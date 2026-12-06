#!/bin/bash
# Nhập Gmail + mật khẩu ứng dụng cho agent (duyệt nháp và ra lệnh qua email), rồi khởi động lại agent.
# Chạy trong Terminal:  bash agent/mac/nhap_gmail.sh
# Mật khẩu ứng dụng tạo ở: https://myaccount.google.com/apppasswords (16 chữ cái). Không in ra màn hình.
set -uo pipefail
REPO="$(cd "$(dirname "$0")/../.." && pwd)"
PY="$REPO/.venv/bin/python"

printf "Địa chỉ Gmail của anh (vd ten@gmail.com): "
read -r DIA_CHI
printf "Dán mật khẩu ứng dụng 16 chữ (không hiện khi dán), rồi Enter: "
read -rs MAT_KHAU
echo
MAT_KHAU="$(printf '%s' "$MAT_KHAU" | tr -d ' ')"
if [ "${#MAT_KHAU}" -ne 16 ]; then
  echo "SAI_DO_DAI: mật khẩu ứng dụng phải có 16 chữ (đang có ${#MAT_KHAU}). Chạy lại lệnh này."
  exit 1
fi

echo "Đang thử đăng nhập Gmail..."
if ! GM_DC="$DIA_CHI" GM_MK="$MAT_KHAU" "$PY" - <<'PYEOF'
import imaplib, os, smtplib
m = imaplib.IMAP4_SSL("imap.gmail.com", 993, timeout=30); m.login(os.environ["GM_DC"], os.environ["GM_MK"]); m.logout()
with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=30) as s: s.login(os.environ["GM_DC"], os.environ["GM_MK"])
PYEOF
then
  echo "DANG_NHAP_LOI: Gmail không nhận mật khẩu này. Anh kiểm tra lại mật khẩu ứng dụng rồi chạy lại."
  exit 1
fi

for KHOA in GMAIL_DIA_CHI GMAIL_MAT_KHAU_UD KENH_BAO_ANH; do
  /usr/bin/sed -i '' "/^$KHOA=/d" "$REPO/.env"
done
printf 'GMAIL_DIA_CHI=%s\nGMAIL_MAT_KHAU_UD=%s\nKENH_BAO_ANH=email\n' "$DIA_CHI" "$MAT_KHAU" >> "$REPO/.env"
chmod 600 "$REPO/.env"
launchctl kickstart -k "gui/$(id -u)/vn.annhung.agent" 2>/dev/null || true
echo "DA_LUU: đã lưu Gmail vào .env và khởi động lại agent."
echo "Thử: gửi thư cho chính anh, tiêu đề: huongdan  → khoảng 1 phút sau agent trả lời."
