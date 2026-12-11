# Quy tắc An Nhung cho mọi phiên làm việc với repo này

Claude đọc file này mỗi khi mở repo `kiotviet-mcp`. Áp dụng cho code, trả lời và tư vấn liên quan KiotViet.

## Kho trên KiotViet (anh An xác nhận 07/12/2026)

- Chỉ có **1 chi nhánh: "Tô Hiệu"** = **kho tổng** = Kho 21 + Kho 31. Không có kho thứ 3.
- **Kho 21** = kho "Kho 21 Tô Hiệu" (hàng có sẵn tại cửa hàng Tô Hiệu).
- **Kho 31** = kho "Kho kế hoạch (gửi công ty)".
- Gọi tắt luôn là **Kho 21** và **Kho 31**; "Tô Hiệu" = tổng hai kho.
- **Cách Public API trả số liệu** (đã đối chiếu với app KiotViet, mã SP217784: app báo tổng 433 = Kho 21 133 + Kho 31 300):
  - `inventories` có 3 dòng: `branchName` "Tô Hiệu" = **số của Kho 21** (133), "Kho kế hoạch (gửi công ty)" = **Kho 31** (300), "Kho 21 Tô Hiệu" = luôn 0.
  - Quy đổi: Kho 21 = dòng "Tô Hiệu" + dòng "Kho 21 Tô Hiệu"; Kho 31 = dòng "Kho kế hoạch (gửi công ty)"; Tồn tổng = cộng tất cả.

## Lô hàng ở Kho 31

- Lô có **số lô thật** → hàng **có thật ở Kho 31**.
- Lô có tên chứa **"gửi"**, **"công ty nợ"**, **"đăng ký gửi công ty"** → hàng **còn nằm ở công ty**, chưa về Kho 31.
- Khi báo tồn để **bán hàng**: **không cộng** các lô gửi công ty vào tồn bán được; ghi **một dòng riêng** "Gửi công ty: …" để anh biết còn lấy được.
- Public API: thêm `includeBatchExpires=true` → mảng `productBatchExpires` (batchName, expireDate, onHand, branchId).

## Cách báo tồn kho

- Hỏi để **bán hàng, báo giá, tư vấn khách** → báo **tồn tổng** (đã trừ lô gửi công ty).
- Hỏi về **kho, chuyển kho, đặt hàng nhà cung cấp (NCC), đặt hàng của khách / lên đơn, nhập hàng** → **tách Kho 21 / Kho 31**, kèm số khách đặt và lô gửi công ty.

## Ưu tiên khi tư vấn / gợi ý hàng

1. Hàng **tồn nhiều nhất** lên đầu.
2. Hàng **cận date**, ghi rõ hạn dùng (anh An chốt 07/12/2026, áp dụng cho mọi skill):
   - Lô còn hạn **dưới 6 tháng** → báo **để biết**.
   - Lô còn hạn **dưới 90 ngày** (hoặc đã hết hạn) → **đẩy deal** 🔥.
3. Hàng **vừa phân khúc giá của khách**: xác định theo **lịch sử mua** (hóa đơn cũ của khách trên KiotViet). Món khách **đã mua từ 2 hóa đơn trở lên** luôn tính là vừa phân khúc (anh An chốt 07/12/2026).

## Bảo mật và an toàn dữ liệu

- MCP Server chỉ **đọc** KiotViet (GET), không thêm/sửa/xoá.
- Không ghi `KIOTVIET_CLIENT_ID`, `KIOTVIET_CLIENT_SECRET` vào code hay commit; chỉ đặt trên Render.
- Server đang chạy: `https://kiotviet-mcp.onrender.com` (cổng MCP: `/mcp`, kiểu SSE).

## Gửi tin Zalo: không bao giờ gửi tin cụt (anh An chốt 11/12/2026)

Lỗi 11/12: tin báo xe chỉ tới khách dòng "🚚 AN NHUNG BÁO XE NHẬN HÀNG", vì tác vụ gõ tin trên Zalo Web và phím Enter (xuống dòng) = gửi. Áp dụng cho mọi tác vụ/skill gửi Zalo Web (khách, nhóm NPP AN NHUNG, nhóm làm toa, chị Mai...):

1. Không gõ tin bằng phím, không gõ từng dòng, không nhấn Enter/Shift+Enter giữa chừng.
2. Chỉ chép và dán nguyên khối 1 lần: ClipboardEvent('paste') với DataTransfer chứa nguyên văn tin, dispatch vào ô `#richInput`.
3. Trước khi nhấn Enter: đọc lại nội dung ô soạn và chụp màn hình; chỉ gửi khi có đủ dòng đầu và dòng cuối. Thiếu thì xóa, dán lại 1 lần; vẫn thiếu thì không gửi, báo anh.
4. Nhấn Enter đúng 1 lần, rồi đọc bong bóng tin vừa gửi; bị cụt thì không tự gửi lại, ghi "Gửi cụt – chờ anh" và báo anh ngay.
