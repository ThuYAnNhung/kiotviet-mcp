# Agent An Nhung: hướng dẫn cài đặt

Bản đầy đủ, luôn mới nhất: sổ tay "Agent An Nhung – Sổ tay vận hành" trên claude.ai
(https://claude.ai/artifact/W249DqdJvof5fhdWBLiaY4).

| Chức năng | File | Cách dùng |
|---|---|---|
| Trả lời khách (Messenger, bình luận Fanpage, Zalo OA) | `modules/tra_loi_khach.py` | Tự động khi có tin; cần đường hầm `PUBLIC_URL` |
| Soạn trả lời khi anh dán tin | `modules/tra_loi_khach.py` | thư tiêu đề `khach <tin khách>` |
| Tư vấn thú y | `modules/tu_van_thu_y.py` | thư tiêu đề `bacsi <mô tả ca bệnh>` |
| Soạn bài Facebook lẻ | `modules/dang_bai.py` | thư tiêu đề `dangbai [sản phẩm]` (lịch tự đăng TẮT vì trùng tác vụ 1h42) |
| Tra kho | `modules/dieu_khien.py` | thư tiêu đề `ton <tên sp>` |
| Đổi model, xem chi phí | `modules/dieu_khien.py` | `model opus\|sonnet`, `chiphi` |

## Điều khiển bằng Gmail (từ 07/12/2026, Telegram đã tắt)
- Ra lệnh: gửi thư cho chính mình, TIÊU ĐỀ là lệnh (có dấu hay không đều được), nội dung dài viết trong thân thư.
  Thư `huongdan` để xem lại hướng dẫn. Agent đọc hộp thư mỗi 1 phút, trả lời nối vào đúng luồng thư.
- Duyệt nháp: thư tiêu đề `[An Nhung DUYỆT #mã]`. Bấm Trả lời, gõ `OK` (gửi), `SỬA: nội dung mới` (em gửi lại bản mới để xem), hoặc `BỎ`.
- Chỉ thư có nhãn Đã gửi của chính Gmail anh mới được tính: người ngoài giả địa chỉ anh không ra lệnh được.
  Thư lệnh lạ (không bắt đầu bằng tên lệnh) được bỏ qua, nên ghi chú anh tự gửi mình không bị đụng tới.
- Cài: `bash agent/mac/nhap_gmail.sh` (hỏi địa chỉ Gmail + mật khẩu ứng dụng 16 chữ từ
  myaccount.google.com/apppasswords, thử đăng nhập, ghi `.env`, khởi động lại agent).
- Muốn quay lại Telegram: đặt `KENH_BAO_ANH=telegram` trong `.env` rồi khởi động lại.

Không có gì được gửi cho khách hay đăng lên Page khi anh chưa trả lời OK.

## Cài trên máy Mac (giai đoạn 1: không cần đường hầm; bước Telegram dưới đây đã thay bằng Gmail)
1. Tạo bot: nhắn @BotFather trên Telegram, gõ `/newbot`, lưu token.
2. Trên Mac, mở Terminal:
   ```
   cd ~/CLAUDE && git clone https://github.com/ThuYAnNhung/kiotviet-mcp.git
   cd kiotviet-mcp && git checkout ccr-db682d36-fxi539
   bash agent/mac/cai_dat.sh
   ```
   Lần đầu script tạo file `.env` và mở ra: điền `ANTHROPIC_API_KEY`, 3 dòng `KIOTVIET_...`, `TELEGRAM_BOT_TOKEN`.
3. Chạy lại `bash agent/mac/cai_dat.sh`. Nhắn bất kỳ câu nào cho bot: bot trả lời "Chat ID của bạn: …".
   Điền số đó vào `TELEGRAM_OWNER_CHAT_ID` trong `.env`, chạy lại script lần cuối. Gõ `/help`.

Dữ liệu (nháp, lịch sử chat, chi phí) nằm trong máy và được sao lưu 0h47 mỗi đêm vào
Google Drive, thư mục `AnNhungAgent-saoluu` (giữ 14 ngày).

## Giai đoạn 2: Facebook (cần đường hầm)
Cài Cloudflare Tunnel hoặc ngrok trỏ về `http://127.0.0.1:8787`, đặt `PUBLIC_URL=https://...` trong `.env`,
rồi khai webhook Facebook `PUBLIC_URL/webhook/facebook` (xem sổ tay).

## Zalo OA: hoãn đến khi anh có Official Account.

## Kiểm thử
```
pip install pytest && python -m pytest tests/ -q
```
