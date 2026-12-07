import functools
import hmac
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


def cong_cu(fn):
    """Đăng ký công cụ MCP, chạy ở luồng riêng: gọi KiotViet lâu cũng không chặn server
    (nếu chặn, Render tưởng server chết và khởi động lại -> 502)."""
    @functools.wraps(fn)
    async def chay(*args, **kwargs):
        return await anyio.to_thread.run_sync(functools.partial(fn, *args, **kwargs))

    mcp.add_tool(chay, name=fn.__name__, description=fn.__doc__)
    return fn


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
def ten_kho(branch_name: str) -> str:
    n = bo_dau(branch_name)
    if "ke hoach" in n or "31" in n:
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


def tim_khach(tu_khoa: str) -> list[dict]:
    chi_so = re.sub(r"[\s.\-+]", "", tu_khoa)
    if chi_so.isdigit() and len(chi_so) >= 6:
        cach_tim = [{"contactNumber": chi_so}]
    else:
        cach_tim = [{"name": tu_khoa}, {"code": tu_khoa}]
    for tham_so in cach_tim:
        data = (goi_api("/customers", {**tham_so, "pageSize": 5}) or {}).get("data") or []
        if data:
            return data
    return []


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
                m = mua.setdefault(ma, {"ten": ct.get("productName"), "so_luong": 0, "so_lan": 0})
                m["so_luong"] += ct.get("quantity") or 0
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
        muc_gia = {nhom: trung_vi(g) for nhom, g in gia_theo_nhom.items()}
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
            muc = "; ".join(f"{n} ≈ {muc_gia[n]:,.0f}" for n in nhom_hien) or f"chung ≈ {tat_ca_gia:,.0f}"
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


# 2. Hai kiểu kết nối MCP trên cùng địa chỉ /mcp:
#    - Streamable HTTP (chuẩn mới, Claude.ai dùng): POST /mcp  (POST / cũng nhận, phòng khi dán thiếu /mcp)
#    - SSE (kiểu cũ): GET /mcp (Accept: text/event-stream) + POST /messages
mcp_http_app = mcp.streamable_http_app()
mcp_sse_app = mcp.sse_app()

TRA_LOI_KIEM_TRA = {"status": "ok", "service": "KiotViet MCP Server", "transport": ["streamable-http", "sse"]}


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
# Trang "/" (GET/HEAD) vẫn mở để Render kiểm tra sống. Lệnh gửi lên /messages không cần mã: nó kèm session_id
# ngẫu nhiên, chỉ ai đã mở được /mcp (có mã) mới nhận được.
MCP_API_KEY = os.getenv("MCP_API_KEY", "").strip()
if not MCP_API_KEY:
    print("CẢNH BÁO: chưa đặt MCP_API_KEY: ai biết địa chỉ /mcp đều tra được tồn kho và công nợ.")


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
                    co_ma = _dung_ma(_ma_tu_yeu_cau(scope))
                if not co_ma:
                    await JSONResponse({"error": "Thiếu hoặc sai mã khoá"}, status_code=401)(scope, receive, send)
                    return
        elif scope["type"] == "http" and scope["path"].startswith("/k/"):
            await JSONResponse({"error": "Server chưa đặt MCP_API_KEY"}, status_code=404)(scope, receive, send)
            return
        await inner(scope, receive, send)
    return gac


app.mount("/", khoa_bang_ma(mcp_router))
