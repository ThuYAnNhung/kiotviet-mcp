"""Test hoan_thanh_phieu_nhap. Giả lập KiotViet (có thể giả lập KiotViet giữ hoặc không giữ lô)."""
import copy
from datetime import date, timedelta

import pytest

import main

HOM_NAY = date.today()
HSD_XA = (HOM_NAY + timedelta(days=1000)).isoformat() + "T00:00:00"
HSD_GAN = (HOM_NAY + timedelta(days=400)).isoformat() + "T00:00:00"

PHIEU_TAM = {"id": 99, "code": "PN004400", "status": 1, "statusValue": "Phiếu tạm", "branchId": 7,
             "branchName": "Tô Hiệu", "supplierCode": "NCC000045", "supplierName": "Công ty Hanvet",
             "purchaseDate": HOM_NAY.isoformat() + "T10:00:00", "total": 10_215_000,
             "purchaseOrderDetails": [
                 {"productCode": "SP000714", "productName": "Hantox 200 50ml", "quantity": 450, "price": 17700, "discount": "0"},
                 {"productCode": "SP000907", "productName": "Hantox 200 1 lít", "quantity": 8, "price": 280000, "discount": "0"},
             ]}
SP = {"SP000714": {"code": "SP000714", "isBatchExpireControl": True,
                   "productBatchExpires": [{"batchName": "2026", "expireDate": HSD_GAN, "onHand": 10},
                                           {"batchName": "2027", "expireDate": HSD_XA, "onHand": 5},
                                           {"batchName": "gửi công ty", "expireDate": HSD_XA, "onHand": 50}]},
      "SP000907": {"code": "SP000907", "isBatchExpireControl": False}}
DA_NHAP = [{"id": 50, "code": "PN004300", "status": 3, "purchaseOrderDetails": [
    {"productCode": "SP000714", "productBatchExpire": {"batchName": "2026", "expireDate": HSD_GAN}}]}]


@pytest.fixture
def kv(monkeypatch):
    st = {"phieu": copy.deepcopy(PHIEU_TAM), "put": [], "giu_lo": True}

    def get(duong_dan, params=None):
        params = params or {}
        if duong_dan == "/purchaseorders":
            if params.get("currentItem"):
                return {"data": []}
            if params.get("status") == 3:
                return {"data": DA_NHAP}
            return {"data": [st["phieu"]]}
        if duong_dan == "/purchaseorders/99":
            return copy.deepcopy(st["phieu"])
        if duong_dan.startswith("/products/code/"):
            return SP.get(duong_dan.rsplit("/", 1)[1])
        raise AssertionError(duong_dan)

    def put(duong_dan, body):
        assert duong_dan == "/purchaseorders/99"
        st["put"].append(copy.deepcopy(body))
        p = st["phieu"]
        for c, b in zip(p["purchaseOrderDetails"], body["purchaseOrderDetails"]):
            if st["giu_lo"] and b.get("productBatchExpire"):
                c["productBatchExpire"] = b["productBatchExpire"]
        if not body["isDraft"]:
            p["status"], p["statusValue"] = 3, "Đã nhập hàng"
        return {"id": 99}

    monkeypatch.setattr(main, "goi_api", get)
    monkeypatch.setattr(main, "goi_api_put", put)
    return st


def test_xem_truoc_lo_gan_nhat(kv):
    kq = main.hoan_thanh_phieu_nhap("PN004400")
    assert "XEM TRƯỚC" in kq and not kv["put"]
    assert "| 2026 |" in kq and "PN004300" in kq and "không quản lý lô" in kq


def test_lo_han_lau_nhat_bo_lo_gui(kv):
    kq = main.hoan_thanh_phieu_nhap("PN004400", cach_chon_lo="han_lau_nhat")
    assert "| 2027 |" in kq and "gửi công ty" not in kq


def test_lo_anh_gui_uu_tien(kv):
    kq = main.hoan_thanh_phieu_nhap("pn004400", lo_han="SP000714 | L2612 | 09/2029")
    assert "| L2612 | 30/09/2029 | anh gửi |" in kq


def test_hoan_thanh(kv):
    kq = main.hoan_thanh_phieu_nhap("PN004400", lo_han="SP000714 | L2612 | 14/09/2029", xac_nhan=True)
    assert [b["isDraft"] for b in kv["put"]] == [True, False]
    ct = kv["put"][0]["purchaseOrderDetails"]
    assert ct[0]["productBatchExpire"] == {"batchName": "L2612", "expireDate": "2029-09-14T00:00:00"}
    assert "batches" not in ct[1] and ct[1]["quantity"] == 8 and ct[1]["price"] == 280000
    assert "ĐÃ HOÀN THÀNH phiếu nhập PN004400" in kq and "⚠️" not in kq


def test_kiotviet_khong_giu_lo_thi_dung(kv):
    kv["giu_lo"] = False
    kq = main.hoan_thanh_phieu_nhap("PN004400", xac_nhan=True)
    assert "CHƯA HOÀN THÀNH" in kq
    assert [b["isDraft"] for b in kv["put"]] == [True]   # không gửi lệnh hoàn thành
    assert kv["phieu"]["status"] == 1


def test_phieu_da_hoan_thanh_khong_dung(kv):
    kv["phieu"]["status"] = 3
    assert main.hoan_thanh_phieu_nhap("PN004400", xac_nhan=True).startswith("⛔") and not kv["put"]


def test_thieu_lo_thi_dung(kv, monkeypatch):
    monkeypatch.setattr(main, "lo_goi_y", lambda ma, cach: None)
    kq = main.hoan_thanh_phieu_nhap("PN004400", xac_nhan=True)
    assert "chưa có lô" in kq and not kv["put"]


def test_lo_het_han_va_ma_la(kv):
    assert "hết hạn" in main.hoan_thanh_phieu_nhap("PN004400", lo_han="SP000714 | X | 01/01/2020", xac_nhan=True)
    assert "không có trong phiếu" in main.hoan_thanh_phieu_nhap("PN004400", lo_han="SP999 | X | 01/01/2030")
    assert not kv["put"]


def test_doc_ngay_hsd():
    assert main.doc_ngay_hsd("09/2029") == date(2029, 9, 30)
    assert main.doc_ngay_hsd("02/2028") == date(2028, 2, 29)
    assert main.doc_ngay_hsd("14.09.2029") == date(2029, 9, 14)


def test_giu_chiet_khau_phieu_khi_ghi_lo(kv):
    kv["phieu"]["discount"] = 100000
    main.hoan_thanh_phieu_nhap("PN004400", lo_han="SP000714 | L2612 | 14/09/2029", xac_nhan=True)
    assert [b["discount"] for b in kv["put"]] == [100000, 100000]


def test_phieu_khong_phai_kho_21_khong_dung(kv):
    kv["phieu"]["branchName"] = "Kho kế hoạch (gửi công ty)"
    kq = main.hoan_thanh_phieu_nhap("PN004400", xac_nhan=True)
    assert kq.startswith("⛔") and "Kho 21" in kq and not kv["put"]
