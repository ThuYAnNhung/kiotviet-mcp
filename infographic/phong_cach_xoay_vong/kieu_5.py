"""KIỂU 5 – BỘ 3 ẢNH TRƯỢT (xoay vòng 5 kiểu, anh chốt 18/12/2026). Mẫu thật: Glucomin KC 100 ml (VIBO), nhóm B (Xanh lá–Vàng cam).
Dựng 1 tấm 3600x1200 có nền + dải sóng chạy liền qua 3 khung, cắt thành 3 ảnh 1200 → 1080:
_1-bia, _2-cong-dung, _3-lieu-dung; cộng ảnh 5 phiếu (không logo). Sản phẩm không nằm vắt qua đường cắt.
Dùng: python kieu_5.py <thư mục ra>"""
import sys
from chung import *

m = NHOM["B"]; C, N = m["C"], m["N"]; TOI = "#164d22"
SP = dict(ten="Glucomin-KC-100ml", anh="sp_gluco.png", nsx="TNHH VIBO", nhan_sdk="Số đăng ký lưu hành", sdk="HCM-X33-194",
          phu="Glucomin KC · dung dịch tiêm 100 ml")

def chan(x0):
    f = footer(SP, m)
    return f.replace('style="left:0;right:0;bottom:0;', f'style="left:{x0}px;width:1200px;bottom:0;', 1)

def song():
    d = "M0 930 C400 860 800 1010 1200 930 S2000 860 2400 930 S3200 1010 3600 920 V1090 H0Z"
    d2 = "M0 960 C400 890 800 1040 1200 960 S2000 890 2400 960 S3200 1040 3600 950 V1090 H0Z"
    return (f'<svg class="a" style="left:0;top:0" width="3600" height="1200"><path d="{d}" fill="{N}"/><path d="{d2}" fill="{TOI}"/></svg>'
            + "".join(f'<div class="a" style="left:{x}px;top:1010px;width:{w}px;height:6px;background:#fff6;border-radius:3px"></div>' for x, w in [(80, 3440)]))

b = f'<div class="a" style="left:0;top:0;width:3600px;height:1200px;background:linear-gradient(100deg,#1f6b2d,{C} 35%,#3d9a4c 60%,{TOI})"></div>'
b += hexgrid("#fff", .07, 0, 60, 44, 9)
b += song()
# số trang + mũi tên vuốt
for i in range(3):
    x0 = i * 1200
    b += logo(False, x0 + 36, 34)
    b += f'<div class="a" style="left:{x0+1060}px;top:1000px;width:104px;height:56px;border-radius:30px;background:#fff;color:{C};font-size:26px;font-weight:800;display:flex;align-items:center;justify-content:center">{i+1}/3</div>'
    if i < 2:
        b += f'<div class="a" style="left:{x0+760}px;top:1004px;color:#fff;font-size:28px;font-weight:800">Vuốt xem tiếp ➜</div>'

# KHUNG 1 – BÌA
b += '<div class="a t" style="left:130px;top:30px;font-size:66px;color:#fff;white-space:nowrap">Glucomin <span style="color:#F5A623">KC</span></div>'
b += '<div class="a" style="left:132px;top:110px;font-size:26px;font-weight:800;color:#e6f3e8">Dung dịch tiêm 100 ml · đông trùng hạ thảo, thảo dược</div>'
b += '<div class="a t" style="left:40px;top:200px;font-size:100px;color:#fff;line-height:1.08;text-shadow:0 8px 22px #0006">Hồi sức<br><span style="color:#F5A623">nhanh</span></div>'
for j, t in enumerate(["Hạ sốt", "Kháng viêm", "Chống stress", "Giải nhiệt"]):
    b += f'<div class="a" style="left:44px;top:{470+j*84}px">{pill("✔ " + t, "#fff", C, 30)}</div>'
b += '<div class="a" style="left:580px;top:240px;width:580px;height:620px;border-radius:50%;background:radial-gradient(#ffffffb0,#fff0 68%)"></div>'
s, w, h = sp_img(SP["anh"], 850, 900, 640, maxw=640); b += s

