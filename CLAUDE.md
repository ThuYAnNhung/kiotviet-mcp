# CLAUDE.md — repo kiotviet-mcp (NPP Thuốc Thú Y An Nhung)

## Cách làm việc với anh An
- Trả lời tiếng Việt, xưng "em", gọi "anh". Anh không phải dân lập trình: giải thích bằng lời thường, ít thuật ngữ.
- Việc lớn: đọc kỹ yêu cầu, hỏi lại điểm chưa rõ (đánh số câu hỏi) trước khi làm.
- Hướng dẫn thao tác: từng bước đánh số, mỗi lệnh một khung riêng để bấm chép.
- Làm xong báo kết quả thật: đã chạy thử chưa, chạy được hay lỗi, file nằm ở đâu.

## Repo có 2 phần độc lập
1. **MCP Server KiotViet** — `main.py`, `requirements.txt`, `render.yaml`.
   - Chạy trên Render: https://kiotviet-mcp.onrender.com (cổng MCP: `/mcp`, kiểu SSE). Gộp PR vào `main` là Render tự cập nhật.
   - 3 mã `KIOTVIET_RETAILER`, `KIOTVIET_CLIENT_ID`, `KIOTVIET_CLIENT_SECRET` khai báo ở Render → Environment. Không bao giờ ghi vào code, commit hay tin nhắn.
   - Server **chỉ đọc** KiotViet (GET). Không thêm công cụ ghi/sửa/xoá dữ liệu nếu anh chưa đồng ý rõ ràng.
   - Cổng `/mcp` khoá bằng `MCP_API_KEY` (đặt trên Render): trợ lý dùng `.../mcp?key=<mã>`, `/k/<mã>/mcp` hoặc header `Authorization: Bearer`. Không bỏ lớp `GacCongMCP`.
   - Giữ `message_path="/messages/"` (có `/` cuối) và danh sách `ALLOWED_HOSTS` có địa chỉ Render, thiếu là trợ lý AI không kết nối được.
   - Sửa xong: chạy `MCP_API_KEY=thu uvicorn main:app --port 8000`, kiểm tra `/` và `curl -N -H "Accept: text/event-stream" "http://localhost:8000/mcp?key=thu"` ra `event: endpoint` (không có `?key=` phải ra 403).
2. **Ảnh & video sản phẩm** — `infographic/`, `brand/`, thư viện ở `requirements-anh-video.txt`, cần ffmpeg.
   - Quy trình đầy đủ: `README.md` phần 2 và `infographic/README.md`.
   - File làm việc và file xuất để ở `~/AnNhung_xuat/<ten-san-pham>/`, **không** để trong repo.
   - Ảnh mạng xã hội và video chỉ có logo An Nhung: không SĐT, địa chỉ, website, QR.

## Git
- Làm trên nhánh `claude/<tên việc>`, commit message tiếng Việt có dấu, nói rõ đổi gì.
- Không force-push, không sửa thẳng `main`. Mở PR để anh xem rồi gộp.
- Đổi cách chạy hay thêm tính năng thì cập nhật `README.md` cùng lúc.
