import functools
import hmac
import math
from contextlib import asynccontextmanager
import os
from concurrent.futures import ThreadPoolExecutor
import re
import threading
import time
import unicodedata
from datetime import date, datetime, timedelta
from urllib.parse import parse_qs, quote

import anyio
import requests
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations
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
    os.getenv("MCP_TEN", "").strip() or "KiotViet-MCP",  # dịch vụ gian mới đặt MCP_TEN riêng
    sse_path="/mcp",
    message_path="/messages",
    streamable_http_path="/mcp",
    stateless_http=True,  # không giữ phiên: Render khởi động lại cũng không làm hỏng kết nối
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

# Server CHỈ ĐỌC dữ liệu KiotViet (GET), không sửa/xoá gì. Ngoại lệ duy nhất (anh An duyệt 14/12/2026):
# tao_phieu_nhap_tam được POST /purchaseorders tạo phiếu nhập ở trạng thái PHIẾU TẠM (isDraft);
# hoan_thanh_phieu_nhap được PUT /purchaseorders/{id} để điền lô/HSD và hoàn thành một PHIẾU TẠM khi anh An duyệt.
# Không xoá phiếu, không sửa phiếu đã hoàn thành, không sửa số lượng/đơn giá.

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


# Chống lỗi 420/429 (KiotViet báo gọi quá nhanh/quá nhiều): giãn nhịp, thử lại có chờ, nhớ kết quả ngắn hạn.
MA_QUA_TAI = {420, 429, 502, 503, 504}
CHO_THU_LAI = [2, 5, 10]          # giây chờ giữa các lần thử lại
KHOANG_CACH_TOI_THIEU = 0.25      # giây giữa 2 lần gọi KiotViet liên tiếp (toàn server)
TTL_CACHE_API = 90                # giây nhớ kết quả GET giống hệt
_nhip_lock = threading.Lock()
_lan_goi_cuoi = {"t": 0.0}
_api_cache: dict = {}
_api_cache_lock = threading.Lock()


def _gian_nhip():
    with _nhip_lock:
        cho = _lan_goi_cuoi["t"] + KHOANG_CACH_TOI_THIEU - time.time()
        if cho > 0:
            time.sleep(cho)
        _lan_goi_cuoi["t"] = time.time()


def goi_api(duong_dan: str, params: dict | None = None):
    """GET tới Public API KiotViet. Trả JSON, hoặc None nếu không tìm thấy (404).
    Tự giãn nhịp, nhớ kết quả 90 giây, và thử lại có chờ khi gặp 420/429/5xx."""
    khoa = (duong_dan, tuple(sorted((params or {}).items())))
    with _api_cache_lock:
        if khoa in _api_cache and time.time() - _api_cache[khoa][0] < TTL_CACHE_API:
            return _api_cache[khoa][1]
    token = get_access_token()
    if not token:
        raise LoiKiotViet("Không lấy được token xác thực KiotViet (kiểm tra CLIENT_ID / CLIENT_SECRET).")
    da_lam_moi_token = False
    lan_qua_tai = 0
    while True:
        headers = {"Retailer": RETAILER, "Authorization": f"Bearer {token}"}
        _gian_nhip()
        res = requests.get(f"{API_URL}{duong_dan}", params=params, headers=headers, timeout=15)
        if res.status_code == 401 and not da_lam_moi_token:
            da_lam_moi_token = True
            token = get_access_token(lam_moi=True)
            if not token:
                raise LoiKiotViet("KiotViet từ chối xác thực (kiểm tra KIOTVIET_RETAILER).")
            continue
        if res.status_code == 401:
            raise LoiKiotViet("KiotViet từ chối xác thực (kiểm tra KIOTVIET_RETAILER).")
        if res.status_code == 404:
            return None
        if res.status_code in MA_QUA_TAI and lan_qua_tai < len(CHO_THU_LAI):
            cho = CHO_THU_LAI[lan_qua_tai]
            try:
                cho = max(cho, min(int(res.headers.get("Retry-After", 0)), 30))
            except ValueError:
                pass
            lan_qua_tai += 1
            print(f"KiotViet trả {res.status_code} cho {duong_dan}, chờ {cho}s rồi thử lại ({lan_qua_tai}/{len(CHO_THU_LAI)})")
            time.sleep(cho)
            continue
        if res.status_code != 200:
            raise LoiKiotViet(f"Lỗi gọi KiotViet API (Mã: {res.status_code})"
                              + (" - KiotViet đang giới hạn lượt gọi, thử lại sau 1-2 phút." if res.status_code in MA_QUA_TAI else ""))
        data = res.json()
        with _api_cache_lock:
            if len(_api_cache) > 500:
                _api_cache.clear()
            _api_cache[khoa] = (time.time(), data)
        return data


def _dang_ky(fn, chi_doc: bool):
    @functools.wraps(fn)
    async def chay(*args, **kwargs):
        return await anyio.to_thread.run_sync(functools.partial(fn, *args, **kwargs))

    # Công cụ chỉ ĐỌC: gắn nhãn để Gemini/Claude không xếp vào nhóm "Ghi / xoá".
    # Công cụ GHI (chỉ tạo phiếu tạm): gắn nhãn ghi, không phá dữ liệu, không lặp lại được.
    mcp.add_tool(chay, name=fn.__name__, description=fn.__doc__,
                 annotations=ToolAnnotations(readOnlyHint=chi_doc, destructiveHint=False,
                                             idempotentHint=chi_doc, openWorldHint=True))
    return fn


def cong_cu(fn):
    """Đăng ký công cụ MCP CHỈ ĐỌC, chạy ở luồng riêng: gọi KiotViet lâu cũng không chặn server
    (nếu chặn, Render tưởng server chết và khởi động lại -> 502)."""
    return _dang_ky(fn, chi_doc=True)


# Công tắc công cụ GHI: mặc định TẮT (anh An duyệt tắt 14/12/2026). Muốn bật lại: đặt MCP_CONG_CU_GHI=1 trên Render.
CHO_GHI = os.getenv("MCP_CONG_CU_GHI", "").strip() == "1"


def cong_cu_ghi(fn):
    """Công cụ MCP có GHI KiotViet (tao_phieu_nhap_tam, hoan_thanh_phieu_nhap): chỉ đăng ký khi CHO_GHI bật."""
    return _dang_ky(fn, chi_doc=False) if CHO_GHI else fn


def so(x) -> str:
    x = x or 0
    return f"{x:,.0f}" if float(x).is_integer() else f"{x:,.2f}"


def bo_dau(s: str) -> str:
    """Bỏ dấu tiếng Việt, chữ thường: 'Gửi Công ty' -> 'gui cong ty'."""
    s = unicodedata.normalize("NFD", (s or "").replace("đ", "d").replace("Đ", "D"))
    return "".join(c for c in s if unicodedata.category(c) != "Mn").lower()


# ---- Quy tắc kho An Nhung (xem CLAUDE.md) ----
# 1 chi nhánh "Tô Hiệu" = kho tổng = Kho 21 + Kho 31.
# Public API trả: "Tô Hiệu" = số của Kho 21; "Kho 21 Tô Hiệu" = luôn 0; "Kho kế hoạch (gửi công ty)" = Kho 31.
# Gian mới (từ 01/01/2027): 1 chi nhánh "Kho 21"; dòng tồn "Kho 21", "Hàng ký gửi công ty" (= Kho 31),
# "21 Tô Hiệu" (luôn 0). Hàm này nhận tên của CẢ 2 gian.
def ten_kho(branch_name: str) -> str:
    n = bo_dau(branch_name)
    if "ke hoach" in n or "ky gui" in n or "31" in n:
        return "Kho 31"
    return "Kho 21"


# Lô ghi "gửi", "công ty nợ", "đăng ký gửi công ty" = hàng còn ở công ty, chưa về Kho 31.
LO_GUI_CONG_TY = re.compile(r"\bgui\b|cong ty no|\bcty no\b|dang ky gui")
CAN_DATE_NGAY = 183  # cận date = còn hạn dưới 6 tháng: báo để biết
DAY_DEAL_NGAY = 90   # còn hạn dưới 90 ngày (hoặc đã hết hạn): đẩy deal
SO_SP_HIEN = 10


def la_lo_gui_cong_ty(ten_lo: str) -> bool:
    return bool(LO_GUI_CONG_TY.search(bo_dau(ten_lo)))


def doc_ngay(s):
    if not s:
        return None
    try:
        return datetime.fromisoformat(str(s)[:19]).date()
    except ValueError:
        return None


def phan_tich_ton(item: dict) -> dict:
    """Gom tồn theo Kho 21 / Kho 31, tách lô gửi công ty, tìm lô cận date."""
    kho = {"Kho 21": {"ton": 0.0, "dat": 0.0}, "Kho 31": {"ton": 0.0, "dat": 0.0}}
    ten_theo_id = {}
    for k in item.get("inventories") or []:
        tk = ten_kho(k.get("branchName") or "")
        ten_theo_id[k.get("branchId")] = tk
        kho[tk]["ton"] += k.get("onHand") or 0
        kho[tk]["dat"] += k.get("reserved") or 0

    hom_nay = date.today()
    lo_gui, lo_that, can_date = [], [], []
    lo_list = item.get("productBatchExpires") or item.get("batchExpires") or []
    for lo in lo_list:
        ton = lo.get("onHand") or 0
        if ton <= 0:
            continue
        ten = lo.get("batchName") or lo.get("fullNameVirgule") or ""
        hsd = doc_ngay(lo.get("expireDate"))
        thong_tin = {"ten": ten, "ton": ton, "hsd": hsd, "kho": ten_theo_id.get(lo.get("branchId"), "")}
        if la_lo_gui_cong_ty(ten):
            lo_gui.append(thong_tin)
            continue
        lo_that.append(thong_tin)
        if hsd and (hsd - hom_nay).days < CAN_DATE_NGAY:
            can_date.append(thong_tin)

    gui_cty = sum(l["ton"] for l in lo_gui)
    tong = kho["Kho 21"]["ton"] + kho["Kho 31"]["ton"]
    return {
        "kho": kho,
        "tong": tong,
        "gui_cty": gui_cty,
        "ban_duoc": tong - gui_cty,
        "lo_gui": lo_gui,
        "lo_that": sorted(lo_that, key=lambda l: l["hsd"] or date.max),
        "can_date": sorted(can_date, key=lambda l: l["hsd"] or date.max),
        "co_lo": bool(lo_list),
    }


def ngay_vn(d) -> str:
    return d.strftime("%d/%m/%Y") if d else "?"


def mo_ta_can_date(t: dict, dvt: str) -> str:
    hom_nay = date.today()
    phan = []
    for l in t["can_date"]:
        con = (l["hsd"] - hom_nay).days
        if con < 0:
            trang_thai = "ĐÃ HẾT HẠN"
        elif con < DAY_DEAL_NGAY:
            trang_thai = f"còn {con} ngày 🔥 ĐẨY DEAL"
        else:
            trang_thai = f"còn {con} ngày"
        phan.append(f"lô {l['ten']} ({l['kho']}): {so(l['ton'])} {dvt}, HSD {ngay_vn(l['hsd'])} – {trang_thai}")
    return "⚠️ Cận date (dưới 6 tháng): " + "; ".join(phan)


def dinh_dang_san_pham(item: dict, tach_kho: bool = False, t: dict | None = None) -> str:
    t = t or phan_tich_ton(item)
    ten = item.get("fullName") or item.get("name")
    ma = item.get("code")
    gia = item.get("basePrice") or 0
    dvt = item.get("unit") or ""
    dong = f"• [{ma}] {ten} | Tồn bán được: {so(t['ban_duoc'])} {dvt}".rstrip() + f" | Giá: {gia:,.0f} VNĐ"
    if t["gui_cty"] and not tach_kho:
        dong += f"\n    Gửi công ty (chưa về kho): {so(t['gui_cty'])} {dvt}".rstrip()
    if tach_kho:
        dong += f"\n    Tồn tổng (Tô Hiệu): {so(t['tong'])}"
        for tk in ("Kho 21", "Kho 31"):
            k = t["kho"][tk]
            s = f"\n    - {tk}: tồn {so(k['ton'])}"
            if tk == "Kho 31" and t["gui_cty"]:
                s += f" (có thật {so(k['ton'] - t['gui_cty'])}, gửi công ty {so(t['gui_cty'])})"
            if k["dat"]:
                s += f", khách đặt {so(k['dat'])}"
            dong += s
        for l in t["lo_gui"]:
            dong += f"\n      · Lô gửi công ty: {l['ten']} – {so(l['ton'])}"
        if t["lo_that"]:
            dong += "\n    Lô: " + "; ".join(
                f"{l['ten']} ({l['kho']}) {so(l['ton'])}, HSD {ngay_vn(l['hsd'])}" for l in t["lo_that"][:6])
    if t["can_date"]:
        dong += "\n    " + mo_ta_can_date(t, dvt)
    return dong


def tim_san_pham(tu_khoa: str, so_luong: int = 50) -> list[dict]:
    params = {"name": tu_khoa, "includeInventory": "true", "includeBatchExpires": "true", "pageSize": so_luong}
    data = (goi_api("/products", params) or {}).get("data") or []
    if not data:
        # không khớp tên thì thử tìm đúng theo mã hàng
        sp = goi_api(f"/products/code/{quote(tu_khoa, safe='')}")
        if sp and sp.get("id"):
            sp = goi_api(f"/products/{sp['id']}", {"includeInventory": "true", "includeBatchExpires": "true"}) or sp
            data = [sp]
    return data


def xep_hang(ds: list[dict]) -> list[tuple[dict, dict]]:
    """Hàng tồn bán được nhiều nhất lên đầu; hàng hết tồn xuống cuối."""
    cap = [(sp, phan_tich_ton(sp)) for sp in ds]
    return sorted(cap, key=lambda c: -c[1]["ban_duoc"])


@cong_cu
def tra_cuu_ton_kho(ten_hoac_ma_san_pham: str, tach_kho: bool = False) -> str:
    """Tra cứu tồn kho, giá bán, lô và hạn dùng sản phẩm trên KiotViet theo tên hoặc mã sản phẩm.
    Kết quả xếp hàng TỒN NHIỀU NHẤT lên đầu, đánh dấu ⚠️ hàng CẬN DATE (còn hạn dưới 6 tháng) để ưu tiên đẩy.

    Kho An Nhung: 1 chi nhánh "Tô Hiệu" = kho tổng = Kho 21 (hàng sẵn ở cửa hàng) + Kho 31 (Kho kế hoạch).
    Lô ghi "gửi"/"công ty nợ"/"đăng ký gửi công ty" ở Kho 31 là hàng còn nằm ở công ty: không tính vào
    "Tồn bán được", báo riêng dòng "Gửi công ty".

    tach_kho:
    - False (mặc định): báo TỒN BÁN ĐƯỢC (tổng). Dùng khi hỏi để BÁN HÀNG, báo giá, tư vấn khách.
    - True: tách KHO 21 / KHO 31, số khách đặt, lô gửi công ty, danh sách lô + hạn dùng. Dùng khi hỏi về
      KHO, CHUYỂN KHO, ĐẶT HÀNG NHÀ CUNG CẤP (NCC), ĐẶT HÀNG CỦA KHÁCH / LÊN ĐƠN, NHẬP HÀNG.
    """
    tu_khoa = (ten_hoac_ma_san_pham or "").strip()
    if not tu_khoa:
        return "Vui lòng nhập tên hoặc mã sản phẩm."
    try:
        ds = tim_san_pham(tu_khoa)
        if not ds:
            return f"Không tìm thấy sản phẩm '{tu_khoa}'."
        xep = xep_hang(ds)
        dong = [dinh_dang_san_pham(sp, tach_kho, t) for sp, t in xep[:SO_SP_HIEN]]
        if len(xep) > SO_SP_HIEN:
            dong.append(f"(Còn {len(xep) - SO_SP_HIEN} sản phẩm khác khớp '{tu_khoa}', gõ tên cụ thể hơn để xem.)")
        return "\n".join(dong)
    except LoiKiotViet as e:
        return f"Lỗi: {e}"
    except Exception as e:
        return f"Lỗi xử lý: {e}"


@cong_cu
def tra_cuu_nhieu_san_pham(danh_sach: str, tach_kho: bool = False) -> str:
    """Tra cứu tồn kho/giá/lô/hạn NHIỀU sản phẩm trong MỘT lần gọi (đỡ gọi lặp, đỡ bị KiotViet giới hạn lượt).
    danh_sach: các tên hoặc mã sản phẩm, cách nhau bằng dấu phẩy hoặc xuống dòng (tối đa 15).
    tach_kho: như công cụ tra_cuu_ton_kho (True khi hỏi về kho/đặt hàng/nhập hàng)."""
    ds = [x.strip() for x in re.split(r"[,\n;]+", danh_sach or "") if x.strip()][:15]
    if not ds:
        return "Vui lòng nhập danh sách tên hoặc mã sản phẩm."
    kq = []
    for tu_khoa in ds:  # tuần tự, không gọi song song
        kq.append(f"=== {tu_khoa} ===\n" + tra_cuu_ton_kho(tu_khoa, tach_kho))
    return "\n\n".join(kq)


