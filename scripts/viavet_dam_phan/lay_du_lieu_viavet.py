# -*- coding: utf-8 -*-
"""
LẤY DỮ LIỆU NHÀ CUNG CẤP VIAVET VIỆT ANH TỪ KIOTVIET -> WEB ĐÀM PHÁN GIÁ
NPP Thú Y An Nhung – chạy CHỈ ĐỌC, không sửa gì trên KiotViet.

Thư viện cần (requirements.txt):
    requests>=2.31.0
    python-dotenv>=1.0.0
    openpyxl>=3.1.0

Kết quả (thư mục ket_qua/):
    viavet_dam_phan.html  – trang web 3 tab (mở bằng Chrome)
    viavet_2026.xlsx      – bảng đầy đủ mọi mặt hàng Viavet (để anh gửi lại cho em)
    viavet_2026.json      – dữ liệu thô đã tổng hợp
    nhat_ky.txt           – nhật ký chạy (gửi kèm cho em nếu có lỗi)

Chạy:  python lay_du_lieu_viavet.py
"""
from __future__ import annotations

import json
import re
import sys
import time
import unicodedata
from collections import defaultdict, Counter
from datetime import datetime, timedelta
from pathlib import Path

try:
    import requests
    from dotenv import load_dotenv
    import os
except ImportError:
    print("THIẾU THƯ VIỆN. Chạy lệnh: pip install -r requirements.txt")
    sys.exit(1)

# ---------------------------------------------------------------------------
# 0. CẤU HÌNH CHUNG
# ---------------------------------------------------------------------------
THU_MUC = Path(__file__).resolve().parent
THU_MUC_KQ = THU_MUC / "ket_qua"
THU_MUC_KQ.mkdir(exist_ok=True)
FILE_NHAT_KY = THU_MUC_KQ / "nhat_ky.txt"

load_dotenv(THU_MUC / ".env")
RETAILER = os.getenv("KIOTVIET_RETAILER", "").strip()
CLIENT_ID = os.getenv("KIOTVIET_CLIENT_ID", "").strip()
CLIENT_SECRET = os.getenv("KIOTVIET_CLIENT_SECRET", "").strip()
TU_KHOA_NCC = os.getenv("NCC_TU_KHOA", "viavet").strip()
URL_TOKEN = "https://id.kiotviet.vn/connect/token"
# Địa chỉ API chính thức của KiotViet; nếu báo lỗi kết nối, thử đổi sang https://public.kiotviet.vn
URL_API = os.getenv("KIOTVIET_API_URL", "https://public.kiotapi.com").rstrip("/")

# Trạng thái được tính (mã trạng thái của KiotViet – script in ra bảng trạng thái để anh kiểm tra)
TRANG_THAI_HOA_DON = {1}        # 1 = Hoàn thành (bỏ Đã hủy, Đang xử lý)
TRANG_THAI_PHIEU_NHAP = {3}     # 3 = Đã nhập hàng (bỏ Phiếu tạm, Đã hủy)
SO_DONG_MOI_TRANG = 100


def ghi_log(noi_dung: str) -> None:
    """In ra màn hình và ghi vào nhat_ky.txt."""
    dong = f"[{datetime.now():%H:%M:%S}] {noi_dung}"
    print(dong)
    with FILE_NHAT_KY.open("a", encoding="utf-8") as f:
        f.write(dong + "\n")


def bo_dau(chuoi: str) -> str:
    """Bỏ dấu tiếng Việt + chữ thường, để so khớp tên NCC."""
    chuoi = (chuoi or "").replace("đ", "d").replace("Đ", "D")
    chuoi = unicodedata.normalize("NFD", chuoi)
    return "".join(c for c in chuoi if unicodedata.category(c) != "Mn").lower()


def doc_ngay(chuoi: str, mac_dinh: datetime) -> datetime:
    """Đọc ngày dạng dd/mm/yyyy."""
    try:
        return datetime.strptime(chuoi.strip(), "%d/%m/%Y")
    except Exception:
        return mac_dinh


def doc_ngay_api(chuoi):
    """Đọc ngày KiotViet trả về (VD 2026-03-15T10:20:30.123)."""
    if not chuoi:
        return None
    try:
        return datetime.fromisoformat(str(chuoi)[:19])
    except Exception:
        return None


# ---------------------------------------------------------------------------
# 1. KẾT NỐI API: lấy token, gọi có thử lại
# ---------------------------------------------------------------------------
_token = {"gia_tri": None}