# KHUNG 2 – CÔNG DỤNG
X = 1200
b += f'<div class="a t" style="left:{X+130}px;top:30px;font-size:66px;color:#fff;white-space:nowrap">Công dụng <span style="color:#F5A623">theo nhãn</span></div>'
b += f'<div class="a" style="left:{X+132}px;top:110px;font-size:26px;font-weight:800;color:#e6f3e8">{SP["phu"]}</div>'
cds = ["Hồi sức", "Hạ sốt", "Kháng viêm", "Chống xuất huyết", "Hỗ trợ trị rối loạn chuyển hóa", "Tăng sức đề kháng", "Giảm stress", "Giải độc", "Giải nhiệt"]
for j, t in enumerate(cds):
    cx, cy = X + 32 + (j % 3) * 384, 180 + (j // 3) * 128
    b += card(cx, cy, 368, 112, "#fff", f'<div style="display:flex;align-items:center;gap:12px;height:66px"><span style="flex:none;width:44px;height:44px;border-radius:50%;background:{C};color:#fff;font-size:24px;font-weight:800;display:flex;align-items:center;justify-content:center">✔</span><b style="font-size:{27 if len(t) < 20 else 22}px;line-height:1.2;color:{C}">{t}</b></div>', extra=f"border-bottom:8px solid {N};padding:18px 18px")
b += card(X + 32, 572, 1136, 150, "#fff", f'<b style="font-size:25px;color:{N}">HỒI SỨC CHO</b><div style="font-size:28px;font-weight:800;line-height:1.35;margin-top:4px">Thú bệnh, thú mang thai, thú sau khi sinh, thú suy nhược; cung cấp năng lượng cho thú</div>', C, extra=f"border-left:12px solid {N}")
b += f'<div class="a" style="left:{X+40}px;top:742px;font-size:27px;font-weight:800;color:#fff">Trên trâu, bò, ngựa, dê, cừu, gia cầm</div>'
b += (animal("trau", X + 30, 990, 170) + animal("bo", X + 240, 990, 180) + animal("ngua", X + 450, 990, 190)
      + animal("de", X + 680, 992, 160) + animal("cuu", X + 830, 992, 140) + animal("ga", X + 1000, 994, 130))

# KHUNG 3 – LIỀU DÙNG + THÀNH PHẦN
X = 2400
b += f'<div class="a t" style="left:{X+130}px;top:30px;font-size:66px;color:#fff;white-space:nowrap">Liều dùng <span style="color:#F5A623">& thành phần</span></div>'
b += f'<div class="a" style="left:{X+132}px;top:110px;font-size:26px;font-weight:800;color:#e6f3e8">Tiêm bắp hoặc tiêm dưới da</div>'
rows = [("Gia súc", "1 ml / 10 kg"), ("Gia cầm", "1 ml / 8–10 kg")]
b += card(X + 32, 176, 640, 470, "#fff", f'<b style="font-size:26px;color:{N}">LIỀU DÙNG · THỂ TRỌNG</b>' + "".join(
    f'<div style="border-top:2px solid #e3e9f2;margin-top:8px;padding-top:6px"><div style="font-size:27px;font-weight:800">{a}</div><div class="t" style="font-size:60px;color:{C}">{v}</div></div>' for a, v in rows)
    + '<div style="font-size:23px;font-weight:700;line-height:1.35;margin-top:8px">Dùng kèm kháng sinh khi điều trị kế phát (tai xanh, dịch tả…). Dùng đến khi hết triệu chứng.</div>', C, extra=f"border-left:12px solid {N}")
b += card(X + 688, 176, 480, 470, "#fff", f'<b style="font-size:26px;color:{N}">THÀNH PHẦN · 100 ml</b><ul style="font-size:22px;font-weight:700;margin-top:6px;--dot:{N}"><li>Methionine 5.000 mg</li><li>Arginine (HCl) 4.130 mg</li><li>Axit aspartic 3.780 mg</li><li>Vitamin C 5.000 mg</li><li>Dung môi: Calci gluconate 25.000 mg, Vitamin K 1.500 mg, Tolfenamic 250 mg</li></ul>', C)
b += card(X + 32, 662, 640, 120, C, '<div style="display:flex;align-items:center;justify-content:space-around;height:100%;font-weight:800"><span style="font-size:26px">Ngưng thuốc</span><span class="t" style="font-size:58px;color:#F5A623">0 ngày</span></div>', "#fff", extra=f"border:3px solid {N};padding:0 18px")
b += f'<div class="a" style="left:{X+40}px;top:800px;width:640px;font-size:22px;font-weight:700;color:#fff;line-height:1.35">Chống chỉ định: thú nhạy cảm với thành phần thuốc. Dùng theo hướng dẫn bác sĩ thú y.</div>'
s, w, h = sp_img(SP["anh"], X + 928, 960, 300, maxw=330); b += s

b += chan(0) + chan(1200) + chan(2400)
S3 = {"1-bia|2-cong-dung|3-lieu-dung": b}

SP.update(td5="Glucomin KC 100 ml", y5=126, fs5=74,
          tp5=["Methionine 5 g · Arginine 4,13 g · Axit aspartic 3,78 g · Vitamin C 5 g", "Dung môi: Calci gluconate, Vitamin K, Tolfenamic, vừa đủ 100 ml"],
          cd5=["Hồi sức, hạ sốt, kháng viêm, chống xuất huyết, giảm stress, giải độc, giải nhiệt", "Hồi sức thú bệnh, thú mang thai, sau sinh, suy nhược"],
          ld5_tieu="LIỀU DÙNG · TIÊM BẮP HOẶC DƯỚI DA",
          ld5=["Gia súc: 1 ml / 10 kg thể trọng", "Gia cầm: 1 ml / 8–10 kg thể trọng", "Dùng đến khi hết triệu chứng"],
          h5=(206, 226),
          chip5=[("Ngưng thuốc", "0 ngày"), ("Bảo quản", "Khô thoáng, < 30°C"), ("Quy cách", "Chai 100 ml")])
S5 = {"5-phieu-thong-tin": phieu5(SP, m)}

if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "ra"
    f = xuat(S3, SP["ten"], out, rong=3600) + xuat(S5, SP["ten"], out)
    ghep(f, f"{out}/_chk_{SP['ten']}.jpg")
    W = Image.new("RGB", (3 * 1080, 1080)); [W.paste(Image.open(x), (i * 1080, 0)) for i, x in enumerate(f[:3])]
    W.resize((2400, 800)).save(f"{out}/_chk_noi_mach.jpg", quality=88)
