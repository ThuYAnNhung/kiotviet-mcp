"""KIỂU 1 – BENTO (xoay vòng 5 kiểu, anh chốt 18/12/2026). Mẫu thật: Goovet Aziflor New 100 ml, nhóm A (Navy–Cam).
Bố cục: 4–6 ô bo góc như hộp cơm bento; logo góc trên trái ~5%; chân trang chính hãng + SĐK.
Dùng: python kieu_1.py <thư mục ra>  (chạy trong thư mục đã có fonts/, logo_annhung.png, ảnh con vật, sp_*.png)"""
import sys
from chung import *

m = NHOM["A"]; C, N = m["C"], m["N"]
SP = dict(ten="Aziflor-New-100ml", anh="sp_aziflor.png", nsx="CP Tập đoàn Goovet", nhan_sdk="Số đăng ký lưu hành", sdk="GOV-67",
          phu="Aziflor New · Goovet · dung dịch tiêm 100 ml")
NEN = f'<div class="a" style="inset:0;background:linear-gradient(160deg,#f4f7fc,{m["NHAT"]})"></div>'

def dau(t1, t2):
    return logo(True) + (f'<div class="a t" style="left:118px;top:26px;font-size:74px;color:{C};white-space:nowrap">{t1} <span style="color:{N}">{t2}</span></div>'
                         f'<div class="a" style="left:120px;top:112px;font-size:28px;font-weight:800;color:#33475b">{SP["phu"]}</div>')

S = {}
# 1 – BÌA
b = NEN + dau("Aziflor", "New")
b += card(32, 166, 630, 904, f"radial-gradient(circle at 50% 60%,{m['C2']},{C} 70%)", "")
b += f'<div class="a" style="left:60px;top:192px">{pill("Tiêm bắp · 1 liều", N, "#fff", 30)}</div>'
s, w, h = sp_img(SP["anh"], 347, 1010, 700, maxw=580); b += s
b += card(678, 166, 490, 300, f"linear-gradient(135deg,{N},#e0731a)", '<b style="font-size:27px">TRONG 100 ml CHỨA</b><div class="t" style="font-size:118px;line-height:1.05">10 g</div><b style="font-size:29px">Azithromycin dihydrate</b>', "#fff")
b += card(678, 482, 490, 300, "#fff", f'<b style="font-size:27px;color:{N}">HÔ HẤP</b><ul style="font-size:30px;font-weight:800;margin-top:8px;--dot:{N}"><li>Viêm phổi, ho</li><li>Thở giật bụng</li><li>Suyễn lợn, viêm phổi dính sườn</li></ul>', C, extra=f"border-top:10px solid {C}")
b += card(678, 798, 490, 272, "#fff", f'<b style="font-size:27px;color:{N}">DÙNG CHO</b><div style="font-size:25px;font-weight:800;color:{C};margin-top:4px">Trâu, bò, lợn, dê, cừu, gia cầm</div>', C)
b += animal("heo", 700, 1058, 120) + animal("bo", 830, 1058, 140) + animal("de", 990, 1058, 130) + animal("ga", 1090, 1060, 104)
S["1-bia"] = b + footer(SP, m)

# 2 – THÀNH PHẦN & LIỀU DÙNG
b = NEN + dau("Thành phần", "& liều dùng")
b += card(32, 166, 400, 560, "linear-gradient(#fff 40%,#dde5f3)", "")
s, w, h = sp_img(SP["anh"], 232, 690, 470, maxw=360); b += s
b += card(448, 166, 720, 200, f"linear-gradient(120deg,{C},{m['C2']})", f'<b style="font-size:27px">THÀNH PHẦN · trong 100 ml</b><div style="display:flex;align-items:baseline;gap:18px;height:100px"><span class="t" style="font-size:84px;color:{N}">10 g</span><b style="font-size:31px">Azithromycin dihydrate</b></div><div style="font-size:23px;font-weight:600">Dung môi vừa đủ 100 ml</div>', "#fff")
rows = [("Trâu, bò, lợn, dê, cừu", "1 ml / 15–20 kg"), ("Gia cầm", "1 ml / 10 kg")]
b += card(448, 382, 720, 344, "#fff", f'<b style="font-size:28px;color:{N}">LIỀU DÙNG · TIÊM BẮP 1 LIỀU</b>' + "".join(
    f'<div style="border-top:2px solid #e3e9f2;margin-top:8px;padding-top:6px"><div style="font-size:27px;font-weight:800">{a}</div><div class="t" style="font-size:52px;color:{C}">{v} <span style="font-size:30px">thể trọng</span></div></div>' for a, v in rows)
    + '<div style="font-size:23px;font-weight:700;margin-top:6px">Bệnh nặng: tiêm nhắc lại sau 24–48 giờ</div>', C)
