# kiotviet-mcp — Bộ công cụ An Nhung

Repo này có 2 phần độc lập:

| Phần | Thư mục / file | Dùng để làm gì |
|---|---|---|
| **1. MCP Server KiotViet** | `main.py`, `requirements.txt` | Cho trợ lý AI (Gemini Spark, Claude…) tra **tồn kho, giá bán** và **công nợ khách hàng** trên KiotViet |
| **2. Ảnh & video sản phẩm** | `infographic/`, `brand/` | Dựng bộ ảnh infographic 9:16, ảnh vuông KiotViet, video 30 giây có giọng đọc cho từng sản phẩm thú y |

Mục lục:

- [Phần 1. MCP Server KiotViet](#phần-1-mcp-server-kiotviet)
  - [1.1. Server làm được gì](#11-server-làm-được-gì)
  - [1.2. Lấy mã kết nối KiotViet](#12-lấy-mã-kết-nối-kiotviet)
  - [1.3. Chạy thử trên máy tính](#13-chạy-thử-trên-máy-tính)
  - [1.4. Đưa server lên mạng (Render.com)](#14-đưa-server-lên-mạng-rendercom)
  - [1.5. Kết nối với trợ lý AI](#15-kết-nối-với-trợ-lý-ai)
  - [1.6. Lỗi thường gặp](#16-lỗi-thường-gặp)
  - [1.7. Những chỗ cần sửa trong main.py](#17-những-chỗ-cần-sửa-trong-mainpy)
- [Phần 2. Ảnh & video sản phẩm](#phần-2-ảnh--video-sản-phẩm)
  - [2.1. Cài đặt một lần](#21-cài-đặt-một-lần)
  - [2.2. Quy trình cho một sản phẩm](#22-quy-trình-cho-một-sản-phẩm)
  - [2.3. Bảng chỗ cần điền trong mẫu](#23-bảng-chỗ-cần-điền-trong-mẫu)
  - [2.4. Quy tắc nội dung](#24-quy-tắc-nội-dung)
- [Bảo mật](#bảo-mật)

---

## Phần 1. MCP Server KiotViet

### 1.1. Server làm được gì

MCP (Model Context Protocol) là chuẩn để trợ lý AI gọi được công cụ bên ngoài. Server này cung cấp 2 công cụ:

| Công cụ | Hỏi trợ lý kiểu | Trả về |
|---|---|---|
| `tra_cuu_ton_kho(ten_hoac_ma_san_pham)` | "Còn bao nhiêu chai Nano Bạc?" | Tối đa 5 sản phẩm: mã, tên, tồn, giá bán |
| `kiem_tra_cong_no_khach_hang(ten_hoac_sdt)` | "Đại lý Hùng còn nợ bao nhiêu?" | Tối đa 5 khách: mã, tên, SĐT, công nợ |

Đường dẫn của server:

| Đường dẫn | Ý nghĩa |
|---|---|
| `/` | Kiểm tra server còn sống (trả `{"status": "ok"}`) |
| `/mcp` | Cổng MCP, kiểu kết nối **SSE** — dán địa chỉ này vào trợ lý AI |
| `/messages` | Server tự dùng, không cần đụng tới |
| `/.well-known/oauth-protected-resource` | Trả lời giả cho bước kiểm tra OAuth của Gemini Spark (server **không** có đăng nhập) |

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

Trong Inspector chọn Transport **SSE**, URL `http://localhost:8000/mcp`, bấm Connect → Tools → chọn công cụ → Run.

### 1.4. Đưa server lên mạng (Render.com)

Trợ lý AI trên mạng (Gemini Spark, Claude.ai) cần một địa chỉ `https://` công khai. Cách dễ nhất là Render.com:

1. Đăng nhập [render.com](https://render.com) bằng GitHub → **New** → **Web Service** → chọn repo `ThuYAnNhung/kiotviet-mcp`.
2. Điền:

   | Mục | Giá trị |
   |---|---|
   | Branch | `main` |
   | Runtime | Python 3 |
   | Build Command | `pip install -r requirements.txt` |
   | Start Command | `uvicorn main:app --host 0.0.0.0 --port $PORT` |
   | Health Check Path | `/` |

3. Mục **Environment** → thêm 3 biến `KIOTVIET_RETAILER`, `KIOTVIET_CLIENT_ID`, `KIOTVIET_CLIENT_SECRET`.
4. Bấm **Create Web Service**, chờ trạng thái **Live**. Địa chỉ có dạng `https://kiotviet-mcp-xxxx.onrender.com`.
5. Mở `https://kiotviet-mcp-xxxx.onrender.com/` thấy `{"status":"ok"}` là xong.

Lưu ý gói **Free** của Render: server tự ngủ sau ~15 phút không dùng, lần hỏi đầu tiên sau đó chờ khoảng 30–60 giây. Muốn trả lời ngay thì dùng gói trả phí thấp nhất.

Mỗi lần push code mới lên nhánh `main`, Render tự cập nhật.

### 1.5. Kết nối với trợ lý AI

Địa chỉ MCP luôn là: **`https://<địa-chỉ-server>/mcp`**, kiểu kết nối **SSE**, **không** cần đăng nhập/OAuth.

- **Gemini Spark**: thêm MCP server / connector mới, dán địa chỉ trên.
- **Claude Desktop / claude.ai**: Settings → Connectors → Add custom connector → dán địa chỉ trên.
- **Claude Code** (dòng lệnh):

  ```bash
  claude mcp add --transport sse kiotviet https://<địa-chỉ-server>/mcp
  ```

Thử bằng câu: *"Tra tồn kho sản phẩm Nano Bạc"* hoặc *"Khách 0912xxxxxx còn nợ bao nhiêu?"*.

### 1.6. Lỗi thường gặp

| Trợ lý trả về | Nguyên nhân | Cách xử lý |
|---|---|---|
| `Lỗi: Không lấy được token xác thực KiotViet` | Thiếu hoặc sai `KIOTVIET_CLIENT_ID` / `KIOTVIET_CLIENT_SECRET` | Kiểm tra lại biến môi trường trên Render, bấm **Manual Deploy** để nạp lại |
| `Lỗi gọi KiotViet API (Mã: 401)` | Sai `KIOTVIET_RETAILER` hoặc token hết hạn | Kiểm tra tên gian hàng (chỉ phần đầu, không có `.kiotviet.vn`) |
| `Lỗi xử lý: ... Failed to resolve` / không kết nối được | Sai địa chỉ API (xem lỗi 1 ở mục 1.7) | Sửa theo mục 1.7 |
| Tồn kho luôn ra 0 | Thiếu `includeInventory=true` (xem lỗi 2 ở mục 1.7) | Sửa theo mục 1.7 |
| Trợ lý báo không kết nối được MCP | Dán thiếu `/mcp`, chọn sai kiểu kết nối, hoặc server Render đang ngủ | Dán đủ `.../mcp`, chọn SSE, mở trang `/` cho server thức rồi thử lại |

Xem nhật ký lỗi: Render → service → tab **Logs**.

### 1.7. Những chỗ cần sửa trong main.py

Em đã đọc kỹ `main.py` và đối chiếu tài liệu Public API KiotViet. Các chỗ dưới đây **chưa sửa** trong code, xếp theo mức độ quan trọng:

| # | Mức độ | Vấn đề | Cách sửa |
|---|---|---|---|
| 1 | 🔴 Nặng | Địa chỉ API đang là `https://public.kiotviet.vn/...`. Địa chỉ Public API của KiotViet (bán lẻ) là `https://public.kiotapi.com/...` → hai công cụ có thể không chạy được | Đổi cả 2 chỗ sang `https://public.kiotapi.com` |
| 2 | 🔴 Nặng | API sản phẩm chỉ trả tồn kho khi có `includeInventory=true`; tồn nằm trong mảng `inventories` (mỗi chi nhánh một dòng), không phải trường `onHand` ở ngoài → tồn kho có thể luôn ra 0 | Thêm `includeInventory=true`, cộng `onHand` trong `inventories` (hoặc ghi riêng từng chi nhánh / kho 21, kho 31) |
| 3 | 🟠 Vừa | Tham số tìm kiếm `kw` (sản phẩm) và `searchText` (khách hàng) chưa thấy trong tài liệu; tài liệu dùng `name`, `code`, `contactNumber` | Gọi thử với tài khoản thật; nếu không lọc được thì đổi tham số |
| 4 | 🟠 Vừa | Chữ tìm kiếm ghép thẳng vào URL (`?kw={...}`): tên có dấu cách, `&`, `+` sẽ bị hỏng | Dùng `requests.get(url, params={...})` |
| 5 | 🟡 Nhẹ | Mỗi lần hỏi đều xin token mới (token KiotViet sống ~24 giờ) → chậm và dễ bị giới hạn lượt gọi | Lưu token trong bộ nhớ, chỉ xin lại khi gần hết hạn |
| 6 | 🟡 Nhẹ | Middleware `@app.middleware("http")` bọc cả luồng SSE: mỗi khi trợ lý ngắt kết nối, log hiện `AssertionError: Unexpected message` (đã chạy thử thấy) | Viết lại middleware dạng ASGI thuần, hoặc chỉ bọc các đường dẫn không phải SSE |
| 7 | 🟡 Nhẹ | Server chỉ hỗ trợ kiểu SSE (kiểu cũ). Chuẩn MCP mới là **Streamable HTTP**; một số trợ lý mới có thể bỏ SSE | Thêm `mcp.streamable_http_app()` song song khi cần |
| 8 | 🟡 Nhẹ | `requirements.txt` cho phép `mcp` 1.2 → 1.x mới nhất; bản mới có thể đổi cách gọi `FastMCP(sse_path=...)` | Ghim bản đã chạy được. Đã chạy thử OK với `mcp==1.30.0` (Python 3.13) |

Khi anh muốn, em sửa các mục trên trong một lần.

---

## Phần 2. Ảnh & video sản phẩm

Chi tiết từng mẫu xem [`infographic/README.md`](infographic/README.md). Phần này là hướng dẫn cài đặt và chạy từ đầu đến cuối.

### 2.1. Cài đặt một lần

Cần Python 3.10+ và **ffmpeg** (cho video).

```bash
pip install pillow numpy playwright opencv-python-headless qrcode scipy soundfile sherpa-onnx==1.13.8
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
- Server **không có đăng nhập**: ai biết địa chỉ `/mcp` đều tra được tồn kho và công nợ khách. Giữ kín địa chỉ; nếu lộ, đổi tên service trên Render hoặc tạo lại Client Secret trên KiotViet.
- Lỡ để lộ Client Secret: vào KiotViet → Thiết lập kết nối API → tạo mã mới, cập nhật lại trên Render.