def tim_khach(tu_khoa: str) -> list[dict]:
    chi_so = re.sub(r"[\s.\-+]", "", tu_khoa)
    if chi_so.isdigit() and len(chi_so) >= 6:
        cach_tim = [{"contactNumber": chi_so}]
    else:
        cach_tim = [{"name": tu_khoa}, {"code": tu_khoa}]
    # Sửa 13/12/2026: mã ngắn (vd "284") tìm theo tên ra nhiều khách chứa "284" (khách Shopee KHSPE...284...).
    # Gom kết quả, khách có MÃ TRÙNG KHỚP (không phân biệt hoa/thường) luôn đứng đầu.
    gop = {}
    for tham_so in cach_tim:
        data = (goi_api("/customers", {**tham_so, "pageSize": 20}) or {}).get("data") or []
        for c in data:
            gop.setdefault(c.get("id"), c)
    khop = tu_khoa.strip().upper()
    return sorted(gop.values(), key=lambda c: (str(c.get("code") or "").upper() != khop))[:5]


@cong_cu
def kiem_tra_cong_no_khach_hang(ten_hoac_sdt: str) -> str:
    """Tra cứu dư nợ công nợ khách hàng hoặc đại lý trên KiotViet theo tên, số điện thoại hoặc mã khách."""
    tu_khoa = (ten_hoac_sdt or "").strip()
    if not tu_khoa:
        return "Vui lòng nhập tên, số điện thoại hoặc mã khách hàng."
    try:
        data = tim_khach(tu_khoa)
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


# ---- Gợi ý hàng theo phân khúc giá của khách ----
SO_LAN_MUA_VUA_GIA = 2  # anh An chốt 07/12/2026: mua từ 2 lần trở lên luôn tính vừa phân khúc
_sp_cache: dict = {}


def lay_sp_theo_ma(ma: str):
    if ma not in _sp_cache:
        try:
            _sp_cache[ma] = goi_api(f"/products/code/{quote(ma, safe='')}")
        except Exception:
            return None
    return _sp_cache[ma]


_ls_cache: dict = {}


def lich_su_mua(khach: dict, so_thang: int) -> dict:
    """{mã hàng: {ten, so_luong, so_lan}} từ hóa đơn (bỏ hóa đơn huỷ) trong so_thang tháng gần đây.
    Nhớ kết quả 30 phút để hỏi tiếp cùng khách cho nhanh."""
    khoa = (khach.get("id"), so_thang)
    if khoa in _ls_cache and time.time() - _ls_cache[khoa][0] < 1800:
        return _ls_cache[khoa][1]
    mua = _lich_su_mua(khach, so_thang)
    _ls_cache[khoa] = (time.time(), mua)
    return mua


def _lich_su_mua(khach: dict, so_thang: int) -> dict:
    # Cố ý KHÔNG chặn theo MOC_DU_LIEU: hóa đơn chép cho biết giá khách đã mua, dùng để gợi ý và tính deal.
    tu_ngay = (date.today() - timedelta(days=30 * so_thang)).isoformat()
    params = {"customerIds": khach.get("id"), "customerCode": khach.get("code"), "fromPurchaseDate": tu_ngay,
              "orderBy": "purchaseDate", "orderDirection": "Desc", "pageSize": 100}
    mua = {}
    for trang in range(5):  # tối đa 500 hóa đơn
        data = (goi_api("/invoices", {**params, "currentItem": trang * 100}) or {}).get("data") or []
        for hd in data:
            # lọc lại cho chắc (phòng khi API bỏ qua tham số lọc khách)
            if hd.get("customerId") != khach.get("id") and hd.get("customerCode") != khach.get("code"):
                continue
            if hd.get("status") == 2:  # 2 = đã huỷ
                continue
            da_dem = set()  # so_lan = số HÓA ĐƠN có món đó (1 hóa đơn nhiều dòng cùng món vẫn tính 1 lần)
            for ct in hd.get("invoiceDetails") or []:
                ma = ct.get("productCode")
                if not ma:
                    continue
                m = mua.setdefault(ma, {"ten": ct.get("productName"), "so_luong": 0, "so_lan": 0,
                                        "lan_cuoi": "", "gia_min": None})
                sl = ct.get("quantity") or 0
                m["so_luong"] += sl
                ngay = (hd.get("purchaseDate") or "")[:10]
                if ngay > m["lan_cuoi"]:
                    m["lan_cuoi"] = ngay
                # giá THỰC TRẢ = thành tiền ÷ SL (dòng tặng 0đ bỏ qua); không dùng đơn giá trước chiết khấu
                thanh_tien = ct.get("subTotal")
                if thanh_tien is None:
                    thanh_tien = ((ct.get("price") or 0) - (ct.get("discount") or 0)) * sl
                if sl and thanh_tien and thanh_tien > 0:
                    g = thanh_tien / sl
                    m["gia_min"] = g if m["gia_min"] is None else min(m["gia_min"], g)
                if ma not in da_dem:
                    da_dem.add(ma)
                    m["so_lan"] += 1
        if len(data) < 100:
            break
    return mua


