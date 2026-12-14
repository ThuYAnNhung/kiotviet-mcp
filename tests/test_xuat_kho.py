"""Test 2 công cụ xuất dữ liệu thô (trả hàng, sổ quỹ). Giả lập goi_api, không gọi KiotViet thật."""
import json

import pytest

import main

TRA = [
    {"code": "TH001", "returnDate": "2026-11-10T09:00:00", "customerCode": "KH001", "customerName": "Đại lý A",
     "invoiceCode": "HD100", "status": 1, "statusValue": "Đã trả", "returnTotal": 300000, "returnFee": 0,
     "returnDetails": [{"productCode": "SP1", "productName": "Thuốc 1", "quantity": 2, "price": 100000, "subTotal": 200000},
                       {"productCode": "SP2", "productName": "Thuốc 2", "quantity": 1, "price": 100000}]},
    {"code": "TH002", "returnDate": "2026-11-11T09:00:00", "status": 2, "statusValue": "Đã hủy", "returnDetails": []},
    {"code": "TH000", "returnDate": "2026-10-01T09:00:00", "status": 1, "returnDetails": [{"productCode": "SP1"}]},
]
QUY = [
    {"code": "TT001", "transDate": "2026-11-10T08:00:00", "amount": 5000000, "isReceipt": True,
     "partnerName": "Đại lý A", "cashFlowGroupName": "Thu tiền khách", "usedForFinancialReporting": False, "statusValue": "Đã thanh toán"},
    {"code": "PC001", "transDate": "2026-11-12T08:00:00", "amount": 2000000, "isReceipt": False,
     "partnerName": "Đại lý A", "cashFlowGroupName": "Chiết khấu năm", "usedForFinancialReporting": True},
    {"code": "PC002", "transDate": "2026-11-12T08:00:00", "amount": -100, "statusValue": "Đã hủy"},
]


@pytest.fixture
def api(monkeypatch):
    goi = []

    def gia_lap(duong_dan, params=None):
        goi.append((duong_dan, params))
        if (params or {}).get("currentItem", 0):
            return {"data": []}
        return {"data": {"/returns": TRA, "/cashflow": QUY}[duong_dan]}

    monkeypatch.setattr(main, "goi_api", gia_lap)
    return goi


def test_tra_hang(api):
    kq = json.loads(main.xuat_tra_hang("01/11/2026", "30/11/2026"))
    assert kq["so_phieu"] == 1
    assert [d[5] for d in kq["dong"]] == ["SP1", "SP2"]
    assert kq["dong"][0][9] == 200000 and kq["dong"][1][9] == 100000
    assert kq["dong"][0][4] == "HD100"
    assert api[0][1]["fromReturnDate"] == "2026-11-01"


def test_so_quy(api):
    kq = json.loads(main.xuat_so_quy("01/11/2026", "30/11/2026"))
    assert kq["so_phieu"] == 2
    thu, chi = kq["dong"]
    assert thu[2] == 5000000 and thu[3] == "thu"
    assert chi[2] == -2000000 and chi[3] == "chi" and chi[9] == 1


def test_ngay_sai():
    assert main.xuat_so_quy("abc").startswith("Lỗi")


def test_so_quy_nhom_thu_chi(monkeypatch):
    phieu = [
        {"code": "TT1", "transDate": "2026-11-10T08:00:00", "amount": 100, "isReceipt": True, "cashFlowGroupId": 7,
         "cashFlowGroupName": "Phiếu thu CHIẾT KHẤU NĂM"},
        {"code": "TT2", "transDate": "2026-11-10T09:00:00", "amount": 100, "isReceipt": True,
         "cashGroup": {"id": 9, "name": "Thu tiền khách trả"}},
        {"code": "TT3", "transDate": "2026-11-10T10:00:00", "amount": 100, "isReceipt": True, "cashFlowGroupId": 5},
    ]
    monkeypatch.setattr(main, "goi_api", lambda d, p=None: {"data": [] if (p or {}).get("currentItem") else phieu})
    kq = json.loads(main.xuat_so_quy("01/11/2026", "30/11/2026"))
    assert kq["cot"][-1] == "ma_nhom"
    assert [(d[4], d[13]) for d in kq["dong"]] == [("Phiếu thu CHIẾT KHẤU NĂM", "7"), ("Thu tiền khách trả", "9"), ("", "5")]


def test_so_quy_xem_truong(monkeypatch):
    phieu = [{"code": "TT1", "transDate": "2026-11-10T08:00:00", "amount": 1, "contactNumber": "0900", "cashFlowGroupId": 7}]
    monkeypatch.setattr(main, "goi_api", lambda d, p=None: {"data": [] if (p or {}).get("currentItem") else phieu})
    kq = json.loads(main.xuat_so_quy("01/11/2026", "30/11/2026", xem_truong=True))
    assert "cashFlowGroupId" in kq["truong"] and "contactNumber" not in kq["mau"][0]
