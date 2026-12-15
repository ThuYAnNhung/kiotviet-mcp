"""File nhập phiếu phải giữ đúng XML mẫu KiotViet (chữ t="str", không inlineStr), đọc lại khớp tổng."""
import json
import sys
import zipfile
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import nhap_phieu as np  # noqa: E402
from tao_file_nhap import FILE_MAU, tao_file_nhap  # noqa: E402

DONG = [{"ma": "SP000714", "ten": "Hantox 50ml", "dvt": "Lọ", "gia": 17700, "sl": 450, "lo": [("2026", date(2029, 9, 14), 450)]},
        {"ma": "8935119902322", "ten": "Shampoo & co", "dvt": "Lọ", "gia": 27300, "sl": 20},
        {"ma": "SP002448", "ten": "Vaccine", "dvt": "Lọ", "gia": 45000, "sl": 50, "lo": [("2726", date(2028, 2, 13), 50)]},
        {"ma": "X1", "gia": 1000, "sl": 1}]


def test_giu_dung_mau_va_doc_lai(tmp_path):
    p = tao_file_nhap(tmp_path / "hv.xlsx", DONG)
    p.with_suffix(".json").write_text(json.dumps({"ma_ncc": "NCC000045", "tong_tien": 10762000, "so_hoa_don": "00012345"}), encoding="utf-8")
    with zipfile.ZipFile(FILE_MAU) as a, zipfile.ZipFile(p) as b:
        assert a.namelist() == b.namelist()
        for n in a.namelist():
            if not n.endswith(("sheet1.xml", "table1.xml")):
                assert a.read(n) == b.read(n), n
        sheet = b.read("xl/worksheets/sheet1.xml").decode()
        assert "inlineStr" not in sheet and 'r="I2" s="9" t="n"><x:v>47375<' in sheet
        assert 'ref="A1:M5"' in b.read("xl/tables/table1.xml").decode()
    v = np.doc_viec(p)
    assert v["tong"] == 10762000 and [d["ma"] for d in v["dong"]] == ["SP000714", "8935119902322", "SP002448", "X1"]


def test_lo_lech_so_luong(tmp_path):
    import pytest
    with pytest.raises(ValueError):
        tao_file_nhap(tmp_path / "x.xlsx", [{"ma": "A", "gia": 1, "sl": 5, "lo": [("L", date(2030, 1, 1), 4)]}])
