"""KIỂU 4 – CHỮ LỚN ANTON SAU CHAI (xoay vòng 5 kiểu, anh chốt 18/12/2026). Mẫu thật: VB-Alben 10 ml (gà đá), nhóm E (Nâu đất–Vàng chanh).
Bố cục: 1–2 chữ Anton cao 35–50% khung đặt SAU sản phẩm, sản phẩm che tối đa ~30% chữ; ô nội dung gọn.
Dùng: python kieu_4.py <thư mục ra>"""
import sys
from chung import *

m = NHOM["E"]; C, N = m["C"], m["N"]
SP = dict(ten="VB-Alben-10ml-ga-da", anh="sp_alben.png", nsx="TNHH VIBO", nhan_sdk="Số đăng ký lưu hành", sdk="HCM-X33-30",
          phu="VB-Alben FC · dung dịch uống · hộp 10 chai × 10 ml")
NEN = (f'<div class="a" style="inset:0;background:radial-gradient(circle at 50% 70%,#8c6844 0%,{C} 45%,#3a2716 100%)"></div>'
       + hexgrid(N, .08, 0, 120, 14, 10))

def chu_lon(t, top, fs, op=1.0, mau=None):
    return f'<div class="a t" style="left:0;right:0;top:{top}px;text-align:center;font-size:{fs}px;line-height:.95;color:{mau or N};opacity:{op};white-space:nowrap;letter-spacing:4px;text-shadow:0 10px 30px #0006">{t}</div>'

def dau(t1, t2):
    return logo(False) + (f'<div class="a t" style="left:130px;top:28px;font-size:64px;color:#fff;white-space:nowrap">{t1} <span style="color:{N}">{t2}</span></div>'
                          f'<div class="a" style="left:132px;top:106px;font-size:25px;font-weight:800;color:#efe5d8">{SP["phu"]}</div>')

def o(x, y, w, h, tieu, noi):
    return card(x, y, w, h, "#fffdf7", f'<b style="font-size:26px;color:{C}">{tieu}</b>{noi}', extra=f"border-left:12px solid {N}")

S = {}
# 1 – BÌA: XỔ LÃI cao ~40% khung
b = NEN + logo(False) + f'<div class="a" style="left:130px;top:40px;font-size:30px;font-weight:800;color:#fff">{SP["phu"]}</div>'
b += chu_lon("XỔ LÃI", 175, 380)
s, w, h = sp_img(SP["anh"], 600, 1000, 470, maxw=900); b += s
b += f'<div class="a" style="left:0;right:0;top:1010px;text-align:center">{pill("Trị giun, sán dây, sán lá cho gà đá", "#fff", C, 30)}</div>'
b += animal("ga_da", 40, 1060, 250) + animal("ga_da_2", 1000, 1060, 230, flip=True)
S["1-bia"] = b + footer(SP, m)

# 2 – THÀNH PHẦN & LIỀU: chữ GIỌT
b = NEN + dau("Thành phần", "& liều dùng")
b += chu_lon("GIỌT", 170, 290, .95)
s, w, h = sp_img(SP["anh"], 600, 645, 250, maxw=560); b += s
b += o(32, 660, 420, 400, "THÀNH PHẦN · 10 ml", f'<div class="t" style="font-size:86px;color:{C};margin-top:6px">1.000 mg</div><b style="font-size:30px">Albendazole</b><div style="font-size:23px;font-weight:600;margin-top:10px;line-height:1.35">Dung môi (chiết xuất thảo dược) vừa đủ 10 ml</div>')
rows = [("Gà nòi, gà Mỹ, gà Peru", "3–4 giọt / con"), ("Gà tre", "1–2 giọt / con")]
b += o(468, 660, 700, 400, "LIỀU DÙNG · LẮC KỸ TRƯỚC KHI DÙNG", "".join(
    f'<div style="border-top:2px solid #eadfce;margin-top:8px;padding-top:6px"><div style="font-size:26px;font-weight:800">{a}</div><div class="t" style="font-size:56px;color:{C}">{v}</div></div>' for a, v in rows)
    + '<div style="font-size:23px;font-weight:700;margin-top:8px;line-height:1.35">Lặp lại sau 18 ngày (gà nòi, Mỹ, Peru). Định kỳ 2 tháng/lần, tính từ liều lặp lại.</div>')
