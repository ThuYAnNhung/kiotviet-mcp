"""Gmail: kênh điều khiển của anh (thay Telegram).

- Agent gửi thư từ Gmail của anh cho chính anh (SMTP, mật khẩu ứng dụng).
- Mỗi phút agent đọc hộp thư (IMAP) tìm thư ANH GỬI (có nhãn Đã gửi của Gmail):
    • trả lời thư nháp "[An Nhung DUYỆT #mã]": OK / SỬA: nội dung mới / BỎ
    • thư mới có tiêu đề là lệnh: ton ..., bacsi ..., khach ..., dangbai, chiphi, model, huongdan
- Chỉ thư có nhãn Đã gửi mới được tính, nên người ngoài giả địa chỉ của anh cũng không ra lệnh được.
"""
import email
import imaplib
import logging
import re
import smtplib
import threading
import unicodedata
from email.message import EmailMessage
from email.policy import default as CHINH_SACH
from email.utils import make_msgid

from .. import config, storage

log = logging.getLogger(__name__)

NHAN = "AnNhung-Agent"  # nhãn Gmail gom thư của agent cho gọn
DAU_HIEU = "X-AnNhung-Agent"  # đánh dấu thư do agent gửi để không tự đọc lại
MA_DUYET = re.compile(r"DUY[ỆE]T\s*#([0-9a-f]{10})", re.IGNORECASE)
CHU_KY = re.compile(r"^(Gửi từ|Sent from|Được gửi từ)\b", re.IGNORECASE)


# ---------- Gửi ----------
def _dia_chi() -> str:
    return config.GMAIL_DIA_CHI


def _mat_khau() -> str:
    return config.GMAIL_MAT_KHAU_UD.replace(" ", "")


def _gui_thu(chu_de: str, noi_dung: str, tra_loi: dict | None = None) -> str:
    thu = EmailMessage()
    thu["From"] = f"Agent An Nhung <{_dia_chi()}>"
    thu["To"] = _dia_chi()
    if tra_loi and tra_loi.get("message_id"):
        goc = tra_loi.get("chu_de") or chu_de
        thu["Subject"] = goc if goc.lower().startswith("re:") else f"Re: {goc}"
        thu["In-Reply-To"] = tra_loi["message_id"]
        thu["References"] = tra_loi["message_id"]
    else:
        thu["Subject"] = chu_de
    thu["Message-ID"] = make_msgid(domain="annhung.agent")
    thu[DAU_HIEU] = "1"
    thu.set_content(noi_dung)
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=30) as s:
        s.login(_dia_chi(), _mat_khau())
        s.send_message(thu)
    return thu["Message-ID"]


def gui(text: str, tra_loi: dict | None = None) -> None:
    """Gửi thông báo cho anh. Tiêu đề lấy từ dòng đầu của nội dung."""
    dong_dau = next((d.strip() for d in text.splitlines() if d.strip()), "Thông báo")
    try:
        _gui_thu(f"[An Nhung] {dong_dau[:80]}", text, tra_loi)
    except Exception as e:  # noqa: BLE001
        log.error("Không gửi được Gmail: %s", e)


def gui_ban_nhap(tieu_de: str, noi_dung: str, bn_id: str) -> None:
    dong_dau = next((d.strip() for d in tieu_de.splitlines() if d.strip()), "Bản nháp")
    than = (
        f"{tieu_de}\n\n━━━━━━━━━━\n{noi_dung}\n━━━━━━━━━━\n\n"
        "ANH TRẢ LỜI THƯ NÀY:\n"
        "  OK          → gửi/đăng đúng nội dung trên\n"
        "  SỬA: <nội dung mới>  → em lưu bản mới và gửi anh xem lại\n"
        "  BỎ          → hủy\n\n"
        f"Mã nháp: {bn_id}"
    )
    try:
        _gui_thu(f"[An Nhung DUYỆT #{bn_id}] {dong_dau[:70]}", than)
    except Exception as e:  # noqa: BLE001
        log.error("Không gửi được bản nháp qua Gmail: %s", e)


# ---------- Đọc thư anh gửi ----------
def bo_dau(s: str) -> str:
    s = unicodedata.normalize("NFD", s.replace("đ", "d").replace("Đ", "D"))
    return "".join(c for c in s if unicodedata.category(c) != "Mn").lower()


def lay_noi_dung_moi(than: str) -> str:
    """Bỏ phần trích thư cũ ('Vào ... đã viết:', dòng '>') và chữ ký điện thoại."""
    dong = than.replace("\r\n", "\n").split("\n")
    for i, d in enumerate(dong):
        if d.lstrip().startswith(">"):
            dong = dong[:i]
            break
    # Dòng "Vào <ngày> ... đã viết:" / "On ... wrote:" có thể bị ngắt thành 2–3 dòng ở cuối
    for i in range(max(0, len(dong) - 4), len(dong)):
        if re.match(r"^\s*(Vào|On)\s", dong[i]) and re.search(r"(viết|wrote):?\s*$", " ".join(dong[i:]).strip()):
            dong = dong[:i]
            break
    dong = [d for d in dong if not CHU_KY.match(d.strip())]
    return "\n".join(dong).strip()


