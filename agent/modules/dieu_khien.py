"""Điều khiển của anh: lệnh tra cứu + duyệt nháp.

Kênh chính là Gmail (KENH_BAO_ANH=email): thư tiêu đề là lệnh, trả lời thư nháp OK / SỬA / BỎ.
Telegram (nút ✅ Gửi / ✏️ Sửa / ❌ Bỏ) giữ lại để dùng khi đặt KENH_BAO_ANH=telegram.
"""
import logging

from .. import brain, config, kiotviet, storage
from ..kenh import bao_anh, facebook, gmail, telegram, zalo
from . import dang_bai, tra_loi_khach, tu_van_thu_y

log = logging.getLogger(__name__)

HUONG_DAN = """🤖 Agent An Nhung đang chạy.

LỆNH:
/bacsi <mô tả ca bệnh> — tư vấn thú y, phác đồ bằng thuốc trong kho
/khach <tin nhắn khách> — soạn câu trả lời để anh copy gửi khách
/dangbai [tên sp hoặc chủ đề] — soạn bài Facebook ngay (bỏ trống = agent tự chọn sp)
/ton <tên sp> — tra giá & tồn kho
/model [opus|sonnet] — xem hoặc đổi model AI
/chiphi — chi phí Claude và tỷ lệ nháp anh sửa, 7 ngày qua
/huy — hủy chế độ đang sửa nháp

TỰ ĐỘNG:
• Tin Messenger, bình luận Fanpage, Zalo OA → agent soạn trả lời, gửi anh duyệt

Bấm ✅ Gửi để gửi/đăng, ✏️ Sửa rồi gõ nội dung mới, ❌ Bỏ để hủy."""


HUONG_DAN_EMAIL = """🤖 Agent An Nhung đang chạy. Anh ra lệnh bằng cách gửi thư cho chính mình,
TIÊU ĐỀ là lệnh (có dấu hay không dấu đều được), nội dung dài thì viết trong thân thư:

  ton ivermectin             — tra giá & tồn kho
  bacsi heo 50kg sốt bỏ ăn 2 ngày — tư vấn thú y, phác đồ bằng thuốc trong kho
  khach 5 enro               — soạn câu trả lời để anh copy gửi khách
  dangbai [tên sp/chủ đề]    — soạn bài Facebook (bỏ trống = em tự chọn sp)
  chiphi                     — chi phí Claude và tỷ lệ nháp anh sửa, 7 ngày qua
  model [opus|sonnet]        — xem hoặc đổi model AI
  huongdan                   — xem lại thư này
  thuduyet                   — em gửi 1 nháp THỬ để anh tập trả lời OK / SỬA / BỎ (không gửi khách nào)

DUYỆT NHÁP: thư có tiêu đề "[An Nhung DUYỆT #mã]". Anh bấm Trả lời và gõ:
  OK                    → gửi/đăng
  SỬA: <nội dung mới>   → em lưu bản mới, gửi anh xem lại
  BỎ                    → hủy

Em đọc hộp thư mỗi 1 phút. Thư của em có nhãn AnNhung-Agent."""

LENH_EMAIL = {
    "ton": "/ton", "bacsi": "/bacsi", "khach": "/khach", "dangbai": "/dangbai", "chiphi": "/chiphi",
    "model": "/model", "thuduyet": "/thuduyet", "huongdan": "/help", "help": "/help", "trogiup": "/help",
}


def _la_chu(chat_id) -> bool:
    return str(chat_id) == str(config.TELEGRAM_OWNER_CHAT_ID)


def xu_ly_update(update: dict) -> None:
    if "callback_query" in update:
        _xu_ly_nut(update["callback_query"])
    elif "message" in update:
        _xu_ly_tin(update["message"])


# ---------- Tin nhắn / lệnh ----------
def _xu_ly_tin(msg: dict) -> None:
    chat_id = msg.get("chat", {}).get("id")
    text = (msg.get("text") or "").strip()
    if not _la_chu(chat_id):
        nguoi = msg.get("from", {})
        log.info("Tin từ người lạ: chat_id=%s, tên=%s %s, username=%s", chat_id,
                 nguoi.get("first_name", ""), nguoi.get("last_name", ""), nguoi.get("username", ""))
        telegram.gui(f"Bot riêng của An Nhung. Chat ID của bạn: {chat_id}", chat_id=str(chat_id))
        return
    if not text:
        return

    lenh, _, tham_so = text.partition(" ")
    lenh = lenh.split("@")[0].lower()
    tham_so = tham_so.strip()
    if lenh == "/huy":
        storage.kv_set("dang_sua", None)
        bao_anh.gui("Đã hủy chế độ sửa.")
    elif not lenh.startswith("/") and storage.kv_get("dang_sua"):
        _luu_ban_sua(text)
    elif not _chay_lenh(lenh, tham_so, "telegram"):
        bao_anh.gui("Em chưa hiểu lệnh. Gõ /help để xem hướng dẫn.")


