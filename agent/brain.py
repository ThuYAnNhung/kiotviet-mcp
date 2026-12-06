"""Bộ não Claude dùng chung: gọi Claude, cho phép Claude tự tra kho KiotViet khi cần."""
import json
import logging
import subprocess
import sys
from pathlib import Path

import anthropic

from . import config, kiotviet, storage

log = logging.getLogger(__name__)

_client = anthropic.Anthropic()  # đọc ANTHROPIC_API_KEY từ biến môi trường

# Công cụ Claude được phép dùng (chỉ đọc, không thay đổi dữ liệu)
CONG_CU = [
    {
        "name": "tra_cuu_kho",
        "description": (
            "Tra cứu sản phẩm/thuốc trong kho KiotViet của An Nhung theo tên, hoạt chất hoặc mã. "
            "Trả về giá bán, số lượng tồn và mô tả. Luôn dùng công cụ này trước khi báo giá, "
            "báo còn/hết hàng hoặc đề xuất thuốc cho khách."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "tu_khoa": {"type": "string", "description": "Tên, hoạt chất hoặc mã sản phẩm"},
            },
            "required": ["tu_khoa"],
            "additionalProperties": False,
        },
        "strict": True,
    }
]


MODEL_TAT = {"opus": "claude-opus-5-5", "sonnet": "claude-sonnet-5-5"}
# Giá USD / 1 triệu token: (vào, ra, đọc cache, ghi cache)
BANG_GIA = {"claude-opus-5-5": (4.0, 20.0, 0.20, 5.0), "claude-sonnet-5-5": (2.0, 10.0, 0.10, 2.5)}


def model_hien_tai() -> str:
    """Model đang dùng: anh đổi bằng lệnh /model trên Telegram, không cần cài lại."""
    return storage.kv_get("model") or config.CLAUDE_MODEL


def _ghi_chi_phi(res, chuc_nang: str) -> None:
    try:
        u = res.usage
        storage.ghi_su_dung(
            res.model or model_hien_tai(), chuc_nang, u.input_tokens or 0, u.output_tokens or 0,
            getattr(u, "cache_read_input_tokens", 0) or 0, getattr(u, "cache_creation_input_tokens", 0) or 0,
        )
    except Exception:  # noqa: BLE001
        log.warning("Không ghi được chi phí", exc_info=True)


def uoc_tinh_usd(dong: dict) -> float:
    gia = BANG_GIA.get(dong["model"], BANG_GIA["claude-opus-5-5"])
    return (dong["vao"] * gia[0] + dong["ra"] * gia[1] + dong["cache_doc"] * gia[2] + dong["cache_ghi"] * gia[3]) / 1e6


def _chay_cong_cu(ten: str, dau_vao: dict) -> tuple[str, bool]:
    try:
        if ten == "tra_cuu_kho":
            return kiotviet.dinh_dang_sp(kiotviet.tim_san_pham(dau_vao["tu_khoa"])), False
        return f"Công cụ không tồn tại: {ten}", True
    except Exception as e:  # noqa: BLE001
        log.exception("Lỗi công cụ %s", ten)
        return f"Lỗi khi tra cứu: {e}", True


# Mỗi lệnh chỉ đọc tệp của nó (đỡ tốn lượt dùng, và /khach không bao giờ thấy chính sách giá vốn)
KIEN_THUC_THEO_LENH = {
    "bacsi": ["bacsi.md"],
    "tra_loi_khach": ["khach.md"],
    "dang_bai": ["dang_bai.md"],
    "khuyen_mai": ["khuyen_mai.md"],
}


def doc_kien_thuc(chuc_nang: str = "khac") -> str:
    """Ghép kiến thức chung (agent/kien_thuc/chung/*.md) với tệp riêng của lệnh đang chạy."""
    tep = sorted((config.KIEN_THUC_DIR / "chung").glob("*.md"))
    tep += [config.KIEN_THUC_DIR / t for t in KIEN_THUC_THEO_LENH.get(chuc_nang, [])]
    return "\n\n".join(f"## {f.stem}\n{f.read_text(encoding='utf-8')}" for f in tep if f.exists())


THU_MUC_REPO = Path(__file__).resolve().parent.parent


def _van_ban(tin_nhan: str | list) -> str:
    if isinstance(tin_nhan, str):
        return tin_nhan
    return "\n".join(b.get("text", "") for b in tin_nhan if isinstance(b, dict) and b.get("type") == "text")