def phan_tich_duyet(noi_dung: str) -> tuple[str, str]:
    """Trả về (hanh_dong, noi_dung_sua). hanh_dong: ok | sua | bo | ''."""
    noi_dung = unicodedata.normalize("NFC", noi_dung).strip()
    if not noi_dung:
        return "", ""
    m = re.match(r"^\s*s[uưửứừữự]a\b\s*:?\s*", noi_dung, flags=re.IGNORECASE)
    if m:
        return "sua", noi_dung[m.end():].strip()
    tu = re.split(r"[\s.,!:]+", bo_dau(noi_dung.split("\n", 1)[0]).strip())[0]
    if tu in ("ok", "oke", "gui", "duyet", "dong"):
        return "ok", ""
    if tu in ("bo", "huy"):
        return "bo", ""
    return "", ""


def _than_thu(thu) -> str:
    phan = thu.get_body(preferencelist=("plain", "html"))
    if phan is None:
        return ""
    text = phan.get_content()
    if phan.get_content_type() == "text/html":
        text = re.sub(r"<br\s*/?>|</p>|</div>", "\n", text, flags=re.IGNORECASE)
        text = re.sub(r"<blockquote.*", "", text, flags=re.IGNORECASE | re.DOTALL)
        text = re.sub(r"<[^>]+>", "", text)
    return text


def doc_thu(raw: bytes) -> dict:
    thu = email.message_from_bytes(raw, policy=CHINH_SACH)
    return {
        "chu_de": str(thu.get("Subject", "")).strip(),
        "tu": email.utils.parseaddr(str(thu.get("From", "")))[1].lower(),
        "message_id": str(thu.get("Message-ID", "")).strip(),
        "cua_agent": thu.get(DAU_HIEU) is not None,
        "noi_dung": lay_noi_dung_moi(_than_thu(thu)),
    }


class ChayGmail(threading.Thread):
    """Mỗi CHU_KY giây đọc thư mới anh gửi trong Hộp thư đến."""

    CHU_KY_GIAY = 60

    def __init__(self, xu_ly):
        super().__init__(daemon=True, name="gmail-polling")
        self.xu_ly = xu_ly
        self._dung = threading.Event()

    def dung(self):
        self._dung.set()

    def run(self):
        while not self._dung.is_set():
            try:
                self.mot_luot()
            except Exception as e:  # noqa: BLE001
                log.warning("Lỗi đọc Gmail, thử lại sau: %s", e)
            self._dung.wait(self.CHU_KY_GIAY)

    def mot_luot(self) -> None:
        m = imaplib.IMAP4_SSL("imap.gmail.com", 993, timeout=30)
        try:
            m.login(_dia_chi(), _mat_khau())
            m.select("INBOX")
            _, st = m.status("INBOX", "(UIDNEXT UIDVALIDITY)")
            so = dict(re.findall(r"(UIDNEXT|UIDVALIDITY) (\d+)", st[0].decode()))
            uid_tiep, hieu_luc = int(so["UIDNEXT"]), so["UIDVALIDITY"]
            cuoi = storage.kv_get("gmail_uid_cuoi")
            if storage.kv_get("gmail_uidvalidity") != hieu_luc or cuoi is None:
                # Lần đầu (hoặc Gmail đổi đánh số): bỏ qua thư cũ, chỉ đọc thư từ giờ
                storage.kv_set("gmail_uidvalidity", hieu_luc)
                storage.kv_set("gmail_uid_cuoi", str(uid_tiep - 1))
                log.info("Gmail: bắt đầu đọc thư từ UID %s", uid_tiep)
                return
            cuoi = int(cuoi)
            if uid_tiep - 1 <= cuoi:
                return
            _, kq = m.uid("SEARCH", None, f"UID {cuoi + 1}:*", "X-GM-RAW", '"in:sent"')
            uids = sorted(int(u) for u in (kq[0] or b"").split() if int(u) > cuoi)
            for uid in uids:
                self._xu_ly_uid(m, uid)
            storage.kv_set("gmail_uid_cuoi", str(uid_tiep - 1))
        finally:
            try:
                m.logout()
            except Exception:  # noqa: BLE001
                pass

    def _xu_ly_uid(self, m, uid: int) -> None:
        _, du_lieu = m.uid("FETCH", str(uid), "(X-GM-LABELS BODY.PEEK[])")
        dau, raw = None, None
        for phan in du_lieu:
            if isinstance(phan, tuple):
                dau, raw = phan[0], phan[1]
                break
        if raw is None:
            return
        if b"\\Sent" not in dau:
            return  # không phải thư anh tự gửi
        thu = doc_thu(raw)
        if thu["tu"] != _dia_chi().lower():
            return
        la_cua_agent = thu["cua_agent"] or "[An Nhung" in thu["chu_de"]
        if la_cua_agent:
            try:
                m.uid("STORE", str(uid), "+X-GM-LABELS", f"({NHAN})")
            except Exception:  # noqa: BLE001
                pass
        if thu["cua_agent"]:
            return
        try:
            self.xu_ly(thu)
        except Exception:  # noqa: BLE001
            log.exception("Lỗi xử lý thư Gmail")
