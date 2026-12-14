# Báo cáo đêm bằng code (Google Apps Script)

Mã của dự án Apps Script **"An Nhung - Bao cao dem bang code"**. Mỗi đêm đọc Sheet "Bộ não An Nhung" (dữ liệu đồng bộ từ KiotViet) và gửi email báo cáo cho anh An. Không sửa KiotViet, không gửi cho ai khác. Chỉ đọc Sheet, trừ phần chốt sổ khách 22h ghi vào 3 tab `KhachNgay`, `HoSoKhach`, `NhatKyViec`.

| File | Dùng để |
|---|---|
| `Ma.gs` | Toàn bộ mã (dán vào file `Mã.gs` của dự án Apps Script) |
| `appsscript.json` | Cấu hình dự án: múi giờ `Asia/Ho_Chi_Minh`, V8 |
| `ChotSoKhach.gs` | Chốt sổ khách 22h (file thứ 2 của cùng dự án, dán vào file mới `ChotSoKhach.gs`) |
| `test/chay_thu.js` | Chạy thử bằng Node với dữ liệu giả, in email ra màn hình |
| `test/chay_thu_chot_so.js` | Chạy thử chốt sổ khách với dữ liệu giả |

## Các báo cáo và giờ chạy

| Hàm | Giờ chạy (GMT+7) | Nội dung |
|---|---|---|
| `baoCaoTonKho` | hằng ngày ~2h30 | Hết hàng, sắp hết, đề xuất chuyển Kho 31 → Kho 21, cận date, lô hết hạn, gửi công ty, tồn lâu |
| `baoCaoLoiLo` | hằng ngày ~2h50 | Lời lỗ hôm qua, hàng lãi mỏng / lỗ, điểm cần kiểm đúng sai, bán chạy |
| `khachLauChuaMua` | thứ Hai–thứ Bảy ~3h15 | Khách quen 20–45 ngày chưa mua, gợi ý câu mở đầu |
| `baoCaoGiaVon` | hằng ngày ~4h30 | Giá vốn thực theo phiếu nhập (đã chia giảm giá cuối phiếu), giá nhập tăng, lãi sỉ dưới 10% |
| `khachGiamSanLuong` | thứ Năm ~1h20 | Khách ngưng mua / giảm mạnh / bỏ nhóm hàng |
| `datHangNCC` | thứ Bảy ~1h40 | Đề xuất chuyển Kho 31 → Kho 21 trước, sau đó đặt nhà cung cấp phần còn thiếu |
| `baoCaoThang` | ngày 1 ~4h15 | Báo cáo tháng để anh chuyển kế toán |
| `chotSoKhach` | hằng ngày ~22h10 | Chốt sổ khách: ghi tab `KhachNgay`, `HoSoKhach`, `NhatKyViec` từ hóa đơn hôm nay (xem mục dưới) |

Báo cáo nào không có việc cần làm thì không gửi email.

## Chốt sổ khách 22h (`ChotSoKhach.gs`)

Thay tác vụ Claude "22h Chốt sổ khách trong ngày". Đây là phần **duy nhất ghi vào Sheet** (không sửa KiotViet):

- `KhachNgay`: mỗi khách có hóa đơn hôm nay thêm 1 dòng. Đã có dòng cùng Ngày + Mã KH (ví dụ Claude ghi khi lên đơn) thì bỏ qua. Không sửa, không xoá dòng cũ.
- `HoSoKhach`: tra theo `Mã KH`. Code chỉ ghi các cột tính từ hóa đơn: Lần mua cuối, Số đơn 90 ngày, Doanh số 90 ngày, Nhóm hàng hay mua, Top món hay mua (giá thực trả gần nhất = thành tiền ÷ số lượng, bỏ dòng tặng giá 0), Cập nhật; Tên KiotViet khi còn trống. **Không đụng** Tên Zalo, Xưng hô, Deal đã chốt gần đây, Ghi chú riêng. Khách chưa có thì thêm dòng.
- `NhatKyViec`: thêm 1 dòng tóm tắt.
- Bỏ hóa đơn hủy, khách lẻ, Shopee; bỏ hàng tinh bò khỏi Top món. Không ghi SĐT, không ghi công nợ.
- Email chỉ khi có việc cần anh: khách mới vào hồ sơ (bổ sung Tên Zalo / Xưng hô), hoặc KV_HoaDon cũ hơn 6 giờ.
- Phần code không làm được (đọc email đơn hàng, deal, tin Zalo, bộ nhớ Claude) vẫn do Claude ghi khi lên đơn trong ngày.

