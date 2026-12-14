"""Test 2 công cụ chỉ đọc: công nợ NCC và hàng lãi mỏng. Không gọi KiotViet thật (giả lập goi_api).

Chạy: pip install -r requirements.txt pytest && pytest -q
"""
import ast
import asyncio
from datetime import date, timedelta
from pathlib import Path

import pytest

import main

HOM_NAY = date.today()


def ngay(truoc: int) -> str:
    return (HOM_NAY - timedelta(days=truoc)).isoformat() + "T08:00:00"


NCC = [
    {"id": 1, "code": "NCC001", "name": "Công ty Thuốc A", "contactNumber": "0901111111", "debt": -15_000_000,
     "totalInvoiced": 90_000_000},
    {"id": 2, "code": "NCC002", "name": "Công ty B", "contactNumber": "0902222222", "debt": 4_000_000},
    {"id": 3, "code": "NCC003", "name": "Công ty C", "contactNumber": "", "debt": 0},
]

PHIEU_NHAP = [
    # NCC001: 2 phiếu còn nợ 10tr + 3tr = 13tr, KiotViet báo 15tr → chênh 2tr
    {"code": "PN0001", "supplierId": 1, "supplierCode": "NCC001", "status": 3, "purchaseDate": ngay(40),
     "total": 10_000_000, "totalPayment": 0},
    {"code": "PN0002", "supplierId": 1, "supplierCode": "NCC001", "status": 3, "purchaseDate": ngay(10),
     "total": 5_000_000, "payments": [{"amount": 2_000_000, "status": 0}]},
    {"code": "PN0003", "supplierId": 1, "supplierCode": "NCC001", "status": 3, "purchaseDate": ngay(5),
     "total": 7_000_000, "totalPayment": 7_000_000},  # đã trả đủ
    {"code": "PN0004", "supplierId": 1, "supplierCode": "NCC001", "status": 4, "purchaseDate": ngay(3),
     "total": 9_000_000, "totalPayment": 0},  # đã huỷ
    {"code": "PN0005", "supplierId": 2, "supplierCode": "NCC002", "status": 3, "purchaseDate": ngay(3),
     "total": 4_000_000, "totalPayment": 0},  # NCC khác
]


def sp(code, name, base, costs, sach_gia=(), nhom="Kháng sinh"):
    return {"code": code, "name": name, "fullName": name, "basePrice": base, "categoryName": nhom,
            "inventories": [{"branchName": "Tô Hiệu", "cost": c, "onHand": t} for c, t in costs],
            "priceBooks": [{"priceBookName": n, "price": p, "isActive": True} for n, p in sach_gia]}


SAN_PHAM = [
    sp("SP01", "Amox lãi tốt", 120_000, [(80_000, 10)], [("Giá sỉ", 100_000)]),          # biên sỉ 20%
    sp("SP02", "Amox lãi mỏng", 110_000, [(95_000, 10)], [("Giá sỉ", 100_000)]),         # biên sỉ 5%
    sp("SP03", "Enro lỗ", 110_000, [(105_000, 5)], [("Bảng giá sỉ đại lý", 100_000)]),  # lỗ
    sp("SP04", "Men vốn sai", 200_000, [(10_000, 5)], [("Giá sỉ", 150_000)], nhom="Men"),  # vốn < 30%
    sp("SP05", "Sát trùng chưa vốn", 50_000, [(0, 0)], nhom="Sát trùng"),
    sp("SP06", "Vitamin lệch kho", 100_000, [(60_000, 0), (85_000, 0)], [("Giá lẻ", 130_000)], nhom="Vitamin"),
]


@pytest.fixture
def api(monkeypatch):
    goi = []

    def gia_lap(duong_dan, params=None):
        params = params or {}
        goi.append((duong_dan, dict(params)))
        if duong_dan == "/suppliers":
            if "name" in params:
                ds = [n for n in NCC if params["name"].lower() in n["name"].lower()]
            elif "code" in params:
                ds = [n for n in NCC if n["code"] == params["code"]]
            elif "contactNumber" in params:
                ds = [n for n in NCC if n["contactNumber"] == params["contactNumber"]]
            else:
                ds = NCC if params.get("currentItem", 0) == 0 else []
            return {"data": ds}
        if duong_dan == "/purchaseorders":
            return {"data": PHIEU_NHAP if params.get("currentItem", 0) == 0 else []}
        if duong_dan == "/products":
            if params.get("currentItem", 0):
                return {"data": []}
            ten = params.get("name", "").lower()
            return {"data": [s for s in SAN_PHAM if ten in s["name"].lower()]}
        if duong_dan.startswith("/products/code/"):
            return None
        raise AssertionError(f"Gọi API không mong đợi: {duong_dan}")

    monkeypatch.setattr(main, "goi_api", gia_lap)
    main._ds_sp_cache.clear()
    return goi


