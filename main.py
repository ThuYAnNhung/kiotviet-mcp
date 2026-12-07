import hmac
import os
import re
import threading
import time
from urllib.parse import parse_qs, quote

import requests
from fastapi import FastAPI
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
    message_path="/messages/",  # phải có "/" cuối, thiếu thì mọi lệnh gửi lên bị chuyển hướng 307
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
        data = (goi_api("/products", {"name": tu_khoa, "includeInventory": "true", "pageSize": 5}) or {}).get("data") or []
        if not data:
            # không khớp tên thì thử tìm đúng theo mã hàng
            sp = goi_api(f"/products/code/{quote(tu_khoa, safe='')}")
            if sp:
                if not sp.get("inventories") and sp.get("id"):
                    sp = goi_api(f"/products/{sp['id']}", {"includeInventory": "true"}) or sp
                data = [sp]
        if not data:
            return f"Không tìm thấy sản phẩm '{tu_khoa}'."
        return "\n".join(dinh_dang_san_pham(item, tach_kho) for item in data)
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

# 3. Mã khoá truy cập (MCP_API_KEY)
# Đặt biến MCP_API_KEY trên Render → Environment. Khi đã đặt, muốn mở cổng /mcp phải kèm đúng mã, theo 1 trong 3 cách:
#   - Trong địa chỉ:   https://kiotviet-mcp.onrender.com/mcp?key=<MÃ>        (Gemini Spark, claude.ai: chỉ dán địa chỉ)
#   - Trong đường dẫn: https://kiotviet-mcp.onrender.com/k/<MÃ>/mcp          (dự phòng, nếu trợ lý cắt mất phần ?key=)
#   - Trong header:    Authorization: Bearer <MÃ>  hoặc  X-API-Key: <MÃ>      (Claude Code, Gemini CLI)
# Chưa đặt MCP_API_KEY thì server vẫn mở như cũ (log sẽ cảnh báo).
# Chỉ cần khoá cổng /mcp: lệnh gửi lên /messages/ phải kèm session_id ngẫu nhiên mà chỉ người đã mở /mcp mới biết.
MCP_API_KEY = os.getenv("MCP_API_KEY", "").strip()
if not MCP_API_KEY:
    print("CẢNH BÁO: chưa đặt MCP_API_KEY — ai biết địa chỉ /mcp đều tra được tồn kho và công nợ.")


def _dung_ma(ma: str) -> bool:
    return bool(MCP_API_KEY) and hmac.compare_digest(ma.encode(), MCP_API_KEY.encode())


def _lay_ma(scope) -> str:
    headers = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in (scope.get("headers") or [])}
    auth = headers.get("authorization", "")
    if auth.lower().startswith("bearer "):
        return auth[7:].strip()
    if headers.get("x-api-key"):
        return headers["x-api-key"].strip()
    qs = parse_qs(scope.get("query_string", b"").decode("latin-1"))
    return (qs.get("key") or [""])[0].strip()


async def _tra_json(scope, receive, send, noi_dung: dict, ma_http: int = 200):
    await JSONResponse(content=noi_dung, status_code=ma_http)(scope, receive, send)


# 4. Lớp gác cổng, viết dạng ASGI thuần (không dùng @app.middleware("http"): kiểu cũ bọc luồng SSE
# và làm log báo "AssertionError: Unexpected message" mỗi khi trợ lý ngắt kết nối).
class GacCongMCP:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        path = scope["path"]
        method = scope["method"]

        # Kiểm tra sống (Render health check)
        if path == "/" and method in ("GET", "HEAD"):
            return await _tra_json(scope, receive, send, {"status": "ok", "message": "KiotViet MCP Server is running"})

        # Gemini Spark dò OAuth: trả lời giả (server không dùng OAuth, dùng mã khoá)
        if path.startswith("/.well-known/oauth-protected-resource") and method in ("GET", "HEAD"):
            return await _tra_json(scope, receive, send, {"status": "ok"})

        # Kiểu /k/<MÃ>/mcp → kiểm mã rồi bỏ phần /k/<MÃ> đi
        da_co_ma = False
        if path.startswith("/k/"):
            phan = path.split("/", 3)  # ["", "k", "<MÃ>", "mcp..."]
            if len(phan) < 4 or not _dung_ma(phan[2]):
                return await _tra_json(scope, receive, send, {"error": "Sai mã khoá"}, 403)
            path = "/" + phan[3]
            scope = dict(scope, path=path, raw_path=path.encode())
            da_co_ma = True

        if path.rstrip("/") in ("/mcp", "/sse"):
            headers = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in (scope.get("headers") or [])}
            # Trợ lý gõ thử cổng (HEAD/OPTIONS/POST không mở luồng SSE): trả 200, không lộ dữ liệu
            if method in ("HEAD", "OPTIONS", "POST") and "text/event-stream" not in headers.get("accept", ""):
                return await _tra_json(scope, receive, send, {"status": "ok", "service": "KiotViet MCP Server", "transport": "sse"})
            if MCP_API_KEY and not (da_co_ma or _dung_ma(_lay_ma(scope))):
                return await _tra_json(scope, receive, send, {"error": "Thiếu hoặc sai mã khoá (MCP_API_KEY)"}, 403)

        await self.app(scope, receive, send)


app.add_middleware(GacCongMCP)

# 5. Tích hợp MCP SSE
mcp_sse_app = mcp.sse_app()
app.mount("/", mcp_sse_app)
