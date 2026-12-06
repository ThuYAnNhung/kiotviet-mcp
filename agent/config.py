"""Đọc cấu hình từ biến môi trường (đặt trên Render/VPS hoặc file .env)."""
import os
from pathlib import Path

try:  # cho phép chạy local với file .env
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass


def _env(name: str, default: str = "") -> str:
    return os.getenv(name, default).strip()


# --- Claude ---
CLAUDE_MODEL = _env("CLAUDE_MODEL", "claude-opus-5-5")
CLAUDE_EFFORT = _env("CLAUDE_EFFORT", "medium")  # low | medium | high
# api: gọi API trả phí (cần ANTHROPIC_API_KEY)
# goi: dùng gói Claude của anh qua Claude Code trên Mac (cần CLAUDE_CODE_OAUTH_TOKEN từ `claude setup-token`)
CLAUDE_NGUON = _env("CLAUDE_NGUON", "api").lower()
CLAUDE_BIN = _env("CLAUDE_BIN", str(Path.home() / ".local/bin/claude"))

# --- KiotViet ---
KIOTVIET_CLIENT_ID = _env("KIOTVIET_CLIENT_ID")
KIOTVIET_CLIENT_SECRET = _env("KIOTVIET_CLIENT_SECRET")
KIOTVIET_RETAILER = _env("KIOTVIET_RETAILER")

# --- Telegram (kênh điều khiển của anh) ---
TELEGRAM_BOT_TOKEN = _env("TELEGRAM_BOT_TOKEN")
TELEGRAM_OWNER_CHAT_ID = _env("TELEGRAM_OWNER_CHAT_ID")  # chỉ người này được ra lệnh/duyệt
TELEGRAM_WEBHOOK_SECRET = _env("TELEGRAM_WEBHOOK_SECRET")

# --- Gmail (kênh điều khiển chính: duyệt nháp + lệnh tra cứu qua email) ---
# Agent gửi thư từ Gmail của anh cho chính anh. Mật khẩu ứng dụng: myaccount.google.com/apppasswords
GMAIL_DIA_CHI = _env("GMAIL_DIA_CHI")
GMAIL_MAT_KHAU_UD = _env("GMAIL_MAT_KHAU_UD")
# email | telegram — mặc định email khi đã điền GMAIL_DIA_CHI
KENH_BAO_ANH = (_env("KENH_BAO_ANH") or ("email" if GMAIL_DIA_CHI else "telegram")).lower()

# Địa chỉ internet công khai của agent (đường hầm Cloudflare/ngrok, hoặc Render).
# Để trống = chạy trên máy nhà không có đường hầm: Telegram tự hỏi tin mới (polling),
# Facebook/Zalo chưa nhận được tin.
PUBLIC_URL = _env("PUBLIC_URL") or _env("RENDER_EXTERNAL_URL")

# --- Facebook Page / Messenger ---
FB_PAGE_ID = _env("FB_PAGE_ID")
FB_PAGE_ACCESS_TOKEN = _env("FB_PAGE_ACCESS_TOKEN")
FB_APP_SECRET = _env("FB_APP_SECRET")
FB_VERIFY_TOKEN = _env("FB_VERIFY_TOKEN", "annhung-verify")
FB_GRAPH_VERSION = _env("FB_GRAPH_VERSION", "v21.0")

# --- Zalo OA ---
ZALO_APP_ID = _env("ZALO_APP_ID")
ZALO_APP_SECRET = _env("ZALO_APP_SECRET")
ZALO_OA_SECRET_KEY = _env("ZALO_OA_SECRET_KEY")  # dùng kiểm tra chữ ký webhook
ZALO_ACCESS_TOKEN = _env("ZALO_ACCESS_TOKEN")
ZALO_REFRESH_TOKEN = _env("ZALO_REFRESH_TOKEN")

# --- Lịch đăng bài ---
TIMEZONE = _env("TIMEZONE", "Asia/Ho_Chi_Minh")
# Tắt mặc định: anh đã có tác vụ 1h42 + GitHub đăng 5 bài/ngày, bật sẽ bị trùng.
DANG_BAI_TU_DONG = _env("DANG_BAI_TU_DONG", "0") == "1"
DANG_BAI_GIO = int(_env("DANG_BAI_GIO", "8"))  # giờ soạn bài mỗi ngày
DANG_BAI_PHUT = int(_env("DANG_BAI_PHUT", "0"))

# --- Lưu trữ ---
DATA_DIR = Path(_env("DATA_DIR", str(Path(__file__).resolve().parent.parent / "data")))
DATA_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = DATA_DIR / "agent.db"

# Sao lưu dữ liệu mỗi đêm (VD thư mục Google Drive trên Mac) để đổi máy không mất bản nháp, lịch sử chat.
BACKUP_DIR = _env("BACKUP_DIR")

KIEN_THUC_DIR = Path(__file__).resolve().parent / "kien_thuc"


def kiem_tra_cau_hinh() -> list[str]:
    """Trả về danh sách cấu hình còn thiếu (để báo khi khởi động)."""
    thieu = []
    bat_buoc = {
        **(
            {"CLAUDE_CODE_OAUTH_TOKEN": os.getenv("CLAUDE_CODE_OAUTH_TOKEN", "")}
            if CLAUDE_NGUON == "goi"
            else {"ANTHROPIC_API_KEY": os.getenv("ANTHROPIC_API_KEY", "")}
        ),
        **(
            {"GMAIL_DIA_CHI": GMAIL_DIA_CHI, "GMAIL_MAT_KHAU_UD": GMAIL_MAT_KHAU_UD}
            if KENH_BAO_ANH == "email"
            else {"TELEGRAM_BOT_TOKEN": TELEGRAM_BOT_TOKEN, "TELEGRAM_OWNER_CHAT_ID": TELEGRAM_OWNER_CHAT_ID}
        ),
        "KIOTVIET_CLIENT_ID": KIOTVIET_CLIENT_ID,
        "KIOTVIET_CLIENT_SECRET": KIOTVIET_CLIENT_SECRET,
        "KIOTVIET_RETAILER": KIOTVIET_RETAILER,
    }
    for ten, gia_tri in bat_buoc.items():
        if not gia_tri:
            thieu.append(ten)
    return thieu
