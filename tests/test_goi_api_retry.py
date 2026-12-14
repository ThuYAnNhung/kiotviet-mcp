"""Test goi_api: thử lại khi 420, nhớ kết quả, không thử lại vô hạn."""
import pytest
import main


class Res:
    def __init__(self, code, data=None, headers=None):
        self.status_code, self._d, self.headers = code, data or {}, headers or {}

    def json(self):
        return self._d


@pytest.fixture(autouse=True)
def nhanh(monkeypatch):
    monkeypatch.setattr(main, "get_access_token", lambda lam_moi=False: "t")
    monkeypatch.setattr(main.time, "sleep", lambda s: None)
    main._api_cache.clear()


def test_thu_lai_khi_420(monkeypatch):
    kq = iter([Res(420), Res(420), Res(200, {"ok": 1})])
    monkeypatch.setattr(main.requests, "get", lambda *a, **k: next(kq))
    assert main.goi_api("/x") == {"ok": 1}


def test_het_luot_thu_lai(monkeypatch):
    monkeypatch.setattr(main.requests, "get", lambda *a, **k: Res(420))
    with pytest.raises(main.LoiKiotViet) as e:
        main.goi_api("/y")
    assert "420" in str(e.value)


def test_cache(monkeypatch):
    n = {"c": 0}

    def get(*a, **k):
        n["c"] += 1
        return Res(200, {"v": 1})
    monkeypatch.setattr(main.requests, "get", get)
    main.goi_api("/z", {"a": 1}); main.goi_api("/z", {"a": 1})
    assert n["c"] == 1
