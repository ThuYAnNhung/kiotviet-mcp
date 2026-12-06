"""Báo anh: một chỗ duy nhất để các chức năng gửi tin/bản nháp cho anh.

KENH_BAO_ANH=email (mặc định khi đã có GMAIL_DIA_CHI) → Gmail; =telegram → Telegram.
Khi đang xử lý thư lệnh của anh, câu trả lời được gửi nối vào đúng luồng thư đó.
"""
import threading
from contextlib import contextmanager

from .. import config
from . import gmail, telegram

_ngu_canh = threading.local()


def dung_email() -> bool:
    return config.KENH_BAO_ANH == "email"


@contextmanager
def tra_loi_thu(thu: dict):
    """Trong khối này, mọi tin gửi anh đi thành thư trả lời của `thu`."""
    _ngu_canh.thu = thu
    try:
        yield
    finally:
        _ngu_canh.thu = None


def gui(text: str) -> None:
    if dung_email():
        gmail.gui(text, tra_loi=getattr(_ngu_canh, "thu", None))
    else:
        telegram.gui(text)


def gui_tam(text: str) -> None:
    """Tin chờ kiểu 'đang xử lý...': chỉ gửi trên Telegram, email thì bỏ cho đỡ rác hộp thư."""
    if not dung_email():
        telegram.gui(text)


def gui_ban_nhap(tieu_de: str, noi_dung: str, bn_id: str) -> None:
    if dung_email():
        gmail.gui_ban_nhap(tieu_de, noi_dung, bn_id)
    else:
        telegram.gui_ban_nhap(tieu_de, noi_dung, bn_id)