b += card(32, 742, 560, 328, "#fff", f'<b style="font-size:28px;color:#c0161b">THỜI GIAN NGƯNG THUỐC</b><div style="display:flex;gap:14px;margin-top:14px">' + "".join(
    f'<div style="flex:1;height:200px;border-radius:18px;background:{c};color:#fff;text-align:center;padding-top:14px"><b style="font-size:24px">{a}</b><div class="t" style="font-size:80px;line-height:1.15">{v}</div><b style="font-size:23px">ngày</b></div>' for a, v, c in [("Trâu, bò, lợn", "30", C), ("Dê, cừu", "25", N)]) + '</div>', C)
b += card(608, 742, 560, 160, "#fff", f'<b style="font-size:26px;color:{N}">KẾT HỢP</b><div style="font-size:24px;font-weight:700;line-height:1.35;margin-top:4px">Kháng sinh nhóm Aminosid và kháng viêm hỗ trợ hô hấp</div>', C)
b += card(608, 918, 560, 152, "#fff", f'<b style="font-size:26px;color:{N}">BẢO QUẢN</b><div style="font-size:24px;font-weight:700;line-height:1.35;margin-top:4px">Khô ráo, thoáng mát, tránh ánh sáng trực tiếp, ≤ 30°C</div>', C)
S["2-thanh-phan-lieu-dung"] = b + footer(SP, m)

# 3 – CÔNG DỤNG
b = NEN + dau("Công dụng", "theo nhãn")
b += card(32, 166, 560, 430, "#fff", f'<b style="font-size:28px;color:{N}">LỢN · TRÂU · BÒ</b><ul style="font-size:30px;font-weight:800;margin-top:10px;--dot:{N}"><li>Viêm phổi, ho, thở giật bụng</li><li>Suyễn lợn</li><li>Viêm phổi dính sườn</li><li>Viêm đa xoang</li></ul>', C, extra=f"border-left:14px solid {C}")
b += animal("heo", 400, 586, 120) + animal("bo", 470, 520, 100)
b += card(608, 166, 560, 430, "#fff", f'<b style="font-size:28px;color:{N}">GIA CẦM</b><ul style="font-size:29px;font-weight:800;margin-top:10px;--dot:{N}"><li>CRD, CRD ghép E.coli</li><li>ORT</li><li>Coryza (sưng phù đầu)</li><li>Hen khẹc, vẩy mỏ</li></ul>', C, extra=f"border-left:14px solid {N}")
b += animal("ga", 1040, 586, 120)
b += card(32, 612, 560, 458, f"radial-gradient(circle at 50% 60%,{m['C2']},{C} 70%)", "")
s, w, h = sp_img(SP["anh"], 312, 1030, 400, maxw=500); b += s
b += card(608, 612, 560, 250, f"linear-gradient(135deg,{N},#e0731a)", '<b style="font-size:28px">BỆNH KẾ PHÁT</b><div style="font-size:30px;font-weight:800;line-height:1.35;margin-top:8px">Trị các bệnh kế phát Newcastle, IB, ILT, PRRS…</div>', "#fff")
b += card(608, 878, 560, 192, "#fff", '<b style="font-size:26px;color:#c0161b">⚠ CHỐNG CHỈ ĐỊNH</b><div style="font-size:24px;font-weight:700;line-height:1.35;margin-top:4px">Động vật mẫn cảm với thành phần thuốc. Dùng theo hướng dẫn bác sĩ thú y.</div>', C, extra="border-left:14px solid #c0161b")
S["3-cong-dung"] = b + footer(SP, m)

