#!/bin/bash
# Nhập tên đăng nhập + Application Password của WordPress thuyannhung.com vào .env (không in ra màn hình).
# Chạy trong Terminal:  bash agent/mac/nhap_wordpress.sh
# Tạo mật khẩu ở: thuyannhung.com/wp-admin → Người dùng → Hồ sơ → Application Passwords.
set -uo pipefail
REPO="$(cd "$(dirname "$0")/../.." && pwd)"
PY="$REPO/.venv/bin/python"

printf "Tên đăng nhập wp-admin của anh: "
read -r TEN
printf "Dán Application Password (dạng abcd efgh ..., không hiện khi dán), rồi Enter: "
read -rs MAT_KHAU
echo
MAT_KHAU="$(printf '%s' "$MAT_KHAU" | tr -d ' ')"
if [ "${#MAT_KHAU}" -ne 24 ]; then
  echo "SAI_DO_DAI: Application Password có 24 chữ (đang có ${#MAT_KHAU}). Chạy lại lệnh này."
  exit 1
fi

echo "Đang thử đăng nhập WordPress..."
if ! WP_TEN="$TEN" WP_MK="$MAT_KHAU" "$PY" - <<'PYEOF'
import base64, json, os, urllib.request
tk = base64.b64encode(f"{os.environ['WP_TEN']}:{os.environ['WP_MK']}".encode()).decode()
rq = urllib.request.Request("https://thuyannhung.com/wp-json/wp/v2/users/me?context=edit",
                            headers={"Authorization": "Basic " + tk, "User-Agent": "AnNhung-Agent"})
d = json.load(urllib.request.urlopen(rq, timeout=30))
assert "edit_pages" in (d.get("capabilities") or {}) or "administrator" in (d.get("roles") or []), "Tài khoản không có quyền sửa trang"
print("Đăng nhập được:", d.get("name"))
PYEOF
then
  echo "DANG_NHAP_LOI: WordPress không nhận tên/mật khẩu này (hoặc tài khoản không có quyền sửa trang). Kiểm tra rồi chạy lại."
  exit 1
fi

for KHOA in WP_TEN_DANG_NHAP WP_MAT_KHAU_UD; do
  /usr/bin/sed -i '' "/^$KHOA=/d" "$REPO/.env"
done
printf 'WP_TEN_DANG_NHAP=%s\nWP_MAT_KHAU_UD=%s\n' "$TEN" "$MAT_KHAU" >> "$REPO/.env"
chmod 600 "$REPO/.env"
echo "DA_LUU: đã lưu WordPress vào .env. Báo em để em sửa trang."
