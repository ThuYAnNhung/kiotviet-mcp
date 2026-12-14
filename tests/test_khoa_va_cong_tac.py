"""Khoá cổng, chế độ chuyển tiếp và công tắc công cụ ghi. Mỗi ca chạy ở tiến trình riêng vì main đọc biến lúc import."""
import json
import os
import subprocess
import sys
from pathlib import Path

GOC = Path(__file__).resolve().parent.parent
MA = "ma-thu-nghiem-khong-that"

KICH_BAN = """
import json, sys
from fastapi.testclient import TestClient
import main
main.bat_dau_tai_ban90 = lambda: None
H = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json", "Host": "localhost:8000"}
B = {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}
ra = {}
with TestClient(main.app) as c:
    for ten, duong, them in json.loads(sys.argv[1]):
        r = c.post(duong, json=B, headers={**H, **them})
        ra[ten] = [r.status_code, "tao_phieu_nhap_tam" in r.text, "hoan_thanh_phieu_nhap" in r.text]
print("KQ" + json.dumps(ra))
"""

CA = [
    ["khong_ma", "/mcp", {}],
    ["dung_ma_duong_dan", f"/k/{MA}/mcp", {}],
    ["dung_ma_key", f"/mcp?key={MA}", {}],
    ["dung_ma_bearer", "/mcp", {"Authorization": f"Bearer {MA}"}],
    ["sai_ma_duong_dan", "/k/sai/mcp", {}],
    ["sai_ma_key", "/mcp?key=sai", {}],
]


def chay(**bien):
    env = {k: v for k, v in os.environ.items() if not k.startswith("MCP_")}
    env.update(bien)
    p = subprocess.run([sys.executable, "-c", KICH_BAN, json.dumps(CA)], cwd=GOC, env=env,
                       capture_output=True, text=True, timeout=60)
    assert p.returncode == 0, p.stderr
    return json.loads(p.stdout.split("KQ", 1)[1])


def test_khoa_hoan_toan():
    kq = chay(MCP_API_KEY=MA)
    for ten in ("dung_ma_duong_dan", "dung_ma_key", "dung_ma_bearer"):
        assert kq[ten][0] == 200, ten
    for ten in ("khong_ma", "sai_ma_duong_dan", "sai_ma_key"):
        assert kq[ten][0] == 401, ten


def test_chuyen_tiep_ca_cu_va_moi_cung_chay_ma_sai_van_chan():
    kq = chay(MCP_API_KEY=MA, MCP_CHUYEN_TIEP="1")
    for ten in ("khong_ma", "dung_ma_duong_dan", "dung_ma_key", "dung_ma_bearer"):
        assert kq[ten][0] == 200, ten
    for ten in ("sai_ma_duong_dan", "sai_ma_key"):
        assert kq[ten][0] == 401, ten


def test_cong_cu_ghi_mac_dinh_tat():
    assert chay()["khong_ma"] == [200, False, False]


def test_bat_lai_cong_cu_ghi():
    assert chay(MCP_CONG_CU_GHI="1")["khong_ma"] == [200, True, True]
