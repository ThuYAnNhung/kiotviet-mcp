"""Máy nhập phiếu KiotViet An Nhung (chạy trên máy tính của anh An, Windows hoặc Mac).

Vì sao cần: KiotViet Public API từ chối phiếu nhập có hàng quản lý lô/hạn dùng (thử thật 14/12/2026), và tài khoản
KiotViet bắt buộc thiết bị tin cậy. Chương trình này chạy TRÊN MÁY ĐÃ TIN CẬY, mở web KiotViet bằng Chrome và làm
đúng các bước người làm: + Nhập hàng → Chọn file dữ liệu → chọn NCC → ghi chú → kiểm tổng tiền → LƯU TẠM.

Không bao giờ bấm "Hoàn thành". Anh An (hoặc anh em) kiểm phiếu tạm rồi tự bấm Hoàn thành.

Cách giao việc: Kế toán bỏ vào thư mục  <thu_muc_goc>/cho-nhap/  hai file cùng tên:
    Hanvet_13-12.xlsx   (đúng mẫu "MauFileNhapHang" của KiotViet, có cột Lô/Hạn sử dụng)
    Hanvet_13-12.json   {"ma_ncc": "NCC000045", "tong_tien": 10761000, "so_hoa_don": "00012345",
                         "lech_gia": [{"ten": "Hantox 50ml", "cu": 17700, "moi": 18200}], "ghi_chu": "..."}
    so_hoa_don BẮT BUỘC (chuỗi, hoặc danh sách khi 1 phiếu gộp nhiều HĐ, vd Eco 5% + KCT).
    Ghi chú phiếu do máy ghép, LUÔN mở đầu bằng số HĐ (luật anh An 14/12/2026):
        "HĐ 00012345 | Lệch giá: Hantox 50ml 17,700 → 18,200 | ..."
    Thưởng bia, chiết khấu cuối tháng KHÔNG ghi vào phiếu.
Thư mục gốc nên là một thư mục Google Drive được "Google Drive cho máy tính" đồng bộ về máy.

Chạy:
    python nhap_phieu.py --dang-nhap     # lần đầu: mở Chrome riêng để anh đăng nhập KiotViet + xác nhận thiết bị
    python nhap_phieu.py --thu           # làm 1 phiếu nhưng DỪNG trước Lưu tạm, để anh xem màn hình
    python nhap_phieu.py                 # làm hết phiếu đang chờ rồi thoát
    python nhap_phieu.py --theo-doi      # chạy liên tục, 2 phút xem thư mục 1 lần
    python nhap_phieu.py --kiem-file     # chỉ nhập thử các file trong thu-file/ (KHÔNG làm phiếu, không lưu)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import sys
import tempfile
import time
import zipfile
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


class LoiDinhDang(LoiPhieu):
    """KiotViet trả "Tệp tin không đúng định dạng". Nhật ký mạng 15/12/2026: lỗi do máy chủ KiotViet, NGẪU NHIÊN
    (cùng 1 file lượt này nhận, lượt sau chê; khi chê máy chủ trả lời chậm 6–12 giây, khi nhận < 1 giây).
    Chưa lưu gì → mở trang mới và thử lại."""


SO_LAN_THU_FILE = 8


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
    return {"xlsx": xlsx, "json": js, "dong": dong, "tong": tong, **tt, "ghi_chu": ghep_ghi_chu(tt)}


def _tien(x) -> str:
    return f"{so(x):,.0f}"


def ghep_ghi_chu(tt: dict) -> str:
    """Ghi chú phiếu: 'HĐ <số> | Lệch giá: <tên> <cũ> → <mới>; ... | <ghi chú thêm>'. Thiếu số HĐ thì lỗi."""
    shd = tt.get("so_hoa_don")
    ds = [str(x).strip() for x in (shd if isinstance(shd, list) else [shd]) if x not in (None, "") and str(x).strip()]
    if not ds:
        raise LoiPhieu("File .json thiếu so_hoa_don: ghi chú phiếu phải mở đầu bằng số hóa đơn.")
    phan = ["HĐ " + ", ".join(ds)]
    lech = []
    for m in tt.get("lech_gia") or []:
        if isinstance(m, dict):
            lech.append(f"{m['ten']} {_tien(m['cu'])} → {_tien(m['moi'])}")
        elif str(m).strip():
            lech.append(str(m).strip())
    if lech:
        phan.append("Lệch giá: " + "; ".join(lech))
    them = str(tt.get("ghi_chu") or "").strip()
    if them:
        phan.append(them)
    return " | ".join(phan)


def ban_sao_cuc_bo(xlsx: Path) -> Path:
    """Chép file sang thư mục tạm trên ổ máy, tên chữ không dấu, rồi mới đưa cho Chrome.

    Vì sao: 15/12/2026 --kiem-file đọc thẳng từ thư mục Google Drive thì 6/7 file bị KiotViet báo
    "Tệp tin không đúng định dạng", dù file T3 và T5 giống hệt nhau về cấu trúc (chỉ khác 1 dòng hàng) và T5 được nhận.
    Nghi Chrome đọc file Google Drive (chế độ trực tuyến) không trọn. Bản sao cục bộ loại bỏ khả năng đó."""
    du_lieu = xlsx.read_bytes()
    if len(du_lieu) < 100 or du_lieu[:2] != b"PK":
        raise LoiPhieu(f"File {xlsx.name} đọc ra {len(du_lieu)} byte, không phải file Excel (Google Drive chưa tải xong?).")
    dich = Path(tempfile.mkdtemp(prefix="kv_nhap_")) / "phieu_nhap.xlsx"
    dich.write_bytes(du_lieu)
    if not zipfile.is_zipfile(dich):
        raise LoiPhieu(f"File {xlsx.name} hỏng (không mở được như file Excel).")
    return dich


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


def nhin_thay(page, chu_hien: str, trong: str = ""):
    """Phần tử đang hiện có đúng chữ (KiotViet dùng thẻ <a> làm nút, không phải <button>)."""
    return page.locator(f'{trong} :text-is("{chu_hien}"):visible'.strip())


JS_CHON_KHO = """(kho) => {
  const w = document.querySelector('.k-window-select-warehouse');
  if (!w) return 'khong-co-hop';
  const s = w.querySelector('select');
  if (!s) return 'khong-co-o-chon';
  const o = [...s.options].find(x => x.text.trim() === kho);
  if (!o) return 'khong-co-lua-chon: ' + [...s.options].map(x => x.text.trim()).join(', ');
  const dd = window.jQuery && window.jQuery(s).data('kendoDropDownList');
  if (dd) { dd.value(o.value); dd.trigger('change'); }
  else { s.value = o.value; s.dispatchEvent(new Event('change', {bubbles: true})); }
  return 'ok';
}"""


def bo_qua_ban_nhap(page) -> bool:
    """KiotViet hỏi "Mở bản nháp" (bản nháp còn trong trình duyệt từ lần chạy trước, chưa lưu lên máy chủ)
    → bấm "Bỏ qua" để bắt đầu phiếu trắng. Không đụng phiếu nào trên máy chủ. (Ảnh anh An gửi 14/12/2026.)"""
    if page.locator(':text("Mở bản nháp"):visible').count() == 0:
        return False
    nut = page.locator(':text-is("Bỏ qua"):visible')
    if nut.count() == 0:
        raise LoiPhieu("Thấy hộp 'Mở bản nháp' nhưng không thấy nút Bỏ qua. Dừng.")
    nut.last.click(timeout=5000)
    page.wait_for_timeout(1500)
    return True


def chon_kho(page, chu: dict, tm: dict, ten: str) -> bool:
    """KiotViet hỏi "Chọn kho hàng" (khung .k-window-select-warehouse, ô chọn Kendo trên <select> ẩn, nút <a>Xác nhận</a>;
    xem HTML thật 14/12/2026) → chọn Kho 21 rồi Xác nhận. Trả True nếu đã chọn, False nếu không có hộp này."""
    hop = page.locator(".k-window-select-warehouse:visible")
    if hop.count() == 0:
        return False
    kho = chu["ten_kho"]
    kq = page.evaluate(JS_CHON_KHO, kho)
    page.wait_for_timeout(800)
    if kq != "ok" or hop.locator(f':text-is("{kho}"):visible').count() == 0:
        chup(page, tm["anh-chup"], ten + "_khong-chon-duoc-kho")
        raise LoiPhieu(f"Không chọn được '{kho}' trong hộp Chọn kho hàng ({kq}). Dừng (đã lưu ảnh + HTML).")
    nhin_thay(page, chu["nut_xac_nhan"], ".k-window-select-warehouse").last.click(timeout=5000)
    page.wait_for_timeout(1500)
    if page.locator(".k-window-select-warehouse:visible").count():
        chup(page, tm["anh-chup"], ten + "_chua-dong-hop-kho")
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
        if bo_qua_ban_nhap(page):
            cho_yen(page)
        chon_kho(page, chu, tm, ten)
        van_ban = page.inner_text("body")
        if chu["ten_chi_nhanh"] not in van_ban:
            chup(page, tm["anh-chup"], ten + "_sai-chi-nhanh")
            raise LoiPhieu(f"Không thấy chi nhánh '{chu['ten_chi_nhanh']}' (Kho 21) trên màn hình. Dừng.")

        # 1. Nhập file (ô chọn file ẩn sau nút "Chọn file dữ liệu", chỉ có khi bảng hàng còn trống)
        o_file = page.locator("input#files[type=file]")
        if o_file.count() == 0:
            o_file = page.locator("input[type=file][title*='file dữ liệu']")
        if o_file.count() == 0:
            chup(page, tm["anh-chup"], ten + "_khong-thay-o-file")
            raise LoiPhieu("Không thấy nút Chọn file dữ liệu (bảng hàng phải trống). Dừng.")
        kich_thuoc = viec["xlsx"].stat().st_size
        print(f"File: {viec['xlsx']} ({kich_thuoc} byte, đầu file {viec['xlsx'].read_bytes()[:2]!r})")
        mang = []          # ghi lại các lần web gửi/nhận khi nhập file, để biết KiotViet chê file vì sao

        tra_loi = []       # chỉ giữ lại, đọc nội dung sau (không gọi lệnh chờ trong lúc nhận sự kiện)

        def ghi_mang(r):
            rq = r.request
            if rq.resource_type in ("xhr", "fetch") and (
                    rq.method == "POST" or any(k in r.url.lower() for k in ("import", "upload", "excel", "file"))):
                tra_loi.append(r)
        page.on("response", ghi_mang)
        page.on("console", lambda m: mang.append(f"console {m.type}: {m.text[:500]}") if m.type in ("error", "warning") else None)
        # Bấm nút như người (hộp chọn file của trình duyệt). Có lần KiotViet không nhận file mà không báo gì
        # (14/12/2026 16:09) → chờ thấy mã hàng đầu tiên trên bảng, chưa thấy thì chọn lại, tối đa 3 lần.
        ban_sao = ban_sao_cuc_bo(viec["xlsx"])
        print(f"Bản sao cục bộ: {ban_sao}")
        ma_dau = viec["dong"][0]["ma"]
        da_vao = False
        for lan in range(1, 4):
            try:
                if lan == 2:
                    raise RuntimeError("lần 2 đặt thẳng vào ô file")
                with page.expect_file_chooser(timeout=8000) as fc:
                    page.locator(".k-upload-button:visible").first.click(timeout=5000)
                fc.value.set_files(str(ban_sao))
                print(f"Lần {lan}: đã chọn file qua nút Chọn file dữ liệu.")
            except Exception as e:
                print(f"Lần {lan}: đặt thẳng file vào ô file ({str(e).splitlines()[0][:80]}).")
                page.locator("input#files[type=file]").first.set_input_files(str(ban_sao))
            for _ in range(15):
                page.wait_for_timeout(1000)
                chon_kho(page, chu, tm, ten)
                nut_th = nhin_thay(page, chu["nut_thuc_hien"])
                if nut_th.count():
                    nut_th.last.click(timeout=10000)
                if page.locator(':text("không đúng định dạng"):visible').count():
                    break
                if page.locator(f'.k-grid :text("{ma_dau}"), table :text("{ma_dau}")').count() or \
                        ma_dau in page.inner_text("body"):
                    da_vao = True
                    break
            if da_vao or page.locator(':text("không đúng định dạng"):visible').count():
                break
            if page.locator(".k-upload-button:visible").count() == 0:
                break
        print("Hàng đã vào bảng." if da_vao else "Chọn file 3 lần, hàng chưa vào bảng.")
        page.wait_for_timeout(6000)
        page.remove_listener("response", ghi_mang)
        for r in tra_loi:
            try:
                mang.append(f"{r.request.method} {r.status} {r.url}\n{(r.text() or '')[:3000]}")
            except Exception as e:
                mang.append(f"{r.request.method} {r.status} {r.url} (không đọc được nội dung: {e})")
        loi_file = page.locator(':text("không đúng định dạng"):visible')
        if loi_file.count() or mang:
            anh = chup(page, tm["anh-chup"], ten + ("_file-sai-dinh-dang" if loi_file.count() else "_sau-chon-file"))
            nk = anh.with_suffix(".mang.txt")
            nk.write_text("\n\n".join(mang) or "(không có lần gửi/nhận nào)", encoding="utf-8")
            print(f"Nhật ký web khi nhập file: {nk.name} ({len(mang)} mục)")
            for m in mang[:8]:
                print("  " + m.replace("\n", " | ")[:300])
        if loi_file.count():
            raise LoiDinhDang("KiotViet báo tệp tin không đúng định dạng. Chưa lưu.")
        chon_kho(page, chu, tm, ten)            # có máy hỏi kho sau khi chọn file
        nut_th = nhin_thay(page, chu["nut_thuc_hien"])
        if nut_th.count():
            nut_th.last.click(timeout=10000)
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
        o_ncc = page.locator("#idSupplierSearchTerm")
        if o_ncc.count() == 0:
            o_ncc = page.get_by_placeholder(re.compile(chu["o_tim_ncc"], re.I))
        o_ncc = o_ncc.first
        o_ncc.click()
        o_ncc.fill(viec["ma_ncc"])
        page.wait_for_timeout(2000)
        # Danh sách gợi ý chỉ hiện TÊN + SỐ ĐIỆN THOẠI (không hiện mã NCC): <li suggestion val="Công ty Hanvet">
        # (HTML thật 14/12/2026). Tìm theo mã thì phải ra đúng 1 gợi ý mới bấm.
        goi_y = page.locator("li[suggestion]:visible")
        if goi_y.count() != 1:
            chup(page, tm["anh-chup"], ten + "_khong-thay-ncc")
            raise LoiPhieu(f"Tìm NCC {viec['ma_ncc']} ra {goi_y.count()} gợi ý (cần đúng 1). Dừng, chưa lưu.")
        ten_goi_y = (goi_y.first.get_attribute("val") or goi_y.first.inner_text()).strip()
        if viec.get("ten_ncc") and viec["ten_ncc"].lower() not in ten_goi_y.lower():
            chup(page, tm["anh-chup"], ten + "_sai-ncc")
            raise LoiPhieu(f"Mã {viec['ma_ncc']} ra '{ten_goi_y}', khác tên NCC '{viec['ten_ncc']}'. Dừng, chưa lưu.")
        goi_y.first.click()
        page.wait_for_timeout(1500)
        print(f"Đã chọn NCC: {ten_goi_y} ({viec['ma_ncc']})")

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
        nut = nhin_thay(page, chu["nut_luu_tam"])     # <a ng-click="saveData(false)">Lưu tạm</a>
        if nut.count() == 0:
            raise LoiPhieu("Không thấy nút Lưu tạm. Dừng, chưa lưu.")
        if chu["nut_hoan_thanh"] in (nut.last.inner_text() or ""):
            raise LoiPhieu("Nút tìm được là Hoàn thành, không bấm. Dừng.")
        nut.last.click(timeout=10000)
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
                for lan in range(1, SO_LAN_THU_FILE + 1):
                    try:
                        kq = lam_mot_phieu(ctx, ch, viec, tm, chi_thu)
                        break
                    except LoiDinhDang:
                        if lan == SO_LAN_THU_FILE:
                            raise LoiPhieu(f"KiotViet chê định dạng {lan} lần liền. Chưa lưu, anh nhập tay hoặc chạy lại sau.")
                        print(f"KiotViet chê định dạng (lần {lan}), máy chủ chập chờn: chờ 15 giây rồi thử lại.")
                        time.sleep(15)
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


def kiem_file(ch: dict) -> int:
    """KIỂM FILE (không làm phiếu, không chọn NCC, không lưu): lần lượt nhập từng file trong <thu_muc_goc>/thu-file/
    vào màn hình Nhập hàng, ghi KiotViet nhận hay chê, rồi đóng trang. Dùng để tìm vì sao KiotViet báo
    "Tệp tin không đúng định dạng" (14/12/2026: file 16:04 nhận, file 16:18 bị chê). Kết quả ghi vào thu-file/ket-qua.txt."""
    goc = Path(ch["thu_muc_goc"]).expanduser()
    tm = thu_muc(goc)
    thu = goc / "thu-file"
    thu.mkdir(parents=True, exist_ok=True)
    ds = sorted(thu.glob("*.xlsx"))
    if not ds:
        print(f"Không có file nào trong {thu}.")
        return 0
    chu = ch["chu_tren_web"]
    pw, ctx = mo_chrome(ch)
    dong_kq = []
    try:
        # Mỗi file thử tới khi được nhận, tối đa SO_LAN_THU_FILE lần (máy chủ KiotViet chê ngẫu nhiên).
        for luot, xlsx in [(l, x) for l in range(1, SO_LAN_THU_FILE + 1) for x in ds]:
            if any(d.startswith(f"{xlsx.name}: NHẬN") for d in dong_kq):
                continue                      # file đã được nhận ở lần trước, không thử nữa
            ten = f"kiem_L{luot}_" + xlsx.stem
            page = ctx.new_page()
            nhat_ky = []      # mọi lần web gửi/nhận khi nhập file + lỗi console, để biết KiotViet chê vì sao
            t0 = time.time()

            def ghi_rq(rq, nk=nhat_ky, t0=t0):
                if rq.resource_type in ("xhr", "fetch") and rq.method != "GET":
                    try:
                        co = len(rq.post_data_buffer or b"")
                    except Exception:
                        co = -1
                    nk.append(f"{time.time()-t0:6.1f}s GỬI {rq.method} {rq.url} ({co} byte)")

            def ghi_rs(r, nk=nhat_ky, t0=t0):
                rq = r.request
                if rq.resource_type in ("xhr", "fetch") and (rq.method != "GET" or any(
                        x in r.url.lower() for x in ("import", "upload", "excel", "file"))):
                    try:
                        than = (r.text() or "")[:1500]
                    except Exception as e:
                        than = f"(không đọc được: {e})"
                    nk.append(f"{time.time()-t0:6.1f}s NHẬN {r.status} {rq.method} {r.url}\n    {than}")
            page.on("request", ghi_rq)
            page.on("response", ghi_rs)
            page.on("console", lambda m, nk=nhat_ky, t0=t0: nk.append(
                f"{time.time()-t0:6.1f}s console {m.type}: {m.text[:500]}") if m.type in ("error", "warning") else None)
            page.on("pageerror", lambda e, nk=nhat_ky, t0=t0: nk.append(f"{time.time()-t0:6.1f}s LỖI JS: {str(e)[:500]}"))
            try:
                ma = [d["ma"] for d in doc_file_excel(xlsx)]
                ban_sao = ban_sao_cuc_bo(xlsx)
                page.goto(ch["dia_chi_nhap_hang"], wait_until="domcontentloaded")
                cho_yen(page)
                if dang_o_trang_dang_nhap(page):
                    raise LoiPhieu("KiotViet đang đòi đăng nhập. Chạy: python3 nhap_phieu.py --dang-nhap")
                page.wait_for_timeout(2000)
                if bo_qua_ban_nhap(page):
                    cho_yen(page)
                chon_kho(page, chu, tm, ten)
                try:
                    with page.expect_file_chooser(timeout=8000) as fc:
                        page.locator(".k-upload-button:visible").first.click(timeout=5000)
                    fc.value.set_files(str(ban_sao))
                except Exception:
                    page.locator("input#files[type=file]").first.set_input_files(str(ban_sao))
                nhat_ky.append(f"{time.time()-t0:6.1f}s đã chọn file {xlsx.name} ({ban_sao.stat().st_size} byte)")
                kq = "KHÔNG PHẢN ỨNG (không báo lỗi, hàng không vào bảng)"
                for _ in range(20):
                    page.wait_for_timeout(1000)
                    chon_kho(page, chu, tm, ten)
                    nut_th = nhin_thay(page, chu["nut_thuc_hien"])
                    if nut_th.count():
                        nhat_ky.append(f"{time.time()-t0:6.1f}s bấm Thực hiện")
                        nut_th.last.click(timeout=10000)
                    if page.locator(':text("không đúng định dạng"):visible').count():
                        kq = "BỊ CHÊ: tệp tin không đúng định dạng"
                        break
                    van_ban = page.inner_text("body")
                    vao = [m for m in ma if m in van_ban]
                    if len(vao) == len(ma):
                        kq = f"NHẬN: {len(vao)}/{len(ma)} mã vào bảng"
                        break
                    if vao:
                        kq = f"NHẬN MỘT PHẦN: {len(vao)}/{len(ma)} mã ({', '.join(vao)})"
                anh = chup(page, tm["anh-chup"], ten)
                page.wait_for_timeout(1500)
                anh.with_suffix(".mang.txt").write_text(kq + "\n" + "\n".join(nhat_ky) + "\n", encoding="utf-8")
            except LoiPhieu as e:
                kq = f"LỖI: {e}"
            except Exception as e:
                kq = f"LỖI TRÌNH DUYỆT: {str(e).splitlines()[0][:200]}"
            finally:
                page.close()          # không lưu gì, bỏ trang
            print(f"Lần {luot} {xlsx.name}: {kq}")
            dong_kq.append(f"{xlsx.name}: {kq} (lần {luot})")
    finally:
        ctx.close()
        pw.stop()
    (thu / "ket-qua.txt").write_text(f"{datetime.now():%d/%m/%Y %H:%M}\n" + "\n".join(dong_kq) + "\n", encoding="utf-8")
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
    ap.add_argument("--kiem-file", action="store_true", help="chỉ nhập thử các file trong thu-file/, không lưu")
    a = ap.parse_args(argv)
    ch = doc_cau_hinh()
    if a.dang_nhap:
        return dang_nhap(ch)
    if a.kiem_file:
        kiem_file(ch)
        print("Xong kiểm file. Kết quả ở thu-file/ket-qua.txt")
        return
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