def _hoi_qua_goi(he_thong: str, tin_nhan: str | list, *, dung_kho: bool, chuc_nang: str,
                 schema: dict | None = None) -> dict:
    """Chạy Claude Code (`claude -p`) bằng gói Claude của anh. Chỉ cho phép đúng 1 lệnh tra kho (chỉ đọc)."""
    he_thong = he_thong + "\n\n# KIẾN THỨC CỬA HÀNG\n" + doc_kien_thuc(chuc_nang)
    lenh = [
        config.CLAUDE_BIN, "-p", "--output-format", "json", "--model", model_hien_tai(),
        "--effort", config.CLAUDE_EFFORT, "--no-session-persistence", "--strict-mcp-config",
        "--disable-slash-commands", "--permission-mode", "dontAsk", "--max-turns", "8",
    ]
    if dung_kho:
        tra = f"{sys.executable} -m agent.tra_kho"
        he_thong += (
            "\n\n# TRA KHO\nĐể tra sản phẩm/giá/tồn trong kho KiotViet, chạy đúng lệnh Bash: "
            f'{tra} "từ khóa 1" "từ khóa 2" ... (tối đa 12 từ khóa, mỗi từ khóa tra riêng). '
            "Lệnh phải bắt đầu NGUYÊN VĂN như trên: không cd, không biến, không vòng lặp for, "
            "không nối lệnh bằng ; && |, không head/grep. Lệnh khác sẽ bị chặn. "
            "Muốn tra nhiều hoạt chất thì đưa hết vào một lệnh. "
            "Luôn tra trước khi báo giá, báo còn/hết hàng hoặc đề xuất thuốc."
        )
        lenh += ["--tools", "Bash", "--allowedTools", f"Bash({tra}:*)"]
    else:
        lenh += ["--tools", ""]
    if schema:
        lenh += ["--json-schema", json.dumps(schema, ensure_ascii=False)]
    lenh += ["--system-prompt", he_thong]
    kq = subprocess.run(lenh, input=_van_ban(tin_nhan), capture_output=True, text=True,
                        cwd=THU_MUC_REPO, timeout=900)
    try:
        data = json.loads(kq.stdout)
    except json.JSONDecodeError:
        log.error("Claude Code lỗi (mã %s): %s", kq.returncode, (kq.stderr or kq.stdout)[-500:])
        raise RuntimeError("Claude Code không trả kết quả") from None
    if data.get("permission_denials"):
        log.warning("Claude Code bị chặn lệnh: %s",
                    json.dumps(data["permission_denials"], ensure_ascii=False)[:800])
    u = data.get("usage") or {}
    try:
        storage.ghi_su_dung(model_hien_tai(), chuc_nang, u.get("input_tokens", 0), u.get("output_tokens", 0),
                            u.get("cache_read_input_tokens", 0), u.get("cache_creation_input_tokens", 0))
    except Exception:  # noqa: BLE001
        log.warning("Không ghi được lượt dùng", exc_info=True)
    if data.get("is_error"):
        log.error("Claude Code báo lỗi: %s", str(data.get("result"))[:500])
        raise RuntimeError(f"Claude Code báo lỗi: {str(data.get('result'))[:200]}")
    return data


def hoi_claude(
    he_thong: str, tin_nhan: str | list, *, dung_kho: bool = True, max_vong: int = 6, chuc_nang: str = "khac"
) -> str:
    """Gửi yêu cầu tới Claude, tự xử lý vòng gọi công cụ, trả về câu trả lời cuối cùng."""
    if config.CLAUDE_NGUON == "goi":
        return (_hoi_qua_goi(he_thong, tin_nhan, dung_kho=dung_kho, chuc_nang=chuc_nang).get("result") or "").strip()
    messages = [{"role": "user", "content": tin_nhan}]
    system = [
        {
            "type": "text",
            "text": he_thong + "\n\n# KIẾN THỨC CỬA HÀNG\n" + doc_kien_thuc(chuc_nang),
            "cache_control": {"type": "ephemeral"},
        }
    ]

    for _ in range(max_vong):
        try:
            res = _client.beta.messages.create(
                model=model_hien_tai(),
                max_tokens=16000,
                system=system,
                messages=messages,
                tools=CONG_CU if dung_kho else anthropic.omit,
                output_config={"effort": config.CLAUDE_EFFORT},
                # Nếu bị từ chối vì bộ lọc an toàn, tự chuyển sang model dự phòng
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
            )
        except anthropic.APIStatusError as e:
            log.error("Lỗi Claude API (%s): %s", e.status_code, e.message)
            raise
        except anthropic.APIConnectionError:
            log.error("Không kết nối được Claude API")
            raise

        _ghi_chi_phi(res, chuc_nang)
        if res.stop_reason == "refusal":
            return "(Claude không soạn được nội dung cho yêu cầu này — anh vui lòng tự trả lời.)"

        if res.stop_reason == "pause_turn":
            messages.append({"role": "assistant", "content": res.content})
            continue

        if res.stop_reason == "tool_use":
            messages.append({"role": "assistant", "content": res.content})
            ket_qua = []
            for b in res.content:
                if b.type == "tool_use":
                    noi_dung, loi = _chay_cong_cu(b.name, b.input)
                    ket_qua.append(
                        {"type": "tool_result", "tool_use_id": b.id, "content": noi_dung, "is_error": loi}
                    )
            messages.append({"role": "user", "content": ket_qua})
            continue

        return "\n".join(b.text for b in res.content if b.type == "text").strip()

    return "(Agent tra cứu quá nhiều lần mà chưa xong — anh kiểm tra lại giúp.)"


def hoi_claude_json(he_thong: str, tin_nhan: str, schema: dict, chuc_nang: str = "khac") -> dict:
    """Gọi Claude và nhận về JSON đúng cấu trúc (dùng cho bài đăng)."""
    if config.CLAUDE_NGUON == "goi":
        data = _hoi_qua_goi(he_thong, tin_nhan, dung_kho=False, chuc_nang=chuc_nang, schema=schema)
        return data.get("structured_output") or json.loads(data.get("result") or "{}")
    res =_client.beta.messages.create(
        model=model_hien_tai(),
        max_tokens=16000,
        system=he_thong + "\n\n# KIẾN THỨC CỬA HÀNG\n" + doc_kien_thuc(chuc_nang),
        messages=[{"role": "user", "content": tin_nhan}],
        output_config={"effort": config.CLAUDE_EFFORT, "format": {"type": "json_schema", "schema": schema}},
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
    )
    _ghi_chi_phi(res, chuc_nang)
    if res.stop_reason == "refusal":
        raise RuntimeError("Claude từ chối yêu cầu")
    text = next(b.text for b in res.content if b.type == "text")
    return json.loads(text)
