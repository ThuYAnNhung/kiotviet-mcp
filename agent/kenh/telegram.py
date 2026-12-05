"""Telegram Bot API: gửi tin cho anh, gửi bản nháp kèm nút duyệt."""
import hashlib
import logging
import threading
import time

import requests

from .. import config

log = logging.getLogger(__name__)

GIOI_HAN = 4000  # Telegram giới hạn 4096 ký tự/tin


def _api(method: str, payload: dict) -> dict:
    url = f"https://api.telegram.org/bot{config.TELEGRAM_BOT_TOKEN}/{method}"
    try:
        res = requests.post(url, json=payload, timeout=20)
        data = res.json()
        if not data.get("ok"):
            log.error("Telegram %s lỗi: %s", method, data)
        return data
    except Exception as e:  # noqa: BLE001
        log.error("Không gọi được Telegram %s: %s", method, e)
        return {"ok": False}


def gui(text: str, chat_id: str | None = None, nut: list | None = None) -> dict:
    chat_id = chat_id or config.TELEGRAM_OWNER_CHAT_ID
    phan = [text[i : i + GIOI_HAN] for i in range(0, len(text), GIOI_HAN)] or [""]
    kq = {}
    for i, p in enumerate(phan):
        payload = {"chat_id": chat_id, "text": p, "disable_web_page_preview": True}
        if nut and i == len(phan) - 1:  # nút gắn vào phần cuối
            payload["reply_markup"] = {"inline_keyboard": nut}
        kq = _api("sendMessage", payload)
    return kq


def nut_duyet(bn_id: str) -> list:
    return [
        [
            {"text": "✅ Gửi", "callback_data": f"ok:{bn_id}"},
            {"text": "✏️ Sửa", "callback_data": f"sua:{bn_id}"},
            {"text": "❌ Bỏ", "callback_data": f"bo:{bn_id}"},
        ]
    ]


def gui_ban_nhap(tieu_de: str, noi_dung: str, bn_id: str) -> None:
    gui(f"{tieu_de}\n\n━━━━━━━━━━\n{noi_dung}\n━━━━━━━━━━\nMã nháp: {bn_id}", nut=nut_duyet(bn_id))


def tra_loi_nut(callback_id: str, text: str = "") -> None:
    _api("answerCallbackQuery", {"callback_query_id": callback_id, "text": text})


def bo_nut(chat_id, message_id) -> None:
    _api("editMessageReplyMarkup", {"chat_id": chat_id, "message_id": message_id, "reply_markup": {"inline_keyboard": []}})


def webhook_secret() -> str:
    """Mã bí mật webhook: lấy từ cấu hình, hoặc tự sinh từ token bot (anh không cần đặt)."""
    if config.TELEGRAM_WEBHOOK_SECRET:
        return config.TELEGRAM_WEBHOOK_SECRET
    return hashlib.sha256(("annhung:" + config.TELEGRAM_BOT_TOKEN).encode()).hexdigest()[:48]


def dat_webhook(url: str) -> dict:
    return _api(
        "setWebhook",
        {"url": url, "allowed_updates": ["message", "callback_query"], "secret_token": webhook_secret()},
    )


class ChayPolling(threading.Thread):
    """Chế độ máy nhà: agent tự hỏi Telegram tin mới, không cần địa chỉ internet công khai."""

    def __init__(self, xu_ly):
        super().__init__(daemon=True, name="telegram-polling")
        self.xu_ly = xu_ly
        self._dung = threading.Event()

    def dung(self):
        self._dung.set()

    def run(self):
        _api("deleteWebhook", {})
        offset = None
        while not self._dung.is_set():
            try:
                res = requests.post(
                    f"https://api.telegram.org/bot{config.TELEGRAM_BOT_TOKEN}/getUpdates",
                    json={"timeout": 50, "offset": offset, "allowed_updates": ["message", "callback_query"]},
                    timeout=60,
                ).json()
                for u in res.get("result", []):
                    offset = u["update_id"] + 1
                    try:
                        self.xu_ly(u)
                    except Exception:  # noqa: BLE001
                        log.exception("Lỗi xử lý tin Telegram")
            except Exception as e:  # noqa: BLE001
                log.warning("Mất kết nối Telegram, thử lại sau 10 giây: %s", e)
                time.sleep(10)
