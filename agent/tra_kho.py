"""Tra kho KiotViet từ dòng lệnh (chỉ đọc). Claude Code gọi lệnh này khi chạy bằng gói Claude.

    python -m agent.tra_kho "ivermectin"
"""
import sys

from . import kiotviet

if __name__ == "__main__":
    tu_khoa = " ".join(sys.argv[1:]).strip()
    if not tu_khoa:
        print("Cần từ khóa: python -m agent.tra_kho \"tên hoặc mã\"")
        sys.exit(1)
    print(kiotviet.dinh_dang_sp(kiotviet.tim_san_pham(tu_khoa)))