class LoiDuLieu(Exception):
    """KiotViet trả lỗi 4xx (hàng đã xóa, phiếu không tồn tại...): bỏ qua, không thử lại."""


def lay_token() -> str:
    """Xin token truy cập bằng Client ID / Client Secret."""
    try:
        r = requests.post(URL_TOKEN, timeout=30, data={
            "scopes": "PublicApi.Access", "grant_type": "client_credentials",
            "client_id": CLIENT_ID, "client_secret": CLIENT_SECRET})
        r.raise_for_status()
        _token["gia_tri"] = r.json()["access_token"]
        ghi_log("✅ Lấy token thành công")
        return _token["gia_tri"]
    except Exception as e:
        ghi_log(f"❌ Không lấy được token: {e}. Kiểm tra lại Client ID/Secret trong file .env")
        sys.exit(1)


def goi_api(duong_dan: str, tham_so: dict | None = None) -> dict:
    """GET 1 trang. Tự chờ và thử lại khi bị giới hạn tốc độ gọi (429) hoặc lỗi máy chủ."""
    for lan in range(1, 7):
        try:
            r = requests.get(f"{URL_API}{duong_dan}", params=tham_so or {}, timeout=60, headers={
                "Retailer": RETAILER, "Authorization": f"Bearer {_token['gia_tri']}"})
            if r.status_code == 401:            # token hết hạn -> xin lại
                lay_token()
                continue
            if r.status_code == 429 or r.status_code >= 500:
                cho = 5 * lan
                ghi_log(f"⏳ {duong_dan}: mã {r.status_code}, chờ {cho} giây rồi thử lại (lần {lan})")
                time.sleep(cho)
                continue
            if 400 <= r.status_code < 500:      # lỗi dữ liệu (VD hàng đã xóa) -> không thử lại
                raise LoiDuLieu(f"{duong_dan}: mã {r.status_code} {r.text[:120]}")
            return r.json()
        except requests.RequestException as e:
            ghi_log(f"⚠️ {duong_dan}: lỗi mạng {e}, thử lại lần {lan}")
            time.sleep(3 * lan)
    raise RuntimeError(f"Gọi {duong_dan} thất bại sau 6 lần")


def lay_het_trang(duong_dan: str, tham_so: dict) -> list:
    """Duyệt hết các trang của 1 danh sách (không bỏ sót trang cuối)."""
    ket_qua, vi_tri = [], 0
    while True:
        p = dict(tham_so, pageSize=SO_DONG_MOI_TRANG, currentItem=vi_tri)
        du_lieu = goi_api(duong_dan, p)
        trang = du_lieu.get("data") or []
        ket_qua.extend(trang)
        tong = du_lieu.get("total", 0) or 0
        vi_tri += len(trang)
        if not trang or vi_tri >= tong:
            break
    return ket_qua


