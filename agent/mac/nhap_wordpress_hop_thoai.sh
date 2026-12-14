#!/bin/bash
# Hiện hộp thoại trên Mac để anh dán Application Password WordPress (tên đăng nhập mặc định: An).
# Thử đăng nhập, đúng thì lưu vào .env. Không bao giờ in mật khẩu ra.
REPO="$HOME/CLAUDE/03_Code_tu_dong_hoa/agent_an_nhung"
PY="$REPO/.venv/bin/python"
TEN="${1:-An}"

for LAN in 1 2 3; do
  MK="$(osascript -e 'display dialog "Dán Application Password WordPress (dãy 24 chữ vừa tạo trong wp-admin) rồi bấm OK:" default answer "" with hidden answer with title "An Nhung – sửa trang web" buttons {"Huỷ", "OK"} default button "OK"' -e 'text returned of result' 2>/dev/null)" || { echo "HUY: anh bấm Huỷ."; exit 1; }
  MK="$(printf '%s' "$MK" | tr -d ' \n\t')"
  if [ "${#MK}" -ne 24 ]; then
    osascript -e "display dialog \"Mật khẩu phải có 24 chữ (anh dán ${#MK} chữ). Dán lại nhé.\" buttons {\"OK\"} with title \"An Nhung\"" >/dev/null 2>&1
    echo "SAI_DO_DAI lần $LAN (${#MK} chữ)"
    continue
  fi
  if WP_TEN="$TEN" WP_MK="$MK" "$PY" - <<'PYEOF'
import base64, json, os, urllib.request
tk = base64.b64encode(f"{os.environ['WP_TEN']}:{os.environ['WP_MK']}".encode()).decode()
rq = urllib.request.Request("https://thuyannhung.com/wp-json/wp/v2/users/me?context=edit",
                            headers={"Authorization": "Basic " + tk, "User-Agent": "AnNhung-Agent"})
d = json.load(urllib.request.urlopen(rq, timeout=30))
print("Đăng nhập được:", d.get("name"))
PYEOF
  then
    /usr/bin/sed -i '' '/^WP_TEN_DANG_NHAP=/d;/^WP_MAT_KHAU_UD=/d' "$REPO/.env"
    printf 'WP_TEN_DANG_NHAP=%s\nWP_MAT_KHAU_UD=%s\n' "$TEN" "$MK" >> "$REPO/.env"
    chmod 600 "$REPO/.env"
    osascript -e 'display dialog "Đã lưu. Em sửa 2 trang web ngay." buttons {"OK"} with title "An Nhung"' >/dev/null 2>&1
    echo "DA_LUU"
    exit 0
  fi
  osascript -e 'display dialog "WordPress không nhận mật khẩu này (tên đăng nhập: An). Anh kiểm lại rồi dán lại." buttons {"OK"} with title "An Nhung"' >/dev/null 2>&1
  echo "DANG_NHAP_LOI lần $LAN"
done
exit 1
