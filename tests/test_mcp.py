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
