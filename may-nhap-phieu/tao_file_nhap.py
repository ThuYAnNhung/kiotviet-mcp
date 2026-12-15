"""Tạo file Excel nhập phiếu ĐÚNG ĐỊNH DẠNG KiotViet (sửa thẳng XML của file mẫu gốc KiotViet).

Vì sao không dùng openpyxl để ghi: openpyxl ghi chữ kiểu t="inlineStr", không có sharedStrings.xml, đổi namespace;
KiotViet báo "Tệp tin không đúng định dạng" (thử 14/12/2026). File mẫu KiotViet ghi chữ kiểu t="str", số t="n",
ngày là số serial Excel với style s="9" (dd/MM/yyyy). Hàm này giữ nguyên mọi phần của file mẫu, chỉ thay
<x:sheetData> và vùng bảng (ref) trong table1.xml.

LUẬT ANH AN 15/12/2026 (phiếu tạm): chỉ điền đủ và chuẩn
  - Mã hàng (đúng mã KiotViet), Số lượng nhập, Đơn giá theo hóa đơn (theo luật nhập từng NCC),
  - Lô + Hạn sử dụng CHỈ khi có thực tế (ảnh bao bì/HĐ) hoặc anh bảo chọn lô gần nhất.
  Tên hàng, ĐVT để trống (KiotViet tự lấy theo mã). Giảm giá chỉ điền khi HĐ có.
  Hạn dùng KHÔNG được ở quá khứ; nếu phải tự đặt hạn thì đặt tối thiểu 1–2 năm từ ngày nhập.

Dùng:
    from tao_file_nhap import tao_file_nhap
    tao_file_nhap("Hanvet_13-12-2026.xlsx", [
        {"ma": "SP000714", "ten": "Hantox 200 50ml", "dvt": "Lọ 50ml", "gia": 17700, "sl": 450,
         "lo": [("2026", date(2029, 9, 14), 450)]},
        ...])
"""
from __future__ import annotations

import re
import zipfile
from datetime import date, datetime
from pathlib import Path
from xml.sax.saxutils import escape

FILE_MAU = Path(__file__).resolve().parent / "mau" / "MauFileNhapHang_KiotViet.xlsx"
COT = "ABCDEFGHIJKLM"
NGAY_GOC = date(1899, 12, 30)


def _so(x) -> str:
    x = float(x)
    return str(int(x)) if x.is_integer() else repr(x)


def _ngay(d) -> str:
    if isinstance(d, datetime):
        d = d.date()
    return str((d - NGAY_GOC).days)


def _o_chu(ref: str, gia_tri, s: str = "") -> str:
    st = f' s="{s}"' if s else ""
    if gia_tri in (None, ""):
        return f'<x:c r="{ref}"{st} t="str" />'
    return f'<x:c r="{ref}"{st} t="str"><x:v>{escape(str(gia_tri))}</x:v></x:c>'


def _o_so(ref: str, gia_tri, s: str) -> str:
    if gia_tri in (None, ""):
        return f'<x:c r="{ref}" s="{s}" t="n" />'
    return f'<x:c r="{ref}" s="{s}" t="n"><x:v>{gia_tri}</x:v></x:c>'


def _dong_xml(r: int, d: dict) -> str:
    lo = list(d.get("lo") or [])
    if len(lo) > 2:
        raise ValueError(f"Mã {d['ma']}: mẫu KiotViet chỉ có 2 lô/dòng.")
    if lo and abs(sum(x[2] for x in lo) - d["sl"]) > 1e-9:
        raise ValueError(f"Mã {d['ma']}: tổng số lượng lô khác số lượng.")
    for so_lo, han, _ in lo:
        h = han.date() if isinstance(han, datetime) else han
        if h is not None and h <= date.today():
            raise ValueError(f"Mã {d['ma']}: lô {so_lo} hạn {h:%d/%m/%Y} đã hết hạn. Không dùng lô hết hạn.")
    lo += [(None, None, None)] * (2 - len(lo))
    o = [
        _o_chu(f"A{r}", d["ma"]),
        _o_chu(f"B{r}", None),      # tên: để trống, KiotViet lấy theo mã (luật 15/12)
        _o_chu(f"C{r}", None),      # ĐVT: để trống
        _o_so(f"D{r}", _so(d["gia"]), "7"),
        _o_so(f"E{r}", _so(d["giam_tien"]) if d.get("giam_tien") else None, "7"),
        _o_so(f"F{r}", _so(d["giam_pt"]) if d.get("giam_pt") else None, "8"),
        _o_so(f"G{r}", _so(d["sl"]), "8"),
    ]
    for i, (so_lo, han, sl) in enumerate(lo):
        c = COT[7 + 3 * i: 10 + 3 * i]
        o.append(_o_chu(f"{c[0]}{r}", so_lo))
        o.append(_o_so(f"{c[1]}{r}", _ngay(han) if han else None, "9"))
        o.append(_o_so(f"{c[2]}{r}", _so(sl) if sl else None, "7"))
    return f'<x:row r="{r}" spans="1:13">' + "".join(o) + "</x:row>"


def tao_file_nhap(dich, dong: list[dict], file_mau: Path = FILE_MAU) -> Path:
    if not dong:
        raise ValueError("Không có dòng hàng.")
    dich = Path(dich)
    with zipfile.ZipFile(file_mau) as z:
        muc = [(i, z.read(i.filename)) for i in z.infolist()]
    cuoi = len(dong) + 1
    ra = []
    for info, data in muc:
        if info.filename.endswith("worksheets/sheet1.xml"):
            s = data.decode("utf-8")
            m = re.search(r'<x:row r="1".*?</x:row>', s, re.S)
            moi = m.group(0) + "".join(_dong_xml(i + 2, d) for i, d in enumerate(dong))
            s = re.sub(r"<x:sheetData>.*?</x:sheetData>", lambda _: f"<x:sheetData>{moi}</x:sheetData>", s, flags=re.S)
            data = s.encode("utf-8")
        elif info.filename.endswith("tables/table1.xml"):
            s = data.decode("utf-8").replace('ref="A1:M4"', f'ref="A1:M{cuoi}"')
            data = s.encode("utf-8")
        ra.append((info, data))
    with zipfile.ZipFile(dich, "w") as z:
        for info, data in ra:
            z.writestr(info, data)
    return dich