# 4 – VÌ SAO CHỌN
b = NEN + dau("Vì sao", "nên chọn?")
b += card(32, 166, 520, 904, f"radial-gradient(circle at 50% 62%,{m['C2']},{C} 72%)", "")
s, w, h = sp_img(SP["anh"], 292, 900, 560, maxw=470); b += s
b += f'<div class="a" style="left:32px;top:918px;width:520px;text-align:center;color:#fff;font-size:26px;font-weight:800;line-height:1.35">Chai 100 ml tiêm đủ<br><span style="color:{N};font-size:34px">1,5–2 tấn thể trọng*</span></div>'
for i, (n, a, s2) in enumerate([("1 liều", "tiêm bắp", "Bệnh nặng nhắc lại sau 24–48 giờ"), ("10 g", "trong 100 ml", "Azithromycin dihydrate"), ("GMP", "nhà máy GMP-WHO", "ISO 9001:2015")]):
    y = 166 + i * 196
    b += card(568, y, 600, 180, "#fff", f'<div style="display:flex;align-items:center;gap:20px;height:144px"><div class="t" style="font-size:78px;color:{N};width:210px;text-align:center;white-space:nowrap">{n}</div><div><div style="font-size:34px;font-weight:800">{a}</div><div style="font-size:23px;font-weight:600;color:#33475b">{s2}</div></div></div>', C, extra=f"border-left:12px solid {C}")
b += f'<div class="a" style="left:568px;top:760px;width:600px;text-align:center;color:{C};font-size:28px;font-weight:800">CAM KẾT TỪ AN NHUNG</div>'
for i, (ic, t) in enumerate([("✔", "Chính hãng, có đăng ký"), ("📦", "Phân phối sỉ"), ("💬", "Tư vấn cách dùng")]):
    b += card(568, 806 + i * 88, 600, 76, C, f'<div style="display:flex;align-items:center;gap:16px;margin-top:-6px"><span class="e" style="font-size:36px;color:{N}">{ic}</span><b style="font-size:28px">{t}</b></div>', "#fff", extra="padding:14px 24px")
b += f'<div class="a" style="left:32px;width:520px;text-align:center;top:1030px;color:#d6e4ff;font-size:17px;font-weight:600;">* Ước tính: 100 ml × 15–20 kg/ml (liều trâu, bò, lợn, dê, cừu)</div>'
S["4-vi-sao-chon"] = b + footer(SP, m)

# 5 – PHIẾU (không logo)
SP.update(td5="Aziflor New 100 ml", y5=126, fs5=74,
          tp5=["Azithromycin dihydrate: 10 g / 100 ml", "Dung môi vừa đủ 100 ml"],
          cd5=["Viêm phổi, ho, thở giật bụng; suyễn lợn, viêm phổi dính sườn, viêm đa xoang", "Gia cầm: CRD, CRD ghép E.coli, ORT, Coryza, hen khẹc, vẩy mỏ", "Bệnh kế phát Newcastle, IB, ILT, PRRS…"],
          ld5_tieu="LIỀU DÙNG · TIÊM BẮP 1 LIỀU",
          ld5=["Trâu, bò, lợn, dê, cừu: 1 ml / 15–20 kg TT", "Gia cầm: 1 ml / 10 kg TT", "Bệnh nặng nhắc lại sau 24–48 giờ"],
          h5=(150, 300),
          chip5=[("Ngưng thuốc", "Trâu, bò, lợn 30 ngày<br>Dê, cừu 25 ngày"), ("Bảo quản", "Khô thoáng, ≤ 30°C"), ("Quy cách", "Chai 100 ml")])
S["5-phieu-thong-tin"] = phieu5(SP, m)

if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "ra"
    f = xuat(S, SP["ten"], out); ghep(f, f"{out}/_chk_{SP['ten']}.jpg")
