"""KIỂU 2 – HERO 3D BỤC STUDIO (xoay vòng 5 kiểu, anh chốt 18/12/2026). Mẫu thật: VB F5 Povidine Iodine 1 lít, nhóm C (Xanh dương–Trắng).
Bố cục: sản phẩm cao 55–65% khung đứng trên bục nhiều tầng, đèn studio; tiêu đề + 2–3 viên nhãn; ảnh 2–4 giữ bục + ô nội dung.
Dùng: python kieu_2.py <thư mục ra>"""
import sys
from chung import *

m = NHOM["C"]; C, N = m["C"], m["N"]
SP = dict(ten="F5-Povidine-Iodine-1L", anh="sp_f5.png", nsx="TNHH VIBO", nhan_sdk="Số đăng ký lưu hành", sdk="HCM.TS62-34",
          phu="VB F5 · Povidone Iodine · chai 1 lít")
NEN = (f'<div class="a" style="inset:0;background:radial-gradient(circle at 62% 46%,#4a9bf0 0%,{C} 40%,#0a2f66 100%)"></div>'
       f'<div class="a" style="inset:0;background:conic-gradient(from 160deg at 62% -12%,transparent 0 12deg,#ffffff24 20deg 40deg,transparent 48deg 360deg)"></div>')

def buc(cx, top, w):
    """Bục 3 tầng (elip) – đáy sản phẩm đặt ở 'top'."""
    s = ""
    for i, (k, col) in enumerate([(1.0, "#0d3f86"), (0.84, "#1b5fb8"), (0.7, "#e9f3ff")]):
        ww = w * k; y = top + 70 - i * 34
        s += (f'<div class="a" style="left:{cx-ww/2}px;top:{y}px;width:{ww}px;height:{60}px;border-radius:50%;background:linear-gradient({col},#0005);box-shadow:0 10px 30px #0006"></div>'
              f'<div class="a" style="left:{cx-ww/2}px;top:{y-6}px;width:{ww}px;height:44px;border-radius:50%;background:{col}"></div>')
    s += f'<div class="a" style="left:{cx-w*0.42}px;top:{top-30}px;width:{w*0.84}px;height:60px;border-radius:50%;background:radial-gradient(#fff,#fff0 70%);opacity:.7"></div>'
    return s

def dau(t1, t2):
    return logo(False) + (f'<div class="a t" style="left:130px;top:26px;font-size:74px;color:#fff;white-space:nowrap;text-shadow:0 6px 18px #0006">{t1} <span style="color:{N}">{t2}</span></div>'
                          f'<div class="a" style="left:132px;top:114px">{pill(SP["phu"], "#fff", C, 26)}</div>')

def o(x, y, w, h, tieu, noi, mau=None):
    mau = mau or C
    return card(x, y, w, h, "#fff", f'<b style="font-size:27px;color:{mau}">{tieu}</b>{noi}', "#10222e", extra=f"border-top:10px solid {mau}")

S = {}
# 1 – BÌA: sản phẩm ~62% chiều cao
b = NEN + logo(False)
b += '<div class="a t" style="left:40px;top:150px;font-size:112px;color:#fff;line-height:1.08;text-shadow:0 8px 24px #0007">Sát trùng<br>phổ rộng</div>'
b += f'<div class="a" style="left:44px;top:420px;font-size:34px;font-weight:800;color:#fff;line-height:1.3">Povidone Iodine <span style="color:{N}">8%</span><br>Chai 1 lít</div>'
for i, t in enumerate(["Vi khuẩn · virus · nấm", "Chuồng trại · dụng cụ", "Phương tiện · lò ấp · trứng"]):
    b += f'<div class="a" style="left:44px;top:{580+i*84}px">{pill("✔ " + t, "#fff", C, 30)}</div>'
b += buc(820, 980, 560)
s, w, h = sp_img(SP["anh"], 820, 1010, 800, bong=False); b += s
S["1-bia"] = b + footer(SP, m)

# 2 – THÀNH PHẦN & CÁCH PHA
b = NEN + dau("Thành phần", "& cách pha")
b += buc(220, 990, 340)
s, w, h = sp_img(SP["anh"], 220, 1010, 640, bong=False); b += s
b += o(420, 190, 748, 186, "THÀNH PHẦN · trong 1 lít", f'<div style="display:flex;align-items:baseline;gap:16px"><span class="t" style="font-size:66px;color:{C}">8%</span><b style="font-size:29px">PVP iodine complex</b></div><div style="font-size:22px;font-weight:600">Dung môi (nước RO) vừa đủ 1 lít</div>')
rows = [("Chuồng trại khi có dịch", "50 ml", "1 lít phun 3 m² · ngày 1–2 lần, 3–5 ngày"),
        ("Định kỳ", "20 ml", "1 lít phun 4–5 m² · 5–7 ngày phun lại"),
        ("Phương tiện vận chuyển, lò ấp", "25 ml", "phun xịt đều"),
        ("Dụng cụ, máng ăn, máng uống", "20 ml", "ngâm 15 phút")]
b += o(420, 382, 748, 690, "CÁCH PHA · với 10 lít nước sạch", "".join(
    f'<div style="display:flex;align-items:center;gap:16px;border-top:2px solid #e3e9f2;margin-top:8px;padding-top:8px"><div class="t" style="font-size:52px;color:{C};width:150px;text-align:center;white-space:nowrap">{v}</div><div><div style="font-size:27px;font-weight:800">{a}</div><div style="font-size:22px;font-weight:600;color:#33475b">{g}</div></div></div>' for a, v, g in rows)
    + '<div style="font-size:21px;font-weight:700;color:#33475b;margin-top:10px">Dịch: dịch tả heo Châu Phi, tai xanh… phun sau khi dọn vệ sinh sạch</div>')
