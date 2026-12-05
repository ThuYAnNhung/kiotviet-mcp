#!/bin/bash
# Cài Agent An Nhung lên máy Mac: tự chạy khi bật máy, tự bật lại khi lỗi.
# Chạy trong thư mục repo:  bash agent/mac/cai_dat.sh
set -euo pipefail

REPO="$(cd "$(dirname "$0")/../.." && pwd)"
TEN="vn.annhung.agent"
PLIST="$HOME/Library/LaunchAgents/$TEN.plist"
LOG="$HOME/Library/Logs/annhung-agent.log"
DATA="$HOME/Library/Application Support/AnNhungAgent"

echo "== 1. Kiểm tra Python 3.11+"
export PATH="$HOME/.local/bin:$PATH"   # Python cài bằng uv nằm ở đây
PY="$(command -v python3.13 || command -v python3.12 || command -v python3.11 || true)"
if [ -z "$PY" ]; then
  echo "Chưa có Python 3.11+. Cài bằng uv (không cần mật khẩu máy):"
  echo "  curl -LsSf https://astral.sh/uv/install.sh | sh && ~/.local/bin/uv python install 3.12"
  exit 1
fi

echo "== 2. Tạo môi trường và cài thư viện"
"$PY" -m venv "$REPO/.venv"
"$REPO/.venv/bin/pip" install -q --upgrade pip
"$REPO/.venv/bin/pip" install -q -r "$REPO/requirements.txt"

echo "== 3. File cấu hình .env"
mkdir -p "$DATA"
if [ ! -f "$REPO/.env" ]; then
  cp "$REPO/.env.example" "$REPO/.env"
  # Dữ liệu để trong máy; sao lưu mỗi đêm sang Google Drive nếu có
  sed -i '' "s|^DATA_DIR=.*|DATA_DIR=$DATA|" "$REPO/.env"
  GDRIVE="$(ls -d "$HOME"/Library/CloudStorage/GoogleDrive-*/"My Drive" 2>/dev/null | head -1 || true)"
  [ -z "$GDRIVE" ] && GDRIVE="$(ls -d "$HOME"/Library/CloudStorage/GoogleDrive-*/"Drive của tôi" 2>/dev/null | head -1 || true)"
  if [ -n "$GDRIVE" ]; then
    sed -i '' '/^BACKUP_DIR=/d' "$REPO/.env"
    echo "BACKUP_DIR=$GDRIVE/AnNhungAgent-saoluu" >> "$REPO/.env"
  fi
  chmod 600 "$REPO/.env"
  echo ">> Đã tạo $REPO/.env — anh mở file này điền các khóa (Claude, KiotViet, Telegram) rồi chạy lại script."
  open -e "$REPO/.env" || true
  exit 0
fi
chmod 600 "$REPO/.env"

echo "== 4. Đăng ký tự chạy (launchd)"
mkdir -p "$HOME/Library/LaunchAgents"
cat > "$PLIST" <<PL
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>$TEN</string>
  <key>WorkingDirectory</key><string>$REPO</string>
  <key>ProgramArguments</key><array>
    <string>$REPO/.venv/bin/uvicorn</string><string>agent.server:app</string>
    <string>--host</string><string>127.0.0.1</string><string>--port</string><string>8787</string>
  </array>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
  <key>StandardOutPath</key><string>$LOG</string>
  <key>StandardErrorPath</key><string>$LOG</string>
</dict></plist>
PL
launchctl bootout "gui/$(id -u)/$TEN" 2>/dev/null || true
launchctl bootstrap "gui/$(id -u)" "$PLIST"

sleep 5
if curl -fsS http://127.0.0.1:8787/ ; then
  echo ; echo "== XONG. Agent đang chạy. Nhắn /help cho bot Telegram để thử."
else
  echo "Agent chưa lên, xem lỗi: tail -50 \"$LOG\""
fi
echo "Xem nhật ký:  tail -f \"$LOG\""
echo "Dừng agent:   launchctl bootout gui/\$(id -u)/$TEN"
