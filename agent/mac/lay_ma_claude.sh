#!/bin/bash
# Lấy mã đăng nhập Claude (gói anh đang dùng, không mất thêm phí) và tự ghi vào .env.
# Chạy: bash agent/mac/lay_ma_claude.sh  → trình duyệt mở ra, anh đăng nhập và bấm cho phép.
# Mã không bao giờ in ra màn hình.
set -uo pipefail
REPO="$(cd "$(dirname "$0")/../.." && pwd)"
TAM="$(mktemp -t lay_ma_claude)"
chmod 600 "$TAM"
trap 'rm -f "$TAM"' EXIT

echo "Trình duyệt sẽ mở: anh đăng nhập tài khoản Claude và bấm Authorize/Cho phép (chờ tối đa 10 phút)."
# setup-token cần màn hình terminal thật, nên chạy qua `script`.
# Đặt khung rộng 300 cột: mặc định 80 cột làm mã (~108 ký tự) bị xuống dòng và bị cắt.
script -q "$TAM" /bin/sh -c 'stty cols 300 rows 50 2>/dev/null; exec "$HOME/.local/bin/claude" setup-token' >/dev/null 2>&1 &
PID=$!
for _ in $(seq 1 120); do
  MA="$(LC_ALL=C tr -d '\r' < "$TAM" | LC_ALL=C grep -aoE 'sk-ant-oat[A-Za-z0-9_-]{20,}' | tail -1)"
  [ -n "$MA" ] && break
  kill -0 "$PID" 2>/dev/null || break
  sleep 5
done
# Chờ thêm 2 giây cho mã in ra đủ rồi đọc lại
if [ -n "${MA:-}" ]; then
  sleep 2
  MA="$(LC_ALL=C tr -d '\r' < "$TAM" | LC_ALL=C grep -aoE 'sk-ant-oat[A-Za-z0-9_-]{20,}' | tail -1)"
fi
kill "$PID" 2>/dev/null || true

if [ -z "${MA:-}" ]; then
  echo "CHUA_LAY_DUOC: chưa thấy mã (anh chưa bấm cho phép, hoặc đã hết 10 phút). Chạy lại lệnh này."
  exit 1
fi
if [ "${#MA}" -lt 90 ]; then
  echo "MA_BI_CAT: mã chỉ dài ${#MA} ký tự (bị cắt), không ghi vào .env. Chạy lại lệnh này."
  exit 1
fi
# Thử mã trước khi ghi
if ! CLAUDE_CODE_OAUTH_TOKEN="$MA" "$HOME/.local/bin/claude" -p "Trả lời đúng một chữ: OK" >/dev/null 2>&1; then
  echo "MA_SAI: mã lấy được không đăng nhập được, không ghi vào .env. Chạy lại lệnh này."
  exit 1
fi
/usr/bin/sed -i '' '/^CLAUDE_CODE_OAUTH_TOKEN=/d' "$REPO/.env"
printf 'CLAUDE_CODE_OAUTH_TOKEN=%s\n' "$MA" >> "$REPO/.env"
chmod 600 "$REPO/.env"
echo "DA_LUU: mã đăng nhập Claude đã thử được và ghi vào .env (dài ${#MA} ký tự)."
