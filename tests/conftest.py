"""Chặn gửi thư thật khi chạy kiểm thử.

Trước đây chạy pytest làm agent gửi thư "[An Nhung DUYỆT #...] Thuốc cầu trùng ABC"
thật vào Gmail của anh, trong khi nháp chỉ nằm ở cơ sở dữ liệu tạm của bài kiểm thử,
nên anh trả lời OK thì agent báo "Không tìm thấy nháp".
"""
import smtplib

import pytest


class _SmtpGia:
    def __init__(self, *a, **k):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def login(self, *a, **k):
        pass

    def send_message(self, *a, **k):
        pass

    def quit(self):
        pass


@pytest.fixture(autouse=True)
def _khong_gui_thu_that(monkeypatch):
    monkeypatch.setattr(smtplib, "SMTP_SSL", _SmtpGia)
    monkeypatch.setattr(smtplib, "SMTP", _SmtpGia)
