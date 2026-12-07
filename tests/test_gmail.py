"""Kiểm thử kênh Gmail (lệnh + duyệt nháp qua email) mà không gọi Gmail thật.

Chạy:  python -m pytest tests/ -q
"""
from email.message import EmailMessage
from unittest.mock import patch

import pytest

import tests.test_agent as nen  # dùng chung môi trường giả (DATA_DIR tạm, KiotViet giả)
from agent import brain, config, kiotviet, storage
from agent.kenh import gmail
from agent.modules import dieu_khien, tra_loi_khach

ANH = "anh@example.com"


@pytest.fixture(autouse=True)
def email_moi_truong(monkeypatch):
    storage.khoi_tao()
    monkeypatch.setattr(config, "KENH_BAO_ANH", "email")
    monkeypatch.setattr(config, "GMAIL_DIA_CHI", ANH)
    monkeypatch.setattr(config, "GMAIL_MAT_KHAU_UD", "abcd efgh ijkl mnop")
    da_gui = []

    def gia_gui(chu_de, noi_dung, tra_loi=None):
        da_gui.append({"chu_de": chu_de, "noi_dung": noi_dung, "tra_loi": tra_loi})
        return "<id@annhung.agent>"

    with patch.object(gmail, "_gui_thu", side_effect=gia_gui), \
         patch.object(kiotviet, "_get", return_value={"data": [nen.SP]}):
        yield da_gui


def _thu(chu_de, noi_dung="", mid="<m1@mail.gmail.com>"):
    return {"chu_de": chu_de, "noi_dung": noi_dung, "message_id": mid, "tu": ANH, "cua_agent": False}


def _nhap(moi_truong, kenh="zalo", text="Bản cũ"):
    with patch.object(brain._client.beta.messages, "create",
                      return_value=nen._res("end_turn", [nen._block(type="text", text=text)])):
        bn_id = tra_loi_khach.xu_ly_tin_khach(kenh, "z1", "alo shop")
    thu = moi_truong[-1]
    assert f"[An Nhung DUYỆT #{bn_id}]" in thu["chu_de"]
    assert "OK" in thu["noi_dung"] and "SỬA" in thu["noi_dung"] and "BỎ" in thu["noi_dung"]
    return bn_id, thu["chu_de"]


def test_lenh_ton_qua_email_tra_loi_dung_luong(email_moi_truong):
    dieu_khien.xu_ly_thu(_thu("tồn ivermectin"))
    thu = email_moi_truong[-1]
    assert "Thuốc cầu trùng ABC" in thu["noi_dung"]
    assert thu["tra_loi"]["message_id"] == "<m1@mail.gmail.com>"  # nối vào luồng thư của anh


def test_thu_ghi_chu_khong_phai_lenh_thi_bo_qua(email_moi_truong):
    dieu_khien.xu_ly_thu(_thu("Ghi chú đi chợ", "mua rau"))
    assert email_moi_truong == []


def test_huong_dan(email_moi_truong):
    dieu_khien.xu_ly_thu(_thu("huongdan"))
    assert "DUYỆT NHÁP" in email_moi_truong[-1]["noi_dung"]


def test_lenh_bacsi_noi_dung_trong_than_thu(email_moi_truong):
    with patch.object(brain._client.beta.messages, "create",
                      return_value=nen._res("end_turn", [nen._block(type="text", text="1. Tóm tắt ca...")])) as goi:
        dieu_khien.xu_ly_thu(_thu("Bác sĩ", ""))  # không phải lệnh (bacsi phải viết liền)
        assert goi.call_count == 0
        dieu_khien.xu_ly_thu(_thu("bacsi", "heo 50kg sốt bỏ ăn 2 ngày"))
    assert "heo 50kg" in goi.call_args.kwargs["messages"][0]["content"]
    assert len(email_moi_truong) == 1  # không gửi thư "đang phân tích" cho đỡ rác
    assert "TƯ VẤN THÚ Y" in email_moi_truong[-1]["noi_dung"]


def test_lenh_khach_chi_goi_y_khong_can_duyet(email_moi_truong):
    with patch.object(brain._client.beta.messages, "create",
                      return_value=nen._res("end_turn", [nen._block(type="text", text="Dạ enro còn ạ")])):
        dieu_khien.xu_ly_thu(_thu("khach 5 enro"))
    assert "Gợi ý trả lời" in email_moi_truong[-1]["noi_dung"]
    assert "DUYỆT" not in email_moi_truong[-1]["chu_de"]


