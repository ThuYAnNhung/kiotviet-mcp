"""Test công cụ doanh_so_nhom_khach (chỉ đọc). Giả lập goi_api, không gọi KiotViet thật."""
import pytest

import main

KHACH = [
    {"id": 1, "code": "KH001", "name": "Đại lý A", "groups": "Chương trình Bia 2027"},
    {"id": 2, "code": "KH002", "name": "Đại lý B", "groups": "Sỉ, Chương trình Bia 2027"},
    {"id": 3, "code": "KH003", "name": "Đại lý C", "groups": "Sỉ"},  # không thuộc nhóm
    {"id": 4, "code": "KH004", "name": "Đại lý D", "customerGroupDetails": [{"groupName": "Chuong trinh bia 2027"}]},
]
HD = [
    {"customerId": 1, "status": 1, "purchaseDate": "2026-12-02T08:00:00", "total": 10_000_000},
    {"customerId": 1, "status": 1, "purchaseDate": "2026-12-05T08:00:00", "total": 6_000_000},   # A = 16tr
    {"customerId": 1, "status": 2, "purchaseDate": "2026-12-05T09:00:00", "total": 50_000_000},  # huỷ
    {"customerId": 2, "status": 1, "purchaseDate": "2026-12-03T08:00:00", "total": 8_000_000},   # B = 8tr
    {"customerId": 2, "status": 1, "purchaseDate": "2026-11-30T08:00:00", "total": 9_000_000},   # trước kỳ
    {"customerId": 3, "status": 1, "purchaseDate": "2026-12-03T08:00:00", "total": 99_000_000},  # ngoài nhóm
]


@pytest.fixture
def api(monkeypatch):
    def gia_lap(duong_dan, params=None):
        params = params or {}
        if params.get("currentItem", 0):
            return {"data": []}
        if duong_dan == "/customers":
            return {"data": KHACH}
        if duong_dan == "/invoices":
            return {"data": HD}
        raise AssertionError(duong_dan)

    monkeypatch.setattr(main, "goi_api", gia_lap)
    main._nhom_cache.clear()


def test_xep_hang_va_moc(api):
    kq = main.doanh_so_nhom_khach("chuong trinh bia 2027", "01/12/2026", "07/12/2026")
    dong = [l for l in kq.splitlines() if l.startswith("| ") and "KH0" in l]
    assert [d.split("|")[2].strip() for d in dong] == ["KH001", "KH002", "KH004"]
    assert "16,000,000" in dong[0] and "Mốc 3" in dong[0] and "× 1 thùng" in dong[0]
    assert "15,800,000 → thùng thứ 2" in dong[0]
    assert "8,000,000" in dong[1] and "Mốc 1" in dong[1] and "3,500,000 → Mốc 2" in dong[1]
    assert "Chưa đạt" in dong[2] and "7,600,000 → Mốc 1" in dong[2]
    assert "Tổng doanh số: 24,000,000" in kq and "2 khách đã đạt mốc 1" in kq


def test_khong_co_nhom(api):
    assert "Không tìm thấy" in main.doanh_so_nhom_khach("Nhóm lạ")


def test_ngay_sai(api):
    assert main.doanh_so_nhom_khach("bia", "32/13/2026").startswith("Lỗi")