def trung_vi(xs: list[float]) -> float | None:
    xs = sorted(x for x in xs if x)
    if not xs:
        return None
    n = len(xs)
    return xs[n // 2] if n % 2 else (xs[n // 2 - 1] + xs[n // 2]) / 2


@cong_cu
def goi_y_hang_cho_khach(khach_hang: str, nhu_cau: str = "", so_thang: int = 12) -> str:
    """Gợi ý hàng để tư vấn/chào bán cho MỘT KHÁCH cụ thể, theo PHÂN KHÚC GIÁ khách hay mua.

    khach_hang: tên, số điện thoại hoặc mã khách trên KiotViet.
    nhu_cau: tên/loại hàng khách đang cần (vd. "amox", "sát trùng", "men tiêu hoá"). Để trống thì gợi ý
             theo các nhóm hàng khách đã mua.
    so_thang: xem lịch sử mua trong bao nhiêu tháng gần đây (mặc định 12).

    Cách xếp: (1) hàng VỪA PHÂN KHÚC GIÁ của khách (giá bán ~0,65–1,4 lần mức giá khách hay mua cùng nhóm,
    hoặc món khách đã mua từ 2 lần trở lên),
    (2) trong đó hàng TỒN BÁN ĐƯỢC NHIỀU NHẤT lên đầu; hàng ⚠️ CẬN DATE (còn hạn dưới 6 tháng) được nêu riêng
    để ưu tiên đẩy. Bỏ hàng hết tồn.
    """
    tu_khoa = (khach_hang or "").strip()
    if not tu_khoa:
        return "Vui lòng nhập tên, số điện thoại hoặc mã khách hàng."
    try:
        ds_khach = tim_khach(tu_khoa)
        if not ds_khach:
            return f"Không tìm thấy khách hàng '{tu_khoa}'."
        khach = ds_khach[0]
        dau = [f"Khách: [{khach.get('code')}] {khach.get('name')} | Công nợ: {(khach.get('debt') or 0):,.0f} VNĐ"]
        if len(ds_khach) > 1:
            dau.append("(Có thêm khách trùng tên: " + ", ".join(
                f"[{c.get('code')}] {c.get('name')}" for c in ds_khach[1:]) + " – gõ SĐT/mã để chọn đúng.)")

        mua = lich_su_mua(khach, so_thang)
        # giá + nhóm hàng của các mặt hàng khách đã mua (tối đa 30 mặt hàng mua nhiều nhất, tra song song)
        hay_mua = sorted(mua.items(), key=lambda kv: -kv[1]["so_lan"])[:30]
        with ThreadPoolExecutor(max_workers=8) as ex:
            ds_sp = list(ex.map(lambda kv: lay_sp_theo_ma(kv[0]), hay_mua))
        gia_theo_nhom: dict = {}
        nhom_hay_mua: dict = {}
        for (ma, m), sp in zip(hay_mua, ds_sp):
            if not sp:
                continue
            nhom = sp.get("categoryName") or "Khác"
            gia_theo_nhom.setdefault(nhom, []).append(sp.get("basePrice") or 0)
            nhom_hay_mua.setdefault(nhom, {"id": sp.get("categoryId"), "so_lan": 0})
            nhom_hay_mua[nhom]["so_lan"] += m["so_lan"]
        # Sửa 13/12/2026: nhóm chỉ có hàng giá 0 (hàng tặng, mã chưa đặt giá) → trung_vi = None → lỗi format.
        muc_gia = {nhom: m for nhom, g in gia_theo_nhom.items() if (m := trung_vi(g))}
        tat_ca_gia = trung_vi([g for gs in gia_theo_nhom.values() for g in gs])

        if mua:
            top = ", ".join(f"{m['ten']} ({m['so_lan']} lần)" for _, m in hay_mua[:5])
            dau.append(f"Lịch sử {so_thang} tháng: {len(mua)} mặt hàng. Hay mua: {top}")
        else:
            dau.append(f"Chưa có hóa đơn trong {so_thang} tháng gần đây → không xác định được phân khúc giá, "
                       "gợi ý theo tồn kho.")

        # danh sách hàng ứng viên
        if nhu_cau.strip():
            ung_vien = tim_san_pham(nhu_cau.strip(), 100)
        else:
            ung_vien = []
            for nhom, info in sorted(nhom_hay_mua.items(), key=lambda kv: -kv[1]["so_lan"])[:2]:
                if info["id"]:
                    ung_vien += (goi_api("/products", {"categoryId": info["id"], "includeInventory": "true",
                                                       "includeBatchExpires": "true", "pageSize": 50}) or {}
                                 ).get("data") or []
            if not ung_vien:
                return "\n".join(dau + ["Hãy cho biết khách đang cần loại hàng gì (nhu_cau) để em gợi ý."])

        ung_vien = list({sp.get("code"): sp for sp in ung_vien}.values())  # bỏ trùng
        ket_qua = []
        for sp, t in xep_hang(ung_vien):
            if t["ban_duoc"] <= 0:
                continue
            nhom = sp.get("categoryName") or "Khác"
            moc = muc_gia.get(nhom) or tat_ca_gia
            gia = sp.get("basePrice") or 0
            # món khách đã mua từ 2 lần trở lên = khách đã chịu mức giá đó → luôn tính vừa phân khúc
            mua_lai = (mua.get(sp.get("code")) or {}).get("so_lan", 0) >= SO_LAN_MUA_VUA_GIA
            vua_gia = mua_lai or (bool(moc) and 0.65 * moc <= gia <= 1.4 * moc)
            ket_qua.append((sp, t, vua_gia, moc, sp.get("code") in mua))
        if not ket_qua:
            return "\n".join(dau + [f"Không có hàng còn tồn khớp '{nhu_cau}'."])

        ket_qua.sort(key=lambda r: (not r[2], -r[1]["ban_duoc"]))
        dong = dau + [""]
        vua = [r for r in ket_qua if r[2]]
        if vua:
            nhom_hien = []
            for sp, *_ in ket_qua[:SO_SP_HIEN]:
                nhom = sp.get("categoryName") or "Khác"
                if nhom in muc_gia and nhom not in nhom_hien:
                    nhom_hien.append(nhom)
            muc = "; ".join(f"{n} ≈ {muc_gia[n]:,.0f}" for n in nhom_hien) or (f"chung ≈ {tat_ca_gia:,.0f}" if tat_ca_gia else "chưa xác định")
            dong.append(f"VỪA PHÂN KHÚC GIÁ (giá khách hay mua theo nhóm hàng: {muc} VNĐ):")
        for i, (sp, t, vua_gia, moc, da_mua) in enumerate(ket_qua[:SO_SP_HIEN]):
            if i == len(vua) and vua and i < SO_SP_HIEN:
                dong.append("NGOÀI PHÂN KHÚC GIÁ (tham khảo):")
            khoi = dinh_dang_san_pham(sp, False, t)
            if da_mua:
                dau_dong, _, phan_sau = khoi.partition("\n")
                khoi = dau_dong + " [khách đã từng mua]" + ("\n" + phan_sau if phan_sau else "")
            dong.append(khoi)
        hom_nay = date.today()
        deal, biet = [], []
        for sp, t, *_ in ket_qua:
            if not t["can_date"]:
                continue
            hsd = t["can_date"][0]["hsd"]
            mo_ta = f"[{sp.get('code')}] {sp.get('fullName') or sp.get('name')} – HSD {ngay_vn(hsd)}"
            (deal if (hsd - hom_nay).days < DAY_DEAL_NGAY else biet).append(mo_ta)
        if deal:
            dong.append("")
            dong.append("🔥 ĐẨY DEAL (lô còn hạn dưới 90 ngày): " + "; ".join(deal[:5]))
        if biet:
            dong.append("")
            dong.append("⚠️ Cận date dưới 6 tháng (để biết, chưa cần deal): " + "; ".join(biet[:5]))
        return "\n".join(dong)
    except LoiKiotViet as e:
        return f"Lỗi: {e}"
    except Exception as e:
        return f"Lỗi xử lý: {e}"


# ---- Công nợ nhà cung cấp (NCC) ----
# Public API: GET /suppliers (debt = nợ cần trả NCC) và GET /purchaseorders (phiếu nhập hàng).
# Dấu của "debt" NCC không thống nhất giữa các bản KiotViet (có nơi ghi âm = mình nợ NCC) → lấy trị tuyệt đối,
# số âm/dương vẫn ghi rõ trong dòng "Số gốc KiotViet" để anh đối chiếu với màn hình KiotViet.
# KiotViet KHÔNG lưu hạn trả NCC trên phiếu nhập → cột "Hạn trả" ghi [cần bổ sung], kèm số ngày đã nợ.
PHIEU_NHAP_DA_NHAP = 3  # trạng thái phiếu nhập: 1 = phiếu tạm, 3 = đã nhập hàng, 4 = đã huỷ
SO_NCC_HIEN = 20


def o_bang(x) -> str:
    """Chữ an toàn cho một ô bảng Markdown."""
    return str(x if x is not None else "").replace("|", "/").replace("\n", " ").strip()


def no_ncc(ncc: dict) -> float:
    return abs(ncc.get("debt") or 0)


def tim_ncc(tu_khoa: str) -> list[dict]:
    chi_so = re.sub(r"[\s.\-+]", "", tu_khoa)
    if chi_so.isdigit() and len(chi_so) >= 6:
        cach_tim = [{"contactNumber": chi_so}]
    else:
        cach_tim = [{"name": tu_khoa}, {"code": tu_khoa}]
    for tham_so in cach_tim:
        data = (goi_api("/suppliers", {**tham_so, "pageSize": 10, "includeTotal": "true"}) or {}).get("data") or []
        if data:
            return data
    return []


def tat_ca_ncc(so_trang: int = 10) -> list[dict]:
    ds = []
    for trang in range(so_trang):
        data = (goi_api("/suppliers", {"pageSize": 100, "currentItem": trang * 100, "includeTotal": "true"})
                or {}).get("data") or []
        ds += data
        if len(data) < 100:
            break
    return ds


def da_tra_phieu(pn: dict) -> float:
    if pn.get("totalPayment") is not None:
        return pn.get("totalPayment") or 0
    return sum((p.get("amount") or 0) for p in pn.get("payments") or [] if p.get("status") != 2)


def phieu_nhap_chua_tra(ncc: dict, so_thang: int, so_trang: int = 10) -> list[dict]:
    """Phiếu nhập ĐÃ NHẬP HÀNG của NCC trong so_thang tháng, còn nợ (cần trả - đã trả > 0). Cũ nhất lên đầu."""
    tu_ngay = (date.today() - timedelta(days=30 * so_thang)).isoformat()
    params = {"supplierIds": ncc.get("id"), "supplierCode": ncc.get("code"), "status": PHIEU_NHAP_DA_NHAP,
              "includePayment": "true", "fromPurchaseDate": tu_ngay,
              "orderBy": "purchaseDate", "orderDirection": "Desc", "pageSize": 100}
    hom_nay = date.today()
    ket_qua = []
    for trang in range(so_trang):
        data = (goi_api("/purchaseorders", {**params, "currentItem": trang * 100}) or {}).get("data") or []
        for pn in data:
            # lọc lại cho chắc (phòng khi API bỏ qua tham số lọc)
            if pn.get("supplierId") != ncc.get("id") and pn.get("supplierCode") != ncc.get("code"):
                continue
            if pn.get("status") not in (None, PHIEU_NHAP_DA_NHAP):
                continue
            ngay = doc_ngay(pn.get("purchaseDate"))
            if ngay and ngay < date.fromisoformat(tu_ngay):
                continue
            can_tra = pn.get("total") or 0
            da_tra = da_tra_phieu(pn)
            con = can_tra - da_tra
            if con > 0.5:
                ket_qua.append({"ma": pn.get("code"), "ngay": ngay, "can_tra": can_tra, "da_tra": da_tra,
                                "con": con, "so_ngay": (hom_nay - ngay).days if ngay else None})
        if len(data) < 100:
            break
    return sorted(ket_qua, key=lambda p: p["ngay"] or date.min)


def bang_phieu_chua_tra(ds: list[dict]) -> list[str]:
    dong = ["| Mã phiếu nhập | Ngày nhập | Số ngày nợ | Cần trả NCC | Đã trả | Còn nợ | Hạn trả |",
            "|---|---|---:|---:|---:|---:|---|"]
    for p in ds:
        dong.append(f"| {o_bang(p['ma'])} | {ngay_vn(p['ngay'])} | {p['so_ngay'] if p['so_ngay'] is not None else '?'}"
                    f" | {so(p['can_tra'])} | {so(p['da_tra'])} | {so(p['con'])} | [cần bổ sung] |")
    return dong


@cong_cu
def cong_no_nha_cung_cap(ten_hoac_ma_ncc: str = "", so_thang: int = 6) -> str:
    """Tra CÔNG NỢ NHÀ CUNG CẤP (NCC) trên KiotViet: An Nhung còn nợ NCC bao nhiêu, phiếu nhập nào chưa trả.

    ten_hoac_ma_ncc: tên, mã hoặc số điện thoại NCC. Để TRỐNG → danh sách mọi NCC đang có nợ, nợ nhiều nhất lên
                     đầu, kèm tổng nợ NCC.
    so_thang: xem phiếu nhập trong bao nhiêu tháng gần đây (mặc định 6).

    Trả về (khi có tên NCC): tổng nợ theo KiotViet; bảng phiếu nhập chưa trả hết (Mã phiếu | Ngày nhập |
    Số ngày nợ | Cần trả NCC | Đã trả | Còn nợ | Hạn trả); bảng đối chiếu Nợ KiotViet với tổng phiếu chưa trả
    (cột Chênh lệch, Cảnh báo ⚠️ khi khác 0). KiotViet không lưu hạn trả NCC nên Hạn trả = [cần bổ sung].
    Chỉ đọc, không sửa gì trên KiotViet.
    """
    tu_khoa = (ten_hoac_ma_ncc or "").strip()
    so_thang = max(1, min(int(so_thang or 6), 24))
    try:
        if not tu_khoa:
            ds = [n for n in tat_ca_ncc() if no_ncc(n) > 0.5]
            if not ds:
                return "Không có nhà cung cấp nào đang có công nợ trên KiotViet."
            ds.sort(key=lambda n: -no_ncc(n))
            dong = [f"Công nợ NCC – Tổng An Nhung đang nợ {len(ds)} NCC: {so(sum(no_ncc(n) for n in ds))} VNĐ", "",
                    "| Mã NCC | Tên NCC | SĐT | Nợ cần trả (VNĐ) |", "|---|---|---|---:|"]
            for n in ds[:SO_NCC_HIEN]:
                dong.append(f"| {o_bang(n.get('code'))} | {o_bang(n.get('name'))} | {o_bang(n.get('contactNumber'))}"
                            f" | {so(no_ncc(n))} |")
            if len(ds) > SO_NCC_HIEN:
                dong.append(f"(Còn {len(ds) - SO_NCC_HIEN} NCC nợ ít hơn. Gõ tên NCC để xem phiếu nhập chưa trả.)")
            return "\n".join(dong)

        ds = tim_ncc(tu_khoa)
        if not ds:
            return f"Không tìm thấy nhà cung cấp '{tu_khoa}'."
        ncc = ds[0]
        no = no_ncc(ncc)
        dong = [f"NCC: [{ncc.get('code')}] {ncc.get('name')} (SĐT: {ncc.get('contactNumber') or 'N/A'})",
                f"Nợ cần trả NCC (KiotViet): {so(no)} VNĐ (số gốc KiotViet: {so(ncc.get('debt') or 0)})"]
        if ncc.get("totalInvoiced") is not None:
            dong.append(f"Tổng mua từ NCC: {so(ncc.get('totalInvoiced'))} VNĐ")
        if len(ds) > 1:
            dong.append("(Có thêm NCC trùng tên: " + ", ".join(
                f"[{n.get('code')}] {n.get('name')}" for n in ds[1:]) + " – gõ mã NCC để chọn đúng.)")

        phieu = phieu_nhap_chua_tra(ncc, so_thang)
        tong_phieu = sum(p["con"] for p in phieu)
        dong.append("")
        if phieu:
            dong.append(f"Phiếu nhập chưa trả hết ({so_thang} tháng gần đây, cũ nhất lên đầu):")
            dong += bang_phieu_chua_tra(phieu)
        else:
            dong.append(f"Không có phiếu nhập nào còn nợ trong {so_thang} tháng gần đây.")
        chenh = no - tong_phieu
        canh_bao = "" if abs(chenh) < 1 else "⚠️"
        dong += ["", "Đối chiếu:", "| Nợ KiotViet | Tổng phiếu chưa trả | Chênh lệch | Cảnh báo |",
                 "|---:|---:|---:|---|", f"| {so(no)} | {so(tong_phieu)} | {so(chenh)} | {canh_bao} |"]
        if canh_bao:
            dong.append("⚠️ Chênh lệch thường do: nợ cũ trước khoảng thời gian đang xem (tăng so_thang), trả NCC "
                        "qua sổ quỹ không gắn phiếu, hoặc trả hàng nhập. Anh đối chiếu lại trên KiotViet.")
        return "\n".join(dong)
    except LoiKiotViet as e:
        return f"Lỗi: {e}"
    except Exception as e:
        return f"Lỗi xử lý: {e}"


# ---- Hàng lãi mỏng: so giá vốn với giá sỉ / giá lẻ ----
# Giá vốn = "cost" trong inventories (giá vốn KiotViet, đã tính theo phiếu nhập).
# Giá sỉ / giá lẻ: bảng giá có tên chứa "sỉ" = giá sỉ, chứa "lẻ" = giá lẻ; giá chung (basePrice) bù cho bên còn thiếu.
# Không có bảng giá nào → giá chung tính là giá GIA_CHUNG_LA ("si" mặc định vì An Nhung là NPP sỉ; đổi bằng biến môi trường).
GIA_CHUNG_LA = (os.getenv("GIA_CHUNG_LA", "si").strip().lower() or "si")
BIEN_LAI_MONG = float(os.getenv("BIEN_LAI_MONG", "10"))  # % biên lãi dưới mức này = lãi mỏng
VON_THAP_BAT_THUONG = 0.3  # giá vốn < 30% giá bán: nghi giá vốn sai (mã chuyển từ app KiotViet khác)
VON_LECH_KHO = 1.2         # giá vốn giữa các kho lệch > 20%
SO_DONG_LAI_MONG = 40
_ds_sp_cache: dict = {}


def loai_bang_gia(ten: str) -> str | None:
    n = f" {re.sub(r'[^a-z0-9]+', ' ', bo_dau(ten))} "
    if " si " in n:
        return "si"
    if " le " in n:
        return "le"
    return None


def gia_si_le(sp: dict) -> tuple[float | None, float | None]:
    gia = {"si": None, "le": None}
    for bg in sp.get("priceBooks") or []:
        if bg.get("isActive") is False:
            continue
        loai = loai_bang_gia(bg.get("priceBookName") or "")
        if loai and gia[loai] is None and bg.get("price"):
            gia[loai] = bg.get("price")
    chung = sp.get("basePrice") or None
    if gia["si"] is None and gia["le"] is None:
        gia["le" if GIA_CHUNG_LA == "le" else "si"] = chung
    elif gia["si"] is None:
        gia["si"] = chung
    elif gia["le"] is None:
        gia["le"] = chung
    return gia["si"], gia["le"]


def gia_si_rieng(sp: dict) -> float | None:
    """Giá sỉ đặt RIÊNG cho đúng đơn vị này trong bảng giá sỉ (không bù bằng giá chung)."""
    for bg in sp.get("priceBooks") or []:
        if bg.get("isActive") is False:
            continue
        if loai_bang_gia(bg.get("priceBookName") or "") == "si" and bg.get("price"):
            return bg.get("price")
    return None


def _he_so_quy_doi(goc: dict, khac: dict) -> float | None:
    """Đơn vị 'khac' bằng bao nhiêu đơn vị 'goc' (vd hộp 10 lọ so với lọ = 10).
    Ưu tiên conversionValue của KiotViet; không có thì suy từ tỉ lệ giá chung."""
    a, b = goc.get("conversionValue"), khac.get("conversionValue")
    if a and b and b != a:
        return b / a
    ga, gb = goc.get("basePrice"), khac.get("basePrice")
    if ga and gb and gb > ga:
        return round(gb / ga, 2)
    return None


def si_tu_don_vi_khac(sp: dict, ds_ho: list[dict] | None = None) -> tuple[float | None, str]:
    """Đơn vị nhỏ (lọ/gói) chưa có giá sỉ riêng: lấy giá sỉ của đơn vị lớn cùng tên (hộp/thùng/10in1) chia ra.
    Lỗi đã gặp 08/12/2026: Doxycol lọ giá chung 24.000 bị coi là giá sỉ, sỉ thật = hộp 142.900 / 10."""
    ten = bo_dau(sp.get("name") or "").strip()
    if not ten:
        return None, ""
    if ds_ho is None:
        try:
            ds_ho = lay_ds_san_pham((sp.get("name") or "")[:60], so_trang=1)
        except LoiKiotViet:
            return None, ""
    ung_vien = []
    for x in ds_ho or []:
        if x.get("code") == sp.get("code") or bo_dau(x.get("name") or "").strip() != ten:
            continue
        s, k = gia_si_rieng(x), _he_so_quy_doi(sp, x)
        if s and k and k > 1:
            ung_vien.append((k, s, x))
    if not ung_vien:
        return None, ""
    k, s, x = min(ung_vien, key=lambda u: u[0])   # lấy đơn vị gần nhất (hộp trước thùng)
    return s / k, f"sỉ lấy từ {x.get('code')} ({x.get('unit') or 'đv lớn'}) {s:,.0f} ÷ {k:g}".replace(",", ".")


def gia_von(sp: dict) -> tuple[float, bool]:
    """(giá vốn, các kho lệch giá vốn > 20%?). Bình quân theo tồn các kho; hết tồn thì lấy giá vốn lớn nhất."""
    ds = [(k.get("cost") or 0, k.get("onHand") or 0) for k in sp.get("inventories") or []]
    co_von = [c for c, _ in ds if c > 0]
    if not co_von:
        return 0.0, False
    lech = max(co_von) > VON_LECH_KHO * min(co_von)
    co_ton = [(c, t) for c, t in ds if c > 0 and t > 0]
    if co_ton:
        return sum(c * t for c, t in co_ton) / sum(t for _, t in co_ton), lech
    return max(co_von), lech


def bien(gia, von) -> float | None:
    if not gia or not von:
        return None
    return (gia - von) / gia * 100


def danh_gia_lai(sp: dict, bien_toi_thieu: float) -> dict:
    von, lech_kho = gia_von(sp)
    si, le = gia_si_le(sp)
    b_si, b_le = bien(si, von), bien(le, von)
    canh_bao = []
    if not von:
        canh_bao.append("⚠️ chưa có giá vốn")
    else:
        for ten, g in (("sỉ", si), ("lẻ", le)):
            if g and von > g:
                canh_bao.append(f"⚠️ LỖ: vốn cao hơn giá {ten}")
        if lech_kho:
            canh_bao.append("⚠️ giá vốn 2 kho lệch nhau")
        gia_thap_nhat = min([g for g in (si, le) if g] or [0])
        if gia_thap_nhat and von < VON_THAP_BAT_THUONG * gia_thap_nhat:
            canh_bao.append("⚠️ giá vốn thấp bất thường, nghi sai (mã chuyển app?)")
    b_ban = b_si if b_si is not None else b_le
    if b_ban is not None and 0 <= b_ban < bien_toi_thieu:
        canh_bao.append(f"⚠️ lãi mỏng (< {so(bien_toi_thieu)}%)")
    if not si and not le:
        canh_bao.append("⚠️ chưa có giá bán")
    return {"von": von, "si": si, "le": le, "b_si": b_si, "b_le": b_le, "canh_bao": canh_bao,
            "xep": b_ban if b_ban is not None else -1e9}


def lay_ds_san_pham(tu_khoa: str = "", so_trang: int = 30) -> list[dict]:
    """Sản phẩm kèm tồn kho (giá vốn) và bảng giá. Toàn bộ hàng: tối đa so_trang x 100 mã, nhớ 30 phút."""
    khoa = (tu_khoa, so_trang)
    if khoa in _ds_sp_cache and time.time() - _ds_sp_cache[khoa][0] < 1800:
        return _ds_sp_cache[khoa][1]
    params = {"includeInventory": "true", "includePricebook": "true", "pageSize": 100}
    if tu_khoa:
        params["name"] = tu_khoa
    ds = []
    for trang in range(so_trang):
        data = (goi_api("/products", {**params, "currentItem": trang * 100}) or {}).get("data") or []
        ds += data
        if len(data) < 100:
            break
    if not ds and tu_khoa:
        sp = goi_api(f"/products/code/{quote(tu_khoa, safe='')}")
        if sp and sp.get("id"):
            ds = [goi_api(f"/products/{sp['id']}", {"includeInventory": "true", "includePricebook": "true"}) or sp]
    _ds_sp_cache[khoa] = (time.time(), ds)
    return ds


def o_bien(b) -> str:
    return "?" if b is None else f"{b:.1f}%"


@cong_cu
def hang_lai_mong(ten_hoac_ma_san_pham: str = "", nhom_hang: str = "", bien_toi_thieu: float = BIEN_LAI_MONG,
                  chi_hien_canh_bao: bool = True, chi_hang_con_ton: bool = False) -> str:
    """Báo HÀNG LÃI MỎNG / GIÁ VỐN BẤT THƯỜNG: so giá vốn KiotViet với giá sỉ, giá lẻ.

    ten_hoac_ma_san_pham: tên hoặc mã hàng. Để TRỐNG → quét toàn bộ hàng hóa (chậm hơn, nhớ kết quả 30 phút).
    nhom_hang: lọc theo tên nhóm hàng (vd. "kháng sinh"), không bắt buộc.
    bien_toi_thieu: % biên lãi tối thiểu (mặc định 10). Biên theo giá sỉ (không có giá sỉ thì theo giá lẻ)
                    thấp hơn mức này → ⚠️ lãi mỏng.
    chi_hien_canh_bao: True (mặc định) chỉ liệt kê mã có cảnh báo; False liệt kê tất cả mã tìm được.
    chi_hang_con_ton: True → bỏ mã hết tồn.

    Trả về bảng Markdown: Mã | Tên hàng | Giá nhập | Giá sỉ | Giá lẻ | Biên độ lợi nhuận sỉ | Biên độ lợi nhuận lẻ
    | Cảnh báo. Biên = (giá bán − giá vốn) / giá bán. Cảnh báo ⚠️: lãi mỏng, LỖ (vốn > giá bán), chưa có giá vốn,
    giá vốn thấp bất thường (< 30% giá bán, nghi mã chuyển từ app KiotViet khác bị sai giá vốn), giá vốn 2 kho
    lệch nhau. Mã biên thấp nhất lên đầu. CHỈ BÁO, KHÔNG SỬA giá vốn/giá bán trên KiotViet.
    """
    tu_khoa = (ten_hoac_ma_san_pham or "").strip()
    nhom = bo_dau((nhom_hang or "").strip())
    try:
        bien_toi_thieu = float(bien_toi_thieu if bien_toi_thieu is not None else BIEN_LAI_MONG)
        ds = lay_ds_san_pham(tu_khoa)
        if not ds:
            return f"Không tìm thấy sản phẩm '{tu_khoa}'." if tu_khoa else "Không đọc được danh sách hàng hóa."
        if nhom:
            ds = [sp for sp in ds if nhom in bo_dau(sp.get("categoryName") or "")]
        if chi_hang_con_ton:
            ds = [sp for sp in ds if phan_tich_ton(sp)["tong"] > 0]
        hang = [(sp, danh_gia_lai(sp, bien_toi_thieu)) for sp in ds]
        co_canh_bao = [h for h in hang if h[1]["canh_bao"]]
        hien = co_canh_bao if chi_hien_canh_bao else hang
        pham_vi = f"'{tu_khoa}'" if tu_khoa else "toàn bộ hàng hóa"
        if nhom_hang.strip():
            pham_vi += f", nhóm '{nhom_hang.strip()}'"
        dau = [f"Kiểm tra lãi {pham_vi}: {len(hang)} mã, {len(co_canh_bao)} mã có cảnh báo "
               f"(lãi mỏng = biên < {so(bien_toi_thieu)}%)."]
        if not hien:
            return "\n".join(dau + ["Không có mã nào lãi mỏng hay giá vốn bất thường."])
        hien.sort(key=lambda h: h[1]["xep"])
        dong = dau + ["", "| Mã | Tên hàng | Giá nhập | Giá sỉ | Giá lẻ | Biên độ lợi nhuận sỉ | Biên độ lợi nhuận lẻ"
                          " | Cảnh báo |", "|---|---|---:|---:|---:|---:|---:|---|"]
        for sp, d in hien[:SO_DONG_LAI_MONG]:
            dong.append(f"| {o_bang(sp.get('code'))} | {o_bang(sp.get('fullName') or sp.get('name'))}"
                        f" | {so(d['von']) if d['von'] else '?'} | {so(d['si']) if d['si'] else '?'}"
                        f" | {so(d['le']) if d['le'] else '?'} | {o_bien(d['b_si'])} | {o_bien(d['b_le'])}"
                        f" | {o_bang('; '.join(d['canh_bao']))} |")
        if len(hien) > SO_DONG_LAI_MONG:
            dong.append(f"(Còn {len(hien) - SO_DONG_LAI_MONG} mã nữa, lọc theo nhom_hang hoặc tên để xem.)")
        dong.append("")
        dong.append("Giá nhập = giá vốn KiotViet. Mã ⚠️ giá vốn bất thường: anh kiểm tra lại phiếu nhập, "
                    "em chỉ báo, không sửa trên KiotViet.")
        return "\n".join(dong)
    except LoiKiotViet as e:
        return f"Lỗi: {e}"
    except Exception as e:
        return f"Lỗi xử lý: {e}"


# ---- Doanh số theo NHÓM KHÁCH (chương trình khuyến mãi, vd. "Chương trình Bia 2027") ----
MOC_MAC_DINH = "7600000,11500000,15900000"  # mốc quà Tết 2027: Coca / Tiger 250-Larue / Heineken-Tiger 330
TEN_MOC = {7_600_000: "Mốc 1 (Coca)", 11_500_000: "Mốc 2 (Tiger 250/Larue)", 15_900_000: "Mốc 3 (Heineken/Tiger 330)"}
HD_HUY = 2  # trạng thái hóa đơn: 1 hoàn thành, 2 đã huỷ, 3 đang xử lý, 5 không giao được
_nhom_cache: dict = {}


def doc_ngay_nhap(s: str, mac_dinh: date) -> date:
    """Nhận '01/12/2026', '1/12/2026' hoặc '2026-12-01'."""
    s = (s or "").strip()
    if not s:
        return mac_dinh
    for kieu in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y"):
        try:
            return datetime.strptime(s, kieu).date()
        except ValueError:
            pass
    raise ValueError(f"Ngày '{s}' không đúng dạng dd/mm/yyyy")


def theo_moc(tu: date, den: date) -> date:
    """Dịch vụ gian mới đặt MOC_DU_LIEU=2027-01-01: phiếu trước mốc là phiếu CHÉP, không được tính doanh số."""
    moc = os.getenv("MOC_DU_LIEU", "").strip()
    if not moc:
        return tu
    moc = date.fromisoformat(moc)
    if den < moc:
        raise ValueError(f"Gian này chỉ có số thật từ {moc:%d/%m/%Y}. Số trước đó hỏi MCP gian cũ.")
    return max(tu, moc)


def nhom_cua_khach(c: dict) -> list[str]:
    ten = []
    if c.get("groups"):
        ten += [x.strip() for x in str(c["groups"]).split(",") if x.strip()]
    for g in c.get("customerGroupDetails") or []:
        if g.get("groupName"):
            ten.append(g["groupName"])
    return ten


def khach_trong_nhom(ten_nhom: str, so_trang: int = 80) -> list[dict]:
    """Mọi khách có nhóm khớp ten_nhom (so không dấu, chứa nhau). Nhớ 30 phút."""
    khoa = bo_dau(ten_nhom)
    if khoa in _nhom_cache and time.time() - _nhom_cache[khoa][0] < 1800:
        return _nhom_cache[khoa][1]
    ds = []
    for trang in range(so_trang):  # tối đa 8.000 khách
        data = (goi_api("/customers", {"includeCustomerGroup": "true", "pageSize": 100,
                                       "currentItem": trang * 100}) or {}).get("data") or []
        for c in data:
            if any(khoa in bo_dau(n) for n in nhom_cua_khach(c)):
                ds.append(c)
        if len(data) < 100:
            break
    _nhom_cache[khoa] = (time.time(), ds)
    return ds


def doanh_so_theo_khach(tu: date, den: date, so_trang: int = 150) -> dict:
    """{customerId: {"tien": tổng hóa đơn, "so_hd": n}} — bỏ hóa đơn huỷ, CHƯA trừ hàng trả."""
    params = {"fromPurchaseDate": tu.isoformat(), "toPurchaseDate": (den + timedelta(days=1)).isoformat(),
              "orderBy": "purchaseDate", "orderDirection": "Asc", "pageSize": 100}
    kq: dict = {}
    for trang in range(so_trang):  # tối đa 15.000 hóa đơn
        data = (goi_api("/invoices", {**params, "currentItem": trang * 100}) or {}).get("data") or []
        for hd in data:
            if hd.get("status") == HD_HUY:
                continue
            ngay_hd = doc_ngay(hd.get("purchaseDate"))
            if ngay_hd and not (tu <= ngay_hd <= den):
                continue
            k = hd.get("customerId") or hd.get("customerCode")
            if not k:
                continue
            m = kq.setdefault(k, {"tien": 0.0, "so_hd": 0})
            m["tien"] += float(hd.get("total") or 0)
            m["so_hd"] += 1
        if len(data) < 100:
            break
    return kq


def danh_gia_moc(ds: float, moc: list[float]) -> tuple[str, str]:
    """(mốc đã đạt + số thùng, còn thiếu để lên mốc / thêm 1 thùng kế tiếp)."""
    dat = [m for m in moc if ds >= m]
    if not dat:
        return "Chưa đạt", f"{so(moc[0] - ds)} → {TEN_MOC.get(moc[0], so(moc[0]))}"
    cao = dat[-1]
    n = int(ds // cao)
    o_dat = f"{TEN_MOC.get(cao, so(cao))} × {n} thùng"
    sau = [m for m in moc if m > ds]
    if sau:
        return o_dat, f"{so(sau[0] - ds)} → {TEN_MOC.get(sau[0], so(sau[0]))}"
    return o_dat, f"{so(cao * (n + 1) - ds)} → thùng thứ {n + 1}"


@cong_cu
def doanh_so_nhom_khach(ten_nhom: str, tu_ngay: str = "01/12/2026", den_ngay: str = "",
                        moc: str = MOC_MAC_DINH) -> str:
    """Tổng DOANH SỐ MUA của mọi khách trong một NHÓM KHÁCH KiotViet (vd. "Chương trình Bia 2027"),
    xếp từ nhiều xuống ít, kèm MỐC QUÀ đã đạt và số tiền còn thiếu để lên mốc kế tiếp.

    ten_nhom: tên nhóm khách trên KiotViet (không cần gõ dấu, chỉ cần chứa một phần tên).
    tu_ngay / den_ngay: dd/mm/yyyy. Để trống den_ngay = hôm nay.
    moc: các mốc doanh số, cách nhau dấu phẩy (mặc định mốc quà Tết 2027: 7,6tr / 11,5tr / 15,9tr).

    Doanh số = tổng tiền hóa đơn (sau giảm giá hóa đơn), BỎ hóa đơn huỷ, CHƯA trừ hàng trả và CHƯA
    loại hãng không tính (Bayer, Boehringer…). Chỉ đọc, không sửa gì trên KiotViet.
    """
    nhom = (ten_nhom or "").strip()
    if not nhom:
        return "Vui lòng nhập tên nhóm khách (vd. 'Chương trình Bia 2027')."
    try:
        tu = doc_ngay_nhap(tu_ngay, date(2026, 12, 1))
        den = doc_ngay_nhap(den_ngay, date.today())
        tu = theo_moc(tu, den)
        ds_moc = sorted(float(x) for x in re.split(r"[,;\s]+", moc or MOC_MAC_DINH) if x.strip())
        khach = khach_trong_nhom(nhom)
        if not khach:
            return f"Không tìm thấy khách nào trong nhóm '{nhom}'."
        doanh_so = doanh_so_theo_khach(tu, den)
        dong = []
        for c in khach:
            m = doanh_so.get(c.get("id")) or doanh_so.get(c.get("code")) or {"tien": 0.0, "so_hd": 0}
            dong.append((m["tien"], m["so_hd"], c))
        dong.sort(key=lambda x: -x[0])
        tong = sum(x[0] for x in dong)
        dat = sum(1 for x in dong if x[0] >= ds_moc[0])
        out = [f"Nhóm khách '{nhom}': {len(dong)} khách | Từ {ngay_vn(tu)} đến {ngay_vn(den)} | "
               f"Tổng doanh số: {so(tong)} VNĐ | {dat} khách đã đạt mốc 1",
               "(Chưa trừ hàng trả, chưa loại hãng không tính; bỏ hóa đơn huỷ.)", "",
               "| # | Mã KH | Khách hàng | Số HĐ | Doanh số (VNĐ) | Mốc đã đạt | Còn thiếu |",
               "|---|---|---|---|---|---|---|"]
        for i, (tien, so_hd, c) in enumerate(dong, 1):
            o_dat, thieu = danh_gia_moc(tien, ds_moc)
            out.append(f"| {i} | {c.get('code')} | {o_bang(c.get('name'))} | {so_hd} | {so(tien)} | {o_dat} | {thieu} |")
        return "\n".join(out)
    except ValueError as e:
        return f"Lỗi: {e}"
    except LoiKiotViet as e:
        return f"Lỗi: {e}"
    except Exception as e:
        return f"Lỗi xử lý: {e}"


# ---- Xuất dữ liệu thô cho kho app "Tra cứu kế toán An Nhung" (chỉ đọc) ----
import json as _json

TRANG_XUAT_TOI_DA = 300   # tối đa 30.000 dòng gốc mỗi lần xuất


def _xuat_trang(duong_dan: str, params: dict, ngay_cua, tu: date, den: date) -> list[dict]:
    """Đọc lần lượt các trang (100 dòng/trang), giữ bản ghi có ngày trong [tu, den]."""
    kq = []
    for trang in range(TRANG_XUAT_TOI_DA):
        data = (goi_api(duong_dan, {**params, "pageSize": 100, "currentItem": trang * 100}) or {}).get("data") or []
        for x in data:
            d = doc_ngay(ngay_cua(x))
            if d is None or tu <= d <= den:
                kq.append(x)
        if len(data) < 100:
            break
    return kq


@cong_cu
def xuat_tra_hang(tu_ngay: str = "01/01/2026", den_ngay: str = "") -> str:
    """XUẤT DỮ LIỆU THÔ phiếu TRẢ HÀNG của khách (để lưu kho dữ liệu, không để đọc trả lời).

    tu_ngay / den_ngay: dd/mm/yyyy (để trống den_ngay = hôm nay). Trả JSON:
    {"tu","den","so_phieu","cot":[...],"dong":[[mã phiếu, ngày yyyy-mm-dd, mã KH, tên KH, mã HĐ gốc,
    mã hàng, tên hàng, số lượng, giá trả, thành tiền dòng, trạng thái, tổng phiếu, phí trả hàng]]}.
    Bỏ phiếu đã huỷ. Chỉ đọc, không sửa gì trên KiotViet.
    """
    try:
        tu = doc_ngay_nhap(tu_ngay, date(2026, 1, 1))
        den = doc_ngay_nhap(den_ngay, date.today())
        tu = theo_moc(tu, den)
        params = {"fromReturnDate": tu.isoformat(), "toReturnDate": (den + timedelta(days=1)).isoformat(),
                  "orderBy": "returnDate", "orderDirection": "Asc"}
        ds = _xuat_trang("/returns", params, lambda x: x.get("returnDate") or x.get("createdDate"), tu, den)
        dong, so_phieu = [], 0
        for p in ds:
            tt = str(p.get("statusValue") or p.get("status") or "")
            if p.get("status") == 2 or "hủy" in tt.lower() or "huỷ" in tt.lower():
                continue
            so_phieu += 1
            ngay = (doc_ngay(p.get("returnDate") or p.get("createdDate")) or tu).isoformat()
            for c in p.get("returnDetails") or [{}]:
                sl = float(c.get("quantity") or 0)
                gia = float(c.get("price") or 0)
                dong.append([p.get("code"), ngay, p.get("customerCode") or "", p.get("customerName") or "",
                             p.get("invoiceCode") or p.get("invoiceId") or "", c.get("productCode") or "",
                             c.get("productName") or "", sl, gia, float(c.get("subTotal") or sl * gia), tt,
                             float(p.get("returnTotal") or 0), float(p.get("returnFee") or 0)])
        return _json.dumps({"tu": tu.isoformat(), "den": den.isoformat(), "so_phieu": so_phieu,
                            "cot": ["ma", "ngay", "ma_kh", "ten_kh", "hd_goc", "ma_hang", "ten_hang", "sl", "gia",
                                    "thanh_tien", "trang_thai", "tong_phieu", "phi_tra"], "dong": dong},
                           ensure_ascii=False, separators=(",", ":"))
    except ValueError as e:
        return f"Lỗi: {e}"
    except LoiKiotViet as e:
        return f"Lỗi: {e}"
    except Exception as e:
        return f"Lỗi xử lý: {e}"


# Mã chi nhánh KiotViet của 2 kho (khớp dự án Apps Script "An Nhung - Kiem kho 21")
MA_CHI_NHANH_KHO = {1000011061: "Kho 21", 1000011867: "Kho 31",   # gian cũ
                    1000027653: "Kho 21", 1000027843: "Kho 31"}   # gian mới


def _kho_cua(branch_id, ten: str = "") -> str:
    try:
        return MA_CHI_NHANH_KHO[int(branch_id)]
    except (KeyError, TypeError, ValueError):
        return ten_kho(ten) if ten else f"chi nhánh {branch_id}"


@cong_cu
def xuat_chuyen_hang(tu_ngay: str = "", den_ngay: str = "") -> str:
    """XUẤT DỮ LIỆU THÔ phiếu CHUYỂN HÀNG giữa Kho 21 và Kho 31, CẢ HAI CHIỀU (31 → 21 và 21 → 31).

    Dùng để học cách anh An chuyển kho (bao nhiêu, khi nào). tu_ngay / den_ngay: dd/mm/yyyy
    (để trống tu_ngay = 180 ngày trước, den_ngay = hôm nay). Ngày tính theo ngày chuyển đi.
    Trả JSON {"tu","den","so_phieu","cot":[...],"dong":[[mã phiếu, ngày chuyển yyyy-mm-dd,
    ngày nhận, trạng thái, từ kho, đến kho, mã hàng, tên hàng, SL chuyển, SL nhận]]}.
    Bỏ phiếu đã huỷ. Chỉ đọc, không sửa gì trên KiotViet.
    """
    try:
        den = doc_ngay_nhap(den_ngay, date.today())
        tu = doc_ngay_nhap(tu_ngay, den - timedelta(days=180))
        tu = theo_moc(tu, den)
        if tu > den:
            return "Lỗi: tu_ngay sau den_ngay."
        dong, so_phieu = [], 0
        for trang in range(TRANG_XUAT_TOI_DA):
            data = (goi_api("/transfers", {"pageSize": 100, "currentItem": trang * 100}) or {}).get("data") or []
            cu_hon = 0
            for p in data:
                d = doc_ngay(p.get("dispatchedDate") or p.get("transferredDate") or p.get("createdDate"))
                if d is None:
                    continue
                if d < tu:
                    cu_hon += 1
                    continue
                if d > den or str(p.get("status")) == "4":  # 4 = đã huỷ
                    continue
                so_phieu += 1
                tu_kho = _kho_cua(p.get("fromBranchId"), p.get("fromBranchName") or "")
                den_kho = _kho_cua(p.get("toBranchId"), p.get("toBranchName") or "")
                nhan = doc_ngay(p.get("receivedDate"))
                for c in p.get("transferDetails") or []:
                    dong.append([p.get("code") or "", d.isoformat(), nhan.isoformat() if nhan else "",
                                 p.get("status"), tu_kho, den_kho, c.get("productCode") or "",
                                 c.get("productName") or "", float(c.get("sendQuantity") or 0),
                                 float(c.get("receiveQuantity") or c.get("receivedQuantity") or 0)])
            # Danh sách trả mới nhất trước: cả trang đều cũ hơn tu_ngay thì dừng
            if len(data) < 100 or (data and cu_hon == len(data)):
                break
        return _json.dumps({"tu": tu.isoformat(), "den": den.isoformat(), "so_phieu": so_phieu,
                            "cot": ["ma", "ngay_chuyen", "ngay_nhan", "trang_thai", "tu_kho", "den_kho",
                                    "ma_hang", "ten_hang", "sl_chuyen", "sl_nhan"], "dong": dong},
                           ensure_ascii=False, separators=(",", ":"))
    except ValueError as e:
        return f"Lỗi: {e}"
    except LoiKiotViet as e:
        return f"Lỗi: {e}"
    except Exception as e:
        return f"Lỗi xử lý: {e}"


def _nhom_thu_chi(p: dict) -> tuple[str, str]:
    """Tìm (tên, mã) loại thu chi của 1 phiếu sổ quỹ, chịu được các cách KiotViet đặt tên trường."""
    ten, ma = "", ""
    for k, v in p.items():
        kl = k.lower()
        if "group" not in kl:
            continue
        if isinstance(v, dict):
            ten = ten or str(v.get("name") or v.get("groupName") or "")
            ma = ma or str(v.get("id") or "")
        elif kl.endswith("id") and v not in (None, ""):
            ma = ma or str(v)
        elif isinstance(v, str) and v.strip():
            ten = ten or v.strip()
    return ten, ma


@cong_cu
def xuat_so_quy(tu_ngay: str = "01/01/2026", den_ngay: str = "", xem_truong: bool = False) -> str:
    """XUẤT DỮ LIỆU THÔ SỔ QUỸ (phiếu thu, phiếu chi) để lưu kho dữ liệu, không để đọc trả lời.

    tu_ngay / den_ngay: dd/mm/yyyy (để trống den_ngay = hôm nay). Trả JSON:
    {"tu","den","so_phieu","cot":[...],"dong":[[mã phiếu, ngày yyyy-mm-dd, số tiền (thu dương, chi âm),
    loại thu/chi, nhóm thu chi, loại đối tượng, tên đối tượng, SĐT, phương thức, hạch toán KQKD (1/0),
    ghi chú, trạng thái, người tạo, mã loại thu chi]]}. Bỏ phiếu đã huỷ. Chỉ đọc, không sửa gì trên KiotViet.
    xem_truong=True: chỉ trả tên các trường KiotViet gửi về (kèm giá trị mẫu của 3 phiếu đầu, đã bỏ SĐT),
    để kiểm trường "loại thu chi".
    """
    try:
        tu = doc_ngay_nhap(tu_ngay, date(2026, 1, 1))
        den = doc_ngay_nhap(den_ngay, date.today())
        tu = theo_moc(tu, den)
        params = {"startDate": tu.isoformat(), "endDate": (den + timedelta(days=1)).isoformat(),
                  "includeAccount": True, "includeUser": True}
        ds = _xuat_trang("/cashflow", params, lambda x: x.get("transDate") or x.get("createdDate"), tu, den)
        if xem_truong:
            mau = [{k: v for k, v in p.items() if k not in ("contactNumber", "address", "wardName", "locationName")}
                   for p in ds[:3]]
            return _json.dumps({"so_phieu": len(ds), "truong": sorted({k for p in ds for k in p}), "mau": mau},
                               ensure_ascii=False, default=str)
        dong = []
        for p in ds:
            tt = str(p.get("statusValue") or p.get("status") or "")
            if "hủy" in tt.lower() or "huỷ" in tt.lower():
                continue
            tien = float(p.get("amount") or 0)
            thu = p.get("isReceipt")
            if thu is None:
                thu = tien >= 0
            if not thu and tien > 0:
                tien = -tien
            nhom, ma_nhom = _nhom_thu_chi(p)
            dong.append([p.get("code"), (doc_ngay(p.get("transDate") or p.get("createdDate")) or tu).isoformat(),
                         tien, "thu" if thu else "chi", nhom,
                         p.get("partnerType") or "", p.get("partnerName") or "", p.get("contactNumber") or "",
                         p.get("method") or "", 1 if p.get("usedForFinancialReporting") else 0,
                         (p.get("description") or "")[:200], tt, p.get("user") or p.get("createdByName") or "",
                         ma_nhom])
        dong.sort(key=lambda r: (r[1], str(r[0])))
        return _json.dumps({"tu": tu.isoformat(), "den": den.isoformat(), "so_phieu": len(dong),
                            "cot": ["ma", "ngay", "tien", "loai", "nhom", "loai_doi_tuong", "doi_tuong", "sdt",
                                    "phuong_thuc", "hach_toan", "ghi_chu", "trang_thai", "nguoi_tao", "ma_nhom"],
                            "dong": dong}, ensure_ascii=False, separators=(",", ":"))
    except ValueError as e:
        return f"Lỗi: {e}"
    except LoiKiotViet as e:
        return f"Lỗi: {e}"
    except Exception as e:
        return f"Lỗi xử lý: {e}"


# 2. Hai kiểu kết nối MCP trên cùng địa chỉ /mcp:
#    - Streamable HTTP (chuẩn mới, Claude.ai dùng): POST /mcp  (POST / cũng nhận, phòng khi dán thiếu /mcp)
#    - SSE (kiểu cũ): GET /mcp (Accept: text/event-stream) + POST /messages
mcp_http_app = mcp.streamable_http_app()
mcp_sse_app = mcp.sse_app()

TRA_LOI_KIEM_TRA = {"status": "ok", "service": "KiotViet MCP Server", "transport": ["streamable-http", "sse"]}


# ---- Tính deal cho đơn hàng (chỉ đọc, tính ngay trên server) ----
LOI_TOI_THIEU_SI = 8.0     # % lời tối thiểu trên giá vốn khi tính theo giá sỉ (anh An chốt 07/12/2026)
HE_SO_LOI_DEAL1 = 1.25     # deal 1: lợi nhuận sau deal phải >= 1,25 lần trước deal
CK_DEAL3 = 0.35            # deal 3: net 35% từ GIÁ CHUNG (anh An chốt 08/12/2026)
DEAL_RE_HON_TOI_THIEU = 3.0  # % giá ưu đãi phải thấp hơn giá cũ / giá sỉ (anh An chốt 08/12/2026)
KHONG_TU_VAN_NGAY = 40       # món khách mua trong 40 ngày gần đây thì không tư vấn
TON_NHIEU = 100            # mốc dự phòng khi chưa lấy được số bán 90 ngày (tồn nhiều = tồn > bán 90 ngày)


_ban90_cache: dict = {}
_ban90_lock = threading.Lock()
_ban90_dang_tai = threading.Event()   # đang có luồng nền tải số bán 90 ngày
_ban90_xong = threading.Event()
BAN90_TTL = 6 * 3600                  # nhớ 6 giờ
BAN90_CHO_TOI_DA = 20                 # giây công cụ chịu chờ; quá thì dùng số cũ/mốc dự phòng


def _tai_ban_90_ngay() -> None:
    """Luồng nền: tải {mã hàng: số lượng bán 90 ngày} từ hóa đơn (bỏ hóa đơn huỷ) rồi ghi vào cache.
    90 ngày có thể vài chục trang hóa đơn, mỗi trang vài giây -> không chạy trong lượt gọi công cụ."""
    tu = (date.today() - timedelta(days=90)).isoformat()
    tu = max(tu, os.getenv("MOC_DU_LIEU", "").strip())  # gian mới: không cộng phiếu chép vào lượng bán
    params = {"fromPurchaseDate": tu, "orderBy": "purchaseDate", "orderDirection": "Desc", "pageSize": 100}
    kq: dict = {}
    try:
        for trang in range(150):  # tối đa 15.000 hóa đơn
            data = (goi_api("/invoices", {**params, "currentItem": trang * 100}) or {}).get("data") or []
            for hd in data:
                if hd.get("status") == HD_HUY:
                    continue
                for ct in hd.get("invoiceDetails") or []:
                    if ct.get("productCode"):
                        kq[ct["productCode"]] = kq.get(ct["productCode"], 0) + (ct.get("quantity") or 0)
            if len(data) < 100:
                break
        _ban90_cache.update(kq=kq, luc=time.time())
        print(f"Đã nạp số bán 90 ngày: {len(kq)} mã hàng, {trang + 1} trang hóa đơn")
    except Exception as e:  # lỗi thì giữ số cũ (nếu có), lần sau thử lại
        print(f"Không tải được số bán 90 ngày: {e}")
    finally:
        _ban90_dang_tai.clear()
        _ban90_xong.set()


def bat_dau_tai_ban90() -> None:
    """Khởi động luồng nền tải số bán 90 ngày nếu chưa có luồng nào đang chạy."""
    with _ban90_lock:
        if _ban90_dang_tai.is_set():
            return
        _ban90_dang_tai.set()
        _ban90_xong.clear()
    threading.Thread(target=_tai_ban_90_ngay, daemon=True, name="ban90").start()


def ban_90_ngay(cho_toi_da: float = BAN90_CHO_TOI_DA) -> dict | None:
    """{mã hàng: số lượng bán 90 ngày}. Số còn mới (< 6 giờ) -> trả ngay. Số cũ -> trả số cũ và làm mới ở nền.
    Chưa có số -> tải ở nền, chờ tối đa cho_toi_da giây; chưa xong thì trả None (dùng mốc dự phòng TON_NHIEU)."""
    co_so = "kq" in _ban90_cache
    if co_so and time.time() - _ban90_cache["luc"] < BAN90_TTL:
        return _ban90_cache["kq"]
    bat_dau_tai_ban90()
    if co_so:
        return _ban90_cache["kq"]
    if cho_toi_da > 0:
        _ban90_xong.wait(cho_toi_da)
    return _ban90_cache.get("kq")


def la_ton_nhieu(ma: str, ton: float, ban90: dict | None) -> tuple[bool, str]:
    """Hàng tồn nhiều (skill lên đơn): tồn bán được > lượng bán 90 ngày. Không lấy được số bán thì dùng mốc cũ."""
    if ban90 is None:
        return ton >= TON_NHIEU, f"tồn {ton:g} (chưa lấy được số bán 90 ngày, tạm dùng mốc {TON_NHIEU})"
    ban = ban90.get(ma, 0)
    return ton > ban and ton > 0, f"tồn {ton:g} so với bán 90 ngày {ban:g}"


def tinh_deal_mot_mon(sp: dict, so_luong: float, gia_ban: float | None = None,
                      ban90: dict | None = None, ds_ho: list[dict] | None = None,
                      tra_don_vi_khac: bool = False) -> dict:
    """Tính deal 1 và deal 3 cho một món. Trả dict chứa số liệu thô (không làm tròn tiền).
    gia_ban: giá thực của đơn (giá cũ của khách); bỏ trống thì dùng giá sỉ."""
    von, _ = gia_von(sp)
    si_bang, le = gia_si_le(sp)
    nguon_si = ""
    if (tra_don_vi_khac or ds_ho is not None) and sp.get("priceBooks") is not None and gia_si_rieng(sp) is None:
        s_that, nguon_si = si_tu_don_vi_khac(sp, ds_ho)
        if s_that:
            si_bang = s_that
        else:
            nguon_si = "⚠️ chưa có giá sỉ riêng, đang tạm dùng giá chung làm giá sỉ – kiểm lại"
    si = gia_ban or si_bang
    t = phan_tich_ton(sp)
    kq = {"ten": sp.get("name", ""), "ma": sp.get("code", ""), "von": von, "si": si, "si_bang": si_bang, "le": le,
          "ton": t["ban_duoc"], "deal1": [], "deal3": None, "ghi_chu": [],
          "chung": sp.get("basePrice"), "nguon_si": nguon_si}
    if not si or not von:
        kq["ghi_chu"].append("thiếu giá sỉ hoặc giá vốn, không tính deal")
        return kq
    if von > si:
        kq["ghi_chu"].append("LỖ: vốn cao hơn giá sỉ, không deal")
        return kq
    loi_dv = si - von
    loi_hien_tai = loi_dv * so_luong
    # Deal 1: tặng thêm 5% / 8% hàng, hoặc giảm 3% / 5% giá; tìm số lượng tối thiểu để lời >= 1,25 lần
    muc_tieu = loi_hien_tai * HE_SO_LOI_DEAL1
    for ten, tang, giam in (("Tặng 5% hàng", 0.05, 0.0), ("Tặng 8% hàng", 0.08, 0.0),
                            ("Giảm 3% giá", 0.0, 0.03), ("Giảm 5% giá", 0.0, 0.05)):
        gia_net = si * (1 - giam)
        # Lời tối thiểu 8% tính trên vốn THỰC của phần khách trả tiền, đã gồm hàng tặng
        if gia_net < von * (1 + tang) * (1 + LOI_TOI_THIEU_SI / 100):
            continue
        n = max(so_luong, 1)
        while n < so_luong * 10:
            so_tang = math.floor(n * tang) if tang else 0   # hàng tặng là số nguyên, làm tròn xuống
            loi = n * gia_net - (n + so_tang) * von
            if (not tang or so_tang >= 1) and loi >= muc_tieu:
                break
            n += 1
        so_tang = math.floor(n * tang) if tang else 0
        loi = n * gia_net - (n + so_tang) * von
        if loi < muc_tieu or (tang and so_tang < 1):
            continue
        kq["deal1"].append({"loai": ten, "mua": n, "tang": so_tang, "gia_net": gia_net,
                            "loi": loi, "loi_truoc": loi_hien_tai,
                            "tang_so_luong": n / so_luong if so_luong else 0})
    kq["deal1"].sort(key=lambda d: d["mua"])
    # Deal 3: hàng tồn nhiều → net 35% từ giá bảng; chỉ giữ khi vẫn lời >= 8% trên giá vốn
    ton_nhieu, ly_do_ton = la_ton_nhieu(sp.get("code", ""), t["ban_duoc"], ban90)
    if ton_nhieu:
        goc = sp.get("basePrice") or le or si   # anh chốt 08/12/2026: net 35% từ GIÁ CHUNG (không phải giá lẻ)
        net = goc * (1 - CK_DEAL3)
        loi_pt = (net - von) / von * 100
        # phải rẻ hơn giá sỉ THẬT ít nhất 3% mới gọi là ưu đãi cho khách sỉ
        # món khách đã mua: so với giá cũ (giá đơn) nếu thấp hơn sỉ; món mới: so với giá sỉ thật
        moc = min(x for x in (si_bang, gia_ban) if x) if (si_bang or gia_ban) else None
        re_hon_si = not moc or net <= moc * (1 - DEAL_RE_HON_TOI_THIEU / 100)
        kq["deal3"] = {"gia_bang": goc, "gia_net": net, "loi_pt": loi_pt, "re_hon_si": re_hon_si, "ly_do": ly_do_ton,
                       "dat": loi_pt >= LOI_TOI_THIEU_SI and re_hon_si}
    return kq


def _tien(x) -> str:
    return f"{round(x):,}".replace(",", ".")


@cong_cu
def tinh_deal_don_hang(danh_sach_hang: str, ma_khach: str = "") -> str:
    """Tính sẵn DEAL 1 và DEAL 3 cho các món trong đơn (chỉ đọc, đỡ phải gọi lẻ từng món).
    danh_sach_hang: mỗi dòng "MÃ HÀNG, số lượng, giá bán của đơn" (giá bỏ trống = giá sỉ), cách nhau xuống dòng
    hoặc dấu chấm phẩy, tối đa 15 món. Ví dụ: "SP002374, 24, 48000; SP003801, 4".

    - Deal 1 (tăng số lượng): thử tặng 5%/8% hàng hoặc giảm 3%/5% giá trên GIÁ SỈ; chỉ giữ phương án có lời tối thiểu
      8% trên giá vốn (đã gồm hàng tặng, hàng tặng làm tròn xuống số nguyên) và lợi nhuận sau deal >= 1,25 lần
      trước deal; báo số lượng khách cần mua và giá net.
    - Deal 3 (hàng tồn nhiều = tồn bán được > lượng bán 90 ngày): net 35% từ giá lẻ; chỉ đạt khi rẻ hơn giá sỉ và còn lời >= 8% trên giá vốn.
    ma_khach (nên có): mã/tên/SĐT khách. Có thì tự lấy GIÁ THỰC TRẢ thấp nhất 6 tháng (thành tiền ÷ SL) làm giá đơn khi
    bỏ trống giá, và đánh dấu ⛔ món khách mua trong 40 ngày (không tư vấn).
    Giá sỉ: đơn vị nhỏ (lọ/gói) chưa có giá sỉ riêng thì lấy giá sỉ của hộp/thùng cùng tên chia ra.
    Kết quả có giá vốn và lời để anh cân đối: CHỈ để anh xem, không gửi khách."""
    dong = [x.strip() for x in re.split(r"[\n;]+", danh_sach_hang or "") if x.strip()][:15]
    if not dong:
        return "Vui lòng nhập danh sách: MÃ, SỐ LƯỢNG (mỗi món một dòng)."
    kq = []
    ban90 = ban_90_ngay()
    ls = {}
    if (ma_khach or "").strip():
        try:
            ds_k = tim_khach(ma_khach.strip())
            if ds_k and len(ds_k) > 1 and str(ds_k[0].get("code") or "").upper() != ma_khach.strip().upper():
                # Sửa 13/12/2026: không khớp đúng mã mà ra nhiều khách → không đoán, báo anh chọn
                kq.append("? Ra nhiều khách, chưa đối chiếu lịch sử – gõ đúng mã KH: " + ", ".join(
                    f"[{c.get('code')}] {c.get('name')}" for c in ds_k))
            elif ds_k:
                ls = lich_su_mua(ds_k[0], 6)
                kq.append(f"Khách: [{ds_k[0].get('code')}] {ds_k[0].get('name')} – đã đối chiếu lịch sử 6 tháng")
            else:
                kq.append(f"? Không tìm thấy khách '{ma_khach}', bỏ qua đối chiếu lịch sử")
        except LoiKiotViet as e:
            kq.append(f"? Lỗi tra khách: {e}")
    for d in dong:
        phan = [x.strip() for x in d.split(",")]
        ma = phan[0]
        try:
            so_luong = float(phan[1]) if len(phan) > 1 and phan[1] else 1.0
            gia_ban = float(phan[2].replace(".", "")) if len(phan) > 2 and phan[2] else None
        except ValueError:
            kq.append(f"? {d}: số lượng hoặc giá không hợp lệ")
            continue
        try:
            sp = lay_sp_theo_ma(ma)
            if sp and sp.get("id"):
                sp = goi_api(f"/products/{sp['id']}", {"includeInventory": "true", "includePricebook": "true",
                                                       "includeBatchExpires": "true"}) or sp
            else:
                ds = lay_ds_san_pham(ma, so_trang=1)
                sp = ds[0] if ds else None
            if not sp:
                kq.append(f"? {ma}: không tìm thấy")
                continue
            ghi_ls = ""
            m = ls.get(sp.get("code") or ma)
            if m:
                if gia_ban is None and m.get("gia_min"):
                    gia_ban = m["gia_min"]
                ghi_ls = f"  khách mua {m['so_lan']} lần, lần cuối {m['lan_cuoi']}, giá thực trả thấp nhất {_tien(m['gia_min'] or 0)}"
                try:
                    so_ngay = (date.today() - date.fromisoformat(m["lan_cuoi"])).days
                    if so_ngay < KHONG_TU_VAN_NGAY:
                        ghi_ls += f"\n  ⛔ mua cách đây {so_ngay} ngày (< {KHONG_TU_VAN_NGAY}) – KHÔNG tư vấn món này"
                except ValueError:
                    pass
            r = tinh_deal_mot_mon(sp, so_luong, gia_ban, ban90, tra_don_vi_khac=True)
        except LoiKiotViet as e:
            kq.append(f"? {ma}: Lỗi {e}")
            continue
        dong_kq = [f"■ {r['ten']} ({r['ma']}) – khách lấy {so_luong:g}",
                   f"  vốn {_tien(r['von'])} | giá đơn {_tien(r['si'] or 0)} (sỉ {_tien(r['si_bang'] or 0)}) | giá chung {_tien(r['chung'] or 0)} | lẻ {_tien(r['le'] or 0)} | tồn bán được {r['ton']:g}"]
        if r.get("nguon_si"):
            dong_kq.append(f"  {r['nguon_si']}")
        if ghi_ls:
            dong_kq.append(ghi_ls)
        dong_kq += [f"  ! {g}" for g in r["ghi_chu"]]
        if r["deal1"]:
            for x in r["deal1"][:2]:
                dong_kq.append(f"  Deal 1 – {x['loai']}: mua {x['mua']:g} (x{x['tang_so_luong']:.2f}), giá net {_tien(x['gia_net'])}"
                               f", tặng {x['tang']:g}; lời {_tien(x['loi'])} so với {_tien(x['loi_truoc'])} hiện tại")
        elif not r["ghi_chu"]:
            dong_kq.append("  Deal 1: không phương án nào đạt (lời ≥ 8% và ≥ 1,25 lần) – bỏ qua")
        if r["deal3"]:
            d3 = r["deal3"]
            dong_kq.append(f"  Deal 3 – tồn nhiều ({d3['ly_do']}): net 35% từ giá chung {_tien(d3['gia_bang'])} = {_tien(d3['gia_net'])}"
                           f" (lời {d3['loi_pt']:.1f}% trên vốn){'' if d3['dat'] else (' – KHÔNG RẺ HƠN GIÁ SỈ/GIÁ CŨ ≥3%, dùng tặng hàng hoặc bỏ' if not d3['re_hon_si'] else ' – KHÔNG ĐỦ LỜI 8%, đổi khuyến mãi nhẹ hơn hoặc bỏ')}")
        kq.append("\n".join(dong_kq))
    return "\n\n".join(kq)


@cong_cu
def hang_theo_thuong_hieu(thuong_hieu: str, so_mon: int = 5, tien_to_ten: str = "") -> str:
    """Liệt kê hàng đang bán của MỘT THƯƠNG HIỆU/nhà cung cấp, xếp theo ưu tiên: lô cận date → tồn nhiều nhất,
    chỉ lấy món còn tồn bán được và còn lời tối thiểu 8% trên giá vốn (theo giá sỉ). Kèm số liệu deal 3 (net 35%
    từ giá bảng) cho món tồn nhiều. Dùng để chọn "N món của hãng X" đưa vào deal.

    thuong_hieu: tên thương hiệu như trên KiotViet (khớp một phần, không phân biệt hoa thường/dấu), vd "Vibo".
    tien_to_ten: lọc thêm theo tiền tố tên hàng khi KiotViet chưa ghi thương hiệu, vd "VB" cho Vibo.
    so_mon: số món trả về (tối đa 20). Chỉ để anh xem: có giá vốn."""
    th = bo_dau(thuong_hieu or "").strip()
    tt = bo_dau(tien_to_ten or "").strip()
    if not th and not tt:
        return "Vui lòng nhập thương hiệu (vd Vibo) hoặc tiền tố tên hàng (vd VB)."
    so_mon = max(1, min(int(so_mon or 5), 20))
    try:
        ds = lay_ds_san_pham("", so_trang=30)
        ban90 = ban_90_ngay(cho_toi_da=0)   # không chờ: có số thì dùng, chưa có thì mốc dự phòng
        ket_qua = []
        for sp in ds:
            if sp.get("isActive") is False or sp.get("allowsSale") is False:
                continue
            nhan = bo_dau(str(sp.get("tradeMarkName") or ""))
            ten = bo_dau(sp.get("name") or "")
            khop = (th and th in nhan) or (tt and ten.startswith(tt))
            if not khop:
                continue
            t = phan_tich_ton(sp)
            if t["ban_duoc"] <= 0:
                continue
            r = tinh_deal_mot_mon(sp, 1, ban90=ban90, ds_ho=ds)
            if not r["von"] or not r["si"] or r["si"] < r["von"] * (1 + LOI_TOI_THIEU_SI / 100):
                continue
            cap = min([(l["hsd"] - date.today()).days for l in t["can_date"] if l["hsd"]] or [9999])
            ket_qua.append((cap, -t["ban_duoc"], r, t))
        if not ket_qua:
            return f"Không có món nào còn tồn và đủ lời của '{thuong_hieu or tien_to_ten}'."
        ket_qua.sort(key=lambda x: (0 if x[0] < DAY_DEAL_NGAY else 1, x[0] if x[0] < DAY_DEAL_NGAY else 0, x[1]))
        dong = [f"{len(ket_qua)} món đủ điều kiện, lấy {min(so_mon, len(ket_qua))}:"]
        for cap, _, r, t in ket_qua[:so_mon]:
            moi = f" | 🔥 lô còn {cap} ngày" if cap < DAY_DEAL_NGAY else (f" | cận date {cap} ngày" if cap < CAN_DATE_NGAY else "")
            d3 = ""
            if r["deal3"]:
                d3 = f" | deal 3 net {_tien(r['deal3']['gia_net'])}" + (
                    "" if r["deal3"]["dat"] else
                    " (KHÔNG rẻ hơn giá sỉ ≥3%)" if not r["deal3"]["re_hon_si"] else " (KHÔNG đủ lời 8%)")
            dong.append(f"- {r['ten']} ({r['ma']}): tồn {t['ban_duoc']:g} | vốn {_tien(r['von'])} | sỉ {_tien(r['si'])}"
                        f" | lời sỉ {(r['si'] - r['von']) / r['von'] * 100:.1f}%{moi}{d3}"
                        + (f" | {r['nguon_si']}" if r.get("nguon_si") else ""))
        return "\n".join(dong)
    except LoiKiotViet as e:
        return f"Lỗi: {e}"


# ---- Tạo phiếu nhập hàng ở trạng thái PHIẾU TẠM (lưu tạm) ----
# Công cụ GHI duy nhất của server (anh An duyệt 14/12/2026). Public API 2.15.3: POST /purchaseorders,
# "isDraft" = lưu tạm. Chỉ TẠO phiếu tạm, không hoàn thành, không sửa/xoá phiếu nào.
# Chặn an toàn: (1) phải ghi đúng tổng tiền (sau chiết khấu) để đối chiếu, (2) giá thực nhập (sau CK) lệch phiếu
# nhập gần nhất của NCC thì dừng, (3) chống trùng: phiếu TẠM hoặc ĐÃ NHẬP (kể cả anh em nhập tay) của cùng NCC trong
# 7 ngày có cùng tổng tiền, hoặc cùng mã + số lượng, hoặc ghi chú chứa số bảng kê → dừng, (4) xac_nhan=False chỉ xem trước.
# Anh An chốt 14/12/2026: MỌI phiếu nhập đều vào Kho 21 (chi nhánh "Tô Hiệu"), không cho chọn chi nhánh khác.
PHIEU_NHAP_TAM = 1
SO_PHIEU_XEM_GIA = 20      # số phiếu nhập gần nhất của NCC dùng để lấy giá nhập cũ
NGAY_CHONG_TRUNG = 7
CHI_NHANH_NHAP = "Tô Hiệu"  # = Kho 21 (Public API: dòng "Tô Hiệu" là số của Kho 21)


def goi_api_post(duong_dan: str, body: dict) -> dict:
    """POST tới Public API KiotViet (chỉ tao_phieu_nhap_tam dùng)."""
    return _goi_ghi("post", duong_dan, body)


def goi_api_put(duong_dan: str, body: dict) -> dict:
    """PUT tới Public API KiotViet (chỉ hoan_thanh_phieu_nhap dùng, sửa phiếu TẠM)."""
    return _goi_ghi("put", duong_dan, body)


def xoa_cache_api() -> None:
    with _api_cache_lock:
        _api_cache.clear()


def _goi_ghi(kieu: str, duong_dan: str, body: dict) -> dict:
    """Ghi KiotViet. Không tự thử lại khi lỗi máy chủ (5xx/timeout) để không ghi 2 lần;
    chỉ thử lại khi KiotViet từ chối vì gọi quá nhanh (420/429, chưa xử lý gì). Ghi xong xoá bộ nhớ GET."""
    token = get_access_token()
    if not token:
        raise LoiKiotViet("Không lấy được token xác thực KiotViet (kiểm tra CLIENT_ID / CLIENT_SECRET).")
    da_lam_moi_token = False
    lan_qua_tai = 0
    while True:
        headers = {"Retailer": RETAILER, "Authorization": f"Bearer {token}", "Content-Type": "application/json"}
        _gian_nhip()
        if kieu == "post":
            res = requests.post(f"{API_URL}{duong_dan}", json=body, headers=headers, timeout=30)
        elif kieu == "put":
            res = requests.put(f"{API_URL}{duong_dan}", json=body, headers=headers, timeout=30)
        else:
            raise ValueError(kieu)
        if res.status_code == 401 and not da_lam_moi_token:
            da_lam_moi_token = True
            token = get_access_token(lam_moi=True)
            if not token:
                raise LoiKiotViet("KiotViet từ chối xác thực (kiểm tra KIOTVIET_RETAILER).")
            continue
        # 420 kèm lỗi kiểm tra dữ liệu (vd KvValidateInvoiceException: hàng lô/date) là KiotViet TỪ CHỐI, không thử lại.
        if res.status_code in (420, 429) and lan_qua_tai < len(CHO_THU_LAI) and "Exception" not in res.text:
            time.sleep(CHO_THU_LAI[lan_qua_tai])
            lan_qua_tai += 1
            continue
        if res.status_code != 200:
            xoa_cache_api()
            raise LoiKiotViet(f"KiotViet không nhận phiếu (Mã: {res.status_code}): {res.text[:500]}")
        xoa_cache_api()
        return res.json()


def doc_so_tien(s: str) -> float:
    """'17.700' / '17,700' / '17700' / '290.000' -> số. Có phần thập phân thì dùng dấu ',' sau 3 chữ số cuối."""
    s = str(s).strip().replace(" ", "").replace("đ", "").replace("₫", "")
    if re.fullmatch(r"\d{1,3}([.,]\d{3})+", s):
        return float(re.sub(r"[.,]", "", s))
    return float(s.replace(",", "."))


def doc_chiet_khau(s: str, gia: float) -> float:
    """Chiết khấu 1 đơn vị: '1.000' (tiền) hoặc '5%' (theo đơn giá). Trống = 0."""
    s = (s or "").strip()
    if not s:
        return 0.0
    if s.endswith("%"):
        tl = float(s[:-1].strip().replace(",", "."))
        if not 0 <= tl <= 100:
            raise ValueError("chiết khấu % phải từ 0 đến 100")
        return round(gia * tl / 100, 2)
    return doc_so_tien(s)


def doc_danh_sach_nhap(danh_sach_hang: str) -> list[dict]:
    """Mỗi dòng (hoặc cách nhau ';'): 'mã hàng | số lượng | đơn giá nhập' hoặc
    'mã hàng | số lượng | đơn giá nhập | chiết khấu 1 đơn vị (tiền hoặc %)'."""
    ds = []
    for dong in re.split(r"[\n;]+", danh_sach_hang or ""):
        dong = dong.strip()
        if not dong:
            continue
        phan = [x.strip() for x in dong.split("|")]
        if len(phan) not in (3, 4) or not phan[0]:
            raise ValueError(f"Dòng '{dong}' sai mẫu. Mẫu đúng: mã hàng | số lượng | đơn giá nhập | chiết khấu (nếu có)")
        try:
            sl, gia = doc_so_tien(phan[1]), doc_so_tien(phan[2])
        except ValueError:
            raise ValueError(f"Dòng '{dong}': số lượng hoặc đơn giá không phải số")
        try:
            ck = doc_chiet_khau(phan[3] if len(phan) == 4 else "", gia)
        except ValueError:
            raise ValueError(f"Dòng '{dong}': chiết khấu không đọc được (ghi tiền, vd 1.000, hoặc %, vd 5%)")
        if sl <= 0 or gia < 0:
            raise ValueError(f"Dòng '{dong}': số lượng phải > 0, đơn giá không âm")
        if ck < 0 or ck > gia:
            raise ValueError(f"Dòng '{dong}': chiết khấu phải từ 0 đến đơn giá")
        ds.append({"ma": phan[0], "sl": sl, "gia": gia, "ck": ck, "gia_net": gia - ck})
    if not ds:
        raise ValueError("Chưa có dòng hàng nào")
    ma = [d["ma"].upper() for d in ds]
    trung = sorted({m for m in ma if ma.count(m) > 1})
    if trung:
        raise ValueError(f"Mã hàng bị lặp: {', '.join(trung)}. Gộp lại thành 1 dòng.")
    return ds


def tim_chi_nhanh(ten: str) -> dict | None:
    data = (goi_api("/branches", {"pageSize": 100}) or {}).get("data") or []
    khop = [b for b in data if bo_dau(b.get("branchName") or "") == bo_dau(ten)]
    return khop[0] if len(khop) == 1 else None


def chi_tiet_phieu_nhap(pn: dict) -> list[dict]:
    if pn.get("purchaseOrderDetails"):
        return pn["purchaseOrderDetails"]
    if pn.get("id"):
        return (goi_api(f"/purchaseorders/{pn['id']}") or {}).get("purchaseOrderDetails") or []
    return []


def phieu_nhap_gan_day(ncc: dict, trang_thai: int, tu_ngay: date, so_phieu: int) -> list[dict]:
    params = {"supplierIds": ncc.get("id"), "supplierCode": ncc.get("code"), "status": trang_thai,
              "fromPurchaseDate": tu_ngay.isoformat(), "orderBy": "purchaseDate", "orderDirection": "Desc",
              "pageSize": 100, "includePayment": "false"}
    ds = []
    for trang in range(5):
        data = (goi_api("/purchaseorders", {**params, "currentItem": trang * 100}) or {}).get("data") or []
        for pn in data:
            if pn.get("supplierId") != ncc.get("id") and pn.get("supplierCode") != ncc.get("code"):
                continue
            if pn.get("status") not in (None, trang_thai):
                continue
            ds.append(pn)
        if len(data) < 100 or len(ds) >= so_phieu:
            break
    ds.sort(key=lambda p: str(p.get("purchaseDate") or ""), reverse=True)
    return ds[:so_phieu]


def _so_an_toan(x) -> float:
    try:
        return float(x or 0)
    except (TypeError, ValueError):
        return 0.0


def gia_nhap_gan_nhat(ncc: dict, ma_hang: set[str]) -> dict:
    """{mã hàng: {gia, phieu, ngay}} theo phiếu ĐÃ NHẬP HÀNG gần nhất của NCC (6 tháng)."""
    can_tim = {m.upper() for m in ma_hang}
    ket_qua: dict = {}
    for pn in phieu_nhap_gan_day(ncc, PHIEU_NHAP_DA_NHAP, date.today() - timedelta(days=180), SO_PHIEU_XEM_GIA):
        for ct in chi_tiet_phieu_nhap(pn):
            ma = (ct.get("productCode") or "").upper()
            if ma in can_tim and ma not in ket_qua:
                gia = (ct.get("price") or 0) - _so_an_toan(ct.get("discount"))
                ket_qua[ma] = {"gia": gia, "phieu": pn.get("code"), "ngay": doc_ngay(pn.get("purchaseDate"))}
        if len(ket_qua) == len(can_tim):
            break
    return ket_qua


def phieu_trung(ncc: dict, dong_hang: list[dict], tong_hang: float, tong: float, ghi_chu: str) -> list[str]:
    """Phiếu TẠM hoặc ĐÃ NHẬP của NCC trong NGAY_CHONG_TRUNG ngày giống phiếu sắp tạo: cùng tổng tiền
    (trước hoặc sau CK phiếu), hoặc cùng mã + số lượng mọi dòng, hoặc ghi chú chứa số bảng kê."""
    tu = date.today() - timedelta(days=NGAY_CHONG_TRUNG)
    moi = sorted((d["ma"].upper(), round(d["sl"], 4)) for d in dong_hang)
    ghi = bo_dau(ghi_chu or "").strip()
    kq = []
    for tt, ten_tt in ((PHIEU_NHAP_TAM, "phiếu tạm"), (PHIEU_NHAP_DA_NHAP, "đã nhập hàng")):
        for p in phieu_nhap_gan_day(ncc, tt, tu, 50):
            ly_do = []
            tong_p = _so_an_toan(p.get("total"))
            if abs(tong_p - tong) <= 0.5 or abs(tong_p - tong_hang) <= 0.5:
                ly_do.append(f"cùng tổng {so(tong_p)}")
            cu = sorted((_ma_dong(c), round(c.get("quantity") or 0, 4)) for c in chi_tiet_phieu_nhap(p))
            if cu and cu == moi:
                ly_do.append("cùng mã hàng và số lượng")
            if len(ghi) >= 6 and ghi in bo_dau(p.get("description") or ""):
                ly_do.append("ghi chú trùng số bảng kê")
            if ly_do:
                kq.append(f"- {p.get('code')} ({ten_tt}, {ngay_vn(doc_ngay(p.get('purchaseDate')))}): {', '.join(ly_do)}")
    return kq


@cong_cu_ghi
def tao_phieu_nhap_tam(nha_cung_cap: str, danh_sach_hang: str, tong_tien: float, ghi_chu: str = "",
                       chiet_khau_phieu: float = 0, xac_nhan: bool = False, chap_nhan_gia_moi: bool = False,
                       bo_qua_trung: bool = False) -> str:
    """Tạo PHIẾU NHẬP HÀNG ở trạng thái PHIẾU TẠM (bấm "Lưu tạm") trên KiotViet. KHÔNG hoàn thành phiếu,
    không sửa/xoá phiếu nào. Lô/hạn dùng anh em bổ sung trên KiotViet rồi mới bấm Hoàn thành.

    nha_cung_cap: mã NCC (ưu tiên, vd NCC000045) hoặc tên NCC. Phải ra đúng 1 NCC.
    danh_sach_hang: mỗi dòng 'mã hàng | số lượng | đơn giá nhập | chiết khấu 1 đơn vị (không bắt buộc)', vd:
        SP000714 | 450 | 17700
        SP000907 | 24 | 290000 | 5%
        SP002448 | 50 | 45000 | 2.000
      Chiết khấu ghi tiền trên 1 đơn vị hoặc % đơn giá. Hàng tặng: đơn giá 0.
    tong_tien: tổng PHẢI TRẢ trên bảng kê NCC (sau mọi chiết khấu), để đối chiếu. Lệch → dừng, không tạo phiếu.
    ghi_chu: ghi chú phiếu nhập, NÊN có số bảng kê/hóa đơn NCC (vd 'Bảng kê Hanvet 13/12/2026') để chống trùng.
    chiet_khau_phieu: chiết khấu tổng phiếu (tiền), nếu bảng kê có CK cả phiếu.
    Chi nhánh: luôn "Tô Hiệu" = Kho 21 (anh An chốt 14/12/2026), không chọn được.
    xac_nhan: False (mặc định) = CHỈ XEM TRƯỚC, không gửi gì. True = tạo phiếu tạm thật.
    chap_nhan_gia_moi: mặc định False → món nào giá thực nhập (sau CK) lệch phiếu nhập gần nhất của NCC thì DỪNG,
                       báo giá cũ/mới. Chỉ đặt True khi anh An đã đồng ý giá mới.
    bo_qua_trung: mặc định False → có phiếu (tạm hoặc đã nhập, kể cả nhập tay) của NCC trong 7 ngày giống phiếu này
                  thì DỪNG. Chỉ đặt True khi anh An đã kiểm và xác nhận không phải nhập trùng.

    Quy trình đúng: gọi lần 1 với xac_nhan=False, đưa bảng xem trước cho anh An; anh đồng ý mới gọi lại
    với xac_nhan=True. Sau khi tạo, công cụ đọc lại phiếu từ KiotViet và báo mã phiếu, trạng thái, tổng tiền.
    """
    try:
        try:
            dong_hang = doc_danh_sach_nhap(danh_sach_hang)
        except ValueError as e:
            return f"⛔ Không tạo phiếu: {e}"

        # 1. Nhà cung cấp: phải ra đúng 1
        ds_ncc = tim_ncc(nha_cung_cap)
        khop = [n for n in ds_ncc if (n.get("code") or "").upper() == nha_cung_cap.strip().upper()]
        if not khop:
            khop = [n for n in ds_ncc if bo_dau(n.get("name") or "") == bo_dau(nha_cung_cap)] or ds_ncc
        if len(khop) != 1:
            ten = ", ".join(f"{n.get('code')} {n.get('name')}" for n in khop[:10]) or "không có"
            return f"⛔ Không tạo phiếu: NCC '{nha_cung_cap}' không ra đúng 1 nhà cung cấp ({ten}). Ghi mã NCC."
        ncc = khop[0]

        # 2. Chi nhánh: luôn Kho 21
        cn = tim_chi_nhanh(CHI_NHANH_NHAP)
        if not cn:
            return f"⛔ Không tạo phiếu: không tìm thấy đúng chi nhánh '{CHI_NHANH_NHAP}' (Kho 21) trên KiotViet."
        try:
            ck_phieu = float(chiet_khau_phieu or 0)
        except (TypeError, ValueError):
            return "⛔ Không tạo phiếu: chiet_khau_phieu phải là số tiền."

        # 3. Hàng hóa: mã phải có thật
        loi, bang = [], []
        for d in dong_hang:
            sp = goi_api(f"/products/code/{quote(d['ma'], safe='')}")
            if not sp or not sp.get("code"):
                loi.append(f"không có mã hàng {d['ma']}")
                continue
            d["ma"] = sp["code"]
            d["co_lo"] = bool(sp.get("isBatchExpireControl"))
            d["ten"] = sp.get("fullName") or sp.get("name") or ""
            d["dvt"] = sp.get("unit") or ""
            d["thanh_tien"] = d["sl"] * d["gia_net"]
        if loi:
            return "⛔ Không tạo phiếu: " + "; ".join(loi) + "."

        # 3b. Hàng quản lý lô/hạn dùng: KiotViet Public API TỪ CHỐI cả phiếu (thử thật 14/12/2026: "Hàng hóa SP002448
        # không hỗ trợ Hàng hóa - lô, hạn sử dụng"), kể cả lưu tạm → dừng sớm, báo rõ món nào phải nhập tay.
        co_lo = [d for d in dong_hang if d["co_lo"]]
        if co_lo:
            return ("⛔ Không tạo phiếu qua API: KiotViet Public API không nhận phiếu nhập (kể cả phiếu tạm) có hàng "
                    "quản lý lô/hạn dùng. Món có lô: "
                    + "; ".join(f"{d['ma']} {d['ten']}" for d in co_lo)
                    + ". Các món này anh em nhập tay trên KiotViet (Kho 21). Món không quản lý lô thì tách ra gọi lại.")

        # 4. Đối chiếu tổng tiền với bảng kê (sau chiết khấu dòng và chiết khấu phiếu)
        tong_hang = sum(d["thanh_tien"] for d in dong_hang)
        if ck_phieu < 0 or ck_phieu > tong_hang:
            return f"⛔ Không tạo phiếu: chiết khấu phiếu {so(ck_phieu)} phải từ 0 đến tổng tiền hàng {so(tong_hang)}."
        tong = tong_hang - ck_phieu
        if abs(tong - float(tong_tien)) > 0.5:
            return (f"⛔ Không tạo phiếu: tổng tính được {so(tong)} khác tổng bảng kê {so(tong_tien)} "
                    f"(lệch {so(tong - float(tong_tien))}). Kiểm lại số lượng, đơn giá, chiết khấu.")

        # 5. So giá với phiếu nhập gần nhất của NCC
        gia_cu = gia_nhap_gan_nhat(ncc, {d["ma"] for d in dong_hang})
        lech = []
        bang.append("| Mã hàng | Tên hàng | ĐVT | SL | Đơn giá | CK/đv | Giá thực nhập | Thành tiền | Giá nhập gần nhất | So giá |")
        bang.append("|---|---|---|---:|---:|---:|---:|---:|---|---|")
        for d in dong_hang:
            cu = gia_cu.get(d["ma"].upper())
            if not cu:
                so_gia, o_cu = "chưa có phiếu nhập 6 tháng: cần kiểm", "—"
            else:
                o_cu = f"{so(cu['gia'])} ({cu['phieu']}, {ngay_vn(cu['ngay'])})"
                if abs(cu["gia"] - d["gia_net"]) > 0.5:
                    so_gia = f"⚠️ LỆCH {so(d['gia_net'] - cu['gia'])}"
                    lech.append(f"{d['ma']} {d['ten']}: giá cũ {so(cu['gia'])} → giá mới {so(d['gia_net'])}")
                else:
                    so_gia = "Khớp"
            bang.append(f"| {o_bang(d['ma'])} | {o_bang(d['ten'])} | {o_bang(d['dvt'])} | {d['sl']:g} | {so(d['gia'])}"
                        f" | {so(d['ck']) if d['ck'] else ''} | {so(d['gia_net'])}"
                        f" | {so(d['thanh_tien'])} | {o_cu} | {so_gia} |")
        dau = [f"NCC: [{ncc.get('code')}] {ncc.get('name')} | Chi nhánh: {cn.get('branchName')} (Kho 21)",
               f"Tổng tiền hàng sau CK dòng: {so(tong_hang)}"
               + (f" | CK phiếu: {so(ck_phieu)}" if ck_phieu else "")
               + f" | Cần trả: {so(tong)} (khớp bảng kê) | {len(dong_hang)} dòng", ""] + bang
        if lech and not chap_nhan_gia_moi:
            return "\n".join(["⛔ DỪNG, KHÔNG TẠO PHIẾU: có món lệch giá phiếu nhập gần nhất của NCC.", *lech,
                              "Báo anh An; anh đồng ý giá mới thì gọi lại với chap_nhan_gia_moi=True.", ""] + dau)

        # 6. Chống tạo trùng: phiếu tạm HOẶC đã nhập (kể cả anh em nhập tay) của NCC trong 7 ngày
        trung = [] if bo_qua_trung else phieu_trung(ncc, dong_hang, tong_hang, tong, ghi_chu)
        if trung:
            return "\n".join(["⛔ KHÔNG TẠO PHIẾU: có thể NHẬP TRÙNG với phiếu của cùng NCC trong 7 ngày:", *trung,
                              "Anh kiểm các phiếu này trên KiotViet. Đúng là lô hàng khác thì anh xác nhận, "
                              "gọi lại với bo_qua_trung=True.", ""] + dau)

        if not xac_nhan:
            return "\n".join(["XEM TRƯỚC (chưa gửi gì lên KiotViet). Anh An đồng ý thì gọi lại với xac_nhan=True.",
                              ""] + dau)

        # 7. Tạo phiếu tạm
        body = {
            "purchaseDate": datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
            "branchId": cn.get("id"),
            "supplier": {"code": ncc.get("code"), "name": ncc.get("name")},
            "description": ghi_chu or "",
            "isDraft": True,
            "discount": ck_phieu,
            "purchaseOrderDetails": [{"productCode": d["ma"], "quantity": d["sl"], "price": d["gia"], "discount": d["ck"]}
                                     for d in dong_hang],
        }
        kq = goi_api_post("/purchaseorders", body)
        ma_phieu, id_phieu = kq.get("code"), kq.get("id")

        # 8. Đọc lại phiếu từ KiotViet để kiểm
        doc_lai = (goi_api(f"/purchaseorders/{id_phieu}") if id_phieu else None) or kq
        ct = doc_lai.get("purchaseOrderDetails") or []
        tong_dong_kv = sum((c.get("quantity") or 0) * ((c.get("price") or 0) - _so_an_toan(c.get("discount"))) for c in ct)
        tong_kv = doc_lai.get("total")
        if tong_kv is None:
            tong_kv = tong_dong_kv - _so_an_toan(doc_lai.get("discount"))
        kiem = []
        trang_thai = doc_lai.get("status")
        kiem.append(f"Trạng thái: {doc_lai.get('statusValue') or trang_thai}"
                    + (" ✅ phiếu tạm" if trang_thai == PHIEU_NHAP_TAM else " ⚠️ KHÔNG PHẢI PHIẾU TẠM, anh kiểm ngay"))
        kiem.append(f"Tiền hàng sau CK dòng (KiotViet): {so(tong_dong_kv)}"
                    + (" ✅" if abs(tong_dong_kv - tong_hang) <= 0.5 else f" ⚠️ khác {so(tong_hang)}, KiotViet chưa nhận đúng chiết khấu dòng"))
        if ck_phieu:
            ck_kv = _so_an_toan(doc_lai.get("discount"))
            kiem.append(f"CK phiếu (KiotViet): {so(ck_kv)}" + (" ✅" if abs(ck_kv - ck_phieu) <= 0.5 else f" ⚠️ khác {so(ck_phieu)}"))
        kiem.append(f"Tổng KiotViet: {so(tong_kv)}" + (" ✅" if abs(tong_kv - tong) <= 0.5 else
                    (" (tổng trước CK phiếu)" if abs(tong_kv - tong_hang) <= 0.5 else f" ⚠️ khác {so(tong)}")))
        kiem.append(f"Số dòng: {len(ct)}" + (" ✅" if len(ct) == len(dong_hang) else f" ⚠️ gửi {len(dong_hang)} dòng"))
        for d in dong_hang:
            c = next((c for c in ct if (c.get("productCode") or "").upper() == d["ma"].upper()), None)
            if not c or abs((c.get("quantity") or 0) - d["sl"]) > 1e-9 or abs((c.get("price") or 0) - d["gia"]) > 0.5 \
                    or abs(_so_an_toan(c.get("discount")) - d["ck"]) > 0.5:
                kiem.append(f"⚠️ Dòng {d['ma']} trên KiotViet khác đã gửi: {c}")
        return "\n".join([f"✅ ĐÃ LƯU TẠM phiếu nhập {ma_phieu} (id {id_phieu}).",
                          f"Chi nhánh: {doc_lai.get('branchName') or cn.get('branchName')} | "
                          f"NCC: {doc_lai.get('supplierName') or ncc.get('name')}", *kiem, ""] + bang
                         + ["", "Lô/hạn dùng: gửi ảnh lô/hạn, anh DUYỆT thì hoàn thành bằng hoan_thanh_phieu_nhap."])
    except LoiKiotViet as e:
        return f"Lỗi: {e}"
    except Exception as e:
        return f"Lỗi xử lý: {e}"


# ---- Lô/hạn dùng cho phiếu nhập tạm và HOÀN THÀNH phiếu khi anh An duyệt (14/12/2026) ----
# Anh An: phiếu nào anh bảo DUYỆT thì hoàn thành luôn để bán. Lô/HSD lấy theo thứ tự: (1) lô anh gửi (ảnh lô/hạn
# sản phẩm, trợ lý bóc tách rồi đưa anh xác nhận), (2) lô của phiếu nhập gần nhất của món đó, hoặc lô hạn dùng
# lâu nhất đang có.
# Tài liệu Public API (bản 2.2) ghi tạo/sửa phiếu nhập CHƯA hỗ trợ hàng lô/date. Vì vậy công cụ THỬ AN TOÀN trước:
# ghi lô vào phiếu nhưng vẫn để phiếu tạm, đọc lại; KiotViet giữ đúng lô cho mọi dòng thì mới hoàn thành.
# KiotViet không giữ lô → DỪNG, phiếu vẫn là phiếu tạm, báo anh em nhập lô tay trên KiotViet.

def tim_phieu_nhap(ma_phieu: str, so_ngay: int = 60) -> dict | None:
    """Tìm phiếu nhập theo mã trong so_ngay gần đây (mọi trạng thái), trả chi tiết đầy đủ."""
    ma = ma_phieu.strip().upper()
    params = {"fromPurchaseDate": (date.today() - timedelta(days=so_ngay)).isoformat(),
              "orderBy": "purchaseDate", "orderDirection": "Desc", "pageSize": 100}
    for trang in range(20):
        data = (goi_api("/purchaseorders", {**params, "currentItem": trang * 100}) or {}).get("data") or []
        for pn in data:
            if (pn.get("code") or "").upper() == ma:
                return goi_api(f"/purchaseorders/{pn['id']}") or pn
        if len(data) < 100:
            break
    return None


def _ma_dong(ct: dict) -> str:
    return (ct.get("productCode") or ct.get("ProductCode") or "").upper()


def doc_ngay_hsd(s: str) -> date:
    s = (s or "").strip()
    for kieu in ("%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y", "%Y-%m-%d", "%m/%Y", "%m-%Y", "%m.%Y"):
        try:
            d = datetime.strptime(s, kieu).date()
            if kieu.startswith("%m"):   # chỉ có tháng/năm (bao bì hay ghi vậy) → ngày cuối tháng
                d = (d.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
            return d
        except ValueError:
            continue
    raise ValueError(f"hạn dùng '{s}' không đọc được (ghi dd/mm/yyyy hoặc mm/yyyy)")


def doc_lo_han(lo_han: str) -> dict:
    """'mã hàng | số lô | hạn dùng' mỗi dòng → {MÃ: {lo, hsd}}."""
    kq = {}
    for dong in re.split(r"[\n;]+", lo_han or ""):
        dong = dong.strip()
        if not dong:
            continue
        phan = [x.strip() for x in dong.split("|")]
        if len(phan) != 3 or not all(phan):
            raise ValueError(f"Dòng lô '{dong}' sai mẫu. Mẫu đúng: mã hàng | số lô | hạn dùng")
        kq[phan[0].upper()] = {"lo": phan[1], "hsd": doc_ngay_hsd(phan[2]), "nguon": "anh gửi"}
    return kq


def lo_goi_y(ma_hang: str, cach_chon: str) -> dict | None:
    """Lô gợi ý cho 1 mã: cach_chon 'gan_nhat' = lô của phiếu nhập ĐÃ NHẬP gần nhất có lô;
    'han_lau_nhat' = lô còn tồn có hạn dùng xa nhất. Không có thì thử cách còn lại."""
    def tu_phieu_gan_nhat():
        params = {"status": PHIEU_NHAP_DA_NHAP, "fromPurchaseDate": (date.today() - timedelta(days=365)).isoformat(),
                  "orderBy": "purchaseDate", "orderDirection": "Desc", "pageSize": 100}
        for trang in range(3):
            data = (goi_api("/purchaseorders", {**params, "currentItem": trang * 100}) or {}).get("data") or []
            for pn in data:
                for ct in chi_tiet_phieu_nhap(pn):
                    lo = ct.get("productBatchExpire") or {}
                    if _ma_dong(ct) == ma_hang.upper() and lo.get("batchName"):
                        return {"lo": lo["batchName"], "hsd": doc_ngay(lo.get("expireDate")),
                                "nguon": f"lô phiếu nhập gần nhất {pn.get('code')}"}
            if len(data) < 100:
                break
        return None

    def han_lau_nhat():
        sp = goi_api(f"/products/code/{quote(ma_hang, safe='')}", {"includeBatchExpires": "true"}) or {}
        ds = [l for l in sp.get("productBatchExpires") or [] if l.get("batchName") and doc_ngay(l.get("expireDate"))
              and not la_lo_gui_cong_ty(l.get("batchName") or "")]
        if not ds:
            return None
        l = max(ds, key=lambda x: doc_ngay(x.get("expireDate")))
        return {"lo": l["batchName"], "hsd": doc_ngay(l.get("expireDate")), "nguon": "lô hạn dùng lâu nhất đang có"}

    thu = [tu_phieu_gan_nhat, han_lau_nhat] if cach_chon == "gan_nhat" else [han_lau_nhat, tu_phieu_gan_nhat]
    for f in thu:
        kq = f()
        if kq:
            return kq
    return None


def _body_phieu(pn: dict, dong: list[dict], nhap_xong: bool) -> dict:
    ct = []
    for d in dong:
        x = {"productCode": d["ma"], "quantity": d["sl"], "price": d["gia"], "discount": d.get("giam") or 0}
        if d.get("lo"):
            hsd = d["lo"]["hsd"].strftime("%Y-%m-%dT00:00:00")
            # Tài liệu chưa ghi trường lô khi gửi lên: gửi cả 2 kiểu tên (giống response và giống SDK),
            # KiotViet bỏ qua trường không biết. Đọc lại phiếu để biết KiotViet có nhận không.
            x["productBatchExpire"] = {"batchName": d["lo"]["lo"], "expireDate": hsd}
            x["batches"] = [{"batchName": d["lo"]["lo"], "quantity": d["sl"], "expireDate": hsd, "expiredDate": hsd}]
        ct.append(x)
    # Giữ nguyên chiết khấu tổng phiếu: thiếu trường này khi PUT thì KiotViet có thể xoá CK phiếu, sai tổng tiền.
    return {"purchaseDate": pn.get("purchaseDate"), "branchId": pn.get("branchId"),
            "supplier": {"code": pn.get("supplierCode"), "name": pn.get("supplierName")},
            "description": pn.get("description") or "", "discount": _so_an_toan(pn.get("discount")),
            "isDraft": not nhap_xong, "purchaseOrderDetails": ct}


def _kiem_lo(pn_doc_lai: dict, dong: list[dict]) -> list[str]:
    """Các dòng mà KiotViet chưa giữ đúng lô/HSD đã gửi."""
    loi = []
    ct_kv = pn_doc_lai.get("purchaseOrderDetails") or []
    for d in dong:
        if not d.get("lo"):
            continue
        c = next((c for c in ct_kv if _ma_dong(c) == d["ma"].upper()), None)
        lo = (c or {}).get("productBatchExpire") or {}
        if (lo.get("batchName") or "").strip().upper() != d["lo"]["lo"].strip().upper() \
                or doc_ngay(lo.get("expireDate")) != d["lo"]["hsd"]:
            loi.append(f"{d['ma']}: gửi lô {d['lo']['lo']} HSD {ngay_vn(d['lo']['hsd'])}, KiotViet giữ "
                       f"{lo.get('batchName') or 'không có lô'} {ngay_vn(doc_ngay(lo.get('expireDate')))}")
    return loi


@cong_cu_ghi
def hoan_thanh_phieu_nhap(ma_phieu: str, lo_han: str = "", cach_chon_lo: str = "gan_nhat",
                          xac_nhan: bool = False) -> str:
    """Điền lô/hạn dùng và HOÀN THÀNH một phiếu nhập đang là PHIẾU TẠM (để bán được). CHỈ gọi xac_nhan=True khi
    anh An đã nói DUYỆT phiếu đó. Không sửa số lượng, đơn giá; không xoá phiếu; phiếu đã hoàn thành thì không đụng.

    ma_phieu: mã phiếu nhập tạm, vd PN004400.
    lo_han: lô anh gửi (vd bóc từ ảnh lô/hạn trên bao bì, ĐÃ đưa anh xác nhận), mỗi dòng
        'mã hàng | số lô | hạn dùng (dd/mm/yyyy hoặc mm/yyyy)'. Món nào không ghi thì tự chọn theo cach_chon_lo.
    cach_chon_lo: 'gan_nhat' (mặc định) = lô của phiếu nhập gần nhất của món đó; 'han_lau_nhat' = lô còn tồn có hạn
        dùng xa nhất. Không có thì thử cách còn lại; vẫn không có thì DỪNG, hỏi anh lô.
    xac_nhan: False (mặc định) = chỉ xem trước bảng lô sẽ điền. True = điền lô và hoàn thành.

    Cách làm khi xac_nhan=True: (1) ghi lô vào phiếu, vẫn để PHIẾU TẠM, đọc lại; (2) KiotViet giữ đúng lô mọi dòng
    mới hoàn thành phiếu, đọc lại kiểm trạng thái + lô. KiotViet không giữ lô → dừng, phiếu vẫn là phiếu tạm.
    """
    try:
        try:
            lo_anh = doc_lo_han(lo_han)
        except ValueError as e:
            return f"⛔ Không làm: {e}"
        if cach_chon_lo not in ("gan_nhat", "han_lau_nhat"):
            return "⛔ Không làm: cach_chon_lo chỉ nhận 'gan_nhat' hoặc 'han_lau_nhat'."
        pn = tim_phieu_nhap(ma_phieu)
        if not pn:
            return f"⛔ Không tìm thấy phiếu nhập {ma_phieu} trong 60 ngày gần đây."
        if pn.get("status") != PHIEU_NHAP_TAM:
            return (f"⛔ Không làm: phiếu {pn.get('code')} đang ở trạng thái "
                    f"'{pn.get('statusValue') or pn.get('status')}', không phải phiếu tạm.")
        if bo_dau(pn.get("branchName") or "") != bo_dau(CHI_NHANH_NHAP):
            return (f"⛔ Không làm: phiếu {pn.get('code')} nhập chi nhánh '{pn.get('branchName')}', không phải "
                    f"'{CHI_NHANH_NHAP}' (Kho 21). Anh chốt mọi phiếu nhập vào Kho 21; anh kiểm phiếu này trên KiotViet.")
        ct = pn.get("purchaseOrderDetails") or []
        if not ct:
            return f"⛔ Không làm: phiếu {pn.get('code')} không có dòng hàng."
        thua = set(lo_anh) - {_ma_dong(c) for c in ct}
        if thua:
            return f"⛔ Không làm: mã {', '.join(sorted(thua))} không có trong phiếu {pn.get('code')}."

        dong, thieu, bang = [], [], []
        bang.append("| Mã hàng | Tên hàng | SL | Đơn giá | Lô | Hạn dùng | Nguồn lô |")
        bang.append("|---|---|---:|---:|---|---|---|")
        for c in ct:
            ma = _ma_dong(c)
            sp = goi_api(f"/products/code/{quote(ma, safe='')}") or {}
            can_lo = bool(sp.get("isBatchExpireControl"))
            lo = lo_anh.get(ma) or (lo_goi_y(ma, cach_chon_lo) if can_lo else None)
            if can_lo and (not lo or not lo.get("hsd")):
                thieu.append(ma)
            gia = c.get("price") or 0
            try:
                giam = float(c.get("discount") or 0)
            except (TypeError, ValueError):
                giam = 0
            d = {"ma": c.get("productCode") or c.get("ProductCode"), "sl": c.get("quantity") or 0,
                 "gia": gia, "giam": giam, "lo": lo}
            dong.append(d)
            bang.append(f"| {o_bang(d['ma'])} | {o_bang(c.get('productName') or sp.get('fullName'))} | {d['sl']:g}"
                        f" | {so(gia - giam)} | {o_bang(lo['lo']) if lo else ('⚠️ THIẾU' if can_lo else 'không quản lý lô')}"
                        f" | {ngay_vn(lo['hsd']) if lo else ''} | {lo['nguon'] if lo else ''} |")
        dau = [f"Phiếu {pn.get('code')} | NCC: {pn.get('supplierName')} | Chi nhánh: {pn.get('branchName')}"
               f" | Tổng: {so(pn.get('total'))} | Trạng thái: phiếu tạm", ""] + bang
        het_han = [d["ma"] for d in dong if d.get("lo") and d["lo"]["hsd"] and d["lo"]["hsd"] <= date.today()]
        if thieu:
            return "\n".join([f"⛔ DỪNG: chưa có lô/hạn dùng cho {', '.join(thieu)}. Anh gửi ảnh lô/hạn hoặc ghi lô.", ""] + dau)
        if het_han:
            return "\n".join([f"⛔ DỪNG: lô của {', '.join(het_han)} đã hết hạn. Anh kiểm lại lô.", ""] + dau)
        if not xac_nhan:
            return "\n".join(["XEM TRƯỚC (chưa ghi gì lên KiotViet). Anh An DUYỆT thì gọi lại với xac_nhan=True.", ""] + dau)

        # Bước 1: ghi lô, vẫn để phiếu tạm, đọc lại
        goi_api_put(f"/purchaseorders/{pn['id']}", _body_phieu(pn, dong, nhap_xong=False))
        doc_lai = goi_api(f"/purchaseorders/{pn['id']}") or {}
        loi = _kiem_lo(doc_lai, dong)
        if loi or doc_lai.get("status") != PHIEU_NHAP_TAM:
            return "\n".join(["⛔ DỪNG, CHƯA HOÀN THÀNH: KiotViet API không giữ đúng lô/hạn dùng (phiếu vẫn là phiếu tạm).",
                              *loi, "Anh em nhập lô theo bảng dưới trên KiotViet rồi bấm Hoàn thành.", ""] + dau)
        if abs((doc_lai.get("total") or 0) - (pn.get("total") or 0)) > 0.5:
            return "\n".join([f"⛔ DỪNG, CHƯA HOÀN THÀNH: tổng tiền đổi từ {so(pn.get('total'))} thành "
                              f"{so(doc_lai.get('total'))} sau khi ghi lô. Anh kiểm phiếu.", ""] + dau)

        # Bước 2: hoàn thành, đọc lại
        goi_api_put(f"/purchaseorders/{pn['id']}", _body_phieu(pn, dong, nhap_xong=True))
        cuoi = goi_api(f"/purchaseorders/{pn['id']}") or {}
        loi = _kiem_lo(cuoi, dong)
        xong = cuoi.get("status") == PHIEU_NHAP_DA_NHAP
        kiem = [f"Trạng thái: {cuoi.get('statusValue') or cuoi.get('status')}" + (" ✅" if xong else " ⚠️ chưa hoàn thành"),
                f"Tổng tiền: {so(cuoi.get('total'))}" + (" ✅" if abs((cuoi.get('total') or 0) - (pn.get('total') or 0)) <= 0.5 else " ⚠️ khác trước")]
        kiem += [f"⚠️ {x}" for x in loi] or ["Lô/hạn dùng: khớp từng dòng ✅"]
        return "\n".join([(f"✅ ĐÃ HOÀN THÀNH phiếu nhập {cuoi.get('code') or pn.get('code')}." if xong and not loi
                           else f"⚠️ Phiếu {pn.get('code')} cần anh kiểm ngay trên KiotViet."), *kiem, ""] + bang)
    except LoiKiotViet as e:
        return f"Lỗi: {e}"
    except Exception as e:
        return f"Lỗi xử lý: {e}"


async def mcp_router(scope, receive, send):
    if scope["type"] == "http":
        duong_dan = scope["path"].rstrip("/") or "/"
        phuong_thuc = scope["method"]
        headers = {k.decode().lower(): v.decode() for k, v in scope.get("headers", [])}
        accept = headers.get("accept", "")
        if duong_dan in ("/mcp", "/", "/sse"):
            # các lượt "gõ cửa" kiểm tra (HEAD/OPTIONS, POST không phải MCP) -> trả 200 cho dễ chịu
            if phuong_thuc in ("HEAD", "OPTIONS") or (
                    phuong_thuc == "POST" and "text/event-stream" not in accept and "application/json" not in accept):
                await JSONResponse(TRA_LOI_KIEM_TRA)(scope, receive, send)
                return
            la_http = phuong_thuc in ("POST", "DELETE") or "mcp-session-id" in headers
            if la_http:
                scope = dict(scope, path="/mcp", raw_path=b"/mcp")
                await mcp_http_app(scope, receive, send)
                return
        if duong_dan == "/messages":  # tránh chuyển hướng 307 sang /messages/
            scope = dict(scope, path="/messages/", raw_path=b"/messages/")
    await mcp_sse_app(scope, receive, send)


@asynccontextmanager
async def lifespan(_app):
    bat_dau_tai_ban90()   # nạp sẵn số bán 90 ngày khi server khởi động
    async with mcp.session_manager.run():
        yield


app = FastAPI(title="KiotViet MCP Server", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["mcp-session-id"],
)


# 3. Trang kiểm tra server còn sống (Render health check)
@app.api_route("/", methods=["GET", "HEAD"])
async def health_check():
    return JSONResponse(content={"status": "ok", "message": "KiotViet MCP Server is running"}, status_code=200)


# Không khai báo /.well-known/oauth-*: server KHÔNG cần đăng nhập, theo chuẩn MCP các địa chỉ này phải 404.
# (Trước đây trả 200 giả -> Claude.ai tưởng server đòi đăng nhập.)

# 4. Khoá bằng mã (MCP_API_KEY)
# Đặt biến MCP_API_KEY trên Render → Environment. Khi đã đặt, mọi lượt vào cổng MCP phải kèm đúng mã, theo 1 trong 3 cách:
#   - Trong đường dẫn: https://kiotviet-mcp.onrender.com/k/<MÃ>/mcp      (khuyên dùng cho Claude.ai / Gemini: chỉ dán địa chỉ)
#   - Trong địa chỉ:   https://kiotviet-mcp.onrender.com/mcp?key=<MÃ>
#   - Trong header:    Authorization: Bearer <MÃ>  hoặc  X-API-Key: <MÃ>  (Claude Code, Inspector)
# Chưa đặt MCP_API_KEY thì server vẫn mở như cũ (log có cảnh báo).
# Chế độ chuyển tiếp (MCP_CHUYEN_TIEP=1): địa chỉ có mã và địa chỉ cũ không mã CÙNG chạy, để đổi dần từng nơi.
# Mã sai vẫn bị chặn (thử địa chỉ mới biết ngay đúng/sai). Đổi xong thì XOÁ biến này để khoá hẳn.
# Trang "/" (GET/HEAD) vẫn mở để Render kiểm tra sống. Lệnh gửi lên /messages không cần mã: nó kèm session_id
# ngẫu nhiên, chỉ ai đã mở được /mcp (có mã) mới nhận được.
MCP_API_KEY = os.getenv("MCP_API_KEY", "").strip()
if not MCP_API_KEY:
    print("CẢNH BÁO: chưa đặt MCP_API_KEY: ai biết địa chỉ /mcp đều tra được tồn kho và công nợ.")


CHUYEN_TIEP = os.getenv("MCP_CHUYEN_TIEP", "").strip() == "1"
if MCP_API_KEY and CHUYEN_TIEP:
    print("CẢNH BÁO: đang ở chế độ chuyển tiếp (MCP_CHUYEN_TIEP=1): địa chỉ cũ không mã vẫn vào được.")


def _dung_ma(ma: str) -> bool:
    return hmac.compare_digest(ma.encode(), MCP_API_KEY.encode())


def _ma_tu_yeu_cau(scope) -> str:
    headers = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope.get("headers", [])}
    auth = headers.get("authorization", "")
    if auth.lower().startswith("bearer "):
        return auth[7:].strip()
    if headers.get("x-api-key"):
        return headers["x-api-key"].strip()
    return (parse_qs(scope.get("query_string", b"").decode("latin-1")).get("key") or [""])[0].strip()


def khoa_bang_ma(inner):
    """Lớp gác cổng viết dạng ASGI thuần (không bọc luồng SSE nên không gây lỗi khi trợ lý ngắt kết nối)."""
    async def gac(scope, receive, send):
        if scope["type"] == "http" and MCP_API_KEY:
            duong_dan = scope["path"]
            if duong_dan.startswith("/messages"):
                pass  # đã có session_id ngẫu nhiên, xem ghi chú ở trên
            else:
                co_ma = False
                if duong_dan.startswith("/k/"):
                    phan = duong_dan.split("/", 3)  # ["", "k", "<MÃ>", "mcp"]
                    co_ma = len(phan) == 4 and _dung_ma(phan[2])
                    if co_ma:  # bỏ phần /k/<MÃ> rồi chuyển tiếp như bình thường
                        scope = dict(scope, path="/" + phan[3], raw_path=("/" + phan[3]).encode())
                else:
                    ma = _ma_tu_yeu_cau(scope)
                    co_ma = _dung_ma(ma) or (CHUYEN_TIEP and not ma)
                if not co_ma:
                    await JSONResponse({"error": "Thiếu hoặc sai mã khoá"}, status_code=401)(scope, receive, send)
                    return
        elif scope["type"] == "http" and scope["path"].startswith("/k/"):
            await JSONResponse({"error": "Server chưa đặt MCP_API_KEY"}, status_code=404)(scope, receive, send)
            return
        await inner(scope, receive, send)
    return gac


app.mount("/", khoa_bang_ma(mcp_router))
