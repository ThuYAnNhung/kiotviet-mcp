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

## Web thuyannhung.com: càng mua càng rẻ, combo, free ship (anh An chốt 17/12/2026)

- Web bán **mã lẻ thật**. **Không tạo mã combo** (cả trên web lẫn trên KiotViet), không dùng mã combo có sẵn của KiotViet (vd SP218402, SP218403). Đơn web đồng bộ về KiotViet bằng plugin (lấy mã qua API KiotViet), nên mỗi dòng đơn là mã lẻ đúng số lượng. Khác với sàn: combo 5/10/20 trên Shopee/TikTok dùng SKU `CBx-<mã KV>` và không đồng bộ KiotViet (xem skill TMĐT, anh chốt 15/12/2026).
- Có **2 loại giảm giá**, cả hai đều **phải hiển thị trên web cho khách thấy** (dưới giá sản phẩm, khối "Mua kèm tiết kiệm", giỏ hàng, thanh toán):
  1. **Càng mua càng rẻ**, một bảng chung cho mọi mã, tính trên cùng một mã: mua **2–4 giảm 5%**, **5–9 giảm 10%**, **10 trở lên giảm 15%** so với giá web. **Sàn là giá sỉ** (không bậc nào thấp hơn giá sỉ). Làm tròn hàng trăm đồng. Chỉ áp cho đơn vị lẻ (lọ, gói, chai); thùng/hộp không áp; mã chưa có giá sỉ thì không có bậc giá.
  2. **Combo riêng từng món**: anh chọn bộ món và mức giảm riêng, cài như luật giảm từng dòng, vẫn là mã lẻ. Chưa chốt: khi trùng bảng chung thì lấy mức rẻ hơn (em đề xuất, chờ anh).
- **Free ship đơn từ 200.000đ, toàn quốc.** Phí ship thực khoảng 22k cho hàng dưới 2kg. Web chỉ **hiển thị** free ship hoặc mức ship; **phí ship anh nhập tay trên KiotViet** (nên ghi chú đơn web "FREE SHIP" hoặc số tiền ship). Câu dùng cho bot: "Đơn từ 200.000đ miễn phí ship toàn quốc (hàng dưới 2kg)."
- Bot Zalo OA (Apps Script "OA Bot An Nhung"): tab `BangGia_OA` có thêm 3 cột H, I, J (giá mua 2-4, 5-9, 10+) tính bằng công thức từ giá web, có sàn giá sỉ; bot chỉ đọc 3 cột này, không đọc giá sỉ. Bot vẫn **chế độ nháp**; chỉ bật `DRY_RUN=0` sau khi kiểm chữ ký webhook và anh cho phép.
- Chưa chốt / chưa kiểm: cách plugin đồng bộ đẩy giá giảm từng dòng về KiotViet (cần thử 1 đơn thật); bỏ nhãn "-12%" và giá gốc gạch ngang hiện tại (web đang bán bằng giá KiotViet nhân 1,10, "giá gốc" nhân 1,25).

## Bảo mật và an toàn dữ liệu

- MCP Server chỉ **đọc** KiotViet (GET). **Ngoại lệ** (anh An duyệt 14/12/2026), chỉ cho phiếu nhập hàng NCC:
  - `tao_phieu_nhap_tam`: tạo phiếu nhập ở trạng thái **Phiếu tạm** (POST /purchaseorders, `isDraft`).
  - `hoan_thanh_phieu_nhap`: điền lô/hạn dùng và **hoàn thành** một phiếu tạm (PUT /purchaseorders/{id}).
  - Không xoá phiếu, không sửa phiếu đã hoàn thành, không sửa số lượng/đơn giá.
  - **Cả 2 công cụ này đang TẮT** (anh An duyệt 14/12/2026): server không đăng ký chúng trừ khi đặt `MCP_CONG_CU_GHI=1` trên Render. Trợ lý không thấy công cụ thì không tự bật, báo anh.

## Quy trình nhập hàng NCC (anh An chốt 14/12/2026)