S["2-thanh-phan-lieu-dung"] = b + footer(SP, m)

# 3 – CÔNG DỤNG: chữ GIUN SÁN
b = NEN + dau("Công dụng", "theo nhãn")
b += chu_lon("GIUN SÁN", 160, 260)
s, w, h = sp_img(SP["anh"], 600, 770, 330, maxw=640); b += s
for i, (t, s2) in enumerate([("Giun", "nội ký sinh trùng"), ("Sán dây", "nội ký sinh trùng"), ("Sán lá", "nội ký sinh trùng")]):
    b += card(32 + i * 384, 790, 368, 140, "#fffdf7", f'<div style="text-align:center"><div class="t" style="font-size:56px;color:{C}">{t}</div><b style="font-size:23px;color:#5b4632">Trị {s2}</b></div>', extra=f"border-bottom:10px solid {N}")
b += card(32, 946, 1136, 120, C, f'<div style="display:flex;justify-content:space-around;align-items:center;height:100%;font-size:24px;font-weight:800;white-space:nowrap"><span>✔ Gà sung – tỉnh táo</span><span>✔ Chiết xuất thảo dược cau</span><span>✔ Dung dịch uống</span></div>', "#fff", extra=f"border:3px solid {N};padding:0 16px")
S["3-cong-dung"] = b + footer(SP, m)

# 4 – VÌ SAO CHỌN: chữ GÀ ĐÁ
b = NEN + dau("Vì sao", "nên chọn?")
b += chu_lon("GÀ ĐÁ", 190, 270)
s, w, h = sp_img(SP["anh"], 600, 695, 270, maxw=560); b += s
for i, (n, a, s2) in enumerate([("10 ml", "nhỏ giọt", "Chai có ống nhỏ giọt"), ("2 tháng", "1 lần", "Xổ định kỳ theo nhãn"), ("12 ngày", "ngưng thuốc", "Theo nhãn")]):
    b += card(32 + i * 384, 708, 368, 206, "#fffdf7", f'<div style="text-align:center"><div class="t" style="font-size:62px;color:{C};white-space:nowrap">{n}</div><div style="font-size:28px;font-weight:800">{a}</div><div style="font-size:21px;font-weight:600;color:#5b4632">{s2}</div></div>', extra=f"border-top:10px solid {N}")
b += f'<div class="a" style="left:0;right:0;top:926px;text-align:center;color:{N};font-size:27px;font-weight:800">CAM KẾT TỪ AN NHUNG</div>'
for i, (ic, t) in enumerate([("✔", "Chính hãng, có đăng ký"), ("📦", "Phân phối sỉ"), ("💬", "Tư vấn cách dùng")]):
    b += card(32 + i * 384, 972, 368, 88, "#fff", f'<div style="display:flex;align-items:center;justify-content:center;gap:12px;height:52px"><span class="e" style="font-size:32px;color:{C}">{ic}</span><b style="font-size:25px">{t}</b></div>', C, extra="padding:18px 14px")
S["4-vi-sao-chon"] = b + footer(SP, m)

# 5 – PHIẾU
SP.update(td5="VB-Alben FC 10 ml (gà đá)", y5=126, fs5=70,
          tp5=["Albendazole: 1.000 mg / 10 ml", "Dung môi (chiết xuất thảo dược) vừa đủ 10 ml"],
          cd5=["Trị nội ký sinh trùng: giun, sán dây, sán lá"],
          ld5_tieu="LIỀU DÙNG · LẮC KỸ TRƯỚC KHI DÙNG",
          ld5=["Gà nòi, gà Mỹ, gà Peru: 3–4 giọt/con, lặp lại sau 18 ngày", "Gà tre: 1–2 giọt/con", "Định kỳ 2 tháng/lần (tính từ liều lặp lại)"],
          h5=(176, 150),
          chip5=[("Ngưng thuốc", "12 ngày"), ("Bảo quản", "Khô thoáng, < 30°C"), ("Quy cách", "Hộp 10 chai × 10 ml")])
S["5-phieu-thong-tin"] = phieu5(SP, m)

if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "ra"
    f = xuat(S, SP["ten"], out); ghep(f, f"{out}/_chk_{SP['ten']}.jpg")
