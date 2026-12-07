import os
import re
import threading
import time
import unicodedata
from urllib.parse import quote

import requests
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings

# 1. Khởi tạo MCP Server
# Chống DNS rebinding: chỉ nhận request gửi tới đúng địa chỉ của server.
# Render tự đặt RENDER_EXTERNAL_HOSTNAME (vd. kiotviet-mcp.onrender.com); thêm địa chỉ khác (tên miền riêng)
# bằng biến MCP_ALLOWED_HOSTS, cách nhau dấu phẩy. Thiếu bước này thì /mcp trả lỗi 421 khi chạy trên mạng.
def _ds_env(ten: str) -> list[str]:
    return [x.strip() for x in os.getenv(ten, "").split(",") if x.strip()]


ALLOWED_HOSTS = ["127.0.0.1:*", "localhost:*", "[::1]:*", "kiotviet-mcp.onrender.com"]
ALLOWED_HOSTS += _ds_env("RENDER_EXTERNAL_HOSTNAME") + _ds_env("MCP_ALLOWED_HOSTS")
ALLOWED_ORIGINS = ["https://claude.ai", "https://gemini.google.com"] + _ds_env("MCP_ALLOWED_ORIGINS")

mcp = FastMCP(
    "KiotViet-MCP",
    sse_path="/mcp",
    message_path="/messages",
    transport_security=TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=ALLOWED_HOSTS,
        allowed_origins=ALLOWED_ORIGINS,
    ),
)

CLIENT_ID = os.getenv("KIOTVIET_CLIENT_ID", "")
CLIENT_SECRET = os.getenv("KIOTVIET_CLIENT_SECRET", "")
RETAILER = os.getenv("KIOTVIET_RETAILER", "")

TOKEN_URL = "https://id.kiotviet.vn/connect/token"
API_URL = "https://public.kiotapi.com"  # Public API KiotViet (bán lẻ)

# Server CHỈ ĐỌC dữ liệu KiotViet (GET), không thêm/sửa/xoá gì.

# Token sống ~24 giờ: giữ lại dùng chung, chỉ xin mới khi sắp hết hạn hoặc bị từ chối (401).
_token = {"value": None, "het_han": 0.0}
_token_lock = threading.Lock()


def get_access_token(lam_moi: bool = False):
    with _token_lock:
        if not lam_moi and _token["value"] and time.time() < _token["het_han"]:
            return _token["value"]
        payload = {
            "client_id": CLIENT_ID,
            "client_secret": CLIENT_SECRET,
            "grant_type": "client_credentials",
            "scopes": "PublicApi.Access",
        }
        try:
            res = requests.post(TOKEN_URL, data=payload, timeout=10)
            if res.status_code == 200:
                data = res.json()
                _token["value"] = data.get("access_token")
                # xin lại sớm 5 phút cho chắc
                _token["het_han"] = time.time() + int(data.get("expires_in", 3600)) - 300
                return _token["value"]
            print(f"Lỗi lấy token KiotViet (Mã: {res.status_code})")
        except Exception as e:
            print(f"Lỗi kết nối KiotViet: {e}")
        _token["value"] = None
        return None


class LoiKiotViet(Exception):
    pass


def goi_api(duong_dan: str, params: dict | None = None):
    """GET tới Public API KiotViet. Trả JSON, hoặc None nếu không tìm thấy (404)."""
    token = get_access_token()
    if not token:
        raise LoiKiotViet("Không lấy được token xác thực KiotViet (kiểm tra CLIENT_ID / CLIENT_SECRET).")
    for lan in range(2):
        headers = {"Retailer": RETAILER, "Authorization": f"Bearer {token}"}
        res = requests.get(f"{API_URL}{duong_dan}", params=params, headers=headers, timeout=15)
        if res.status_code == 401 and lan == 0:
            token = get_access_token(lam_moi=True)
            if not token:
                break
            continue
        if res.status_code == 404:
            return None
        if res.status_code != 200:
            raise LoiKiotViet(f"Lỗi gọi KiotViet API (Mã: {res.status_code})")
        return res.json()
    raise LoiKiotViet("KiotViet từ chối xác thực (kiểm tra KIOTVIET_RETAILER).")


