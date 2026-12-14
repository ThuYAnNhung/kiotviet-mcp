"""Máy nhập phiếu KiotViet An Nhung (chạy trên máy tính của anh An, Windows hoặc Mac).

Vì sao cần: KiotViet Public API từ chối phiếu nhập có hàng quản lý lô/hạn dùng (thử thật 14/12/2026), và tài khoản
KiotViet bắt buộc thiết bị tin cậy. Chương trình này chạy TRÊN MÁY ĐÃ TIN CẬY, mở web KiotViet bằng Chrome và làm
đúng các bước người làm: + Nhập hàng → Chọn file dữ liệu → chọn NCC → ghi chú → kiểm tổng tiền → LƯU TẠM.

Không bao giờ bấm "Hoàn thành". Anh An (hoặc anh em) kiểm phiếu tạm rồi tự bấm Hoàn thành.

Cách giao việc: Kế toán bỏ vào thư mục  <thu_muc_goc>/cho-nhap/  hai file cùng tên:
    Hanvet_13-12.xlsx   (đúng mẫu "MauFileNhapHang" của KiotViet, có cột Lô/Hạn sử dụng)
    Hanvet_13-12.json   {"ma_ncc": "NCC000045", "tong_tien": 10761000, "ghi_chu": "Bảng kê Hanvet 13/12/2026"}
Thư mục gốc nên là một thư mục Google Drive được "Google Drive cho máy tính" đồng bộ về máy.

Chạy:
    python nhap_phieu.py --dang-nhap     # lần đầu: mở Chrome riêng để anh đăng nhập KiotViet + xác nhận thiết bị
    python nhap_phieu.py --thu           # làm 1 phiếu nhưng DỪNG trước Lưu tạm, để anh xem màn hình
    python nhap_phieu.py                 # làm hết phiếu đang chờ rồi thoát
    python nhap_phieu.py --theo-doi      # chạy liên tục, 2 phút xem thư mục 1 lần
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import sys
import time
from datetime import datetime
from pathlib import Path

THU_MUC_CHUONG_TRINH = Path(__file__).resolve().parent
FILE_CAU_HINH = THU_MUC_CHUONG_TRINH / "cau_hinh.json"

COT_MAU = ["Mã hàng", "Tên hàng", "Đơn vị tính", "Đơn giá", "Giảm giá", "Giảm giá (%)", "Số lượng",
           "Lô 1", "Hạn sử dụng 1", "Số lượng 1"]

# Chữ trên nút/ô của KiotViet web. Đặt trong cau_hinh.json mục "chu_tren_web" để sửa khi KiotViet đổi giao diện.
CHU_MAC_DINH = {
    "nut_luu_tam": "Lưu tạm",
    "nut_hoan_thanh": "Hoàn thành",
    "o_tim_ncc": "Tìm nhà cung cấp",
    "o_ghi_chu": "Ghi chú",
    "nhan_can_tra": "Cần trả nhà cung cấp",
    "ten_chi_nhanh": "Tô Hiệu",
    "hop_chon_kho": "Chọn kho hàng",
    "ten_kho": "Kho 21 Tô Hiệu",
    "nut_xac_nhan": "Xác nhận",
    "nut_thuc_hien": "Thực hiện",
}


class LoiPhieu(Exception):
    """Lỗi làm phiếu: dừng phiếu này, chuyển vào thư mục loi/."""


# ---------------------------------------------------------------- phần không cần trình duyệt (có test)

def doc_cau_hinh(duong_dan: Path = FILE_CAU_HINH) -> dict:
    if not duong_dan.exists():
        raise SystemExit(f"Chưa có {duong_dan.name}. Chép cau_hinh.mau.json thành cau_hinh.json rồi điền.")
    ch = json.loads(duong_dan.read_text(encoding="utf-8"))
    for k in ("thu_muc_goc", "dia_chi_nhap_hang"):
        if not ch.get(k):
            raise SystemExit(f"cau_hinh.json thiếu mục '{k}'.")
    ch["chu_tren_web"] = {**CHU_MAC_DINH, **(ch.get("chu_tren_web") or {})}
    ch.setdefault("thu_muc_ho_so_chrome", str(THU_MUC_CHUONG_TRINH / "ho-so-chrome"))
    ch.setdefault("phut_theo_doi", 2)
    return ch


def thu_muc(goc: Path) -> dict[str, Path]:
    ds = {t: goc / t for t in ("cho-nhap", "da-luu-tam", "loi", "anh-chup")}
    for p in ds.values():
        p.mkdir(parents=True, exist_ok=True)
    return ds


def so(x) -> float:
    if x is None or x == "":
        return 0.0
    if isinstance(x, (int, float)):
        return float(x)
    s = str(x).strip().replace(" ", "")
    if re.fullmatch(r"\d{1,3}([.,]\d{3})+", s):
        return float(re.sub(r"[.,]", "", s))
    return float(s.replace(",", "."))


def doc_file_excel(xlsx: Path) -> list[dict]:
    """Đọc file nhập hàng đúng mẫu KiotViet, trả các dòng hàng. Sai mẫu → LoiPhieu."""
    import openpyxl
    ws = openpyxl.load_workbook(xlsx, data_only=True).active
    tieu_de = [str(c.value or "").strip() for c in ws[1]]
    if tieu_de[:len(COT_MAU)] != COT_MAU:
        raise LoiPhieu(f"File {xlsx.name} không đúng mẫu KiotViet (dòng tiêu đề: {tieu_de[:len(COT_MAU)]}).")
    cot = {ten: i for i, ten in enumerate(tieu_de)}
    dong = []
    for r in ws.iter_rows(min_row=2, values_only=True):
        if not r or not r[0]:
            continue
        gia, sl = so(r[cot["Đơn giá"]]), so(r[cot["Số lượng"]])
        giam_tien, giam_tl = so(r[cot["Giảm giá"]]), so(r[cot["Giảm giá (%)"]])
        giam = giam_tien or round(gia * giam_tl / 100, 2)
        if sl <= 0:
            raise LoiPhieu(f"Mã {r[0]}: số lượng phải > 0.")
        tong_lo = sum(so(r[cot[f"Số lượng {i}"]]) for i in (1, 2) if f"Số lượng {i}" in cot)
        if tong_lo and abs(tong_lo - sl) > 1e-9:
            raise LoiPhieu(f"Mã {r[0]}: tổng số lượng các lô {tong_lo:g} khác số lượng {sl:g}.")
        dong.append({"ma": str(r[0]).strip(), "sl": sl, "gia": gia, "giam": giam,
                     "lo": r[cot["Lô 1"]], "thanh_tien": sl * (gia - giam)})
    if not dong:
        raise LoiPhieu(f"File {xlsx.name} không có dòng hàng.")
    return dong


def doc_viec(xlsx: Path) -> dict:
    """Một việc = file .xlsx + file .json cùng tên. Kiểm tổng tiền file Excel khớp tong_tien trong .json."""
    js = xlsx.with_suffix(".json")
    if not js.exists():
        raise LoiPhieu(f"Thiếu file {js.name} (mã NCC, tổng tiền, ghi chú).")
    tt = json.loads(js.read_text(encoding="utf-8"))
    if not tt.get("ma_ncc") or tt.get("tong_tien") in (None, ""):
        raise LoiPhieu(f"{js.name} phải có ma_ncc và tong_tien.")
    dong = doc_file_excel(xlsx)
    tong = sum(d["thanh_tien"] for d in dong) - so(tt.get("chiet_khau_phieu"))
    if abs(tong - so(tt["tong_tien"])) > 0.5:
        raise LoiPhieu(f"Tổng file Excel {tong:,.0f} khác tổng bảng kê {so(tt['tong_tien']):,.0f}.")
    return {"xlsx": xlsx, "json": js, "dong": dong, "tong": tong, **tt}


def dau_van_tay(xlsx: Path) -> str:
    return hashlib.sha256(xlsx.read_bytes()).hexdigest()[:16]


def da_lam(goc: Path) -> dict:
    p = goc / "da-lam.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def ghi_da_lam(goc: Path, van_tay: str, noi_dung: dict) -> None:
    d = da_lam(goc)
    d[van_tay] = noi_dung
    (goc / "da-lam.json").write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")


def doc_so_tren_web(chu: str) -> float | None:
    """'10,761,000' / '10.761.000' → 10761000."""
    m = re.search(r"\d{1,3}(?:[.,]\d{3})+|\d+", chu or "")
    return so(m.group(0)) if m else None


def tien_sau_nhan(van_ban: str, nhan: str) -> float | None:
    """Tìm số tiền ngay sau nhãn (vd 'Cần trả nhà cung cấp') trong chữ của trang."""
    i = (van_ban or "").find(nhan)
    if i < 0:
        return None
    return doc_so_tren_web(van_ban[i + len(nhan): i + len(nhan) + 60])


def chuyen(viec: dict, toi: Path, ghi: str) -> None:
    for p in (viec["xlsx"], viec["json"]):
        if p.exists():
            shutil.move(str(p), str(toi / p.name))
    (toi / (viec["xlsx"].stem + ".ket-qua.txt")).write_text(ghi, encoding="utf-8")


# ---------------------------------------------------------------- phần trình duyệt

def mo_chrome(ch: dict):
    from playwright.sync_api import sync_playwright
    pw = sync_playwright().start()
    kieu = dict(user_data_dir=ch["thu_muc_ho_so_chrome"], headless=False, accept_downloads=False,
                viewport={"width": 1400, "height": 900})
    try:
        ctx = pw.chromium.launch_persistent_context(channel="chrome", **kieu)   # Chrome thật đã cài trên máy
    except Exception:
        ctx = pw.chromium.launch_persistent_context(**kieu)                    # Chromium của Playwright
    return pw, ctx


def cho_yen(page, giay: int = 15) -> None:
    """Chờ trang tải xong; web KiotViet có kết nối chạy liên tục nên không bắt buộc 'yên' hẳn."""
    try:
        page.wait_for_load_state("networkidle", timeout=giay * 1000)
    except Exception:
        pass
    page.wait_for_timeout(1500)


def dang_o_trang_dang_nhap(page) -> bool:
    url = page.url.lower()
    return any(k in url for k in ("dang-nhap", "login", "signin", "id.kiotviet"))


def chup(page, thu_muc_anh: Path, ten: str) -> Path:
    """Chụp ảnh + lưu HTML trang (để Kế toán xem cấu trúc nút/ô khi KiotViet khác dự kiến)."""
    p = thu_muc_anh / f"{datetime.now():%Y%m%d-%H%M%S}_{ten}.png"
    try:
        page.screenshot(path=str(p), full_page=True)
        p.with_suffix(".html.txt").write_text(page.content(), encoding="utf-8")
    except Exception as e:  # chụp lỗi thì thôi, không che lỗi chính
        print(f"Không chụp được màn hình: {e}")
    return p


def _thay_kho(page, ten_kho: str) -> bool:
    return page.locator(f':text-is("{ten_kho}"):visible').count() > 0


def chon_kho(page, chu: dict, tm: dict, ten: str) -> bool:
    """KiotViet hỏi "Chọn kho hàng" (Chi nhánh Tô Hiệu, Kho hàng: Chọn kho) trước khi tạo phiếu → chọn Kho 21.
    Ô chọn của KiotViet là <select> ẨN + ô hiển thị riêng (thử thật 14/12/2026), nên thử lần lượt:
    (1) đặt giá trị cho <select> ẩn có lựa chọn Kho 21 (force); (2) bấm ô hiển thị "Chọn kho" rồi bấm "Kho 21 Tô Hiệu";
    (3) bấm ô rồi gõ tên kho + Enter. Trả True nếu đã chọn, False nếu không có hộp này."""
    hop = page.locator(f':text-is("{chu["hop_chon_kho"]}"):visible')
    if hop.count() == 0:
        return False
    kho = chu["ten_kho"]
    loi = []

    def cach_select():
        for i in range(page.locator("select").count()):
            sel = page.locator("select").nth(i)
            nhan = sel.evaluate("e => Array.from(e.options).map(o => o.text.trim())")
            if kho in nhan:
                sel.select_option(label=kho, force=True, timeout=5000)
                page.wait_for_timeout(800)
                if _thay_kho(page, kho):
                    return True
        return False

    def cach_bam():
        o = page.locator(':text-is("Chọn kho"):visible').last
        o.click(timeout=5000)
        page.wait_for_timeout(800)
        muc = page.locator(f':text-is("{kho}"):visible')
        if muc.count() == 0:
            return False
        muc.last.click(timeout=5000)
        page.wait_for_timeout(800)
        return _thay_kho(page, kho)

    def cach_go():
        page.locator(':text-is("Chọn kho"):visible').last.click(timeout=5000)
        page.keyboard.type(kho, delay=40)
        page.keyboard.press("Enter")
        page.wait_for_timeout(800)
        return _thay_kho(page, kho)

    ok = False
    for cach in (cach_select, cach_bam, cach_go):
        try:
            if cach():
                ok = True
                break
        except Exception as e:
            loi.append(f"{cach.__name__}: {str(e).splitlines()[0][:150]}")
    if not ok:
        chup(page, tm["anh-chup"], ten + "_khong-chon-duoc-kho")
        raise LoiPhieu(f"Không chọn được '{kho}' trong hộp Chọn kho hàng ({'; '.join(loi) or 'không thấy lựa chọn'}). "
                       "Dừng (đã lưu ảnh + HTML).")
    page.locator(f'button:has-text("{chu["nut_xac_nhan"]}"):visible').last.click(timeout=5000)
    page.wait_for_timeout(1500)
    if page.locator(f':text-is("{chu["hop_chon_kho"]}"):visible').count():
        chup(page, tm["anh-chup"], ten + "_chua-chon-duoc-kho")
        raise LoiPhieu("Đã chọn kho nhưng hộp Chọn kho hàng chưa đóng. Dừng.")
    return True


def lam_mot_phieu(ctx, ch: dict, viec: dict, tm: dict, chi_thu: bool) -> str:
    chu = ch["chu_tren_web"]
    page = ctx.new_page()
    ten = viec["xlsx"].stem
    try:
        page.goto(ch["dia_chi_nhap_hang"], wait_until="domcontentloaded")
        cho_yen(page)
        if dang_o_trang_dang_nhap(page):
            raise LoiPhieu("KiotViet đang đòi đăng nhập. Chạy: python nhap_phieu.py --dang-nhap")

        page.wait_for_timeout(2000)
        chon_kho(page, chu, tm, ten)
        van_ban = page.inner_text("body")
        if chu["ten_chi_nhanh"] not in van_ban:
            chup(page, tm["anh-chup"], ten + "_sai-chi-nhanh")
            raise LoiPhieu(f"Không thấy chi nhánh '{chu['ten_chi_nhanh']}' (Kho 21) trên màn hình. Dừng.")

        # 1. Nhập file (ô chọn file ẩn sau nút "Chọn file dữ liệu", chỉ có khi bảng hàng còn trống)
        o_file = page.locator("input[type=file]")
        if o_file.count() == 0:
            chup(page, tm["anh-chup"], ten + "_khong-thay-o-file")
            raise LoiPhieu("Không thấy nút Chọn file dữ liệu (bảng hàng phải trống). Dừng.")
        o_file.first.set_input_files(str(viec["xlsx"]))
        page.wait_for_timeout(1500)
        chon_kho(page, chu, tm, ten)            # có máy hỏi kho sau khi chọn file
        nut_th = page.get_by_role("button", name=re.compile(chu["nut_thuc_hien"], re.I))
        if nut_th.count() == 0:
            nut_th = page.get_by_text(chu["nut_thuc_hien"], exact=True)
        if nut_th.count():
            nut_th.first.click()
        cho_yen(page)
        page.wait_for_timeout(4000)
        chon_kho(page, chu, tm, ten)
        if chu["ten_kho"] not in page.inner_text("body"):
            chup(page, tm["anh-chup"], ten + "_khong-phai-kho-21")
            raise LoiPhieu(f"Trên phiếu không thấy kho '{chu['ten_kho']}'. Dừng, chưa lưu.")
        van_ban = page.inner_text("body")
        thieu = [d["ma"] for d in viec["dong"] if d["ma"] not in van_ban]
        if thieu:
            chup(page, tm["anh-chup"], ten + "_thieu-hang")
            raise LoiPhieu(f"Sau khi nhập file không thấy mã: {', '.join(thieu)}. Dừng, chưa lưu.")

        # 2. Nhà cung cấp
        o_ncc = page.get_by_placeholder(re.compile(chu["o_tim_ncc"], re.I)).first
        o_ncc.click()
        o_ncc.fill(viec["ma_ncc"])
        page.wait_for_timeout(2000)
        goi_y = page.get_by_text(viec["ma_ncc"], exact=False)
        if goi_y.count() == 0:
            chup(page, tm["anh-chup"], ten + "_khong-thay-ncc")
            raise LoiPhieu(f"Không tìm thấy NCC {viec['ma_ncc']}. Dừng, chưa lưu.")
        goi_y.last.click()
        page.wait_for_timeout(1500)

        # 3. Ghi chú
        if viec.get("ghi_chu"):
            o_gc = page.get_by_placeholder(re.compile(chu["o_ghi_chu"], re.I))
            if o_gc.count():
                o_gc.first.fill(viec["ghi_chu"])

        # 4. Kiểm tổng tiền trên màn hình
        van_ban = page.inner_text("body")
        tong_web = tien_sau_nhan(van_ban, chu["nhan_can_tra"])
        anh = chup(page, tm["anh-chup"], ten + "_truoc-luu")
        if tong_web is None or abs(tong_web - viec["tong"]) > 0.5:
            raise LoiPhieu(f"Tổng trên KiotViet {tong_web} khác tổng bảng kê {viec['tong']:,.0f}. Dừng, chưa lưu. Ảnh: {anh.name}")

        if chi_thu:
            input("CHẠY THỬ: đã dừng trước Lưu tạm. Anh xem màn hình Chrome rồi bấm Enter để đóng (không lưu)...")
            return "CHẠY THỬ, chưa lưu"

        # 5. Lưu tạm (KHÔNG BAO GIỜ bấm Hoàn thành)
        nut = page.get_by_role("button", name=re.compile(chu["nut_luu_tam"], re.I))
        if nut.count() == 0:
            nut = page.get_by_text(chu["nut_luu_tam"], exact=True)
        nut.first.click()
        cho_yen(page)
        page.wait_for_timeout(3000)
        anh = chup(page, tm["anh-chup"], ten + "_da-luu-tam")
        ma = re.search(r"PN\d{5,}", page.inner_text("body"))
        return f"ĐÃ LƯU TẠM {ma.group(0) if ma else '(chưa đọc được mã phiếu, xem ảnh)'} | tổng {viec['tong']:,.0f} | ảnh {anh.name}"
    except LoiPhieu:
        raise
    except Exception as e:
        anh = chup(page, tm["anh-chup"], ten + "_loi-trinh-duyet")
        raise LoiPhieu(f"Lỗi trình duyệt: {str(e).splitlines()[0][:200]}. Dừng, chưa lưu. Ảnh: {anh.name}")
    finally:
        if not chi_thu:
            page.close()


def lam_tat_ca(ch: dict, chi_thu: bool) -> int:
    goc = Path(ch["thu_muc_goc"]).expanduser()
    tm = thu_muc(goc)
    ds = sorted(tm["cho-nhap"].glob("*.xlsx"))
    if not ds:
        return 0
    pw, ctx = mo_chrome(ch)
    try:
        for xlsx in ds:
            gio = f"{datetime.now():%d/%m/%Y %H:%M}"
            van_tay = dau_van_tay(xlsx)
            try:
                if van_tay in da_lam(goc):
                    raise LoiPhieu(f"File này đã lưu tạm trước đây ({da_lam(goc)[van_tay].get('ket_qua')}). Không làm lại.")
                viec = doc_viec(xlsx)
                kq = lam_mot_phieu(ctx, ch, viec, tm, chi_thu)
                print(f"[{gio}] {xlsx.name}: {kq}")
                if not chi_thu:
                    ghi_da_lam(goc, van_tay, {"file": xlsx.name, "gio": gio, "ket_qua": kq})
                    chuyen(viec, tm["da-luu-tam"], f"{gio}\n{kq}\n")
            except LoiPhieu as e:
                print(f"[{gio}] {xlsx.name}: LỖI {e}")
                if chi_thu:
                    input("CHẠY THỬ: Chrome để nguyên để anh xem chỗ dừng. Bấm Enter để đóng...")
                if not chi_thu:
                    chuyen({"xlsx": xlsx, "json": xlsx.with_suffix(".json")}, tm["loi"], f"{gio}\nLỖI: {e}\n")
            if chi_thu:
                break
    finally:
        ctx.close()
        pw.stop()
    return len(ds)


def dang_nhap(ch: dict) -> None:
    pw, ctx = mo_chrome(ch)
    page = ctx.new_page()
    page.goto(ch["dia_chi_nhap_hang"])
    input("Anh đăng nhập KiotViet trong cửa sổ Chrome vừa mở (xác nhận thiết bị nếu được hỏi), "
          "vào được màn hình Nhập hàng thì bấm Enter ở đây...")
    ctx.close()
    pw.stop()


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description="Máy nhập phiếu KiotViet An Nhung")
    ap.add_argument("--dang-nhap", action="store_true", help="mở Chrome riêng để đăng nhập KiotViet lần đầu")
    ap.add_argument("--thu", action="store_true", help="làm 1 phiếu, dừng trước Lưu tạm")
    ap.add_argument("--theo-doi", action="store_true", help="chạy liên tục")
    a = ap.parse_args(argv)
    ch = doc_cau_hinh()
    if a.dang_nhap:
        return dang_nhap(ch)
    if not a.theo_doi:
        n = lam_tat_ca(ch, a.thu)
        print("Không có phiếu nào đang chờ." if n == 0 else "Xong.")
        return
    print(f"Đang theo dõi {ch['thu_muc_goc']}/cho-nhap, {ch['phut_theo_doi']} phút 1 lần. Ctrl+C để dừng.")
    while True:
        try:
            lam_tat_ca(ch, False)
        except Exception as e:  # mạng/Chrome lỗi: ghi lại rồi chờ lượt sau
            print(f"[{datetime.now():%d/%m %H:%M}] Lỗi chung: {e}")
        time.sleep(ch["phut_theo_doi"] * 60)


if __name__ == "__main__":
    sys.exit(main())
