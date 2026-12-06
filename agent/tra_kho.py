"""Tra kho KiotViet từ dòng lệnh (chỉ đọc). Claude Code gọi lệnh này khi chạy bằng gói Claude.

    python -m agent.tra_kho "ivermectin"
    python -m agent.tra_kho "florfenicol" "tulathromycin" "doxycycline"   (nhiều từ khóa, mỗi từ khóa tra riêng)
"""
import sys

from . import kiotviet

if __name__ == "__main__":
    ds_tu_khoa = [t.strip() for t in sys.argv[1:] if t.strip()]
    if not ds_tu_khoa:
        print("Cần từ khóa: python -m agent.tra_kho \"tên hoặc mã\" [\"từ khóa 2\" ...]")
        sys.exit(1)
    for tu_khoa in ds_tu_khoa[:12]:
        if len(ds_tu_khoa) > 1:
            print(f"=== {tu_khoa}")
        print(kiotviet.dinh_dang_sp(kiotviet.tim_san_pham(tu_khoa, 8)))
