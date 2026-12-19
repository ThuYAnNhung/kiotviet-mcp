# Quy chuẩn 5 phong cách xoay vòng (anh An chốt 18/12/2026)

Mỗi sản phẩm 1 bộ ảnh vuông 1080x1080, kiểu xoay vòng theo sổ `_phong_cach_da_dung.csv`:

| Kiểu | File | Bố cục |
|---|---|---|
| 1 | kieu_1.py | Bento (lưới ô) |
| 2 | kieu_2.py | Hero 3D bục studio |
| 3 | kieu_3.py | Chia đôi Vấn đề – Giải pháp |
| 4 | kieu_4.py | Chữ lớn Anton sau chai |
| 5 | kieu_5.py | Bộ 3 ảnh trượt (khung 3600x1200 cắt 3) |

`chung.py`: màu nhóm A–H, mẫu HTML (Anton + Be Vietnam Pro), logo An Nhung góc trên trái 60px (khung 1200), chân trang chính hãng + SĐK, ảnh 5 phiếu thông tin (không logo An Nhung), hàm `xuat()` chụp Playwright 2x, xuất JPG q96 4:4:4, cảnh báo chữ tràn.

Luật: nhãn gốc 100% (chỉ tách nền, làm mờ lô/NSX/HSD); không SĐT/web/QR; không từ cấm. Chi tiết: skill `mo-ta-va-infographic-thu-y`, sổ tay 4 AI mục 7c.

Chạy: `~/.venv-annhung/bin/python kieu_N.py` trong thư mục có `fonts/`, `logo`, ảnh `sp_*.png` đã tách nền.
