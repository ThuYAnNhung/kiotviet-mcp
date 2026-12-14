# Bàn giao sang chat mới (06/12/2026)

Đọc tệp này trước khi làm tiếp. Nhánh làm việc: `ccr-db682d36-fxi539` (repo ThuYAnNhung/kiotviet-mcp). Không tạo PR khi anh chưa bảo.
Sổ tay vận hành: https://claude.ai/artifact/W249DqdJvof5fhdWBLiaY4 (mục 6 "Quy tắc anh đã chốt").

## Cách làm việc với anh An
- Tiếng Việt, gọi "anh", xưng "em". Trước khi trả lời cuối: xem kỹ câu hỏi, đặt câu hỏi khi chưa rõ. Kết đề xuất bằng "Như vậy anh đồng ý không?".
- Không đưa khóa/mật khẩu vào chat hay vào git; anh tự dán vào `.env` (hoặc dùng lệnh tự ghi như `agent/mac/lay_ma_claude.sh`).
- Không sửa KiotViet, không gửi khách khi anh chưa duyệt, không đọc tab "Token" của Sheet, bỏ mọi thứ về tinh bò.
- Từ cấm: "bà con", "đặc trị", "số 1", "nhất" (kể cả "nhất là", "duy nhất").

## Agent trên Mac mini (đã cài, đang chạy)
- Thư mục: `~/CLAUDE/03_Code_tu_dong_hoa/agent_an_nhung` (bản git 193a9a3). Chạy bằng launchd `vn.annhung.agent`, cổng 127.0.0.1:8787.
- Python 3.12 cài bằng uv ở `~/.local/bin`; Claude Code CLI ở `~/.local/bin/claude`.
- `.env` đã có: KiotViet (3 dòng, đã đổi đúng vị trí), TELEGRAM_BOT_TOKEN (bot mới `@AIAGENT_duyet_lenh_claude_bot`, khóa đã đổi sau khi lộ), DATA_DIR, BACKUP_DIR (Google Drive `AnNhungAgent-saoluu`), CLAUDE_NGUON=goi.
- Địa chỉ API KiotViet đúng là `https://public.kiotapi.com` (đã sửa).
- 0h11 mỗi đêm: lấy mô tả + ảnh toàn bộ hàng (1.770 sản phẩm đang bán) ghi `kv_san_pham_mo_ta.json` lên Drive. 0h47: sao lưu.
- AI chạy bằng GÓI CLAUDE của anh qua `claude -p` (không dùng API trả phí). Agent chỉ được chạy đúng lệnh tra kho `python -m agent.tra_kho` (chỉ đọc).

## VIỆC CÒN DỞ (làm đầu tiên ở chat mới)
1. ✅ XONG 06/12 23:56: `CLAUDE_CODE_OAUTH_TOKEN` đã có (108 ký tự, đã thử đăng nhập được). Lần đầu mã bị cắt còn 79 ký tự vì khung 80 cột; script đã sửa (khung 300 cột, kiểm độ dài, thử mã trước khi ghi). Trước đó: Lần chạy `bash agent/mac/lay_ma_claude.sh` trước hết 10 phút mà anh chưa bấm cho phép. Kết nối thư mục CLAUDE trên Mac (list_computer_folders → request_computer_folder), chạy lại lệnh đó ở chế độ nền, nhắc anh bấm Authorize trên trình duyệt Mac qua TeamViewer, rồi kiểm tra `.env` (chỉ kiểm có/không, không in mã).
2. ✅ XONG 07/12: `TELEGRAM_OWNER_CHAT_ID=6284048604` đã điền (anh gửi số). Nhưng anh thấy Telegram khó dùng → CHUYỂN SANG GMAIL (xem mục dưới). Trước đó: Anh nhắn bot một câu; agent ghi nhật ký "Tin từ người lạ: chat_id=…, tên=…" vào `~/Library/Logs/annhung-agent.log` (tệp này đã bị xóa khi agent đang chạy nên không thấy; `launchctl kickstart -k` tạo lại, đã có từ 06/12 23:56). Đối chiếu tên Telegram của anh rồi điền số vào `.env`, `launchctl kickstart -k gui/$(id -u)/vn.annhung.agent`.
3. ✅ XONG 07/12: Thử qua GMAIL (thay Telegram): thư tiêu đề `huongdan`, `ton ivermectin`, `bacsi heo 50kg sốt bỏ ăn 2 ngày`, `khach 5 enro`.
4. ✅ XONG 07/12: sổ tay mục 4 (cài đặt Mac) và mục 5 đã cập nhật sang Gmail.
- Đưa bản sửa sang Mac: đẩy lên nhánh, trên Mac `git fetch` + xem `git diff --raw HEAD <sha>` + `git merge --ff-only <sha>`.

## Điều khiển bằng Gmail (anh chốt 07/12/2026)
- Anh chốt: duyệt bằng trả lời thư (OK / SỬA: … / BỎ); mọi lệnh tra cứu qua email; TẮT Telegram; gửi từ chính Gmail của anh cho anh (nhãn AnNhung-Agent); Gmail đã bật xác minh 2 bước.
- Mã: `agent/kenh/gmail.py` (SMTP gửi, IMAP đọc mỗi 60 giây, chỉ tính thư có nhãn \\Sent + From đúng địa chỉ anh, bỏ thư có header X-AnNhung-Agent), `agent/kenh/bao_anh.py` (một chỗ gửi tin cho anh, chọn kênh theo `KENH_BAO_ANH`), `dieu_khien.xu_ly_thu`. Thử: `tests/test_gmail.py`.
- Cài trên Mac: anh tạo mật khẩu ứng dụng (myaccount.google.com/apppasswords) rồi chạy `bash agent/mac/nhap_gmail.sh` trong Terminal (tự thử đăng nhập, ghi .env, khởi động lại agent).
- ✅ ĐÃ CHẠY THẬT 07/12 06:20: `GMAIL_DIA_CHI`, `GMAIL_MAT_KHAU_UD`, `KENH_BAO_ANH=email` đã có trong .env trên Mac (anh dán mật khẩu ứng dụng vào chat → NÊN THU HỒI mật khẩu đó, tạo cái mới và chạy `bash agent/mac/nhap_gmail.sh`).
  Đã thử: huongdan, ton ivermectin, bacsi (ca thiếu tin → hỏi 5 câu; ca đủ tin → phác đồ có mã/giá/tồn thật), khach 5 enro. Chưa thử duyệt OK/SỬA/BỎ thật (chưa có tin khách từ Facebook/Zalo).
