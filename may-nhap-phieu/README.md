# Máy nhập phiếu KiotViet (chạy trên máy tính anh An)

KiotViet Public API **không nhận phiếu nhập có hàng quản lý lô/hạn dùng**, và tài khoản KiotViet bắt buộc **thiết bị tin cậy**.
Chương trình này chạy trên máy tính đã đăng nhập KiotViet (Windows hoặc Mac), tự mở web KiotViet bằng Chrome và làm như người:
**+ Nhập hàng → Chọn file dữ liệu → chọn NCC → ghi chú → kiểm tổng tiền → Lưu tạm.**

- **Không bao giờ bấm Hoàn thành.** Anh/anh em kiểm phiếu tạm rồi tự bấm.
- Mọi phiếu vào chi nhánh **Tô Hiệu (Kho 21)**. Không thấy chữ "Tô Hiệu" trên màn hình thì dừng.
- Tổng trên màn hình KiotViet khác tổng bảng kê → **dừng, không lưu**, chụp ảnh.
- Cùng một file đã lưu tạm rồi → không làm lại.
- Điện thoại không chạy được chương trình; anh vẫn gửi đơn vào project Kế toán từ điện thoại, máy tính đang bật sẽ tự nhập.

## Cách giao việc

Kế toán (Claude, project "kế toán trưởng") bỏ vào Google Drive thư mục **KiotViet-NhapPhieu/cho-nhap/** hai file cùng tên:

| File | Nội dung |
|---|---|
| `Hanvet_13-12.xlsx` | Đúng mẫu "MauFileNhapHang" của KiotViet: Mã hàng, Đơn giá, Giảm giá, Số lượng, Lô 1, Hạn sử dụng 1, Số lượng 1… |
| `Hanvet_13-12.json` | `{"ma_ncc": "NCC000045", "tong_tien": 10761000, "so_hoa_don": "00012345", "lech_gia": [{"ten": "Hantox 50ml", "cu": 17700, "moi": 18200}]}` (có thể thêm `chiet_khau_phieu`, `ghi_chu`). `so_hoa_don` bắt buộc; 1 phiếu nhiều HĐ thì ghi danh sách. Máy tự ghép ghi chú phiếu: `HĐ 00012345 \| Lệch giá: Hantox 50ml 17,700 → 18,200`. Thưởng bia, CK cuối tháng không ghi vào phiếu. |

Kết quả: file chuyển sang `da-luu-tam/` (kèm `*.ket-qua.txt` có mã phiếu) hoặc `loi/` (kèm lý do); ảnh màn hình ở `anh-chup/`.

## Cài đặt (1 lần, khoảng 15 phút)

1. **Google Drive cho máy tính**: cài từ https://www.google.com/drive/download/, đăng nhập Gmail của anh. Thư mục `KiotViet-NhapPhieu` sẽ hiện trong ổ Google Drive
   (Windows thường là `G:\My Drive\KiotViet-NhapPhieu`; Mac là `~/Library/CloudStorage/GoogleDrive-<gmail>/My Drive/KiotViet-NhapPhieu`).
2. **Python 3.11 trở lên**: https://www.python.org/downloads/ (Windows: tích ô *Add python.exe to PATH* khi cài).
3. **Tải thư mục `may-nhap-phieu`** của repo này về máy, để ở ổ máy (vd `C:\AnNhung\may-nhap-phieu` hoặc `~/AnNhung/may-nhap-phieu`).
   **Không** để trong Google Drive, vì thư mục `ho-so-chrome` bên trong chứa phiên đăng nhập KiotViet.
4. Mở Terminal (Mac) / Command Prompt (Windows) trong thư mục đó, chạy:
   ```
   pip install -r requirements.txt
   python -m playwright install chromium
   ```
   (Mac: dùng `pip3` và `python3`.)
5. Chép `cau_hinh.mau.json` thành `cau_hinh.json`, sửa:
   - `thu_muc_goc`: đường dẫn thư mục `KiotViet-NhapPhieu` ở bước 1 (Windows viết dấu `/`, vd `G:/My Drive/KiotViet-NhapPhieu`).
   - `dia_chi_nhap_hang`: trên Chrome vào **Giao dịch → Nhập hàng → + Nhập hàng**, chép nguyên địa chỉ trên thanh địa chỉ dán vào.
6. **Đăng nhập lần đầu**: `python nhap_phieu.py --dang-nhap` → cửa sổ Chrome riêng mở ra, anh đăng nhập KiotViet và xác nhận thiết bị
   (mã OTP nếu KiotViet hỏi). Vào được màn hình Nhập hàng thì bấm Enter.
7. **Chạy thử**: `python nhap_phieu.py --thu` → làm 1 phiếu nhưng **dừng trước Lưu tạm** để anh xem. Chụp màn hình gửi Kế toán nếu có gì lạ.
8. **Chạy thật**: bấm đúp `chay_windows.bat` (Windows) hoặc `chay_mac.command` (Mac). Cửa sổ đen để đó, 2 phút xem thư mục 1 lần.
   Muốn tự chạy khi bật máy: Windows đặt lối tắt `chay_windows.bat` vào thư mục Startup (`Win+R` → `shell:startup`);
   Mac: System Settings → General → Login Items → thêm `chay_mac.command`.

## Khi KiotViet đổi giao diện

Chữ trên nút/ô nằm trong `cau_hinh.json` mục `chu_tren_web` (Lưu tạm, Tìm nhà cung cấp, Ghi chú, Cần trả nhà cung cấp, Tô Hiệu).
Sai chữ thì phiếu dừng ở `loi/` kèm ảnh màn hình; gửi ảnh cho Kế toán để sửa.

## Kiểm sau khi lưu tạm

Kế toán đọc lại phiếu tạm qua Public API (đọc được), đối chiếu mã hàng, số lượng, đơn giá, lô, tổng tiền, chi nhánh, rồi báo anh bấm Hoàn thành.