def so(x) -> str:
    x = x or 0
    return f"{x:,.0f}" if float(x).is_integer() else f"{x:,.2f}"


SO_SP_TOI_DA = 10  # số mã tối đa trả về một lần tra tồn


def _chuan(s: str) -> str:
    """Chữ thường, bỏ dấu tiếng Việt để so khớp."""
    s = unicodedata.normalize("NFD", (s or "").replace("đ", "d").replace("Đ", "D"))
    return "".join(c for c in s if unicodedata.category(c) != "Mn").lower()


def _cac_tu(s: str) -> list[str]:
    return [t for t in re.split(r"[^0-9a-z.%]+", _chuan(s)) if t]


def _tong_ton(item: dict) -> float:
    return sum((k.get("onHand") or 0) for k in item.get("inventories") or [])


def dinh_dang_san_pham(item: dict, tach_kho: bool = False) -> str:
    ten = item.get("fullName") or item.get("name")
    ma = item.get("code")
    gia = item.get("basePrice") or 0
    dvt = item.get("unit") or ""
    kho = item.get("inventories") or []
    tong = sum((k.get("onHand") or 0) for k in kho)
    dong = f"• [{ma}] {ten} | Tồn tổng: {so(tong)} {dvt}".rstrip() + f" | Giá: {gia:,.0f} VNĐ"
    if tach_kho:
        for k in kho:
            ten_kho = k.get("branchName") or f"Chi nhánh {k.get('branchId')}"
            dat = k.get("reserved") or 0
            dong += f"\n    - {ten_kho}: tồn {so(k.get('onHand'))}"
            if dat:
                dong += f", khách đặt {so(dat)}, còn bán được {so((k.get('onHand') or 0) - dat)}"
        if not kho:
            dong += "\n    - (KiotViet không trả số tồn theo kho)"
    return dong


@mcp.tool()
def tra_cuu_ton_kho(ten_hoac_ma_san_pham: str, tach_kho: bool = False) -> str:
    """Tra cứu tồn kho và giá bán sản phẩm trên KiotViet theo tên hoặc mã sản phẩm.

    tach_kho:
    - False (mặc định): chỉ báo TỔNG TỒN tất cả kho. Dùng khi hỏi để BÁN HÀNG, báo giá, tư vấn khách
      ("còn hàng không", "giá bao nhiêu").
    - True: báo tồn TỪNG KHO/CHI NHÁNH (kho 21, kho 31...), kèm số khách đã đặt. Dùng khi câu hỏi liên quan
      tới KHO, CHUYỂN KHO, ĐẶT HÀNG NHÀ CUNG CẤP (NCC), ĐẶT HÀNG CỦA KHÁCH / LÊN ĐƠN, NHẬP HÀNG.
    """
    tu_khoa = (ten_hoac_ma_san_pham or "").strip()
    if not tu_khoa:
        return "Vui lòng nhập tên hoặc mã sản phẩm."
    try:
        # Lấy rộng (một từ khóa có thể khớp vài chục mã), rồi đưa mã CÒN HÀNG lên trước:
        # KiotViet xếp theo tên nên 5 mã đầu có thể đều hết hàng dù kho còn mã khác.
        data = (goi_api("/products", {"name": tu_khoa, "includeInventory": "true", "pageSize": 50}) or {}).get("data") or []
        tu = _cac_tu(tu_khoa)
        if not data and len(tu) > 1:
            # "bio ivermectin 100" không khớp liền với "Bio ivermectin - 100gr": tìm theo chữ dài nhất,
            # rồi giữ mã có đủ mọi chữ
            hat = max((t for t in tu if not t.isdigit()), key=len, default=tu[0])
            rong = (goi_api("/products", {"name": hat, "includeInventory": "true", "pageSize": 100}) or {}).get("data") or []
            data = [i for i in rong if all(t in _chuan(i.get("fullName") or i.get("name") or "") for t in tu)]
        if not data and not re.search(r"\s", tu_khoa):
            # không khớp tên thì thử tìm đúng theo mã hàng (mã không có dấu cách; KiotViet báo lỗi 420 nếu có)
            sp = goi_api(f"/products/code/{quote(tu_khoa, safe='')}")
            if sp:
                if not sp.get("inventories") and sp.get("id"):
                    sp = goi_api(f"/products/{sp['id']}", {"includeInventory": "true"}) or sp
                data = [sp]
        if not data:
            return f"Không tìm thấy sản phẩm '{tu_khoa}'."
        data = sorted(data, key=lambda i: -_tong_ton(i))
        hien = data[:SO_SP_TOI_DA]
        ket_qua = "\n".join(dinh_dang_san_pham(item, tach_kho) for item in hien)
        con_lai = len(data) - len(hien)
        if con_lai > 0:
            ket_qua += f"\n(Còn {con_lai} mã khác khớp '{tu_khoa}', tồn thấp hơn; hỏi tên cụ thể hơn để xem.)"
        return ket_qua
    except LoiKiotViet as e:
        return f"Lỗi: {e}"
    except Exception as e:
        return f"Lỗi xử lý: {e}"