def _chay_lenh(lenh: str, tham_so: str, kenh: str) -> bool:
    """Chạy một lệnh của anh (dạng "/ton"). Trả về False nếu không phải lệnh."""
    if lenh in ("/start", "/help", "/trogiup"):
        bao_anh.gui(HUONG_DAN_EMAIL if kenh == "email" else HUONG_DAN)
    elif lenh == "/bacsi":
        tu_van_thu_y.xu_ly_lenh(tham_so)
    elif lenh == "/khach":
        if not tham_so:
            bao_anh.gui("Anh dán tin của khách sau lệnh, ví dụ: khach Thuốc trị cầu trùng gà giá bao nhiêu em?")
        else:
            tra_loi_khach.xu_ly_tin_khach(kenh, "owner", tham_so)
    elif lenh == "/dangbai":
        bao_anh.gui_tam("📝 Đang soạn bài...")
        dang_bai.soan_bai(tham_so)
    elif lenh == "/ton":
        try:
            bao_anh.gui("📦 TỒN KHO: " + (tham_so or "") + "\n\n" + kiotviet.dinh_dang_sp(kiotviet.tim_san_pham(tham_so or "", 20), mo_ta=False))
        except Exception as e:  # noqa: BLE001
            bao_anh.gui(f"⚠️ Lỗi tra KiotViet: {e}")
    elif lenh == "/model":
        _lenh_model(tham_so)
    elif lenh == "/chiphi":
        bao_anh.gui(bao_cao_chi_phi())
    elif lenh == "/thuduyet":
        tao_nhap_thu(tham_so)
    else:
        return False
    return True


NHAP_THU_MAU = "Dạ em chào anh, Enrofloxacin 10% chai 100ml còn hàng ạ. Anh lấy mấy chai để em gửi luôn ạ?"


def tao_nhap_thu(noi_dung: str = "") -> str:
    """Nháp THỬ để anh tập duyệt qua thư: OK chỉ báo đã duyệt, không gửi cho khách nào."""
    noi_dung = noi_dung.strip() or NHAP_THU_MAU
    bn_id = storage.tao_ban_nhap("thu_duyet", "thu", "anh", noi_dung)
    bao_anh.gui_ban_nhap("🧪 NHÁP THỬ (không gửi khách nào) — anh tập trả lời OK / SỬA / BỎ:", noi_dung, bn_id)
    return bn_id


# ---------- Thư Gmail của anh ----------
def xu_ly_thu(thu: dict) -> None:
    """Thư anh tự gửi (đã lọc nhãn Đã gửi): trả lời thư nháp, hoặc thư lệnh."""
    chu_de = thu.get("chu_de", "")
    m = gmail.MA_DUYET.search(chu_de)
    with bao_anh.tra_loi_thu(thu):
        if m:
            _duyet_bang_thu(m.group(1), thu.get("noi_dung", ""))
            return
        if "[An Nhung" in chu_de:
            # Báo cáo của lịch trình tự động (hoặc anh trả lời/ghi chú vào báo cáo đó):
            # không phải lệnh cho agent, im lặng bỏ qua để không trả lời "chưa hiểu".
            log.info("Bỏ qua thư báo cáo tự động: %s", chu_de[:80])
            return
        tieu_de = chu_de.strip().lstrip("/")
        tu_dau, _, phan_sau = tieu_de.partition(" ")
        lenh = LENH_EMAIL.get(gmail.bo_dau(tu_dau).strip(":"))
        if not lenh:
            return  # thư anh tự ghi chú, không phải lệnh
        tham_so = "\n".join(p for p in (phan_sau.strip(), thu.get("noi_dung", "").strip()) if p)
        log.info("Lệnh email: %s", lenh)
        _chay_lenh(lenh, tham_so, "email")


