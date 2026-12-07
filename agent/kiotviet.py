"""Kết nối KiotViet Public API (dùng chung cho mọi module)."""
import html
import logging
import re
import time
import unicodedata

import requests

from . import config

log = logging.getLogger(__name__)

_token = {"value": None, "het_han": 0.0}
BASE = "https://public.kiotapi.com"


def _lay_token() -> str | None:
    if _token["value"] and time.time() < _token["het_han"] - 60:
        return _token["value"]
    try:
        res = requests.post(
            "https://id.kiotviet.vn/connect/token",
            data={
                "client_id": config.KIOTVIET_CLIENT_ID,
                "client_secret": config.KIOTVIET_CLIENT_SECRET,
                "grant_type": "client_credentials",
                "scopes": "PublicApi.Access",
            },
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            timeout=15,
        )
        res.raise_for_status()
        data = res.json()
        _token["value"] = data.get("access_token")
        _token["het_han"] = time.time() + int(data.get("expires_in", 3600))
        return _token["value"]
    except Exception as e:  # noqa: BLE001
        log.error("Lỗi lấy token KiotViet: %s", e)
        return None


def _get(path: str, params: dict) -> dict:
    token = _lay_token()
    if not token:
        raise RuntimeError("Không lấy được token KiotViet")
    res = requests.get(
        f"{BASE}{path}",
        params=params,
        headers={"Retailer": config.KIOTVIET_RETAILER, "Authorization": f"Bearer {token}"},
        timeout=20,
    )
    res.raise_for_status()
    return res.json()


def _bo_html(text: str) -> str:
    text = re.sub(r"<br\s*/?>|</(p|div|li|h\d)>", " ", text or "", flags=re.IGNORECASE)
    text = html.unescape(re.sub(r"<[^>]+>", "", text))
    return re.sub(r"\s+", " ", text).strip()


def _rut_gon_sp(item: dict) -> dict:
    # Tồn kho nằm trong từng chi nhánh (inventories); onHand ở ngoài thường không có
    kho = [(k.get("branchName") or "", k.get("onHand") or 0) for k in item.get("inventories") or []]
    ton = sum(t for _, t in kho) if kho else item.get("onHand", 0)
    return {
        "ma": item.get("code"),
        "ten": item.get("fullName") or item.get("name"),
        "gia": item.get("basePrice", 0),
        "ton": ton,
        "ton_kho": [(ten, t) for ten, t in kho if t],
        "don_vi": item.get("unit"),
        "nhom": item.get("categoryName"),
        "mo_ta": _bo_html(item.get("description") or "")[:300],
        "anh": (item.get("images") or [None])[0],
    }


def tim_san_pham(tu_khoa: str, so_luong: int = 5) -> list[dict]:
    # KiotViet tìm theo tên bằng tham số "name" (tham số "kw" bị bỏ qua, trả về hàng bất kỳ)
    data = _get("/products", {"name": tu_khoa, "pageSize": so_luong, "includeInventory": "true"})
    ds = data.get("data") or []
    tu = _cac_tu(tu_khoa)
    if not ds and len(tu) > 1:
        # "bio ivermectin 100" không khớp liền với "Bio ivermectin - 100gr": tìm theo chữ dài nhất, lọc đủ chữ
        hat = max((t for t in tu if not t.isdigit()), key=len, default=tu[0])
        rong = _get("/products", {"name": hat, "pageSize": 100, "includeInventory": "true"}).get("data") or []
        ds = [i for i in rong if all(t in _chuan(i.get("fullName") or i.get("name") or "") for t in tu)][:so_luong]
    return [_rut_gon_sp(i) for i in ds]


def _chuan(s: str) -> str:
    s = unicodedata.normalize("NFD", (s or "").replace("đ", "d").replace("Đ", "D"))
    return "".join(c for c in s if unicodedata.category(c) != "Mn").lower()


def _cac_tu(s: str) -> list[str]:
    return [t for t in re.split(r"[^0-9a-z.%]+", _chuan(s)) if t]


def danh_sach_san_pham(so_luong: int = 100, vi_tri: int = 0) -> list[dict]:
    data = _get("/products", {"pageSize": so_luong, "currentItem": vi_tri, "includeInventory": "true"})
    return [_rut_gon_sp(i) for i in data.get("data", [])]


def dinh_dang_sp(ds: list[dict], mo_ta: bool = True) -> str:
    if not ds:
        return "Không tìm thấy sản phẩm phù hợp trong kho."
    dong = []
    for sp in ds:
        chi_tiet = ", ".join(f"{ten} {t:g}" for ten, t in sp.get("ton_kho") or [])
        dong.append(
            f"• [{sp['ma']}] {sp['ten']} | Giá: {sp['gia']:,.0f}đ | Tồn: {(sp['ton'] or 0):g} {sp['don_vi'] or ''}".strip()
            + (f" ({chi_tiet})" if chi_tiet else "")
            + (f" | Nhóm: {sp['nhom']}" if sp.get("nhom") else "")
            + (f"\n  Mô tả: {sp['mo_ta']}" if mo_ta and sp.get("mo_ta") else "")
        )
    return "\n".join(dong)