# ---------- Công nợ NCC ----------

def test_danh_sach_ncc_dang_no(api):
    kq = main.cong_no_nha_cung_cap("")
    assert "2 NCC: 19,000,000 VNĐ" in kq
    assert kq.index("NCC001") < kq.index("NCC002")  # nợ nhiều lên đầu
    assert "NCC003" not in kq  # không nợ thì không hiện
    assert "| Mã NCC | Tên NCC | SĐT | Nợ cần trả (VNĐ) |" in kq


def test_chi_tiet_ncc_phieu_chua_tra_va_doi_chieu(api):
    kq = main.cong_no_nha_cung_cap("Thuốc A")
    assert "Nợ cần trả NCC (KiotViet): 15,000,000 VNĐ" in kq  # debt âm → trị tuyệt đối
    assert "PN0001" in kq and "PN0002" in kq
    assert "PN0003" not in kq  # đã trả đủ
    assert "PN0004" not in kq  # đã huỷ
    assert "PN0005" not in kq  # NCC khác
    assert kq.index("PN0001") < kq.index("PN0002")  # cũ nhất lên đầu
    assert "| PN0002 |" in kq and "| 5,000,000 | 2,000,000 | 3,000,000 | [cần bổ sung] |" in kq
    assert "| 15,000,000 | 13,000,000 | 2,000,000 | ⚠️ |" in kq  # Chênh lệch + Cảnh báo


def test_ncc_khop_khong_canh_bao(api):
    kq = main.cong_no_nha_cung_cap("NCC002")  # không khớp tên → tìm theo mã
    assert "| 4,000,000 | 4,000,000 | 0 |  |" in kq


def test_ncc_tim_theo_sdt_va_khong_thay(api):
    assert "NCC002" in main.cong_no_nha_cung_cap("0902.222.222")
    assert "Không tìm thấy nhà cung cấp" in main.cong_no_nha_cung_cap("Không có")


def test_ncc_loi_kiotviet(monkeypatch):
    def loi(*a, **k):
        raise main.LoiKiotViet("Không lấy được token xác thực KiotViet")
    monkeypatch.setattr(main, "goi_api", loi)
    assert main.cong_no_nha_cung_cap("A").startswith("Lỗi: Không lấy được token")


# ---------- Hàng lãi mỏng ----------

def dong_cua(kq, ma):
    return next(d for d in kq.splitlines() if d.startswith(f"| {ma} |"))


def test_bang_lai_mong_dung_cot(api):
    kq = main.hang_lai_mong()
    assert "| Mã | Tên hàng | Giá nhập | Giá sỉ | Giá lẻ | Biên độ lợi nhuận sỉ | Biên độ lợi nhuận lẻ | Cảnh báo |" in kq
    assert "6 mã, 5 mã có cảnh báo" in kq
    assert "SP01" not in kq  # lãi tốt, không cảnh báo
    assert dong_cua(kq, "SP02") == ("| SP02 | Amox lãi mỏng | 95,000 | 100,000 | 110,000 | 5.0% | 13.6% "
                                    "| ⚠️ lãi mỏng (< 10%) |")
    assert "LỖ: vốn cao hơn giá sỉ" in dong_cua(kq, "SP03")
    assert "giá vốn thấp bất thường" in dong_cua(kq, "SP04")
    assert "chưa có giá vốn" in dong_cua(kq, "SP05")
    d6 = dong_cua(kq, "SP06")
    assert "giá vốn 2 kho lệch nhau" in d6
    assert "| 85,000 | 100,000 | 130,000 |" in d6  # hết tồn → lấy vốn lớn nhất; giá chung = sỉ khi có bảng lẻ
    assert kq.index("SP03") < kq.index("SP02")  # biên thấp nhất (lỗ) lên đầu


