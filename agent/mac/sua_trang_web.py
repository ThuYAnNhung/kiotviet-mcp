"""Thay nội dung 2 trang chính sách thuyannhung.com bằng bản trong web_sua/.

Chạy thử (không ghi):   .venv/bin/python agent/mac/sua_trang_web.py
Ghi thật:               .venv/bin/python agent/mac/sua_trang_web.py --ghi

- Đọc WP_TEN_DANG_NHAP / WP_MAT_KHAU_UD trong .env (không in ra).
- Trước khi ghi: lưu nguyên bản cũ (raw) vào web_sua/sao_luu/<id>_<giờ>.txt để quay lại được.
- Chỉ thay phần giữa [col ...] và [/col] của trang (giữ khung Flatsome [row][col]).
- WordPress tự giữ Bản sửa đổi: hỏng thì vào Trang → Bản sửa đổi để khôi phục.
"""
import base64
import os
import json
import re
import sys
import time
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
WEB = "https://thuyannhung.com/wp-json/wp/v2/pages/"
TRANG = {93: "van_chuyen_va_giao_nhan.html", 95: "phuong_thuc_thanh_toan.html"}
TU_CAM = ["tinh bò", "nitơ", "duy nhất", "đặc trị", "số 1", "bà con", "[Quý khách vui lòng điền", "&lt;h"]


def _env() -> dict:
    kq = {k: os.environ[k] for k in ("WP_TEN_DANG_NHAP", "WP_MAT_KHAU_UD") if os.environ.get(k)}
    if len(kq) == 2:
        return kq
    for dong in ((REPO / ".env").read_text().splitlines() if (REPO / ".env").exists() else []):
        if "=" in dong and not dong.lstrip().startswith("#"):
            k, _, v = dong.partition("=")
            kq[k.strip()] = v.strip().strip('"').strip("'")
    return kq


def _goi(url: str, tk: str, du_lieu: dict | None = None) -> dict:
    rq = urllib.request.Request(url, headers={"Authorization": "Basic " + tk, "User-Agent": "AnNhung-Agent",
                                              "Content-Type": "application/json"},
                                data=json.dumps(du_lieu).encode() if du_lieu else None,
                                method="POST" if du_lieu else "GET")
    return json.load(urllib.request.urlopen(rq, timeout=60))


def thay_trong_col(raw: str, moi: str) -> str:
    m1 = re.search(r"\[col\b[^\]]*\]", raw)
    i2 = raw.rfind("[/col]")
    if not m1 or i2 < m1.end():
        raise RuntimeError("Không thấy khung [col]...[/col] trong trang, em dừng để không làm hỏng trang.")
    return raw[: m1.end()] + "\n\n" + moi.strip() + "\n\n" + raw[i2:]


def main() -> None:
    ghi = "--ghi" in sys.argv
    e = _env()
    if not e.get("WP_TEN_DANG_NHAP") or not e.get("WP_MAT_KHAU_UD"):
        sys.exit("❌ Chưa có WordPress trong .env. Chạy: bash agent/mac/nhap_wordpress.sh")
    tk = base64.b64encode(f"{e['WP_TEN_DANG_NHAP']}:{e['WP_MAT_KHAU_UD']}".encode()).decode()
    sao_luu = REPO / "web_sua" / "sao_luu"
    sao_luu.mkdir(exist_ok=True)
    gio = time.strftime("%Y%m%d_%H%M%S")
    for pid, ten in TRANG.items():
        moi = (REPO / "web_sua" / ten).read_text()
        cu = _goi(f"{WEB}{pid}?context=edit", tk)
        raw = cu["content"]["raw"]
        (sao_luu / f"{pid}_{gio}.txt").write_text(raw)
        noi_dung = thay_trong_col(raw, moi)
        print(f"• Trang {pid} «{cu['title']['raw']}»: cũ {len(raw)} ký tự → mới {len(noi_dung)} ký tự; đã sao lưu {pid}_{gio}.txt")
        if not ghi:
            continue
        _goi(f"{WEB}{pid}", tk, {"content": noi_dung})
        html = _goi(f"{WEB}{pid}?_fields=content", tk)["content"]["rendered"]
        con = [t for t in TU_CAM if t in html]
        print(f"  ✅ Đã cập nhật. Kiểm tra: {'CÒN ' + ', '.join(con) if con else 'sạch (không còn mã thô, chữ mẫu, từ cấm)'}")
    if not ghi:
        print("Chạy thử xong, CHƯA ghi. Thêm --ghi để ghi thật.")


if __name__ == "__main__":
    main()
