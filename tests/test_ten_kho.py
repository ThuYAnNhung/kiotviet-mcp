"""Tên kho của gian cũ và gian mới (dữ liệu giả)."""
from datetime import date

import pytest

import main

GIAN_CU = [(1000011061, "Tô Hiệu"), (1000011867, "Kho kế hoạch (gửi công ty)"), (1000011868, "Kho 21 Tô Hiệu")]
GIAN_MOI = [(1000027653, "Kho 21"), (1000027843, "Hàng ký gửi công ty"), (1000027844, "21 Tô Hiệu")]


@pytest.mark.parametrize("ten,kho", [
    ("Tô Hiệu", "Kho 21"), ("Kho 21 Tô Hiệu", "Kho 21"), ("Kho kế hoạch (gửi công ty)", "Kho 31"),
    ("Kho 21", "Kho 21"), ("21 Tô Hiệu", "Kho 21"), ("Hàng ký gửi công ty", "Kho 31"),
])
def test_ten_kho(ten, kho):
    assert main.ten_kho(ten) == kho


@pytest.mark.parametrize("gian", [GIAN_CU, GIAN_MOI], ids=["gian_cu", "gian_moi"])
@pytest.mark.parametrize("thu_tu", [1, -1], ids=["xuoi", "nguoc"])
def test_ton_2_kho(gian, thu_tu):
    (k21, _), (k31, _), _ = gian
    ton = [133, 300, 0]
    item = {
        "inventories": [{"branchId": i, "branchName": t, "onHand": n, "reserved": 0}
                        for (i, t), n in zip(gian, ton)][::thu_tu],
        "productBatchExpires": [
            {"branchId": k21, "batchName": "L1", "onHand": 133},
            {"branchId": k31, "batchName": "L2", "onHand": 250},
            {"branchId": k31, "batchName": "Công ty nợ", "onHand": 50},
        ],
    }
    t = main.phan_tich_ton(item)
    assert t["kho"]["Kho 21"]["ton"] == 133
    assert t["kho"]["Kho 31"]["ton"] == 300
    assert (t["tong"], t["gui_cty"], t["ban_duoc"]) == (433, 50, 383)
    assert {l["ten"]: l["kho"] for l in t["lo_that"]} == {"L1": "Kho 21", "L2": "Kho 31"}
    assert t["lo_gui"][0]["kho"] == "Kho 31"


@pytest.mark.parametrize("gian", [GIAN_CU, GIAN_MOI], ids=["gian_cu", "gian_moi"])
def test_phieu_chuyen_chi_co_ma(gian):
    assert main._kho_cua(gian[0][0]) == "Kho 21"
    assert main._kho_cua(gian[1][0]) == "Kho 31"


def test_moc_du_lieu(monkeypatch):
    tu, den = date(2026, 12, 1), date(2027, 2, 1)
    monkeypatch.delenv("MOC_DU_LIEU", raising=False)
    assert main.theo_moc(tu, den) == tu
    monkeypatch.setenv("MOC_DU_LIEU", "2027-01-01")
    assert main.theo_moc(tu, den) == date(2027, 1, 1)
    assert main.theo_moc(date(2027, 1, 15), den) == date(2027, 1, 15)
    with pytest.raises(ValueError):
        main.theo_moc(tu, date(2026, 12, 31))


@pytest.mark.parametrize("moc", ["", "2099-01-01"])
def test_ban_90_ngay_theo_moc(monkeypatch, moc):
    goi = []
    monkeypatch.setenv("MOC_DU_LIEU", moc)
    monkeypatch.setattr(main, "goi_api", lambda d, p=None: goi.append(p) or {"data": []})
    monkeypatch.setattr(main, "_ban90_cache", {})
    main._tai_ban_90_ngay()
    assert (goi[0]["fromPurchaseDate"] == moc) is bool(moc)