def test_lai_mong_hien_tat_ca_va_loc_nhom(api):
    kq = main.hang_lai_mong("amox", chi_hien_canh_bao=False)
    assert "SP01" in kq and "SP02" in kq
    kq = main.hang_lai_mong("", nhom_hang="men")
    assert "SP04" in kq and "SP02" not in kq


def test_lai_mong_doi_nguong(api):
    kq = main.hang_lai_mong("amox", bien_toi_thieu=25)
    assert "SP01" in kq and "lãi mỏng (< 25%)" in dong_cua(kq, "SP01")


def test_khong_tim_thay_sp(api):
    assert "Không tìm thấy sản phẩm 'xyz'" in main.hang_lai_mong("xyz")


def test_gia_chung_khi_khong_co_bang_gia(monkeypatch):
    s = sp("X", "X", 100_000, [(90_000, 1)])
    monkeypatch.setattr(main, "GIA_CHUNG_LA", "si")
    assert main.gia_si_le(s) == (100_000, None)
    monkeypatch.setattr(main, "GIA_CHUNG_LA", "le")
    assert main.gia_si_le(s) == (None, 100_000)


def test_nhan_dien_bang_gia():
    assert main.loai_bang_gia("Giá sỉ") == "si"
    assert main.loai_bang_gia("BẢNG GIÁ SỈ ĐẠI LÝ") == "si"
    assert main.loai_bang_gia("Giá bán lẻ") == "le"
    assert main.loai_bang_gia("Khuyến mãi Tết") is None


# ---------- An toàn: chỉ đọc, đã đăng ký công cụ ----------

def test_cong_cu_da_dang_ky():
    ten = {t.name for t in asyncio.run(main.mcp.list_tools())}
    assert {"cong_no_nha_cung_cap", "hang_lai_mong"} <= ten


def test_server_chi_doc_kiotviet():
    """Ghi KiotViet chỉ ở 2 chỗ anh An duyệt 14/12/2026: tao_phieu_nhap_tam (POST /purchaseorders, phiếu tạm) và
    hoan_thanh_phieu_nhap (PUT /purchaseorders/{id}). Không DELETE/PATCH. POST khác chỉ để xin token."""
    cay = ast.parse(Path(main.__file__).read_text(encoding="utf-8"))
    ham = {n.name: n for n in ast.walk(cay) if isinstance(n, ast.FunctionDef)}
    for ten, fn in ham.items():
        for nut in ast.walk(fn):
            if isinstance(nut, ast.Call) and isinstance(nut.func, ast.Attribute) \
                    and isinstance(nut.func.value, ast.Name) and nut.func.value.id == "requests":
                assert nut.func.attr in ("get", "post", "put"), nut.func.attr
                if nut.func.attr == "put":
                    assert ten == "_goi_ghi"
                if nut.func.attr == "post":
                    if ten == "_goi_ghi":
                        assert ast.unparse(nut.args[0]) == "f'{API_URL}{duong_dan}'"
                    else:
                        assert ten == "get_access_token" and ast.unparse(nut.args[0]) == "TOKEN_URL"
            if isinstance(nut, ast.Call) and isinstance(nut.func, ast.Name):
                if nut.func.id == "_goi_ghi":
                    assert ten in ("goi_api_post", "goi_api_put"), ten
                if nut.func.id == "goi_api_post":
                    assert ten == "tao_phieu_nhap_tam", ten
                    assert ast.unparse(nut.args[0]) == "'/purchaseorders'"
                if nut.func.id == "goi_api_put":
                    assert ten == "hoan_thanh_phieu_nhap", ten
                    assert ast.unparse(nut.args[0]) == "f\"/purchaseorders/{pn['id']}\""
    assert "'isDraft': True" in ast.unparse(ham["tao_phieu_nhap_tam"])


def test_mac_dinh_khong_co_cong_cu_ghi():
    ghi = sorted(t.name for t in asyncio.run(main.mcp.list_tools()) if not t.annotations.readOnlyHint)
    assert ghi == []  # công tắc MCP_CONG_CU_GHI mặc định tắt (bật: xem test_khoa_va_cong_tac.py)


def test_in_mau(api, capsys):
    """In mẫu kết quả để soát mắt: pytest -s -k in_mau"""
    print(main.cong_no_nha_cung_cap("Thuốc A"))
    print(main.hang_lai_mong())
