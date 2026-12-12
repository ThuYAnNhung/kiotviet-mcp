"""Test tinh_deal_mot_mon: deal 1 phải lời >= 1,25 lần và >= 8% trên vốn; deal 3 cờ không đủ lời."""
import main


def sp(von, si, le, ton):
    return {"name": "Thuốc A", "code": "SP1", "basePrice": le,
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


def test_deal1_tang_hang_tinh_ca_von_hang_tang(monkeypatch):
    # vốn 100, sỉ 110: tặng 8% thì lời thật chỉ ~1,9% -> phải bị loại; giảm giá cũng không đạt 8%
    monkeypatch.setattr(main, "gia_si_le", lambda s: (110.0, 150.0))
    r = main.tinh_deal_mot_mon(sp(100, 110, 150, 10), 10)
    for d in r["deal1"]:
        von_thuc = (d["mua"] + d["tang"]) * 100
        assert d["mua"] * d["gia_net"] >= von_thuc * 1.08 - 1e-6


def test_deal1_hang_tang_la_so_nguyen(monkeypatch):
    monkeypatch.setattr(main, "gia_si_le", lambda s: (100000.0, 130000.0))
    r = main.tinh_deal_mot_mon(sp(70000, 100000, 130000, 10), 10)
    for d in r["deal1"]:
        assert float(d["tang"]).is_integer()
        if "Tặng" in d["loai"]:
            assert d["tang"] >= 1
        assert abs(d["loi"] - (d["mua"] * d["gia_net"] - (d["mua"] + d["tang"]) * 70000)) < 1e-6


def test_deal3_phai_re_hon_gia_si(monkeypatch):
    # lẻ 160, sỉ 100 -> net 104 > sỉ: không có lợi cho khách sỉ
    monkeypatch.setattr(main, "gia_si_le", lambda s: (100.0, 160.0))
    r = main.tinh_deal_mot_mon(sp(50, 100, 160, 500), 5)
    assert r["deal3"]["re_hon_si"] is False and r["deal3"]["dat"] is False


def test_gia_ban_cua_don(monkeypatch):
    monkeypatch.setattr(main, "gia_si_le", lambda s: (100000.0, 130000.0))
    r = main.tinh_deal_mot_mon(sp(70000, 100000, 130000, 10), 10, gia_ban=110000)
    assert r["si"] == 110000 and r["si_bang"] == 100000
    assert abs(r["deal1"][0]["loi_truoc"] - 400000) < 1e-6 if r["deal1"] else True


def test_ton_nhieu_theo_ban_90_ngay(monkeypatch):
    monkeypatch.setattr(main, "gia_si_le", lambda s: (100000.0, 130000.0))
    # tồn 50 > bán 90 ngày 20 -> tồn nhiều dù dưới mốc 100
    r = main.tinh_deal_mot_mon(sp(70000, 100000, 130000, 50), 5, ban90={"SP1": 20})
    assert r["deal3"] is not None
    # tồn 500 nhưng bán 90 ngày 800 -> không phải tồn nhiều
    r2 = main.tinh_deal_mot_mon(sp(70000, 100000, 130000, 500), 5, ban90={"SP1": 800})
    assert r2["deal3"] is None
    # không lấy được số bán -> dùng mốc dự phòng 100
    r3 = main.tinh_deal_mot_mon(sp(70000, 100000, 130000, 500), 5, ban90=None)
    assert r3["deal3"] is not None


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


def test_ban90_khong_bat_cho_lau(monkeypatch):
    import threading, time as _t
    main._ban90_cache.clear(); main._ban90_dang_tai.clear()
    cho = threading.Event()

    def cham(*a, **k):
        cho.wait(5)
        return {"data": [{"status": 1, "invoiceDetails": [{"productCode": "SP1", "quantity": 3}]}]}
    monkeypatch.setattr(main, "goi_api", cham)
    t0 = _t.time()
    assert main.ban_90_ngay(cho_toi_da=0.2) is None      # chưa xong -> trả None ngay, không treo
    assert _t.time() - t0 < 2
    cho.set(); main._ban90_xong.wait(3)
    assert main.ban_90_ngay(cho_toi_da=0) == {"SP1": 3}  # lần sau đã có số trong cache
    main._ban90_cache.clear()


def test_nhan_deal3_khong_re_hon_si(monkeypatch):
    ds = [{"code": "A", "name": "VB Alpha", "tradeMarkName": "Vibo", "basePrice": 200000,
           "inventories": [{"branchName": "Tô Hiệu", "cost": 70000, "onHand": 500}]}]
    monkeypatch.setattr(main, "lay_ds_san_pham", lambda *a, **k: ds)
    monkeypatch.setattr(main, "gia_si_le", lambda s: (100000.0, 200000.0))  # net 35% = 130.000 > sỉ
    monkeypatch.setattr(main, "ban_90_ngay", lambda cho_toi_da=0: None)
    out = main.hang_theo_thuong_hieu("Vibo")
    assert "KHÔNG rẻ hơn giá sỉ" in out


def _bg(gia):
    return [{"priceBookName": "Bảng giá sỉ", "price": gia}]


def test_si_lay_tu_hop_khi_lo_chua_co_gia_si():
    # Doxycol 08/12/2026: lọ giá chung 24.000 (không có giá sỉ riêng), hộp 10 lọ sỉ 142.900 -> sỉ thật 14.290/lọ
    lo = {"code": "SP217048", "name": "VB DOXYCOL HERBAL ORAL 10ml", "unit": "Lọ 10ml", "basePrice": 24000,
          "priceBooks": [], "inventories": [{"branchName": "Tô Hiệu", "cost": 12825, "onHand": 922}]}
    hop = {"code": "Flosal 01", "name": "VB DOXYCOL HERBAL ORAL 10ml", "unit": "Hộp 10 lọ", "basePrice": 240000,
           "priceBooks": _bg(142900), "inventories": [{"branchName": "Tô Hiệu", "cost": 128250, "onHand": 92.2}]}
    r = main.tinh_deal_mot_mon(lo, 10, ds_ho=[lo, hop])
    assert abs(r["si_bang"] - 14290) < 1 and "Flosal 01" in r["nguon_si"]
    # deal 3 tính từ giá chung 24.000 -> 15.600 > sỉ thật 14.290 -> không đạt
    assert r["deal3"] is None or r["deal3"]["dat"] is False


def test_deal3_tu_gia_chung_va_phai_re_hon_si_3pt():
    # Fero B12: lọ chung 18.500, hộp sỉ 126.000 -> 12.600/lọ; net 35% = 12.025 (rẻ hơn 4,6%) -> đạt
    lo = {"code": "SP002051", "name": "VB Fero B12 20ml", "basePrice": 18500, "priceBooks": [],
          "inventories": [{"branchName": "Tô Hiệu", "cost": 8817, "onHand": 400}]}
    hop = {"code": "SP003898", "name": "VB Fero B12 20ml", "basePrice": 185000, "priceBooks": _bg(126000),
           "inventories": [{"branchName": "Tô Hiệu", "cost": 88170, "onHand": 40}]}
    r = main.tinh_deal_mot_mon(lo, 10, ban90={"SP002051": 0}, ds_ho=[lo, hop])
    assert abs(r["si_bang"] - 12600) < 1
    assert r["deal3"]["gia_bang"] == 18500 and abs(r["deal3"]["gia_net"] - 12025) < 1 and r["deal3"]["dat"]


def test_co_gia_si_rieng_thi_giu_nguyen():
    sp_ = {"code": "SP216702", "name": "VB SPECTIN PRO 100ml", "basePrice": 93000, "priceBooks": _bg(60450),
           "inventories": [{"branchName": "Tô Hiệu", "cost": 44888, "onHand": 69}]}
    r = main.tinh_deal_mot_mon(sp_, 5, ds_ho=[sp_])
    assert r["si_bang"] == 60450 and r["nguon_si"] == ""


def test_tinh_deal_danh_dau_khach_mua_trong_40_ngay(monkeypatch):
    from datetime import date, timedelta
    sp_ = {"id": 1, "code": "SP1", "name": "Thuốc A", "basePrice": 130000, "priceBooks": _bg(100000),
           "inventories": [{"branchName": "Tô Hiệu", "cost": 70000, "onHand": 10}]}
    monkeypatch.setattr(main, "ban_90_ngay", lambda *a, **k: {})
    monkeypatch.setattr(main, "lay_sp_theo_ma", lambda m: sp_)
    monkeypatch.setattr(main, "goi_api", lambda *a, **k: sp_)
    monkeypatch.setattr(main, "tim_khach", lambda t: [{"id": 9, "code": "KH9", "name": "Cô Mỹ"}])
    gan = (date.today() - timedelta(days=8)).isoformat()
    monkeypatch.setattr(main, "lich_su_mua", lambda k, n: {"SP1": {"ten": "Thuốc A", "so_luong": 20, "so_lan": 1,
                                                                    "lan_cuoi": gan, "gia_min": 95000}})
    out = main.tinh_deal_don_hang("SP1, 10", ma_khach="KH9")
    assert "KHÔNG tư vấn" in out and "giá đơn 95.000" in out


def test_deal3_phai_re_hon_gia_cu_cua_khach():
    # Cảm Cúm Cô Mỹ 08/12/2026: giá cũ 13.300 < sỉ 14.350; net 35% từ chung 20.500 = 13.325 > giá cũ -> không đạt
    sp_ = {"code": "SP000863", "name": "Á CHÂU CẢM CÚM", "basePrice": 20500, "priceBooks": _bg(14350),
           "inventories": [{"branchName": "Tô Hiệu", "cost": 10790, "onHand": 2239}]}
    r = main.tinh_deal_mot_mon(sp_, 30, gia_ban=13300, ban90={"SP000863": 0}, ds_ho=[sp_])
    assert r["deal3"]["dat"] is False
