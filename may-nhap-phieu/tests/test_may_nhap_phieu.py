"""Test phần không cần trình duyệt của máy nhập phiếu."""
import json
import sys
from datetime import datetime
from pathlib import Path

import openpyxl
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import nhap_phieu as np  # noqa: E402

TIEU_DE = np.COT_MAU + ["Lô 2", "Hạn sử dụng 2", "Số lượng 2"]


def tao_file(tmp: Path, ten: str, dong: list, tt: dict | None) -> Path:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(TIEU_DE)
    for d in dong:
        ws.append(d)
    p = tmp / f"{ten}.xlsx"
    wb.save(p)
    if tt is not None:
        p.with_suffix(".json").write_text(json.dumps(tt), encoding="utf-8")
    return p


HANVET = [["SP000714", "Hantox", "Lọ", 17700, 0, None, 450, "2026", datetime(2029, 9, 14), 450],
          ["8935119902322", "Shampoo", "Lọ", 27300, 0, None, 20],
          ["SP002448", "Vaccine", "Lọ", 45000, 0, None, 50, "2726", datetime(2028, 2, 13), 50]]


def test_doc_viec_khop_tong(tmp_path):
    p = tao_file(tmp_path, "hv", HANVET, {"ma_ncc": "NCC000045", "tong_tien": 10761000, "so_hoa_don": "00012345"})
    v = np.doc_viec(p)
    assert v["tong"] == 10761000 and len(v["dong"]) == 3 and v["ma_ncc"] == "NCC000045"


def test_lech_tong_thi_loi(tmp_path):
    p = tao_file(tmp_path, "hv", HANVET, {"ma_ncc": "NCC000045", "tong_tien": 10000000})
    with pytest.raises(np.LoiPhieu, match="khác tổng"):
        np.doc_viec(p)


def test_giam_gia_tien_va_phan_tram_va_ck_phieu(tmp_path):
    dong = [["A", "", "", 100000, 10000, None, 2], ["B", "", "", 200000, None, 5, 1]]
    p = tao_file(tmp_path, "x", dong, {"ma_ncc": "N1", "tong_tien": 180000 + 190000 - 20000, "chiet_khau_phieu": 20000, "so_hoa_don": "1"})
    assert np.doc_viec(p)["tong"] == 350000


def test_thieu_json_sai_mau_lo_lech(tmp_path):
    with pytest.raises(np.LoiPhieu, match="Thiếu file"):
        np.doc_viec(tao_file(tmp_path, "a", HANVET, None))
    wb = openpyxl.Workbook(); wb.active.append(["Mã", "Tên"]); p = tmp_path / "b.xlsx"; wb.save(p)
    p.with_suffix(".json").write_text('{"ma_ncc":"N","tong_tien":1}', encoding="utf-8")
    with pytest.raises(np.LoiPhieu, match="không đúng mẫu"):
        np.doc_viec(p)
    with pytest.raises(np.LoiPhieu, match="tổng số lượng các lô"):
        np.doc_viec(tao_file(tmp_path, "c", [["A", "", "", 1000, 0, None, 5, "L", datetime(2030, 1, 1), 3]],
                             {"ma_ncc": "N", "tong_tien": 5000}))


def test_doc_tien_tren_web():
    van_ban = "Tổng tiền hàng 10,761,000\nGiảm giá 0\nCần trả nhà cung cấp\n10.761.000\nTiền trả NCC"
    assert np.tien_sau_nhan(van_ban, "Cần trả nhà cung cấp") == 10761000
    assert np.tien_sau_nhan(van_ban, "Không có") is None


def test_da_lam_va_chuyen(tmp_path):
    tm = np.thu_muc(tmp_path)
    p = tao_file(tm["cho-nhap"], "hv", HANVET, {"ma_ncc": "NCC000045", "tong_tien": 10761000, "so_hoa_don": "00012345"})
    vt = np.dau_van_tay(p)
    np.ghi_da_lam(tmp_path, vt, {"ket_qua": "ĐÃ LƯU TẠM PN1"})
    assert vt in np.da_lam(tmp_path)
    np.chuyen(np.doc_viec(p), tm["da-luu-tam"], "ok")
    assert (tm["da-luu-tam"] / "hv.xlsx").exists() and not p.exists()
    assert (tm["da-luu-tam"] / "hv.ket-qua.txt").read_text(encoding="utf-8") == "ok"


def test_cau_hinh(tmp_path):
    p = tmp_path / "c.json"
    p.write_text(json.dumps({"thu_muc_goc": "x", "dia_chi_nhap_hang": "https://a"}), encoding="utf-8")
    ch = np.doc_cau_hinh(p)
    assert ch["chu_tren_web"]["nut_luu_tam"] == "Lưu tạm" and ch["phut_theo_doi"] == 2
    p.write_text("{}", encoding="utf-8")
    with pytest.raises(SystemExit):
        np.doc_cau_hinh(p)


def test_ghi_chu_mo_dau_so_hoa_don_va_lech_gia(tmp_path):
    tt = {"ma_ncc": "NCC000045", "tong_tien": 10761000, "so_hoa_don": "00012345",
          "lech_gia": [{"ten": "Hantox 50ml", "cu": 17700, "moi": 18200}], "ghi_chu": "Giao 13/12"}
    v = np.doc_viec(tao_file(tmp_path, "hv", HANVET, tt))
    assert v["ghi_chu"] == "HĐ 00012345 | Lệch giá: Hantox 50ml 17,700 → 18,200 | Giao 13/12"
    assert np.ghep_ghi_chu({"so_hoa_don": ["00010044", "00010045"]}) == "HĐ 00010044, 00010045"


def test_thieu_so_hoa_don_thi_loi(tmp_path):
    with pytest.raises(np.LoiPhieu, match="so_hoa_don"):
        np.doc_viec(tao_file(tmp_path, "hv", HANVET, {"ma_ncc": "NCC000045", "tong_tien": 10761000}))


def test_ban_sao_cuc_bo(tmp_path):
    p = tao_file(tmp_path, "hv", HANVET, None)
    b = np.ban_sao_cuc_bo(p)
    assert b.name == "phieu_nhap.xlsx" and b.read_bytes() == p.read_bytes() and b.parent != p.parent
    hong = tmp_path / "rong.xlsx"; hong.write_bytes(b"")
    with pytest.raises(np.LoiPhieu, match="không phải file Excel"):
        np.ban_sao_cuc_bo(hong)