1. Anh gửi bảng kê/đơn nhập → kiểm số học, gọi `tao_phieu_nhap_tam` với `xac_nhan=False` (xem trước, so giá phiếu nhập gần nhất của NCC). **Lệch giá → dừng, báo anh giá cũ/giá mới**, không làm phiếu. Khớp → `xac_nhan=True` (Lưu tạm). **Mọi phiếu nhập vào Kho 21** (chi nhánh "Tô Hiệu", anh An chốt 14/12/2026; công cụ không cho chọn chi nhánh khác). Bảng kê có chiết khấu thì ghi cột chiết khấu (tiền/đv hoặc %) và `chiet_khau_phieu`; `tong_tien` = tổng phải trả sau chiết khấu. Công cụ chặn trùng với phiếu tạm và phiếu đã nhập (kể cả nhập tay) của NCC trong 7 ngày; ghi số bảng kê vào `ghi_chu`.
2. Anh gửi **ảnh lô/hạn dùng** trên bao bì → trợ lý tự đọc ảnh, lập bảng `mã hàng | số lô | hạn dùng`, đưa anh xác nhận. Chữ mờ/không chắc → hỏi anh, không đoán.
3. Anh nói **DUYỆT** phiếu nào → gọi `hoan_thanh_phieu_nhap` (xem trước rồi `xac_nhan=True`) để hoàn thành cho bán được. Món chưa có lô từ ảnh: lấy **lô của phiếu nhập gần nhất** (`cach_chon_lo="gan_nhat"`, mặc định) hoặc **lô hạn dùng lâu nhất** (`"han_lau_nhat"`); không có thì hỏi anh.
4. Công cụ ghi lô vào phiếu tạm trước, đọc lại; KiotViet không giữ lô thì dừng (phiếu vẫn tạm), báo anh em nhập lô tay theo bảng. Xong báo mã phiếu, trạng thái, tổng tiền, lô từng dòng.
5. **Hàng quản lý lô/hạn dùng** (API KiotViet từ chối, thử thật 14/12/2026): làm file Excel đúng mẫu `MauFileNhapHang` (cột Lô 1, Hạn sử dụng 1, Số lượng 1…) + file `.json` cùng tên (`ma_ncc`, `tong_tien`, `ghi_chu`), bỏ vào Google Drive `KiotViet-NhapPhieu/cho-nhap/`. Chương trình `may-nhap-phieu/` trên máy tin cậy của anh An tự nhập file trên web và **Lưu tạm** (không bao giờ Hoàn thành). Sau đó đọc lại phiếu tạm qua API để kiểm, báo anh bấm Hoàn thành.
- Không ghi `KIOTVIET_CLIENT_ID`, `KIOTVIET_CLIENT_SECRET` vào code hay commit; chỉ đặt trên Render.
- Server đang chạy: `https://kiotviet-mcp.onrender.com` (cổng MCP: `/mcp`, kiểu SSE).

## Gửi tin Zalo: không bao giờ gửi tin cụt (anh An chốt 11/12/2026)

Lỗi 11/12: tin báo xe chỉ tới khách dòng "🚚 AN NHUNG BÁO XE NHẬN HÀNG", vì tác vụ gõ tin trên Zalo Web và phím Enter (xuống dòng) = gửi. Áp dụng cho mọi tác vụ/skill gửi Zalo Web (khách, nhóm NPP AN NHUNG, nhóm làm toa, chị Mai...):

1. Không gõ tin bằng phím, không gõ từng dòng, không nhấn Enter/Shift+Enter giữa chừng.
2. Chỉ chép và dán nguyên khối 1 lần: ClipboardEvent('paste') với DataTransfer chứa nguyên văn tin, dispatch vào ô `#richInput`.
3. Trước khi nhấn Enter: đọc lại nội dung ô soạn và chụp màn hình; chỉ gửi khi có đủ dòng đầu và dòng cuối. Thiếu thì xóa, dán lại 1 lần; vẫn thiếu thì không gửi, báo anh.
4. Nhấn Enter đúng 1 lần, rồi đọc bong bóng tin vừa gửi; bị cụt thì không tự gửi lại, ghi "Gửi cụt – chờ anh" và báo anh ngay.
