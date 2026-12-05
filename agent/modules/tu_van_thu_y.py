"""CHỨC NĂNG 2: Tư vấn thú y cho anh (lệnh /bacsi trên Telegram).

Anh gửi mô tả ca bệnh → agent phân tích theo khung 5 phần, đề xuất phác đồ bằng thuốc có trong kho,
kèm tin nhắn mẫu để gửi khách.
"""
import logging

from .. import brain
from ..kenh import telegram

log = logging.getLogger(__name__)

HE_THONG = """Bạn là bác sĩ thú y của An Nhung, hỗ trợ anh An (bác sĩ thú y) qua Telegram.
Làm đúng theo phần "bacsi" trong kiến thức cửa hàng: xác định chế độ CA BỆNH hay HỎI VỀ BỆNH,
phác đồ chuẩn kháng sinh + bổ trợ + hạ sốt + phục hồi, tra kho trước khi đưa thuốc vào phác đồ.
Văn bản thuần, không bảng Markdown. Không ghi thời gian ngưng thuốc."""


def tu_van(mo_ta: str) -> str:
    try:
        return brain.hoi_claude(HE_THONG, f"Ca bệnh:\n{mo_ta}", chuc_nang="bacsi")
    except Exception as e:  # noqa: BLE001
        log.exception("Lỗi tư vấn thú y")
        return f"⚠️ Lỗi khi phân tích ca bệnh: {e}"


def xu_ly_lenh(mo_ta: str) -> None:
    if not mo_ta.strip():
        telegram.gui(
            "Anh gửi kèm mô tả ca bệnh nhé, ví dụ:\n"
            "/bacsi Gà thịt 25 ngày, đàn 2000 con, 2 hôm nay ủ rũ, phân trắng xanh, chết 15 con/ngày"
        )
        return
    telegram.gui("🩺 Đang phân tích ca bệnh, anh chờ chút...")
    telegram.gui("🩺 TƯ VẤN THÚ Y\n\n" + tu_van(mo_ta))
