# kiotviet-mcp — Bộ công cụ An Nhung

Repo này có 3 phần độc lập:

| Phần | Thư mục / file | Dùng để làm gì |
|---|---|---|
| **1. MCP Server KiotViet** | `main.py`, `requirements.txt`, `tests/` | Cho trợ lý AI (Gemini, Claude…) tra **tồn kho, giá bán**, **công nợ khách hàng**, **công nợ nhà cung cấp** và **hàng lãi mỏng** trên KiotViet (chỉ đọc) |
| **2. Ảnh & video sản phẩm** | `infographic/`, `brand/` | Dựng bộ ảnh infographic 9:16, ảnh vuông KiotViet, video 30 giây có giọng đọc cho từng sản phẩm thú y |
| **3. Báo cáo đêm bằng code** | `apps-script/bao-cao-dem/` | Google Apps Script gửi email lời lỗ, tồn kho + cận date, giá vốn thực, khách giảm, đặt hàng NCC mỗi đêm. Cài đặt: xem [README riêng](apps-script/bao-cao-dem/README.md) |

Mục lục:

- [Phần 1. MCP Server KiotViet](#phần-1-mcp-server-kiotviet)
  - [1.1. Server làm được gì](#11-server-làm-được-gì)
  - [1.2. Lấy mã kết nối KiotViet](#12-lấy-mã-kết-nối-kiotviet)
  - [1.3. Chạy thử trên máy tính](#13-chạy-thử-trên-máy-tính)
  - [1.4. Đưa server lên mạng (Render.com)](#14-đưa-server-lên-mạng-rendercom)
  - [1.5. Kết nối với trợ lý AI](#15-kết-nối-với-trợ-lý-ai)
  - [1.6. Lỗi thường gặp](#16-lỗi-thường-gặp)
  - [1.7. Những chỗ cần sửa trong main.py](#17-các-lỗi-đã-sửa-và-còn-lại-trong-mainpy)
  - [1.8. Chạy test](#18-chạy-test)
- [Phần 2. Ảnh & video sản phẩm](#phần-2-ảnh--video-sản-phẩm)
  - [2.1. Cài đặt một lần](#21-cài-đặt-một-lần)
  - [2.2. Quy trình cho một sản phẩm](#22-quy-trình-cho-một-sản-phẩm)
  - [2.3. Bảng chỗ cần điền trong mẫu](#23-bảng-chỗ-cần-điền-trong-mẫu)
  - [2.4. Quy tắc nội dung](#24-quy-tắc-nội-dung)
- [Bảo mật](#bảo-mật)

---

## Phần 1. MCP Server KiotViet

### 1.1. Server làm được gì

MCP (Model Context Protocol) là chuẩn để trợ lý AI gọi được công cụ bên ngoài. Server này cung cấp 5 công cụ, tất cả **chỉ đọc**:

| Công cụ | Hỏi trợ lý kiểu | Trả về |
|---|---|---|
| `tra_cuu_ton_kho(ten_hoac_ma_san_pham, tach_kho)` | Bán hàng: "Amox AC còn không?" → **tồn bán được** (đã trừ lô gửi công ty). Kho / đặt hàng NCC / lên đơn khách / nhập hàng: "Kho 31 còn bao nhiêu Amox AC?" → **Kho 21 / Kho 31**, khách đặt, lô + hạn dùng | Tối đa 10 sản phẩm, **tồn nhiều nhất lên đầu**, ⚠️ đánh dấu hàng **cận date** (< 6 tháng để biết, 🔥 < 90 ngày đẩy deal) |
| `kiem_tra_cong_no_khach_hang(ten_hoac_sdt)` | "Đại lý Hùng còn nợ bao nhiêu?" | Tối đa 5 khách: mã, tên, SĐT, công nợ |
| `goi_y_hang_cho_khach(khach_hang, nhu_cau, so_thang)` | "Gợi ý thuốc amox cho đại lý Hùng" | Hàng **vừa phân khúc giá** khách hay mua (theo hóa đơn 12 tháng; món khách đã mua từ 2 lần luôn tính vừa phân khúc), tồn nhiều lên đầu, 🔥 lô < 90 ngày cần đẩy deal, ⚠️ lô < 6 tháng để biết |

| `doanh_so_nhom_khach(ten_nhom, tu_ngay, den_ngay, moc)` | "Khách nhóm Chương trình Bia 2027 mua tới đâu rồi?" | Mọi khách trong **nhóm khách** KiotViet, **doanh số mua** trong kỳ (bỏ hóa đơn huỷ, chưa trừ hàng trả, chưa loại hãng), xếp nhiều xuống ít, **mốc quà đã đạt** (mặc định 7,6tr / 11,5tr / 15,9tr) và **còn thiếu** để lên mốc kế |
| `xuat_tra_hang(tu_ngay, den_ngay)` | (dùng cho lịch cập nhật app tra cứu kế toán) | Xuất **JSON thô** mọi dòng phiếu **trả hàng** của khách trong kỳ (bỏ phiếu huỷ): mã phiếu, ngày, khách, HĐ gốc, hàng, SL, giá, thành tiền |
| `xuat_so_quy(tu_ngay, den_ngay)` | (dùng cho lịch cập nhật app tra cứu kế toán) | Xuất **JSON thô** **sổ quỹ** (phiếu thu dương, phiếu chi âm; bỏ phiếu huỷ): nhóm thu chi, đối tượng, phương thức, hạch toán KQKD, ghi chú |
| `xuat_chuyen_hang(tu_ngay, den_ngay)` | "lịch sử chuyển kho" | Xuất **JSON thô** mọi dòng phiếu **chuyển hàng** giữa Kho 21 và Kho 31, **cả hai chiều** (mặc định 180 ngày; bỏ phiếu huỷ): mã phiếu, ngày chuyển/nhận, từ kho, đến kho, hàng, SL chuyển/nhận. Dùng để học cách chuyển kho |
| `cong_no_nha_cung_cap(ten_hoac_ma_ncc, so_thang)` | "Mình còn nợ công ty A bao nhiêu?", "Đang nợ những NCC nào?" | Để trống tên: mọi NCC đang nợ, nợ nhiều lên đầu, kèm tổng. Có tên: nợ cần trả, bảng **phiếu nhập chưa trả hết** (Mã phiếu \| Ngày nhập \| Số ngày nợ \| Cần trả NCC \| Đã trả \| Còn nợ \| Hạn trả), bảng **đối chiếu** nợ KiotViet với tổng phiếu (cột Chênh lệch, ⚠️ khi khác 0) |
| `hang_lai_mong(ten_hoac_ma_san_pham, nhom_hang, bien_toi_thieu, chi_hien_canh_bao, chi_hang_con_ton)` | "Mã nào đang lãi mỏng?", "Kiểm tra giá vốn nhóm kháng sinh" | Bảng **Mã \| Tên hàng \| Giá nhập \| Giá sỉ \| Giá lẻ \| Biên độ lợi nhuận sỉ \| Biên độ lợi nhuận lẻ \| Cảnh báo**, biên thấp nhất lên đầu. ⚠️ lãi mỏng, LỖ, chưa có giá vốn, giá vốn thấp bất thường (nghi mã chuyển từ app KiotViet khác), giá vốn 2 kho lệch nhau. **Chỉ báo, không sửa** |

Quy tắc kho, lô "gửi công ty", cận date: xem [`CLAUDE.md`](CLAUDE.md).

**Công nợ NCC – cách tính:**

- Nợ cần trả lấy từ `GET /suppliers` (trường `debt`). Bản KiotViet có nơi ghi số âm cho khoản mình nợ NCC, nên server lấy **trị tuyệt đối** và in kèm "số gốc KiotViet" để anh so màn hình.
- Phiếu nhập lấy từ `GET /purchaseorders`, chỉ phiếu **đã nhập hàng** (bỏ phiếu tạm, phiếu huỷ). Còn nợ = Cần trả NCC (`total`) − Đã trả (`totalPayment`, hoặc cộng các lần thanh toán).
- KiotViet **không lưu hạn trả NCC** trên phiếu nhập → cột Hạn trả ghi `[cần bổ sung]`, xem "Số ngày nợ" để biết phiếu nào lâu.
- Chênh lệch giữa nợ KiotViet và tổng phiếu thường do nợ cũ hơn khoảng đang xem (tăng `so_thang`, tối đa 24), trả NCC qua sổ quỹ không gắn phiếu, hoặc trả hàng nhập.

**Hàng lãi mỏng – cách tính:**

- Giá nhập = **giá vốn KiotViet** (trường `cost` trong tồn kho, bình quân theo tồn 2 kho; hết tồn thì lấy giá vốn lớn nhất).
- Giá sỉ / giá lẻ: bảng giá có tên chứa "sỉ" là giá sỉ, chứa "lẻ" là giá lẻ; **giá chung** (`basePrice`) bù cho bên còn thiếu. Không có bảng giá nào thì giá chung tính là giá sỉ (đổi bằng biến `GIA_CHUNG_LA=le`).
- Biên độ lợi nhuận = (Giá bán − Giá vốn) / Giá bán. Lãi mỏng khi biên theo giá sỉ (không có giá sỉ thì theo giá lẻ) dưới `bien_toi_thieu`, mặc định **10%** (đổi mặc định bằng biến `BIEN_LAI_MONG`).
- Giá vốn thấp bất thường = dưới 30% giá bán: hay gặp ở mã chuyển từ app KiotViet khác. Server **chỉ báo**, anh kiểm tra lại phiếu nhập.
- Để trống tên hàng = quét toàn bộ hàng hóa (tối đa 3.000 mã), kết quả nhớ 30 phút.

Biến môi trường tuỳ chọn (đặt trên Render nếu muốn đổi):

| Biến | Mặc định | Ý nghĩa |
|---|---|---|
| `BIEN_LAI_MONG` | `10` | % biên lãi tối thiểu, dưới mức này báo ⚠️ lãi mỏng |
| `GIA_CHUNG_LA` | `si` | Khi mã hàng không có bảng giá sỉ/lẻ: giá chung là giá sỉ (`si`) hay giá lẻ (`le`) |

Đường dẫn của server:

| Đường dẫn | Ý nghĩa |
|---|---|
| `/` | Kiểm tra server còn sống bằng GET (trả `{"status": "ok"}`). POST vào `/` cũng được nhận như `/mcp`, phòng khi dán thiếu `/mcp` |
| `/mcp` | Cổng MCP — dán địa chỉ này vào trợ lý AI. Nhận cả **Streamable HTTP** (chuẩn mới, Claude.ai dùng: POST `/mcp`) và **SSE** (kiểu cũ: GET `/mcp` + POST `/messages`) |
| `/messages` | Phần của kiểu SSE, server tự dùng, không cần đụng tới |

### 1.2. Lấy mã kết nối KiotViet

Cần 3 thông tin, đặt vào **biến môi trường** (không bao giờ ghi vào code):

| Biến môi trường | Lấy ở đâu |
|---|---|
| `KIOTVIET_RETAILER` | Tên gian hàng — phần đầu địa chỉ đăng nhập. Ví dụ `annhung.kiotviet.vn` → `annhung` |
| `KIOTVIET_CLIENT_ID` | KiotViet → **Thiết lập cửa hàng** → **Thiết lập kết nối API** (Public API) → Client Id |
| `KIOTVIET_CLIENT_SECRET` | Cùng chỗ trên → Mã bảo mật (Client Secret) |

> Chỉ tài khoản **chủ cửa hàng** mới thấy mục kết nối API. Gói KiotViet phải có quyền dùng Public API.

### 1.3. Chạy thử trên máy tính

Cần Python 3.10 trở lên.

```bash
git clone https://github.com/ThuYAnNhung/kiotviet-mcp.git
```

```bash
cd kiotviet-mcp
```

```bash
python3 -m venv .venv
```

```bash
source .venv/bin/activate
```

(Windows: `.venv\Scripts\activate`)

```bash
pip install -r requirements.txt
```

Đặt mã kết nối (thay giá trị thật của anh):

```bash
export KIOTVIET_RETAILER="annhung" KIOTVIET_CLIENT_ID="xxx" KIOTVIET_CLIENT_SECRET="yyy"
```

(Windows PowerShell: `$env:KIOTVIET_RETAILER="annhung"`, làm tương tự cho 2 biến còn lại.)

Chạy server:

```bash
uvicorn main:app --host 0.0.0.0 --port 8000
```

Kiểm tra: mở trình duyệt vào `http://localhost:8000/` phải thấy `{"status":"ok", ...}`.

Kiểm tra cổng MCP (giữ kết nối, thấy dòng `event: endpoint` là đúng; bấm Ctrl+C để thoát):

```bash
curl -N -H "Accept: text/event-stream" http://localhost:8000/mcp
```

Thử gọi công cụ bằng giao diện MCP Inspector (cần Node.js):

```bash
npx @modelcontextprotocol/inspector
```

Trong Inspector chọn Transport **Streamable HTTP** (hoặc **SSE**), URL `http://localhost:8000/mcp`, bấm Connect → Tools → chọn công cụ → Run.

### 1.4. Đưa server lên mạng (Render.com)

Trợ lý AI trên mạng (Gemini web, Claude.ai) cần một địa chỉ `https://` công khai. Repo đã có sẵn file `render.yaml` nên chỉ cần vài cú bấm:

1. Đăng nhập [render.com](https://render.com) bằng tài khoản GitHub.
2. Bấm **New** → **Blueprint** → chọn repo `ThuYAnNhung/kiotviet-mcp` (lần đầu Render sẽ xin quyền đọc repo, bấm đồng ý).
3. Render đọc `render.yaml` và hỏi 3 giá trị: `KIOTVIET_RETAILER`, `KIOTVIET_CLIENT_ID`, `KIOTVIET_CLIENT_SECRET` → dán mã từ KiotViet (mục 1.2) → **Apply**.
4. Chờ trạng thái **Live** (2–5 phút). Địa chỉ có dạng `https://kiotviet-mcp-xxxx.onrender.com`.
5. Mở `https://kiotviet-mcp-xxxx.onrender.com/` thấy `{"status":"ok"}` là xong.

Không muốn dùng Blueprint thì tạo tay: **New** → **Web Service** → chọn repo, Build Command `pip install -r requirements.txt`, Start Command `uvicorn main:app --host 0.0.0.0 --port $PORT`, Health Check Path `/`, rồi thêm 3 biến môi trường ở mục **Environment**.

Lưu ý gói **Free** của Render: server tự ngủ sau ~15 phút không dùng, lần hỏi đầu tiên sau đó chờ khoảng 30–60 giây. Muốn trả lời ngay thì dùng gói trả phí thấp nhất.

Mỗi lần push code mới lên nhánh `main`, Render tự cập nhật.

### 1.5. Kết nối với trợ lý AI

Địa chỉ MCP: **`https://kiotviet-mcp.onrender.com/mcp`**, **không** cần đăng nhập (chọn *No sign-in* / *Không yêu cầu đăng nhập*).

- **Gemini web** (gemini.google.com): làm theo mục 1.5a bên dưới.
- **Claude Desktop / claude.ai**: Settings → Connectors → Add custom connector → dán địa chỉ trên.
- **Claude Code** (dòng lệnh):

  ```bash
  claude mcp add --transport http kiotviet https://<địa-chỉ-server>/mcp
  ```

  (Trợ lý đời cũ chỉ hỗ trợ SSE thì đổi `--transport http` thành `--transport sse`.)

Thử bằng câu: *"Tra tồn kho sản phẩm Nano Bạc"*, *"Khách 0912xxxxxx còn nợ bao nhiêu?"*, *"Mình đang nợ những NCC nào?"* hoặc *"Mã kháng sinh nào đang lãi mỏng?"*.

### 1.5a. Nối Gemini web (gemini.google.com)

1. Mở **gemini.google.com/customize/connectors** (hoặc menu Cài đặt → Connector / Ứng dụng kết nối).
2. Bấm **+ Tuỳ chỉnh** (Add custom).
3. Đặt tên **KiotViet MCP**, dán địa chỉ MCP ở mục 1.5 → Lưu. Gemini để tiếng Việt vẫn thêm được.
4. Mở chat mới, thử: *"Dùng KiotViet MCP tra tồn kho amox"*.

Lưu ý:

- **Lần đầu chờ server thức 30–60 giây** (gói Free của Render ngủ sau ~15 phút không dùng). Báo lỗi kết nối thì chờ chút rồi hỏi lại.
- **Gemini không tự gọi công cụ** (chat thường hay bỏ qua connector): bấm nút **Nhiệm vụ** dưới ô nhập, rồi gõ **@** chọn **KiotViet MCP**, sau đó gõ câu hỏi. Ở trang Connector → KiotViet MCP có thể đặt các công cụ "Luôn cho phép" (tất cả đều chỉ đọc).
- **Đã đặt hoặc đổi `MCP_API_KEY`** (mục Bảo mật) thì phải sửa địa chỉ trong Gemini thành `https://kiotviet-mcp.onrender.com/k/<MÃ>/mcp` — sửa ở **cả Gemini và Claude**, không thì trợ lý báo lỗi kết nối.
- Gemini không đọc `CLAUDE.md` hay skill của Claude: quy tắc kho 21/31, tư vấn hàng… phải đưa vào **Gem** riêng.

### 1.6. Lỗi thường gặp

| Trợ lý trả về | Nguyên nhân | Cách xử lý |
|---|---|---|
| `Lỗi: Không lấy được token xác thực KiotViet` | Thiếu hoặc sai `KIOTVIET_CLIENT_ID` / `KIOTVIET_CLIENT_SECRET` | Kiểm tra lại biến môi trường trên Render, bấm **Manual Deploy** để nạp lại |
| `Lỗi: KiotViet từ chối xác thực` | Sai `KIOTVIET_RETAILER` | Kiểm tra tên gian hàng (chỉ phần đầu, không có `.kiotviet.vn`) |
| `Lỗi gọi KiotViet API (Mã: 429)` | Gọi quá nhiều lần trong thời gian ngắn | Chờ vài phút rồi hỏi lại |
| Tìm tên không ra nhưng chắc chắn có hàng | Gõ khác tên trên KiotViet | Gõ một phần tên ngắn hơn, hoặc gõ đúng mã hàng |
| `/mcp` trả lỗi **421 Misdirected Request** | Server chặn địa chỉ lạ (chống DNS rebinding); địa chỉ đang dùng chưa có trong danh sách cho phép | Trên Render tự nhận địa chỉ `.onrender.com`. Dùng tên miền riêng thì thêm biến `MCP_ALLOWED_HOSTS=ten-mien-cua-anh.com` |
| `/mcp` trả lỗi **403 Invalid Origin** | Trợ lý gọi từ trang web chưa được cho phép | Thêm biến `MCP_ALLOWED_ORIGINS=https://...` (địa chỉ trang của trợ lý) |
| Trợ lý báo không kết nối được MCP | Dán thiếu `/mcp`, chọn sai kiểu kết nối, hoặc server Render đang ngủ | Dán đủ `.../mcp`, chọn Streamable HTTP (hoặc SSE nếu trợ lý chỉ hỗ trợ kiểu cũ), mở trang `/` cho server thức rồi thử lại |

Xem nhật ký lỗi: Render → service → tab **Logs**.

### 1.6b. Công cụ ghi duy nhất: `tao_phieu_nhap_tam` (14/12/2026)

> Cả 2 công cụ ghi (mục 1.6b, 1.6c) **mặc định TẮT**. Muốn bật: đặt `MCP_CONG_CU_GHI=1` trên Render.

Tạo phiếu nhập hàng NCC ở trạng thái **Phiếu tạm** (như bấm "Lưu tạm"). Không hoàn thành, không sửa/xoá phiếu.

- `danh_sach_hang`: mỗi dòng `mã hàng | số lượng | đơn giá nhập | chiết khấu 1 đơn vị` (cột chiết khấu không bắt buộc, ghi tiền như `2.000` hoặc `%` như `5%`); `chiet_khau_phieu`: chiết khấu tổng phiếu; `tong_tien`: tổng **phải trả** trên bảng kê NCC (sau mọi chiết khấu) để đối chiếu.
- **Giới hạn đã thử thật 14/12/2026:** KiotViet Public API từ chối phiếu nhập (kể cả phiếu tạm) có hàng quản lý lô/hạn dùng ("không hỗ trợ Hàng hóa - lô, hạn sử dụng"). Công cụ dừng trước khi gửi và liệt kê món có lô; các món đó phải nhập tay trên KiotViet.
- Chi nhánh luôn **"Tô Hiệu" = Kho 21** (anh An chốt 14/12/2026: mọi phiếu nhập vào Kho 21), không có tham số chọn chi nhánh.
- Mặc định `xac_nhan=False` = chỉ xem trước. Dừng, không tạo khi: tổng lệch bảng kê; giá thực nhập (sau chiết khấu) lệch phiếu nhập gần nhất của NCC (trừ khi `chap_nhan_gia_moi=True`); **có phiếu tạm hoặc đã nhập (kể cả anh em nhập tay) của cùng NCC trong 7 ngày** cùng tổng tiền, hoặc cùng mã + số lượng, hoặc ghi chú chứa số bảng kê (trừ khi anh An xác nhận không trùng, `bo_qua_trung=True`).
- Sau khi tạo, đọc lại phiếu từ KiotViet, báo mã phiếu, trạng thái, tổng tiền, từng dòng.
- Lô/hạn dùng: tạo phiếu không kèm lô. Khi anh An duyệt, dùng `hoan_thanh_phieu_nhap`.

### 1.6c. `hoan_thanh_phieu_nhap` (14/12/2026)

Điền lô/hạn dùng và hoàn thành một **phiếu tạm** khi anh An duyệt. Chỉ làm với phiếu nhập Kho 21 (chi nhánh "Tô Hiệu"); giữ nguyên chiết khấu tổng phiếu khi ghi lô. Lô lấy theo `lo_han` (anh gửi, ví dụ bóc từ ảnh bao bì), còn lại tự chọn lô phiếu nhập gần nhất hoặc lô hạn dùng lâu nhất (bỏ lô "gửi công ty"). Tài liệu Public API ghi phiếu nhập chưa hỗ trợ hàng lô/date, nên công cụ ghi lô vào phiếu tạm trước và đọc lại; KiotViet không giữ lô thì dừng, phiếu vẫn là phiếu tạm.

### 1.7. Các lỗi đã sửa và còn lại trong main.py

Đã sửa (06/12/2026). Server **chỉ đọc** dữ liệu KiotViet, không thêm, sửa hay xoá gì:

| # | Lỗi cũ | Đã sửa |
|---|---|---|
| 1 | Địa chỉ API sai `public.kiotviet.vn` | Đổi sang `https://public.kiotapi.com` |
| 2 | Tồn kho có thể luôn ra 0 | Thêm `includeInventory=true`. Mặc định báo **tồn tổng** (bán hàng); trợ lý tự bật `tach_kho` khi hỏi về kho, đặt hàng NCC, đặt hàng khách, nhập hàng → báo **từng kho**, số khách đặt, số còn bán được |
| 3 | Tham số tìm kiếm không có trong tài liệu (`kw`, `searchText`) | Sản phẩm: tìm theo `name`, không ra thì tìm đúng mã hàng. Khách: gõ số → tìm theo SĐT (bỏ dấu chấm, cách); gõ chữ → tìm theo tên, không ra thì theo mã khách |
| 4 | Chữ tìm kiếm ghép thẳng vào URL | Gửi qua `params`, tên có dấu cách, `&`, `+` vẫn đúng |
| 5 | Mỗi lần hỏi xin token mới | Giữ token ~24 giờ, tự xin lại khi hết hạn hoặc bị từ chối |
| 7 | Chỉ hỗ trợ kiểu kết nối SSE | Đã thêm Streamable HTTP, cùng địa chỉ `/mcp`, SSE vẫn giữ |
| 8 | Phiên bản `mcp` không ghim | Ghim `mcp==1.30.0` (đã chạy thử) |

Còn lại, chưa gấp:

| # | Vấn đề | Ghi chú |
|---|---|---|
| 6 | Log hiện `AssertionError: Unexpected message` mỗi khi trợ lý ngắt kết nối | Không ảnh hưởng kết quả; sửa khi viết lại middleware |
| — | Tham số tìm kiếm (mục 3) theo tài liệu KiotViet, chưa thử với tài khoản thật | Sau khi deploy, hỏi thử vài sản phẩm/khách để xác nhận |

### 1.8. Chạy test

Test giả lập KiotViet (không cần mã kết nối, không gọi KiotViet thật), kiểm tra cả việc server **chỉ đọc** (POST chỉ để xin token và để `tao_phieu_nhap_tam` tạo **phiếu tạm** nhập hàng; PUT chỉ trong `hoan_thanh_phieu_nhap`; không DELETE; mọi lệnh khác là GET):

```bash
pip install -r requirements.txt pytest
```

```bash
pytest -q
```

Xem mẫu kết quả 2 công cụ mới: `pytest -q -s -k in_mau`.

---

## Phần 2. Ảnh & video sản phẩm

Chi tiết từng mẫu xem [`infographic/README.md`](infographic/README.md). Phần này là hướng dẫn cài đặt và chạy từ đầu đến cuối.

### 2.1. Cài đặt một lần

Cần Python 3.10+ và **ffmpeg** (cho video).

```bash
python3 -m pip install -r requirements-anh-video.txt
```

```bash
playwright install chromium
```

Cài ffmpeg: Ubuntu `sudo apt install ffmpeg`; macOS `brew install ffmpeg`; Windows `winget install ffmpeg`.

Ghi chú:

- `sherpa-onnx` phải đúng **1.13.8** (bản 2.x đọc tiếng Việt bị lỗi). Chỉ cần cho video 30 giây.
- Font, logo, giọng đọc tự tải lần đầu và lưu ở `~/.annhung/` và `~/.cache/annhung-tts/`; lần sau không tải lại.

### 2.2. Quy trình cho một sản phẩm

Ví dụ sản phẩm *VAQ Nano Bạc Đồng*. Đặt `S=infographic/scripts` cho gọn:

```bash
S=infographic/scripts
```

**Bước 1 — Tạo thư mục làm việc** (tải font, logo, chép CSS + các mẫu HTML; mẫu đã có thì không ghi đè):

```bash
python3 $S/chuan_bi.py lam/vaq-nano
```

**Bước 2 — Đặt ảnh sản phẩm** đã tách nền (PNG nền trong, càng to càng tốt, nên ≥ 1500 px) vào `lam/vaq-nano/sp.png`.

**Bước 3 — Lấy màu từ bao bì** và điền thẳng vào các mẫu:

```bash
python3 $S/lay_mau_bao_bi.py lam/vaq-nano/sp.png --html lam/vaq-nano/mau_*.html
```

Ghi lại `MAU` và `MAU_DAM` in ra để dùng ở bước 4.

**Bước 4 — Tạo nền chìm** (con vật + mầm bệnh, thay `--mau`, `--mau-dam` bằng số ở bước 3):

```bash
python3 $S/tao_nen_chim.py --vat-nuoi heo,ga --mam-benh vi-khuan,virus --mau "#1E7B3A" --mau-dam "#0F4D22" --font lam/vaq-nano/fonts/NotoEmoji.ttf --out lam/vaq-nano/nen_chim.png
```

**Bước 5 — Điền nội dung** vào các chỗ `{{...}}` trong từng file `mau_*.html` (bảng ở mục 2.3). `{{ANH_SAN_PHAM}}` điền `sp.png`.

**Bước 6 — Xuất 5 ảnh dọc 9:16** (mặc định 1080 x 1920; thêm `--co 4k` nếu cần 2160 x 3840):

```bash
cd lam/vaq-nano
```

```bash
python3 ../../$S/xuat_anh_kiotviet.py mau_infographic.html vaq-nano_1-day-du.jpg
```

Làm tương tự cho `mau_mxh_2_bia.html` → `vaq-nano_2-bia.jpg`, `mau_mxh_3_...` → `_3-...`, `mau_mxh_4_...`, `mau_mxh_5_...`.
Script tự báo nếu: còn `{{...}}` chưa điền, thiếu ảnh, chữ tràn, chân trang bị cắt, ảnh MXH lỡ có SĐT/website. Mỗi ảnh có thêm bản `_xem-thu-dien-thoai.jpg` để soát chữ nhỏ (không gửi đi).

**Bước 7 — Ảnh vuông cho KiotViet** (KiotViet thu mọi ảnh về cạnh dài 600 px, ảnh dọc sẽ nát chữ):

```bash
python3 ../../$S/xuat_anh_vuong.py mau_kiotviet_vuong.html vaq-nano_kiotviet --co 600 800 1080
```

**Bước 8 — Video 30 giây** có giọng đọc + phụ đề: viết `kich_ban.json` (mẫu đầy đủ ở đầu file `tao_video_30s.py`), rồi:

```bash
python3 ../../$S/tao_video_30s.py kich_ban.json --out vaq-nano_6-video.mp4
```

Ra kèm `vaq-nano_6-video.srt`. Video không có nhạc: chọn nhạc miễn phí bản quyền của nền tảng lúc đăng.

**Tuỳ chọn:**

- Video kiểu cũ ~35 giây: `python3 ../../$S/tao_video.py mau_video.html --out vaq-nano_6-video.mp4`
- Chèn logo vào một ảnh bất kỳ: `python3 ../../brand/chen_logo.py vao.png ra.png --vi-tri top --ty-le 0.05`

**Quy tắc đặt tên file ra:** `<ten-san-pham>_<so>-<loai>.jpg` (chữ thường, không dấu, nối bằng `-`).

### 2.3. Bảng chỗ cần điền trong mẫu

| Chỗ điền | Nghĩa | Có ở ảnh |
|---|---|---|
| `TIEU_DE`, `PHU_DE` | Tên sản phẩm, dòng phụ | tất cả |
| `ANH_SAN_PHAM` | `sp.png` | tất cả |
| `MAU`, `MAU_DAM`, `MAU_O1`..`MAU_O4` | Màu — **bước 3 tự điền** | 1–5, video cũ |
| `TP_1..3` | Thành phần | 1, 3 |
| `CD_1..4` | Công dụng | 1, 3, video cũ |
| `LD_1..4` | Liều dùng | 1, 4 |
| `TEN_LOAI_1..2`, `EMOJI_LOAI_1..2` | Đối tượng (vd. Heo 🐖, Gà 🐔) | 1, 4, video cũ |
| `NB_1..3` | 3 điểm nổi bật | 2 |
| `DUONG_DUNG`, `NGUNG_THUOC` | Đường dùng, thời gian ngừng thuốc | 4 |
| `TV_1..4`, `QUY_CACH`, `BAO_QUAN` | Tư vấn sử dụng, quy cách, bảo quản | 5 (`QUY_CACH` cả ảnh 1) |
| `NHA_SAN_XUAT`, `SDK` | Công ty sản xuất, số đăng ký lưu hành | tất cả |
| `Y_1..3`, `ICON_1..3` | 3 ý chữ to + biểu tượng | ảnh vuông KiotViet |
| `SLOGAN` | Slogan | video cũ |

### 2.4. Quy tắc nội dung

- Ảnh 2–5 (mạng xã hội) và video: **chỉ logo An Nhung**, không số điện thoại, địa chỉ, website, mã QR.
- Chân trang: "✔ Hàng chính hãng từ công ty `{{NHA_SAN_XUAT}}`" và "Số đăng ký lưu hành: `{{SDK}}`" (không có SĐK thì bỏ dòng).
- Giọng đọc (`"doc"` trong kịch bản): viết số bằng chữ, tên nước ngoài phiên âm.
- Kiểu chữ, cỡ chữ, màu ô dùng chung trong `infographic/assets/an_nhung.css` — sửa một chỗ, cả bộ đổi theo.

---

## Bảo mật

- **Không bao giờ** ghi `CLIENT_ID`, `CLIENT_SECRET` vào code hay commit lên GitHub. Chỉ đặt ở biến môi trường (máy tính hoặc Render).
- Cổng `/mcp` khoá bằng biến `MCP_API_KEY` (đặt trên Render → Environment). Chưa đặt thì server mở, ai biết địa chỉ đều tra được tồn kho và công nợ.
  Khi đã đặt, dán vào trợ lý địa chỉ **`https://kiotviet-mcp.onrender.com/k/<MÃ>/mcp`** (hoặc `/mcp?key=<MÃ>`; Claude Code/Inspector dùng header `Authorization: Bearer <MÃ>`). Cả Streamable HTTP và SSE đều dùng được. Trang `/` vẫn mở để Render kiểm tra sống.
  Mã nên là chuỗi ngẫu nhiên dài (vd. tạo bằng `python3 -c "import secrets;print(secrets.token_urlsafe(32))"`). Lộ mã thì đổi `MCP_API_KEY` trên Render rồi dán địa chỉ mới vào trợ lý. Đã tắt access log để mã không lọt vào Logs.
- Đổi sang khoá mà không đứt việc đang chạy: đặt thêm `MCP_CHUYEN_TIEP=1` cùng lúc với `MCP_API_KEY` (địa chỉ cũ và mới cùng chạy, mã sai vẫn bị chặn). Đổi xong địa chỉ ở mọi nơi thì **xoá** `MCP_CHUYEN_TIEP`.
- Lỡ để lộ Client Secret: vào KiotViet → Thiết lập kết nối API → tạo mã mới, cập nhật lại trên Render.