def _duyet_bang_thu(bn_id: str, noi_dung: str) -> None:
    hanh_dong, noi_dung_sua = gmail.phan_tich_duyet(noi_dung)
    bn = storage.lay_ban_nhap(bn_id)
    if not bn:
        bao_anh.gui(f"Không tìm thấy nháp {bn_id}.")
        return
    if not hanh_dong:
        bao_anh.gui("Em chưa hiểu. Anh trả lời thư nháp bằng: OK, SỬA: <nội dung mới>, hoặc BỎ.")
        return
    if bn["trang_thai"] != "cho_duyet":
        bao_anh.gui(f"Nháp {bn_id} đang ở trạng thái: {bn['trang_thai']}, em không làm gì thêm.")
        return

    if hanh_dong == "bo":
        if storage.chuyen_trang_thai(bn_id, "cho_duyet", "da_bo"):
            bao_anh.gui(f"❌ Đã bỏ nháp {bn_id}.")
    elif hanh_dong == "sua":
        if not noi_dung_sua:
            bao_anh.gui("Anh gõ nội dung mới ngay sau chữ SỬA:, ví dụ:\nSỬA: Dạ còn hàng anh ơi, giá 85.000đ/chai.")
            return
        storage.cap_nhat_ban_nhap(bn_id, noi_dung=noi_dung_sua, trang_thai="cho_duyet")
        storage.danh_dau_da_sua(bn_id)
        bao_anh.gui_ban_nhap("✏️ Bản đã sửa — anh kiểm tra lại:", noi_dung_sua, bn_id)
    elif hanh_dong == "ok":
        if not storage.chuyen_trang_thai(bn_id, "cho_duyet", "dang_gui"):
            return
        try:
            ket_qua = gui_ban_nhap(bn)
            storage.cap_nhat_ban_nhap(bn_id, trang_thai="da_gui")
            bao_anh.gui(f"✅ {ket_qua}")
        except Exception as e:  # noqa: BLE001
            log.exception("Gửi nháp lỗi")
            storage.cap_nhat_ban_nhap(bn_id, trang_thai="cho_duyet")
            bao_anh.gui(f"⚠️ Gửi thất bại: {e}\nAnh trả lời OK lần nữa để thử lại.")


def _luu_ban_sua(text: str) -> None:
    bn_id = storage.kv_get("dang_sua")
    storage.kv_set("dang_sua", None)
    bn = storage.lay_ban_nhap(bn_id)
    if not bn or bn["trang_thai"] != "dang_sua":
        bao_anh.gui("Bản nháp này không còn chờ sửa.")
        return
    storage.cap_nhat_ban_nhap(bn_id, noi_dung=text, trang_thai="cho_duyet")
    storage.danh_dau_da_sua(bn_id)
    bao_anh.gui_ban_nhap("✏️ Bản đã sửa — anh kiểm tra lại:", text, bn_id)


def _lenh_model(ten: str) -> None:
    ten = ten.lower().strip()
    if not ten:
        bao_anh.gui(f"Model đang dùng: {brain.model_hien_tai()}\nĐổi: model opus hoặc model sonnet")
        return
    if ten not in brain.MODEL_TAT:
        bao_anh.gui("Chỉ có: model opus hoặc model sonnet")
        return
    storage.kv_set("model", brain.MODEL_TAT[ten])
    bao_anh.gui(f"Đã chuyển sang {brain.MODEL_TAT[ten]}. Áp dụng từ tin tiếp theo.")


def bao_cao_chi_phi(so_ngay: int = 7) -> str:
    dong = storage.tong_su_dung(so_ngay)
    tong = sum(brain.uoc_tinh_usd(d) for d in dong)
    ten_cn = {"tra_loi_khach": "Trả lời khách", "bacsi": "Bác sĩ", "dang_bai": "Đăng bài"}
    phan = [f"💰 CHI PHÍ CLAUDE {so_ngay} NGÀY: khoảng {tong:.2f} USD (≈ {tong * 26000:,.0f}đ)"]
    for d in dong:
        phan.append(f"• {ten_cn.get(d['chuc_nang'], d['chuc_nang'])} ({d['model']}): {d['lan']} lần, {brain.uoc_tinh_usd(d):.2f} USD")
    tk = storage.thong_ke_duyet(so_ngay)
    da_xu_ly = tk["gui_nguyen"] + tk["da_sua"] + tk["bo"]
    phan.append(
        f"\n✍️ NHÁP TRẢ LỜI KHÁCH: gửi nguyên {tk['gui_nguyen']}, anh sửa {tk['da_sua']}, bỏ {tk['bo']}, còn chờ {tk['cho']}"
    )
    if da_xu_ly >= 30:
        ty_le = tk["gui_nguyen"] / da_xu_ly
        phan.append(
            f"Tỷ lệ gửi nguyên: {ty_le:.0%}. "
            + ("Đủ tốt để thử /model sonnet một tuần rồi so sánh." if ty_le >= 0.8 else "Chưa nên chuyển Sonnet.")
        )
    else:
        phan.append(f"Cần ít nhất 30 nháp đã xử lý để đánh giá chuyển Sonnet (đang có {da_xu_ly}).")
    phan.append(f"Model đang dùng: {brain.model_hien_tai()}")
    return "\n".join(phan)