def chia_thang(tu: datetime, den: datetime):
    """Chia khoảng ngày thành từng tháng để mỗi lần gọi ít trang hơn."""
    dau = tu
    while dau <= den:
        cuoi_thang = (dau.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(seconds=1)
        yield dau, min(cuoi_thang, den)
        dau = cuoi_thang + timedelta(seconds=1)


def lay_theo_thang(duong_dan: str, ten: str, tu: datetime, den: datetime,
                   khoa_ngay: str, tham_so_them: dict, ten_tham_so_ngay=("fromPurchaseDate", "toPurchaseDate")) -> list:
    """Lấy danh sách chứng từ trong kỳ, từng tháng; lọc lại theo ngày ở phía máy anh cho chắc."""
    tat_ca = []
    for a, b in chia_thang(tu, den):
        p = dict(tham_so_them)
        p[ten_tham_so_ngay[0]] = a.strftime("%Y-%m-%dT%H:%M:%S")
        p[ten_tham_so_ngay[1]] = b.strftime("%Y-%m-%dT%H:%M:%S")
        try:
            trang = lay_het_trang(duong_dan, p)
        except Exception as e:
            ghi_log(f"❌ {ten} tháng {a:%m/%Y}: {e}")
            raise
        trong_ky = [x for x in trang if (d := doc_ngay_api(x.get(khoa_ngay))) and a <= d <= b]
        ghi_log(f"   {ten} {a:%m/%Y}: {len(trong_ky)} phiếu")
        tat_ca.extend(trong_ky)
    return tat_ca


# ---------------------------------------------------------------------------
# 2. HÀNG HÓA: đơn vị quy đổi, quy cách, tồn kho
# ---------------------------------------------------------------------------
MAU_QUY_CACH = re.compile(r"(\d+(?:[.,]\d+)?\s?(?:ml|lít|lit|l|kg|g|gr|gam|mg|liều|lieu|ds|viên|vien|gói|goi|ống|ong)\b)", re.I)


def lay_hang_hoa() -> dict:
    """Lấy toàn bộ danh mục hàng hóa (kèm tồn kho). Trả về {id: thông tin}."""
    ghi_log("📦 Đang lấy danh mục hàng hóa...")
    ds = lay_het_trang("/products", {"includeInventory": "true", "includeRemoveIds": "false"})
    ghi_log(f"✅ {len(ds)} mặt hàng")
    return {sp["id"]: sp for sp in ds if "id" in sp}


def bo_sung_hang(hang_hoa: dict, id_hang) -> dict | None:
    """Hàng không có trong danh sách (đã ngừng kinh doanh) -> gọi riêng theo id."""
    if id_hang in hang_hoa:
        return hang_hoa[id_hang]
    try:
        sp = goi_api(f"/products/{id_hang}")
        hang_hoa[id_hang] = sp
        return sp
    except Exception:
        hang_hoa[id_hang] = None
        return None


def quy_ve_don_vi_co_ban(hang_hoa: dict, id_hang):
    """Trả về (id hàng gốc, hệ số quy đổi). VD 1 Thùng = 40 Chai -> (id Chai, 40)."""
    sp = bo_sung_hang(hang_hoa, id_hang)
    if not sp:
        return id_hang, 1.0
    goc = sp.get("masterUnitId") or id_hang
    he_so = float(sp.get("conversionValue") or 1) or 1.0
    return goc, he_so


def quy_cach(sp: dict) -> str:
    """Quy cách = đơn vị tính + dung tích/khối lượng đọc từ tên + thuộc tính."""
    if not sp:
        return "[cần bổ sung]"
    phan = []
    if sp.get("unit"):
        phan.append(sp["unit"])
    m = MAU_QUY_CACH.search(sp.get("fullName") or sp.get("name") or "")
    if m:
        phan.append(m.group(1))
    for tt in sp.get("attributes") or []:
        if tt.get("attributeValue"):
            phan.append(str(tt["attributeValue"]))
    return " · ".join(dict.fromkeys(phan)) or "[cần bổ sung]"


def ton_kho(sp: dict) -> float:
    return sum(float(k.get("onHand") or 0) for k in (sp or {}).get("inventories") or [])


# ---------------------------------------------------------------------------
# 3. TÍNH TOÁN
# ---------------------------------------------------------------------------
def tien_dong(dong: dict) -> float:
    """Thành tiền 1 dòng hàng: ưu tiên subTotal, nếu không có thì SL x (giá - giảm giá)."""
    if dong.get("subTotal") is not None:
        return float(dong["subTotal"])
    sl = float(dong.get("quantity") or 0)
    return sl * (float(dong.get("price") or 0) - float(dong.get("discount") or 0))


def he_so_phan_bo(phieu: dict, cac_dong: list) -> float:
    """Phân bổ giảm giá cả phiếu vào từng dòng theo tỷ lệ (tổng phiếu / tổng các dòng)."""
    tong_dong = sum(tien_dong(d) for d in cac_dong)
    tong = float(phieu.get("total") or 0)
    if tong_dong > 0 and tong > 0:
        h = tong / tong_dong
        if 0.5 <= h <= 1.05:
            return h
    return 1.0


def la_ncc_can_tim(phieu: dict) -> bool:
    ten = bo_dau(f"{phieu.get('supplierName', '')} {phieu.get('supplierCode', '')}")
    return bo_dau(TU_KHOA_NCC) in ten


def chi_tiet(phieu: dict, khoa: str, duong_dan: str) -> list:
    """Lấy dòng hàng; nếu danh sách không kèm chi tiết thì gọi riêng phiếu đó."""
    if khoa in phieu and phieu[khoa] is not None:
        return phieu[khoa]
    try:
        return goi_api(f"{duong_dan}/{phieu['id']}").get(khoa) or []
    except Exception as e:
        ghi_log(f"⚠️ Không lấy được chi tiết {phieu.get('code')}: {e}")
        return []


def chay():
    FILE_NHAT_KY.write_text("", encoding="utf-8")
    if not (RETAILER and CLIENT_ID and CLIENT_SECRET):
        ghi_log("❌ Chưa điền đủ KIOTVIET_RETAILER / CLIENT_ID / CLIENT_SECRET trong file .env")
        sys.exit(1)

    hom_nay = datetime.now()
    tu = doc_ngay(os.getenv("TU_NGAY", ""), datetime(hom_nay.year, 1, 1))
    den = doc_ngay(os.getenv("DEN_NGAY", ""), hom_nay).replace(hour=23, minute=59, second=59)
    tu_nam_truoc, den_nam_truoc = tu.replace(year=tu.year - 1), den.replace(year=den.year - 1)
    ghi_log(f"▶ Bắt đầu: NCC chứa '{TU_KHOA_NCC}', kỳ {tu:%d/%m/%Y} – {den:%d/%m/%Y}, tất cả chi nhánh")

    lay_token()
    hang_hoa = lay_hang_hoa()

    # 3.1 Phiếu nhập: kỳ này + cùng kỳ năm trước (để so sánh và để nhận diện đủ mặt hàng Viavet)
    ghi_log("🚚 Đang lấy phiếu nhập kỳ này...")
    pn_nay = lay_theo_thang("/purchaseorders", "Nhập", tu, den, "purchaseDate", {"includePayment": "true"})
    ghi_log("🚚 Đang lấy phiếu nhập cùng kỳ năm trước...")
    pn_truoc = lay_theo_thang("/purchaseorders", "Nhập", tu_nam_truoc, den_nam_truoc, "purchaseDate", {"includePayment": "true"})

    trang_thai_pn = Counter((p.get("status"), p.get("statusValue")) for p in pn_nay)
    ghi_log(f"   Trạng thái phiếu nhập (mã, tên): {dict(trang_thai_pn)} – đang tính mã {TRANG_THAI_PHIEU_NHAP}")
    ten_ncc_khop = Counter(p.get("supplierName") for p in pn_nay + pn_truoc if la_ncc_can_tim(p))
    ghi_log(f"   NCC khớp từ khóa: {dict(ten_ncc_khop)}")
    if not ten_ncc_khop:
        ghi_log("❌ Không thấy NCC nào khớp từ khóa. Sửa NCC_TU_KHOA trong .env rồi chạy lại.")
        sys.exit(1)

    hang = defaultdict(lambda: defaultdict(float))      # thống kê theo mặt hàng gốc
    gia_nhap_theo_ngay = defaultdict(list)               # để xem giá nhập tăng/giảm trong năm
    ncc_khac = defaultdict(set)
    tong = defaultdict(float)
    theo_thang = defaultdict(float)
    ma_hang_viavet = set()

    for nam, ds_pn in (("nay", pn_nay), ("truoc", pn_truoc)):
        for pn in ds_pn:
            if pn.get("status") not in TRANG_THAI_PHIEU_NHAP:
                continue
            la_viavet = la_ncc_can_tim(pn)
            if nam == "nay":
                tong["nhap_tat_ca_ncc"] += float(pn.get("total") or 0)
            if not la_viavet:
                if nam == "nay":
                    for d in chi_tiet(pn, "purchaseOrderDetails", "/purchaseorders"):
                        goc, _ = quy_ve_don_vi_co_ban(hang_hoa, d.get("productId"))
                        ncc_khac[goc].add(pn.get("supplierName") or "?")
                continue
            dong = chi_tiet(pn, "purchaseOrderDetails", "/purchaseorders")
            h = he_so_phan_bo(pn, dong)
            ngay = doc_ngay_api(pn.get("purchaseDate"))
            if nam == "nay":
                tong["nhap_viavet"] += float(pn.get("total") or 0)
                tong["da_tra_viavet"] += float(pn.get("totalPayment") or 0)
                tong["so_phieu_nhap"] += 1
                theo_thang[f"{ngay:%m/%Y}"] += float(pn.get("total") or 0)
            else:
                tong["nhap_viavet_nam_truoc"] += float(pn.get("total") or 0)
            for d in dong:
                goc, he_so = quy_ve_don_vi_co_ban(hang_hoa, d.get("productId"))
                ma_hang_viavet.add(goc)
                sl = float(d.get("quantity") or 0) * he_so
                tien = tien_dong(d) * h
                hang[goc][f"sl_nhap_{nam}"] += sl
                hang[goc][f"tien_nhap_{nam}"] += tien
                if nam == "nay" and sl > 0:
                    hang[goc]["so_lan_nhap"] += 1
                    if tien / sl >= 1:                      # dòng có giá
                        gia_nhap_theo_ngay[goc].append((ngay, tien / sl))
                    else:                                   # giá 0 = hàng tặng kèm
                        hang[goc]["sl_tang"] += sl
    ghi_log(f"✅ {len(ma_hang_viavet)} mặt hàng Viavet (gom về đơn vị cơ bản)")

    # 3.2 Hóa đơn bán ra
    ghi_log("🧾 Đang lấy hóa đơn bán hàng (bước lâu nhất)...")
    hoa_don = lay_theo_thang("/invoices", "Hóa đơn", tu, den, "purchaseDate", {"includePayment": "false"})
    ghi_log(f"   Trạng thái hóa đơn: {dict(Counter((x.get('status'), x.get('statusValue')) for x in hoa_don))} – đang tính mã {TRANG_THAI_HOA_DON}")
    for hd in hoa_don:
        if hd.get("status") not in TRANG_THAI_HOA_DON:
            continue
        tong["doanh_thu_tat_ca"] += float(hd.get("total") or 0)
        dong = chi_tiet(hd, "invoiceDetails", "/invoices")
        h = he_so_phan_bo(hd, dong)
        da_dem = set()
        for d in dong:
            goc, he_so = quy_ve_don_vi_co_ban(hang_hoa, d.get("productId"))
            if goc not in ma_hang_viavet:
                continue
            hang[goc]["sl_ban"] += float(d.get("quantity") or 0) * he_so
            hang[goc]["doanh_thu"] += tien_dong(d) * h
            if goc not in da_dem:
                hang[goc]["so_hoa_don"] += 1
                da_dem.add(goc)

    # 3.3 Trả hàng bán (trừ ra) – nếu API không trả được thì ghi chú, không dừng
    try:
        ghi_log("↩️ Đang lấy phiếu trả hàng bán...")
        tra = lay_theo_thang("/returns", "Trả hàng", tu, den, "returnDate", {},
                             ten_tham_so_ngay=("fromReturnDate", "toReturnDate"))
        for pt in tra:
            if "huy" in bo_dau(str(pt.get("statusValue"))):
                continue
            for d in chi_tiet(pt, "returnDetails", "/returns"):
                goc, he_so = quy_ve_don_vi_co_ban(hang_hoa, d.get("productId"))
                if goc in ma_hang_viavet:
                    sl = float(d.get("quantity") or 0)
                    hang[goc]["sl_ban"] -= sl * he_so
                    hang[goc]["doanh_thu"] -= sl * float(d.get("price") or 0)
        tong["da_tru_tra_hang"] = 1
    except Exception as e:
        ghi_log(f"⚠️ Chưa trừ được trả hàng bán: {e}")

    # 3.4 Gom thành bảng
    bang = []
    for goc in ma_hang_viavet:
        sp = bo_sung_hang(hang_hoa, goc) or {}
        s = hang[goc]
        gia_nhap = sorted(gia_nhap_theo_ngay.get(goc, []), key=lambda x: x[0])
        gnhap_tb = s["tien_nhap_nay"] / s["sl_nhap_nay"] if s["sl_nhap_nay"] else None
        gban_tb = s["doanh_thu"] / s["sl_ban"] if s["sl_ban"] else None
        bang.append({
            "ma": sp.get("code") or str(goc),
            "ten": sp.get("fullName") or sp.get("name") or f"[mã {goc}]",
            "quy_cach": quy_cach(sp),
            "dvt": sp.get("unit") or "",
            "sl_ban": round(s["sl_ban"], 2), "doanh_thu": round(s["doanh_thu"]),
            "so_hoa_don": int(s["so_hoa_don"]),
            "sl_nhap": round(s["sl_nhap_nay"], 2), "tien_nhap": round(s["tien_nhap_nay"]),
            "so_lan_nhap": int(s["so_lan_nhap"]),
            "sl_nhap_nam_truoc": round(s["sl_nhap_truoc"], 2), "tien_nhap_nam_truoc": round(s["tien_nhap_truoc"]),
            "gia_nhap_tb": round(gnhap_tb) if gnhap_tb else None,
            "gia_ban_tb": round(gban_tb) if gban_tb else None,
            "bien_ln": round((gban_tb - gnhap_tb) / gban_tb * 100, 1) if gnhap_tb and gban_tb else None,
            "gia_nhap_dau": round(gia_nhap[0][1]) if gia_nhap else None,
            "gia_nhap_cuoi": round(gia_nhap[-1][1]) if gia_nhap else None,
            "sl_tang": round(s["sl_tang"], 2),
            "ton_kho": round(ton_kho(sp), 2),
            "ncc_khac": sorted(ncc_khac.get(goc, set())),
        })

    ket_qua = {
        "thoi_diem": f"{datetime.now():%H:%M ngày %d/%m/%Y}",
        "tu_ngay": f"{tu:%d/%m/%Y}", "den_ngay": f"{den:%d/%m/%Y}",
        "tu_ngay_truoc": f"{tu_nam_truoc:%d/%m/%Y}", "den_ngay_truoc": f"{den_nam_truoc:%d/%m/%Y}",
        "ten_ncc": ", ".join(k for k in ten_ncc_khop if k),
        "tong": {k: round(v) for k, v in tong.items()},
        "nhap_theo_thang": dict(theo_thang),
        "hang": bang,
        "thong_tin_anh": doc_thong_tin_anh(),
    }
    ghi_file(ket_qua)


# ---------------------------------------------------------------------------
# 4. GHI KẾT QUẢ: JSON, Excel, Web
# ---------------------------------------------------------------------------
def doc_thong_tin_anh() -> dict:
    """Đọc thong_tin_dam_phan.json (chiết khấu, công nợ, giá hãng khác, mục tiêu) anh tự điền."""
    f = THU_MUC / "thong_tin_dam_phan.json"
    try:
        return json.loads(f.read_text(encoding="utf-8"))
    except Exception as e:
        ghi_log(f"⚠️ Không đọc được {f.name}: {e} – phần thông tin của anh sẽ để [cần bổ sung]")
        return {}


def ghi_file(kq: dict) -> None:
    # JSON
    (THU_MUC_KQ / "viavet_2026.json").write_text(json.dumps(kq, ensure_ascii=False, indent=1), encoding="utf-8")
    ghi_log("✅ Đã ghi viavet_2026.json")

    # Excel
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Font
        wb = Workbook()
        ws = wb.active
        ws.title = "Viavet"
        cot = [("ma", "Mã hàng"), ("ten", "Tên hàng"), ("quy_cach", "Quy cách"), ("sl_ban", "SL bán"),
               ("doanh_thu", "Doanh thu bán (VNĐ)"), ("so_hoa_don", "Số hóa đơn"), ("sl_nhap", "SL nhập"),
               ("tien_nhap", "Tiền nhập (VNĐ)"), ("so_lan_nhap", "Số lần nhập"), ("sl_nhap_nam_truoc", "SL nhập cùng kỳ năm trước"),
               ("tien_nhap_nam_truoc", "Tiền nhập cùng kỳ năm trước"), ("gia_nhap_tb", "Giá nhập TB"),
               ("gia_ban_tb", "Giá bán TB"), ("bien_ln", "Biên LN gộp %"), ("gia_nhap_dau", "Giá nhập lần đầu kỳ"),
               ("gia_nhap_cuoi", "Giá nhập lần cuối kỳ"), ("sl_tang", "SL hàng tặng (giá 0)"), ("ton_kho", "Tồn kho thực tế"), ("ncc_khac", "Cũng nhập từ NCC khác")]
        ws.append([c[1] for c in cot])
        for h in sorted(kq["hang"], key=lambda x: -x["doanh_thu"]):
            ws.append([", ".join(h[k]) if k == "ncc_khac" else h[k] for k, _ in cot])
        for c in ws[1]:
            c.font = Font(bold=True)
        wb.save(THU_MUC_KQ / "viavet_2026.xlsx")
        ghi_log("✅ Đã ghi viavet_2026.xlsx")
    except Exception as e:
        ghi_log(f"⚠️ Không ghi được Excel: {e}")

    # Web
    try:
        mau = (THU_MUC / "mau_web.html").read_text(encoding="utf-8")
        du_lieu = json.dumps(kq, ensure_ascii=False).replace("</", "<\\/")
        (THU_MUC_KQ / "viavet_dam_phan.html").write_text(mau.replace("/*__DU_LIEU__*/null", du_lieu), encoding="utf-8")
        ghi_log(f"✅ Đã tạo web: {THU_MUC_KQ / 'viavet_dam_phan.html'}")
    except Exception as e:
        ghi_log(f"❌ Không tạo được web: {e}")


if __name__ == "__main__":
    try:
        chay()
        ghi_log("🎉 XONG. Mở file ket_qua/viavet_dam_phan.html bằng Chrome.")
    except SystemExit:
        raise
    except Exception as e:
        ghi_log(f"❌ Lỗi không mong muốn: {e}. Gửi file ket_qua/nhat_ky.txt cho em.")
        sys.exit(1)