@mcp.tool()
def kiem_tra_cong_no_khach_hang(ten_hoac_sdt: str) -> str:
    """Tra cứu dư nợ công nợ khách hàng hoặc đại lý trên KiotViet theo tên, số điện thoại hoặc mã khách."""
    tu_khoa = (ten_hoac_sdt or "").strip()
    if not tu_khoa:
        return "Vui lòng nhập tên, số điện thoại hoặc mã khách hàng."
    chi_so = re.sub(r"[\s.\-+]", "", tu_khoa)
    if chi_so.isdigit() and len(chi_so) >= 6:
        cach_tim = [{"contactNumber": chi_so}]
    else:
        cach_tim = [{"name": tu_khoa}, {"code": tu_khoa}]
    try:
        data = []
        for tham_so in cach_tim:
            data = (goi_api("/customers", {**tham_so, "pageSize": 5}) or {}).get("data") or []
            if data:
                break
        if not data:
            return f"Không tìm thấy khách hàng '{tu_khoa}'."
        ket_qua = []
        for c in data:
            ten = c.get("name")
            ma = c.get("code")
            sdt = c.get("contactNumber") or "N/A"
            no = c.get("debt") or 0
            ket_qua.append(f"• [{ma}] {ten} (SĐT: {sdt}) | Công nợ: {no:,.0f} VNĐ")
        return "\n".join(ket_qua)
    except LoiKiotViet as e:
        return f"Lỗi: {e}"
    except Exception as e:
        return f"Lỗi xử lý: {e}"

# 2. Tạo ứng dụng FastAPI chính
app = FastAPI(title="KiotViet MCP Server")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 3. Phản hồi 200 OK cho Health Check và OAuth Check của Spark
@app.api_route("/", methods=["GET", "HEAD"])
async def health_check():
    return JSONResponse(content={"status": "ok", "message": "KiotViet MCP Server is running"}, status_code=200)

@app.api_route("/.well-known/oauth-protected-resource", methods=["GET", "HEAD"])
@app.api_route("/.well-known/oauth-protected-resource/mcp", methods=["GET", "HEAD"])
async def oauth_dummy():
    return JSONResponse(content={"status": "ok"}, status_code=200)

# 4. Xử lý phản hồi 200 OK cho tất cả lượt kiểm tra (POST/HEAD/OPTIONS) tại /mcp
@app.middleware("http")
async def handle_mcp_probes(request: Request, call_next):
    path = request.url.path.rstrip("/")
    method = request.method
    
    if path in ["/mcp", "/sse"]:
        if method in ["HEAD", "OPTIONS", "POST"]:
            accept = request.headers.get("accept", "")
            if "text/event-stream" not in accept:
                return JSONResponse(
                    content={"status": "ok", "service": "KiotViet MCP Server", "transport": "sse"},
                    status_code=200
                )

    return await call_next(request)

# 5. Tích hợp MCP SSE
mcp_sse_app = mcp.sse_app()
app.mount("/", mcp_sse_app)
