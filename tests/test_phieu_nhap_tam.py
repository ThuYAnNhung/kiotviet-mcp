"""Test công cụ tao_phieu_nhap_tam. Giả lập KiotViet, không gọi thật."""
from datetime import date, timedelta

import pytest

import main

HOM_NAY = date.today()
NCC = {"id": 45, "code": "NCC000045", "name": "Công ty Hanvet", "debt": -416_642_205}
SP = {
    "SP000714": {"code": "SP000714", "fullName": "Hantox 200 50ml", "unit": "Lọ 50ml"},
    "8935119902322": {"code": "8935119902322", "fullName": "Hantox Shampoo 200ml", "unit": "Lọ"},
    "SP000907": {"code": "SP000907", "fullName": "HANVET HANTOX 200 - 1 Lít", "unit": "Chai 1 lít"},
    "SP002448": {"code": "SP002448", "fullName": "Vaccine Hanvet Dịch tả vịt 1.000 liều", "unit": "Lọ"},
}
DA_NHAP = [
    {"id": 2, "code": "PN004102", "supplierId": 45, "status": 3, "purchaseDate": (HOM_NAY - timedelta(days=10)).isoformat(),
     "purchaseOrderDetails": [{"productCode": "SP000907", "price": 290000, "discount": 0},
                              {"productCode": "SP000714", "price": 17700, "discount": 0}]},
    {"id": 1, "code": "PN003814", "supplierId": 45, "status": 3, "purchaseDate": (HOM_NAY - timedelta(days=60)).isoformat(),
     "purchaseOrderDetails": [{"productCode": "8935119902322", "price": 27300},
                              {"productCode": "SP002448", "price": 45000},
                              {"productCode": "SP000714", "price": 17500}]},  # giá cũ hơn, không được dùng
]
HANG = "SP000714 | 450 | 17.700\n8935119902322 | 20 | 27.300\nSP000907 | 24 | 290.000\nSP002448 | 50 | 45.000"


@pytest.fixture
def kv(monkeypatch):
    st = {"post": [], "tam": []}

    def get(duong_dan, params=None):
        params = params or {}
        if duong_dan == "/suppliers":
            return {"data": [NCC]}
        if duong_dan == "/branches":
            return {"data": [{"id": 7, "branchName": "Tô Hiệu"}, {"id": 8, "branchName": "Kho 21 Tô Hiệu"}]}
        if duong_dan.startswith("/products/code/"):
            return SP.get(duong_dan.rsplit("/", 1)[1])
        if duong_dan == "/purchaseorders":
            if params.get("currentItem"):
                return {"data": []}
            return {"data": DA_NHAP if params["status"] == 3 else st["tam"]}
        if duong_dan == "/purchaseorders/99":
            b = st["post"][-1]
            return {"id": 99, "code": "PN004400", "status": 1, "statusValue": "Phiếu tạm", "branchName": "Tô Hiệu",
                    "supplierName": "Công ty Hanvet", "total": sum(d["quantity"] * d["price"] for d in b["purchaseOrderDetails"]),
                    "purchaseOrderDetails": b["purchaseOrderDetails"]}
        raise AssertionError(duong_dan)

    def post(duong_dan, body):
        assert duong_dan == "/purchaseorders"
        st["post"].append(body)
        return {"id": 99, "code": "PN004400"}

    monkeypatch.setattr(main, "goi_api", get)
    monkeypatch.setattr(main, "goi_api_post", post)
    return st


def test_xem_truoc_khong_gui(kv):
    kq = main.tao_phieu_nhap_tam("NCC000045", HANG, 17_721_000)
    assert "XEM TRƯỚC" in kq and not kv["post"]
    assert kq.count("Khớp") == 4 and "17,721,000" in kq


def test_tao_phieu_tam(kv):
    kq = main.tao_phieu_nhap_tam("NCC000045", HANG, 17_721_000, ghi_chu="Bảng kê Hanvet 13/12", xac_nhan=True)
    b = kv["post"][0]
    assert b["isDraft"] is True and b["branchId"] == 7 and b["supplier"]["code"] == "NCC000045"
    assert [(d["productCode"], d["quantity"], d["price"]) for d in b["purchaseOrderDetails"]] == [
        ("SP000714", 450, 17700), ("8935119902322", 20, 27300), ("SP000907", 24, 290000), ("SP002448", 50, 45000)]
    assert "ĐÃ LƯU TẠM phiếu nhập PN004400" in kq and "✅ phiếu tạm" in kq and "⚠️" not in kq


def test_lech_tong_dung(kv):
    kq = main.tao_phieu_nhap_tam("NCC000045", HANG, 17_720_000, xac_nhan=True)
    assert kq.startswith("⛔") and not kv["post"]


def test_lech_gia_dung(kv):
    hang = HANG.replace("17.700", "18.000")
    kq = main.tao_phieu_nhap_tam("NCC000045", hang, 17_856_000, xac_nhan=True)
    assert "LỆCH GIÁ" in kq.upper() or "lệch giá" in kq
    assert "giá cũ 17,700 → giá mới 18,000" in kq and not kv["post"]
    kq = main.tao_phieu_nhap_tam("NCC000045", hang, 17_856_000, xac_nhan=True, chap_nhan_gia_moi=True)
    assert kv["post"]


def test_chong_trung(kv):
    kv["tam"] = [{"code": "PN004399", "supplierId": 45, "status": 1, "total": 17_721_000,
                  "purchaseDate": HOM_NAY.isoformat()}]
    kq = main.tao_phieu_nhap_tam("NCC000045", HANG, 17_721_000, xac_nhan=True)
    assert "PN004399" in kq and not kv["post"]


def test_sai_mau_va_ma_khong_co(kv):
    assert main.tao_phieu_nhap_tam("NCC000045", "SP000714 450 17700", 1).startswith("⛔")
    assert "SPXXX" in main.tao_phieu_nhap_tam("NCC000045", "SPXXX | 1 | 1000", 1000)
    assert "lặp" in main.tao_phieu_nhap_tam("NCC000045", "SP000714|1|1\nsp000714|1|1", 2)


def test_doc_so_tien():
    assert main.doc_so_tien("17.700") == 17700
    assert main.doc_so_tien("290,000") == 290000
    assert main.doc_so_tien("20541.18") == 20541.18
    assert main.doc_so_tien("450") == 450