- Đã sửa 07/12: tra kho trước đây sai hoàn toàn (KiotViet bỏ qua tham số `kw` → trả hàng bất kỳ; tồn nằm trong `inventories` → luôn 0). Nay dùng `name` + cộng tồn các kho. Lệnh tra kho nhận nhiều từ khóa một lần (Claude từng bị chặn khi tự viết vòng lặp for). `main.py` (MCP server cũ) vẫn dùng `kw`, chưa sửa.
- Cần kiểm khi thử thật: điện thoại có báo thư tự gửi cho mình không (Gmail đôi khi không báo thư từ chính mình).

## Kiến thức agent (agent/kien_thuc/)
- `chung/thong_tin_cua_hang.md`: 21 Tô Hiệu BMT, 7h30–17h nghỉ Chủ nhật, freeship đơn lẻ >200k / sỉ >2tr, giao toàn quốc 3–5 ngày, đổi trả theo web.
- `bacsi.md` (từ skill AN-TY-02): phác đồ chuẩn kháng sinh + bổ trợ + hạ sốt + phục hồi; KHÔNG ghi thời gian ngưng thuốc.
- `khach.md` (từ skill AN-TD-03): giọng anh An, bảng viết tắt (enro, colis, linspec... hỏi dạng nước/tiêm/trộn), 10 câu khách hay hỏi.
- `dang_bai.md` (từ skill AN-MK-01), `khuyen_mai.md` (chính sách giá KM). Mỗi lệnh chỉ đọc tệp của nó.

## Anh đã trả lời 07/12 (đã ghi vào agent/kien_thuc/khach.md, bản bcc0958, đã lên Mac)
- Không nhận trả hàng: chỉ khi khách đổi ý hoặc dùng không hết; hàng lỗi, vỡ, sai, hết hạn khi nhận vẫn đổi theo web. ĐÚNG.
- Không ghi nợ: khách mới, khách lẻ thì không ghi nợ; khách quen hỏi nợ thì chuyển anh. ĐÚNG.
- Giảm 5–8%: tính theo số lượng để khích khách lấy thêm, chỉ mời khi đơn khoảng 2 triệu trở lên; mức cụ thể anh duyệt.

## Còn chờ anh
- ✅ XONG 14/12 22:52: Web thuyannhung.com đã sửa 2 trang (id 93 Vận chuyển: hết mã HTML thô, bỏ tinh bò, số 0988 370 387; id 95 Thanh toán: TK TPBank HKD THUOC THU Y AN NHUNG 84519999999, KHÔNG dùng TK cá nhân; bỏ "duy nhất"). Bản cũ lưu trên Mac ở web_sua/sao_luu/. WordPress: tên "An", mật khẩu ứng dụng lưu WP_TEN_DANG_NHAP / WP_MAT_KHAU_UD trong .env Mac (nhập bằng `bash agent/mac/nhap_wordpress_hop_thoai.sh`: hộp thoại, anh chỉ dán). Sửa trang: `.venv/bin/python agent/mac/sua_trang_web.py [--ghi]`.
- Anh đã dán mật khẩu chính wp-admin vào chat 14/12 → nhắc anh ĐỔI mật khẩu chính.
- Agent Gmail trên Mac (kiểm 14/12): chỉ giữ đồng bộ sản phẩm 0h11 + sao lưu 0h47; lệnh email gần như không dùng; trả lời khách FB/Zalo OA chưa từng nhận tin (0 webhook) và TRÙNG với tác vụ "Tin nhắn chờ anh" → không bật, bỏ việc thử duyệt.
- Mật khẩu ứng dụng Gmail đã lộ trong chat: thu hồi, tạo mới, chạy `bash agent/mac/nhap_gmail.sh`.
- ✅ XONG 07/12: 2 tệp sửa dở trên Mac (dieu_khien.py: thư báo cáo [An Nhung] bỏ qua im lặng; test_gmail.py) đã lên nhánh (ebecfdc), Mac đã gộp và khởi động lại agent. Thêm tests/conftest.py (chặn kiểm thử gửi thư thật). Anh chốt: thư anh trả lời vào báo cáo tự động → agent bỏ qua, không ghi nhận.

## Tác vụ định kỳ trên đám mây (chạy gói Claude, khoảng 0h để không ăn khung 5 giờ ban ngày)
- 0h23 hằng ngày Cảnh báo dịch; 0h37 thứ Ba Hiệu quả nhắn khách; 0h37 thứ Năm Khách giảm sản lượng; 0h29 thứ Sáu Khuyến mãi + cập nhật trang ưu đãi https://claude.ai/artifact/GzuNktbYrZkTwbDDnRvwym (km.json, `duyet:false` chờ anh); 0h41 thứ Bảy Đề xuất đặt hàng NCC.
- Anh cần bật Google Sheets (và Google Drive cho tác vụ thứ Sáu), chọn Sonnet trong giao diện tác vụ định kỳ.