Cài: tạo file mới tên `ChotSoKhach` trong dự án (dấu **+** cạnh Tệp → Tập lệnh), dán `ChotSoKhach.gs`, Lưu. Chạy `chotSoKhach` một lần để thử, xem 3 tab. Đúng thì chạy `caiDatLichChotSo` một lần để đặt lịch 22h10 mỗi ngày.

## Quy tắc kho đang áp dụng

- **Kho 21** = kho "Kho 21 Tô Hiệu" (hàng sẵn tại cửa hàng, kho bán). **Kho 31** = "Kho kế hoạch (gửi công ty)". "Tô Hiệu" = tổng hai kho.
- Tồn theo kho đọc từ tab `KV_TonTheoKho` (cột `Mã hàng`, `Tồn kho 21`, `Tồn kho 31`) do dự án đồng bộ KiotViet ghi. Dự án đồng bộ phải quy đổi đúng: Kho 21 = dòng "Tô Hiệu" + dòng "Kho 21 Tô Hiệu" của Public API, Kho 31 = dòng "Kho kế hoạch (gửi công ty)". Tab cũ hơn 24 giờ hoặc chưa có thì báo cáo dùng tồn tổng và ghi cảnh báo.
- Lô có tên chứa **"gửi"**, **"công ty nợ"**, **"đăng ký gửi công ty"** (tab `KV_LoHan`, cột `Số lô`) là hàng còn ở công ty: **không tính vào tồn bán được** (trừ khỏi Kho 31), ghi riêng mục / dòng "Gửi công ty". Lô có số lô thật (vd `GUIX99`, `L2301`) vẫn tính bình thường.
- Cận date: còn **dưới 6 tháng** → mục "để biết"; còn **dưới 90 ngày** → 🔥 đẩy deal; đã hết hạn → mục riêng.

## Cài đặt (làm một lần)

1. Mở dự án Apps Script (script.google.com) → file `Mã.gs` → xoá hết, dán toàn bộ `Ma.gs` từ repo này → **Lưu**.
2. **Cài đặt dự án** (biểu tượng bánh răng) → bật "Hiển thị tệp kê khai appsscript.json" nếu muốn chép `appsscript.json`; kiểm tra múi giờ là `(GMT+07:00) Ho Chi Minh`.
3. Cũng trong **Cài đặt dự án** → **Thuộc tính tập lệnh (Script Properties)** → **Thêm thuộc tính**:

   | Thuộc tính | Bắt buộc | Giá trị |
   |---|---|---|
   | `AN_EMAIL` | Có | Email nhận báo cáo |
   | `SHEET_ID` | Có | ID Sheet "Bộ não An Nhung" (đoạn giữa `/d/` và `/edit` trong địa chỉ Sheet) |
   | `ZALO_SHEET_ID` | Không | ID Sheet có tab `DanhSachGui`, để bỏ khách vừa được nhắn Zalo khỏi danh sách "lâu chưa mua". Để trống thì bỏ qua bước này |

   → **Lưu thuộc tính tập lệnh**.
4. Chọn hàm `caiDatLich` → **Chạy** (lần đầu Google hỏi quyền: cho phép đọc Sheet và gửi email). Sau đó chọn `caiDatLich2` → **Chạy**. Hai hàm này xoá lịch cũ rồi tạo lại, chạy lại nhiều lần không bị trùng.
5. Chạy thử ngay: chọn `baoCaoTonKho` → **Chạy**, xem email. Thiếu thuộc tính nào thì nhật ký chạy báo `Chưa đặt Script Property "..."`.

> **Không bao giờ** dán email, ID Sheet, token, mật khẩu vào `Ma.gs` hay bất kỳ file nào trong repo này: repo đang **công khai**. Chỉ đặt trong Script Properties.

## Sửa mã

- Sửa trong repo trước, chạy thử: `node apps-script/bao-cao-dem/test/chay_thu.js` và `node apps-script/bao-cao-dem/test/chay_thu_chot_so.js` (dữ liệu giả, không gửi email), rồi mới dán lên Apps Script.
- Hàm nào lỗi khi chạy theo lịch sẽ gửi email "LỖI báo cáo …" kèm chi tiết; gửi email đó cho Claude để sửa.