S["2-thanh-phan-lieu-dung"] = b + footer(SP, m)

# 3 – CÔNG DỤNG & CÔNG DỤNG KHÁC
b = NEN + dau("Công dụng", "theo nhãn")
b += o(32, 190, 1136, 190, "CÔNG DỤNG", '<div style="font-size:31px;font-weight:800;line-height:1.35;margin-top:6px">Sát khuẩn phổ rộng, tiêu diệt vi khuẩn, virus, nấm và nguyên sinh động vật có hại trong môi trường</div>')
b += buc(930, 990, 400)
s, w, h = sp_img(SP["anh"], 930, 1010, 560, bong=False); b += s
rows = [("Trứng", "15 ml"), ("Thụt rửa tử cung, sát trùng núm vú", "15 ml"), ("Xác chết, hố phân", "100 ml"), ("Hố sát trùng", "100 ml")]
b += o(32, 396, 690, 420, "DÙNG KHÁC · pha với 10 lít nước", "".join(
    f'<div style="display:flex;justify-content:space-between;align-items:center;border-top:2px solid #e3e9f2;margin-top:6px;padding-top:6px"><b style="font-size:26px">{a}</b><span class="t" style="font-size:44px;color:{C};white-space:nowrap">{v}</span></div>' for a, v in rows))
b += o(32, 832, 690, 240, "⚠ LƯU Ý", '<ul style="font-size:24px;font-weight:700;margin-top:6px;--dot:#c0161b"><li>Lắc đều trước khi dùng</li><li>Tránh tiếp xúc trực tiếp với da và niêm mạc</li><li>Không dùng cho thú dị ứng với thành phần · để xa tầm tay trẻ em</li></ul>', "#c0161b")
S["3-cong-dung"] = b + footer(SP, m)

# 4 – VÌ SAO CHỌN
b = NEN + dau("Vì sao", "nên chọn?")
b += buc(300, 960, 460)
s, w, h = sp_img(SP["anh"], 300, 985, 700, bong=False); b += s
for i, (n, a, s2) in enumerate([("8%", "PVP iodine", "Povidone iodine, nước RO"), ("500 L", "dung dịch / 1 lít*", "Pha định kỳ 20 ml / 10 lít nước"), ("8", "cách dùng", "Chuồng, xe, lò ấp, dụng cụ, trứng…")]):
    y = 190 + i * 186
    b += f'<div class="a" style="left:600px;top:{y}px;width:568px;height:168px;border-radius:26px;background:#ffffff1f;border:2px solid #ffffff66;color:#fff;display:flex;align-items:center;padding:0 22px;gap:18px"><div class="t" style="font-size:82px;color:#fff;width:210px;text-align:center;white-space:nowrap">{n}</div><div><div style="font-size:34px;font-weight:800">{a}</div><div style="font-size:23px;font-weight:600;color:#d6e8ff">{s2}</div></div></div>'
b += '<div class="a" style="left:600px;top:748px;width:568px;font-size:18px;font-weight:600;color:#d6e8ff">* Ước tính: 1.000 ml ÷ 20 ml × 10 lít = 500 lít, phun khoảng 2.000–2.500 m²</div>'
b += f'<div class="a" style="left:600px;top:806px;width:568px;text-align:center;color:#fff;font-size:28px;font-weight:800">CAM KẾT TỪ AN NHUNG</div>'
for i, (ic, t) in enumerate([("✔", "Chính hãng, có đăng ký"), ("📦", "Phân phối sỉ"), ("💬", "Tư vấn cách pha")]):
    b += card(600, 852 + i * 74, 568, 64, "#fff", f'<div style="display:flex;align-items:center;gap:16px;margin-top:-8px"><span class="e" style="font-size:32px;color:{C}">{ic}</span><b style="font-size:27px">{t}</b></div>', C, extra="padding:14px 24px")
S["4-vi-sao-chon"] = b + footer(SP, m)

# 5 – PHIẾU
SP.update(td5="F5 Povidone Iodine 1 lít", y5=126, fs5=72,
          tp5=["PVP iodine complex: 8%", "Dung môi (nước RO) vừa đủ 1 lít"],
          cd5=["Sát khuẩn phổ rộng: vi khuẩn, virus, nấm, nguyên sinh động vật có hại trong môi trường"],
          ld5_tieu="CÁCH PHA · VỚI 10 LÍT NƯỚC",
          ld5=["Có dịch: 50 ml, phun 3 m²/lít, ngày 1–2 lần, 3–5 ngày", "Định kỳ: 20 ml, phun 4–5 m²/lít, 5–7 ngày/lần", "Xe, lò ấp 25 ml · dụng cụ 20 ml · trứng 15 ml"],
          h5=(150, 200),
          chip5=[("Lưu ý", "Tránh da, niêm mạc<br>Lắc đều trước khi dùng"), ("Bảo quản", "Khô thoáng, < 30°C"), ("Quy cách", "Chai 1 lít")])
S["5-phieu-thong-tin"] = phieu5(SP, m)

if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "ra"
    f = xuat(S, SP["ten"], out); ghep(f, f"{out}/_chk_{SP['ten']}.jpg")