# ---------- Nút duyệt ----------
def _xu_ly_nut(cq: dict) -> None:
    chat_id = cq.get("message", {}).get("chat", {}).get("id")
    if not _la_chu(chat_id):
        telegram.tra_loi_nut(cq["id"], "Không có quyền")
        return
    hanh_dong, _, bn_id = (cq.get("data") or "").partition(":")
    bn = storage.lay_ban_nhap(bn_id)
    if not bn:
        telegram.tra_loi_nut(cq["id"], "Không tìm thấy bản nháp")
        return
    message_id = cq["message"]["message_id"]

    if hanh_dong == "bo":
        if storage.chuyen_trang_thai(bn_id, "cho_duyet", "da_bo"):
            telegram.bo_nut(chat_id, message_id)
            telegram.tra_loi_nut(cq["id"], "Đã bỏ")
        else:
            telegram.tra_loi_nut(cq["id"], f"Nháp đang ở trạng thái: {bn['trang_thai']}")

    elif hanh_dong == "sua":
        if storage.chuyen_trang_thai(bn_id, "cho_duyet", "dang_sua"):
            storage.kv_set("dang_sua", bn_id)
            telegram.bo_nut(chat_id, message_id)
            telegram.tra_loi_nut(cq["id"])
            telegram.gui(f"✏️ Anh gõ nội dung mới cho nháp {bn_id} (hoặc /huy):\n\n{bn['noi_dung']}")
        else:
            telegram.tra_loi_nut(cq["id"], f"Nháp đang ở trạng thái: {bn['trang_thai']}")

    elif hanh_dong == "ok":
        # Khóa trước khi gửi để bấm 2 lần không gửi trùng
        if not storage.chuyen_trang_thai(bn_id, "cho_duyet", "dang_gui"):
            telegram.tra_loi_nut(cq["id"], f"Nháp đang ở trạng thái: {bn['trang_thai']}")
            return
        telegram.tra_loi_nut(cq["id"], "Đang gửi...")
        try:
            ket_qua = gui_ban_nhap(bn)
            storage.cap_nhat_ban_nhap(bn_id, trang_thai="da_gui")
            telegram.bo_nut(chat_id, message_id)
            telegram.gui(f"✅ {ket_qua}")
        except Exception as e:  # noqa: BLE001
            log.exception("Gửi nháp lỗi")
            storage.cap_nhat_ban_nhap(bn_id, trang_thai="cho_duyet")
            telegram.gui(f"⚠️ Gửi thất bại: {e}\nAnh có thể bấm ✅ thử lại.")


def gui_ban_nhap(bn: dict) -> str:
    """Thực sự gửi nội dung ra ngoài — chỉ được gọi sau khi anh bấm ✅."""
    kenh, nguoi_nhan, noi_dung = bn["kenh"], bn["nguoi_nhan"], bn["noi_dung"]
    if bn["loai"] == "tra_loi_khach":
        if kenh == "messenger":
            facebook.gui_messenger(nguoi_nhan, noi_dung)
        elif kenh == "fb_comment":
            facebook.tra_loi_binh_luan(nguoi_nhan, noi_dung)
        elif kenh == "zalo":
            zalo.gui_tin(nguoi_nhan, noi_dung)
        else:
            raise RuntimeError(f"Kênh không hỗ trợ gửi tự động: {kenh}")
        storage.luu_chat(kenh, nguoi_nhan, "shop", noi_dung)
        return f"Đã gửi trả lời khách qua {tra_loi_khach.TEN_KENH.get(kenh, kenh)}."

    if bn["loai"] == "dang_bai":
        kq = facebook.dang_bai(noi_dung, bn["du_lieu"].get("anh"))
        if bn["du_lieu"].get("ma_sp"):
            storage.danh_dau_da_dang(bn["du_lieu"]["ma_sp"])
        return f"Đã đăng bài lên Facebook (id: {kq.get('post_id') or kq.get('id')})."

    if bn["loai"] == "thu_duyet":
        return "Đã duyệt nháp THỬ. Không gửi cho ai — đường duyệt qua thư chạy đúng."

    raise RuntimeError(f"Loại nháp không rõ: {bn['loai']}")
