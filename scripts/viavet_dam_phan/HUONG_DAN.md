# Lấy số liệu Viavet Việt Anh để đàm phán giá

Script chỉ **đọc** dữ liệu KiotViet, không sửa gì trên gian hàng.

## Bước 1. Cài Python (làm 1 lần)
- **Windows 11:** tải Python 3.10 trở lên tại python.org. Khi cài, **tích ô "Add Python to PATH"**.
- **macOS:** mở Terminal, gõ `python3 --version`. Nếu chưa có, máy sẽ gợi ý cài.

## Bước 2. Tải thư mục này về máy
Tải thư mục `scripts/viavet_dam_phan` về, ví dụ để ở `Documents\viavet_dam_phan`.

## Bước 3. Cài thư viện (làm 1 lần)
Mở **Command Prompt** (Windows) hoặc **Terminal** (macOS) trong thư mục đó rồi gõ:
```
pip install -r requirements.txt
```
(macOS dùng `pip3`.)

## Bước 4. Điền khóa API
1. Trên KiotViet: **Thiết lập → Thiết lập kết nối API** → lấy **Client ID** và **Mã bảo mật (Client Secret)**.
2. Đổi tên file `.env.mau` thành `.env`, mở bằng Notepad và điền vào hai dòng `KIOTVIET_CLIENT_ID=` và `KIOTVIET_CLIENT_SECRET=`.
3. **Không gửi file .env cho ai, kể cả gửi vào chat.**

## Bước 5. (Nên làm) Điền thông tin đàm phán
Mở `thong_tin_dam_phan.json` bằng Notepad, điền chiết khấu, thưởng, hạn thanh toán, công nợ, mục tiêu và giá hàng thay thế. Ô nào chưa có thì để trống.

## Bước 6. Chạy
```
python lay_du_lieu_viavet.py
```
(macOS dùng `python3`.) Script chạy khoảng 5–20 phút, tùy số hóa đơn trong năm.

## Kết quả nằm trong thư mục `ket_qua/`
| File | Dùng để |
|---|---|
| `viavet_dam_phan.html` | Mở bằng Chrome: 3 tab (top số lượng, top doanh thu, đàm phán) |
| `viavet_2026.xlsx` | Bảng đầy đủ mọi mặt hàng Viavet: **gửi file này cho em để em tư vấn sát hơn** |
| `nhat_ky.txt` | Nhật ký chạy, gửi cho em nếu có lỗi |

## Khi gặp lỗi
- `Không lấy được token`: sai Client ID hoặc Secret.
- `Không thấy NCC nào khớp từ khóa`: sửa `NCC_TU_KHOA` trong `.env` theo đúng tên NCC trên KiotViet.
- Lỗi kết nối tới `public.kiotapi.com`: thêm dòng `KIOTVIET_API_URL=https://public.kiotviet.vn` vào `.env`.
- Số lượng hoặc doanh thu lệch với báo cáo KiotViet: gửi `nhat_ky.txt` cho em. Dòng "Trạng thái phiếu nhập/hóa đơn" trong nhật ký cho biết những trạng thái nào đang được tính.