def test_duyet_ok_gui_khach_mot_lan(email_moi_truong):
    bn_id, chu_de = _nhap(email_moi_truong)
    with patch("agent.kenh.zalo.gui_tin") as zl:
        dieu_khien.xu_ly_thu(_thu("Re: " + chu_de, "OK"))
        dieu_khien.xu_ly_thu(_thu("Re: " + chu_de, "OK"))  # trả lời 2 lần không gửi trùng
    zl.assert_called_once_with("z1", "Bản cũ")
    assert storage.lay_ban_nhap(bn_id)["trang_thai"] == "da_gui"


def test_duyet_sua_roi_ok(email_moi_truong):
    bn_id, chu_de = _nhap(email_moi_truong)
    dieu_khien.xu_ly_thu(_thu("Re: " + chu_de, "SỬA: Dạ còn hàng anh ơi\nGiá 85.000đ"))
    assert storage.lay_ban_nhap(bn_id)["noi_dung"] == "Dạ còn hàng anh ơi\nGiá 85.000đ"
    assert f"#{bn_id}" in email_moi_truong[-1]["chu_de"]  # gửi lại bản sửa để anh xem
    with patch("agent.kenh.zalo.gui_tin") as zl:
        dieu_khien.xu_ly_thu(_thu("Re: " + chu_de, "ok"))
    zl.assert_called_once_with("z1", "Dạ còn hàng anh ơi\nGiá 85.000đ")


def test_duyet_bo(email_moi_truong):
    bn_id, chu_de = _nhap(email_moi_truong)
    with patch("agent.kenh.zalo.gui_tin") as zl:
        dieu_khien.xu_ly_thu(_thu("Re: " + chu_de, "Bỏ"))
        dieu_khien.xu_ly_thu(_thu("Re: " + chu_de, "OK"))
    zl.assert_not_called()
    assert storage.lay_ban_nhap(bn_id)["trang_thai"] == "da_bo"


def test_tra_loi_khong_ro_thi_hoi_lai(email_moi_truong):
    bn_id, chu_de = _nhap(email_moi_truong)
    dieu_khien.xu_ly_thu(_thu("Re: " + chu_de, "để mai tính"))
    assert "chưa hiểu" in email_moi_truong[-1]["noi_dung"]
    assert storage.lay_ban_nhap(bn_id)["trang_thai"] == "cho_duyet"


def test_bo_phan_trich_thu_cu():
    than = ("OK\r\n\r\nVào Th 7, 6 thg 12, 2026 vào lúc 23:59 Agent An Nhung <\r\n"
            "anh@example.com> đã viết:\r\n\r\n> SỬA: cái này là thư cũ\r\n")
    assert gmail.lay_noi_dung_moi(than) == "OK"
    assert gmail.lay_noi_dung_moi("Bỏ\n\nGửi từ iPhone của tôi") == "Bỏ"
    assert gmail.phan_tich_duyet("Sửa nội dung mới") == ("sua", "nội dung mới")
    assert gmail.phan_tich_duyet("Đồng ý") == ("ok", "")
    assert gmail.phan_tich_duyet("không biết") == ("", "")


# ---------- Đọc hộp thư (IMAP giả) ----------
def _raw(chu_de, than, tu=ANH, cua_agent=False):
    m = EmailMessage()
    m["From"], m["To"], m["Subject"], m["Message-ID"] = tu, ANH, chu_de, "<x@mail.gmail.com>"
    if cua_agent:
        m[gmail.DAU_HIEU] = "1"
    m.set_content(than)
    return m.as_bytes()


class ImapGia:
    def __init__(self, thu: dict, uidnext: int):
        self.thu, self.uidnext, self.store = thu, uidnext, []

    def login(self, *a):
        pass

    def select(self, *a):
        return "OK", [b"1"]

    def status(self, *a):
        return "OK", [f"INBOX (UIDNEXT {self.uidnext} UIDVALIDITY 7)".encode()]

    def uid(self, lenh, *a):
        if lenh == "SEARCH":
            assert "in:sent" in a[-1]
            return "OK", [" ".join(str(u) for u in self.thu).encode()]
        if lenh == "FETCH":
            nhan, raw = self.thu[int(a[0])]
            return "OK", [(f"{a[0]} (X-GM-LABELS ({nhan}) BODY[] {{1}}".encode(), raw), b")"]
        if lenh == "STORE":
            self.store.append(a)
            return "OK", []

    def logout(self):
        pass


