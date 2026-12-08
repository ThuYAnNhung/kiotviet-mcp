"""Test tinh_deal_mot_mon: deal 1 phải lời >= 1,25 lần và >= 8% trên vốn; deal 3 cờ không đủ lời."""
import main


def sp(von, si, le, ton):
    return {"name": "Thuốc A", "code": "SP1", "basePrice": si,
            "inventories": [{"branchName": "Tô Hiệu", "cost": von, "onHand": ton}],
            "priceBooks": []}


def test_deal1_phai_tang_loi(monkeypatch):
    monkeypatch.setattr(main, "gia_si_le", lambda s: (100000.0, 130000.0))
    r = main.tinh_deal_mot_mon(sp(70000, 100000, 130000, 10), 10)
    assert r["deal1"], "phải có ít nhất 1 phương án"
    for d in r["deal1"]:
        assert d["loi"] >= d["loi_truoc"] * 1.25 - 1e-6
        assert d["gia_net"] >= 70000 * 1.08
        assert d["mua"] > 10


def test_khong_deal_khi_lo(monkeypatch):
    monkeypatch.setattr(main, "gia_si_le", lambda s: (50000.0, 60000.0))
    r = main.tinh_deal_mot_mon(sp(70000, 50000, 60000, 10), 5)
    assert not r["deal1"] and r["ghi_chu"]


def test_deal3_ton_nhieu(monkeypatch):
    monkeypatch.setattr(main, "gia_si_le", lambda s: (100000.0, 130000.0))
    r = main.tinh_deal_mot_mon(sp(70000, 100000, 130000, 500), 5)
    assert r["deal3"] and abs(r["deal3"]["gia_net"] - 84500) < 1
    assert r["deal3"]["dat"] is True      # 84.500 vs vốn 70.000 = 20,7%
    r2 = main.tinh_deal_mot_mon(sp(90000, 100000, 130000, 500), 5)
    assert r2["deal3"]["dat"] is False    # 84.500 < 97.200


def test_hang_theo_thuong_hieu(monkeypatch):
    def mon(code, ten, nhan, von, ton):
        return {"code": code, "name": ten, "tradeMarkName": nhan, "basePrice": 100000,
                "inventories": [{"branchName": "Tô Hiệu", "cost": von, "onHand": ton}]}
    ds = [mon("A", "VB Alpha", "Vibo", 70000, 50), mon("B", "VB Beta", "", 70000, 300),
          mon("C", "Khác", "Goovet", 70000, 999), mon("D", "VB Lỗ", "Vibo", 99000, 80),
          mon("E", "VB Hết", "Vibo", 70000, 0)]
    monkeypatch.setattr(main, "lay_ds_san_pham", lambda *a, **k: ds)
    monkeypatch.setattr(main, "gia_si_le", lambda s: (100000.0, 130000.0))
    out = main.hang_theo_thuong_hieu("Vibo", 5, "VB")
    assert "VB Beta" in out and "VB Alpha" in out
    assert "Khác" not in out and "VB Lỗ" not in out and "VB Hết" not in out
    assert out.index("VB Beta") < out.index("VB Alpha")   # tồn nhiều lên đầu
