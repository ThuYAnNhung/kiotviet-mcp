"""CHỨC NĂNG 3: Soạn bài Facebook Page (lệnh /dangbai).

Lịch tự đăng mỗi ngày TẮT mặc định (DANG_BAI_TU_DONG=0) vì anh đã có tác vụ 1h42 + GitHub
đăng 5 bài/ngày; bật thêm sẽ trùng.

Mỗi sáng: chọn 1 sản phẩm còn hàng (chưa đăng trong 30 ngày) từ KiotViet → Claude viết bài
→ gửi Telegram cho anh duyệt → bấm ✅ thì đăng lên Page (kèm ảnh sản phẩm nếu có).
"""
import logging
import random

from .. import brain, kiotviet, storage
from ..kenh import telegram

log = logging.getLogger(__name__)

HE_THONG = """Bạn viết bài Facebook Page cho NPP Thú Y An Nhung.
Làm đúng theo phần "dang_bai" trong kiến thức cửa hàng (cấu trúc, giọng văn, tự kiểm).
Chỉ dùng thông tin sản phẩm được cung cấp và kiến thức chuyên môn chắc chắn; không bịa thành phần, liều."""

SCHEMA = {
    "type": "object",
    "properties": {
        "noi_dung": {"type": "string", "description": "Toàn bộ nội dung bài đăng"},
        "hashtag": {"type": "array", "items": {"type": "string"}, "description": "3–6 hashtag, có dấu #"},
    },
    "required": ["noi_dung", "hashtag"],
    "additionalProperties": False,
}


def chon_san_pham() -> dict | None:
    da_dang = storage.da_dang_gan_day()
    ung_vien = []
    for vi_tri in (0, 100, 200):
        ds = kiotviet.danh_sach_san_pham(100, vi_tri)
        ung_vien += [sp for sp in ds if (sp["ton"] or 0) > 0 and sp["ma"] not in da_dang]
        if len(ds) < 100:
            break
    return random.choice(ung_vien) if ung_vien else None


def soan_bai(chu_de: str = "") -> None:
    """Soạn 1 bài và gửi về Telegram chờ duyệt. Gọi theo lịch hoặc lệnh /dangbai."""
    try:
        if chu_de:
            ds = kiotviet.tim_san_pham(chu_de, 1)
            sp = ds[0] if ds else None
        else:
            sp = chon_san_pham()

        if sp:
            yeu_cau = (
                f"Viết bài giới thiệu sản phẩm sau:\n{kiotviet.dinh_dang_sp([sp])}"
                + (f"\nGóc độ anh muốn: {chu_de}" if chu_de else "")
            )
        elif chu_de:
            yeu_cau = f"Viết bài chia sẻ kiến thức chăn nuôi/thú y về chủ đề: {chu_de}"
        else:
            telegram.gui("⚠️ Hôm nay không tìm được sản phẩm còn hàng để đăng bài.")
            return

        bai = brain.hoi_claude_json(HE_THONG, yeu_cau, SCHEMA, chuc_nang="dang_bai")
        noi_dung = bai["noi_dung"].strip() + "\n\n" + " ".join(bai["hashtag"])
        bn_id = storage.tao_ban_nhap(
            "dang_bai",
            "facebook_page",
            "",
            noi_dung,
            {"ma_sp": sp["ma"] if sp else None, "anh": sp["anh"] if sp else None},
        )
        tieu_de = "📝 BÀI ĐĂNG FACEBOOK" + (f" — {sp['ten']}" if sp else "")
        if sp and sp.get("anh"):
            tieu_de += f"\n🖼 Ảnh: {sp['anh']}"
        telegram.gui_ban_nhap(tieu_de, noi_dung, bn_id)
    except Exception as e:  # noqa: BLE001
        log.exception("Lỗi soạn bài")
        telegram.gui(f"⚠️ Lỗi khi soạn bài đăng: {e}")