def test_doc_hop_thu_chi_nhan_thu_anh_gui(monkeypatch):
    storage.kv_set("gmail_uid_cuoi", None)
    nhan = []
    chay = gmail.ChayGmail(nhan.append)
    # Lần đầu: chỉ ghi mốc, không đọc thư cũ
    monkeypatch.setattr(gmail.imaplib, "IMAP4_SSL", lambda *a, **k: ImapGia({}, 10))
    chay.mot_luot()
    assert storage.kv_get("gmail_uid_cuoi") == "9"

    hop = {
        10: ("\\Inbox \\Sent", _raw("ton enro", "")),                                # anh gửi: nhận
        11: ("\\Inbox", _raw("ton enro", "")),                                       # giả địa chỉ anh: bỏ
        12: ("\\Inbox \\Sent", _raw("[An Nhung] Tồn kho", "...", cua_agent=True)),   # thư của agent: bỏ
        13: ("\\Inbox \\Sent", _raw("ton enro", "", tu="nguoila@example.com")),      # bỏ
    }
    imap = ImapGia(hop, 14)
    monkeypatch.setattr(gmail.imaplib, "IMAP4_SSL", lambda *a, **k: imap)
    chay.mot_luot()
    assert [t["chu_de"] for t in nhan] == ["ton enro"]
    assert storage.kv_get("gmail_uid_cuoi") == "13"
    assert imap.store and gmail.NHAN in imap.store[0][-1]  # thư agent được gắn nhãn
    chay.mot_luot()  # không đọc lại thư cũ
    assert len(nhan) == 1


def test_tra_kho_dung_tham_so_name_va_cong_ton_cac_kho():
    sp = {"code": "IV1", "fullName": "Á Châu Ivermectin - 10ml (Lọ)", "basePrice": 12000, "unit": "Lọ",
          "description": "<p>Trị <b>nội ngoại</b> ký sinh</p>",
          "inventories": [{"branchName": "Tô Hiệu", "onHand": 3}, {"branchName": "Kho 21 Tô Hiệu", "onHand": 7},
                          {"branchName": "Kho kế hoạch", "onHand": 0}]}
    with patch.object(kiotviet, "_get", return_value={"data": [sp]}) as g:
        ds = kiotviet.tim_san_pham("ivermectin")
    assert g.call_args.args[1]["name"] == "ivermectin"
    assert ds[0]["ton"] == 10 and ds[0]["mo_ta"] == "Trị nội ngoại ký sinh"
    dong = kiotviet.dinh_dang_sp(ds, mo_ta=False)
    assert "Tồn: 10 Lọ (Tô Hiệu 3, Kho 21 Tô Hiệu 7)" in dong and "Mô tả" not in dong


def test_bao_cao_lich_trinh_tu_dong_khong_tra_loi_chua_hieu(email_moi_truong):
    # Báo cáo do lịch trình tự động gửi (không có header của agent) và thư anh trả lời báo cáo:
    # agent phải im lặng, không gửi "Em chưa hiểu thư này".
    dieu_khien.xu_ly_thu(_thu("[An Nhung] Tin khách 07h50 – 1 việc", "TÓM TẮT: ..."))
    dieu_khien.xu_ly_thu(_thu("Re: [An Nhung] Tin khách 07h50 – 1 việc", "Công ty ngưng sản xuất"))
    assert email_moi_truong == []


def test_nhap_thu_duyet_ok_sua_bo_khong_gui_khach(email_moi_truong):
    with patch.object(dieu_khien.facebook, "gui_messenger") as fb, patch.object(dieu_khien.zalo, "gui_tin") as zl:
        dieu_khien.xu_ly_thu(_thu("thuduyet"))
        chu_de = email_moi_truong[-1]["chu_de"]
        bn_id = gmail.MA_DUYET.search(chu_de).group(1)
        assert "NHÁP THỬ" in email_moi_truong[-1]["noi_dung"]

        dieu_khien.xu_ly_thu(_thu("Re: " + chu_de, "SỬA: Dạ còn 5 chai ạ"))
        assert storage.lay_ban_nhap(bn_id)["noi_dung"] == "Dạ còn 5 chai ạ"
        dieu_khien.xu_ly_thu(_thu("Re: " + chu_de, "OK"))
        assert storage.lay_ban_nhap(bn_id)["trang_thai"] == "da_gui"
        assert "Không gửi cho ai" in email_moi_truong[-1]["noi_dung"]

        dieu_khien.xu_ly_thu(_thu("thuduyet"))
        chu_de2 = email_moi_truong[-1]["chu_de"]
        bn2 = gmail.MA_DUYET.search(chu_de2).group(1)
        dieu_khien.xu_ly_thu(_thu("Re: " + chu_de2, "BỎ"))
        assert storage.lay_ban_nhap(bn2)["trang_thai"] == "da_bo"
    fb.assert_not_called()
    zl.assert_not_called()
