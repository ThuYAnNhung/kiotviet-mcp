"""Kiểm thử công cụ MCP tra tồn kho (main.py) mà không gọi KiotViet thật."""
from unittest.mock import patch

import main


def _sp(ma, ton):
    return {"code": ma, "fullName": f"Ivermectin {ma}", "basePrice": 1000, "unit": "Lọ",
            "inventories": [{"branchName": "Tô Hiệu", "onHand": ton}]}


def test_ma_con_hang_len_truoc_va_lay_rong():
    ds = [_sp(f"H{i}", 0) for i in range(12)] + [_sp("CON", 760)]
    with patch.object(main, "goi_api", return_value={"data": ds}) as g:
        kq = main.tra_cuu_ton_kho("ivermectin")
    assert g.call_args.args[1]["name"] == "ivermectin"
    assert g.call_args.args[1]["pageSize"] == 50
    assert kq.splitlines()[0].startswith("• [CON]")
    assert "Còn 3 mã khác" in kq


def test_tu_khoa_nhieu_chu_khong_lien_va_khong_tim_theo_ma_co_dau_cach():
    bio = {"code": "B100", "fullName": "Bio ivermectin - 100gr (Gói 100gr)", "basePrice": 23500, "unit": "Gói",
           "inventories": [{"branchName": "Tô Hiệu", "onHand": 560}]}
    khac = {"code": "B30", "fullName": "Bio ivermectin - 30gr (Gói 30gr)", "basePrice": 8900, "unit": "Gói",
            "inventories": [{"branchName": "Tô Hiệu", "onHand": 310}]}

    def gia(duong_dan, params=None):
        assert "/code/" not in duong_dan  # có dấu cách thì không tìm theo mã (KiotViet báo 420)
        return {"data": [bio, khac]} if params["name"] == "ivermectin" else {"data": []}

    with patch.object(main, "goi_api", side_effect=gia):
        kq = main.tra_cuu_ton_kho("bio ivermectin 100")
    assert "[B100]" in kq and "[B30]" not in kq
