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

- MCP Server chỉ **đọc** KiotViet (GET), không sửa/xoá. **Ngoại lệ duy nhất** (anh An duyệt 14/12/2026): công cụ `tao_phieu_nhap_tam` được tạo phiếu nhập hàng ở trạng thái **Phiếu tạm** (POST /purchaseorders, `isDraft`). Không bao giờ hoàn thành, sửa hay xoá phiếu.
- Dùng `tao_phieu_nhap_tam`: gọi trước với `xac_nhan=False` (xem trước, so giá phiếu nhập gần nhất của NCC), đưa anh xem; lệch giá thì **dừng, báo giá cũ/mới**; anh đồng ý mới gọi `xac_nhan=True`. Lô/hạn dùng anh em bổ sung trên KiotViet. Chi nhánh "Tô Hiệu" = nhập vào Kho 21.
- Không ghi `KIOTVIET_CLIENT_ID`, `KIOTVIET_CLIENT_SECRET` vào code hay commit; chỉ đặt trên Render.
- Server đang chạy: `https://kiotviet-mcp.onrender.com` (cổng MCP: `/mcp`, kiểu SSE).
