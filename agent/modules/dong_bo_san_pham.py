"""Đồng bộ mô tả + ảnh sản phẩm từ KiotViet API ra Google Drive (chỉ đọc KiotViet).

0h11 mỗi đêm (sang ngày mới, trước các báo cáo 0h23-0h41), agent trên Mac lấy toàn bộ hàng hóa qua KiotViet API (mã, tên, đơn vị, mô tả, link ảnh)
và ghi tệp `kv_san_pham_mo_ta.json` vào thư mục Google Drive (BACKUP_DIR). Báo cáo khuyến mãi tối thứ Sáu
đọc tệp này để lấy công dụng, đối tượng, liều dùng và ảnh cho trang ưu đãi, kể cả sản phẩm mới tạo.
"""
import html
import json
import logging
import re
from datetime import datetime
from pathlib import Path

from .. import config, kiotviet

log = logging.getLogger(__name__)

TEN_TEP = "kv_san_pham_mo_ta.json"


def _lam_sach(mo_ta: str) -> str:
    s = re.sub(r"<br\s*/?>|</p>|</li>", "\n", mo_ta or "", flags=re.I)
    s = re.sub(r"<[^>]+>", " ", s)
    s = html.unescape(s).replace("\xa0", " ")
    s = re.sub(r"[ \t]+", " ", s)
    s = re.sub(r" *\n *", "\n", s)
    return re.sub(r"\n\s*\n+", "\n", s).strip()


def lay_tat_ca() -> list[dict]:
    """Lấy toàn bộ hàng hóa đang kinh doanh, kèm mô tả và ảnh."""
    ds, vi_tri = [], 0
    while True:
        data = kiotviet._get("/products", {"pageSize": 100, "currentItem": vi_tri, "isActive": "true"})
        trang = data.get("data", [])
        ds += trang
        vi_tri += len(trang)
        if not trang or vi_tri >= data.get("total", 0):
            break
    ma_theo_id = {sp.get("id"): sp.get("code") for sp in ds}
    return [
        {
            "ma": sp.get("code"),
            "ten": sp.get("fullName") or sp.get("name"),
            "don_vi": sp.get("unit"),
            "ma_dvt_co_ban": ma_theo_id.get(sp.get("masterUnitId")) or "",
            "nhom": sp.get("categoryName"),
            "mo_ta": _lam_sach(sp.get("description") or ""),
            "anh": [a for a in (sp.get("images") or []) if isinstance(a, str)],
            "sua_luc": sp.get("modifiedDate") or sp.get("createdDate"),
        }
        for sp in ds
    ]


def dong_bo(thu_muc: str | None = None) -> str | None:
    thu_muc = thu_muc or config.BACKUP_DIR
    if not thu_muc:
        log.warning("Chưa đặt BACKUP_DIR nên không ghi được mô tả sản phẩm")
        return None
    try:
        ds = lay_tat_ca()
    except Exception:  # noqa: BLE001
        log.exception("Lỗi lấy hàng hóa KiotViet")
        return None
    dich = Path(thu_muc) / TEN_TEP
    dich.parent.mkdir(parents=True, exist_ok=True)
    tam = dich.with_suffix(".tmp")
    tam.write_text(
        json.dumps({"cap_nhat": datetime.now().isoformat(timespec="minutes"), "san_pham": ds}, ensure_ascii=False),
        encoding="utf-8",
    )
    tam.replace(dich)
    log.info("Đã ghi %s sản phẩm vào %s", len(ds), dich)
    return str(dich)
