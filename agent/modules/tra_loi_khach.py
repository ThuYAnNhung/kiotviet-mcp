"""CHỨC NĂNG 1: Trả lời khách tự động (Messenger, bình luận Fanpage, Zalo OA, hoặc dán qua Telegram).

Luồng: tin khách → Claude soạn (tự tra giá/tồn kho) → gửi bản nháp cho anh (Gmail) → anh duyệt (trả lời OK) mới gửi khách.
"""
import logging

from .. import brain, storage
from ..kenh import bao_anh

log = logging.getLogger(__name__)

HE_THONG = """Bạn nhắn tin thay anh An (NPP Thú Y An Nhung) để trả lời khách.
Làm đúng theo phần "khach" trong kiến thức cửa hàng: giọng văn, cách xử lý từng tình huống, bảng viết tắt.
Hỏi giá hoặc còn hàng thì BẮT BUỘC tra kho trước; không bịa giá, liều, tồn kho.
CHỈ TRẢ VỀ đúng nội dung tin nhắn sẽ gửi cho khách, không thêm giải thích."""

TEN_KENH = {
    "messenger": "Messenger",
    "fb_comment": "Bình luận Fanpage",
    "zalo": "Zalo OA",
    "telegram": "Dán từ Telegram",
    "email": "Dán từ email",
}
KENH_DAN_TAY = ("telegram", "email")  # anh dán tin khách vào, tự copy câu trả lời


def xu_ly_tin_khach(kenh: str, khach_id: str, text: str, ten: str = "") -> str:
    """Soạn trả lời cho một tin khách và gửi bản nháp cho anh (Gmail). Trả về mã nháp."""
    lich_su = storage.lay_chat(kenh, khach_id) if kenh not in KENH_DAN_TAY else []
    storage.luu_chat(kenh, khach_id, "khach", text)

    if lich_su:
        hoi_thoai = "\n".join(f"{'Khách' if m['vai_tro'] == 'khach' else 'Shop'}: {m['noi_dung']}" for m in lich_su)
        yeu_cau = f"Hội thoại trước đó:\n{hoi_thoai}\n\nTin mới của khách:\n{text}"
    else:
        yeu_cau = f"Tin nhắn của khách:\n{text}"
    if kenh == "fb_comment":
        yeu_cau += "\n\n(Đây là bình luận công khai: trả lời ngắn 1–2 câu, mời khách nhắn tin Page để tư vấn kỹ, không nêu giá chi tiết.)"

    try:
        nhap = brain.hoi_claude(HE_THONG, yeu_cau, chuc_nang="tra_loi_khach")
    except Exception as e:  # noqa: BLE001
        log.exception("Lỗi soạn trả lời")
        bao_anh.gui(f"⚠️ Không soạn được trả lời cho khách ({TEN_KENH.get(kenh, kenh)}): {e}\n\nTin khách: {text}")
        return ""

    bn_id = storage.tao_ban_nhap(
        "tra_loi_khach", kenh, khach_id, nhap, {"tin_khach": text, "ten": ten}
    )
    ai = f" — {ten}" if ten else ""
    if kenh in KENH_DAN_TAY:
        # Chế độ dán tay: anh tự copy gửi khách, không cần nút gửi
        bao_anh.gui(f"💬 Gợi ý trả lời:\n\n{nhap}")
        storage.cap_nhat_ban_nhap(bn_id, trang_thai="da_gui")
    else:
        bao_anh.gui_ban_nhap(f"📩 {TEN_KENH.get(kenh, kenh)}{ai}\nKhách: {text}", nhap, bn_id)
    return bn_id
