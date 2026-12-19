"""KIỂU 3 – CHIA ĐÔI VẤN ĐỀ–GIẢI PHÁP (xoay vòng 5 kiểu, anh chốt 18/12/2026). Mẫu thật: VB Polybacillus Pro 1 kg, nhóm B (Xanh lá–Vàng cam).
Bố cục: trái tối "VẤN ĐỀ", phải sáng "GIẢI PHÁP"; ảnh 2 và 4 dạng HỎI (trái) – ĐÁP (phải).
Dùng: python kieu_3.py <thư mục ra>"""
import sys
from chung import *

m = NHOM["B"]; C, N = m["C"], m["N"]; TOI = "#123d1c"
SP = dict(ten="VB-Polybacillus-Pro-1kg", anh="sp_poly.png", nsx="TNHH VIBO", nhan_sdk="Tiêu chuẩn cơ sở", sdk="TCCS 03:2019/VB",
          phu="VB Polybacillus Pro · men hòa tan · túi 1 kg")
XL = 470  # vạch chia

def nen(trai, phai):
    return (f'<div class="a" style="inset:0;background:linear-gradient(170deg,#fffdf6,{m["NHAT"]})"></div>'
            f'<div class="a" style="left:0;top:0;bottom:0;width:{XL+40}px;background:linear-gradient(160deg,#1d5a2a,{TOI});clip-path:polygon(0 0,100% 0,{XL}px 100%,0 100%)"></div>'
            f'<div class="a" style="left:0;right:0;top:0;height:140px;background:linear-gradient(90deg,{TOI},#1d5a2a);border-bottom:6px solid {N}"></div>'
            f'<div class="a" style="left:28px;top:160px;background:#0006;color:#fff;border-radius:30px;padding:4px 20px;font-size:26px;font-weight:800;letter-spacing:1px">{trai}</div>'
            f'<div class="a" style="right:28px;top:160px;background:{N};color:#fff;border-radius:30px;padding:4px 20px;font-size:26px;font-weight:800;letter-spacing:1px">{phai}</div>'
            f'<div class="a" style="left:{XL-8}px;top:560px;width:70px;height:70px;border-radius:50%;background:{N};color:#fff;font-size:44px;font-weight:800;display:flex;align-items:center;justify-content:center;box-shadow:0 6px 16px #0005">➜</div>')

def dau(t1, t2):
    return logo(False) + (f'<div class="a t" style="left:130px;top:28px;font-size:70px;color:#fff;white-space:nowrap;text-shadow:0 4px 14px #0006">{t1} <span style="color:{N}">{t2}</span></div>'
                          f'<div class="a" style="left:132px;top:108px;font-size:26px;font-weight:800;color:#e6f3e8">{SP["phu"]}</div>')

def x_list(items, top, fs=30):
    return "".join(f'<div class="a" style="left:36px;top:{top+i*96}px;width:{XL-80}px;color:#fff;display:flex;gap:14px;align-items:center"><span style="flex:none;width:52px;height:52px;border-radius:50%;background:#c0161b;font-size:30px;font-weight:800;display:flex;align-items:center;justify-content:center">✕</span><b style="font-size:{fs}px;line-height:1.2">{t}</b></div>' for i, t in enumerate(items))

def v_card(x, y, w, h, tieu, noi):
    return card(x, y, w, h, "#fff", f'<b style="font-size:26px;color:{C}">{tieu}</b>{noi}', extra=f"border-left:12px solid {N}")

S = {}
# 1 – BÌA
b = nen("VẤN ĐỀ", "GIẢI PHÁP") + dau("VB-Polybacillus", "Pro")
b += x_list(["Chướng hơi, sình bụng", "Tiêu chảy, khó tiêu", "Ăn không hấp thu, FCR cao", "Chuồng trại hôi"], 240)
b += '<div class="a" style="left:36px;top:640px;width:400px;color:#cfe8d3;font-size:25px;font-weight:700;line-height:1.4">Gia súc, gia cầm ăn không tiêu, lớn chậm</div>'
b += animal("heo", 40, 1070, 170) + animal("ga", 230, 1070, 150) + animal("vit", 330, 1070, 140)
s, w, h = sp_img(SP["anh"], 830, 930, 700, maxw=600); b += s
b += f'<div class="a" style="left:560px;top:960px;width:560px;text-align:center">{pill("Men sống Bacillus + enzyme", C, "#fff", 28)} <span style="display:inline-block;height:10px"></span>{pill("Men chịu kháng sinh", N, "#fff", 28)}</div>'
S["1-bia"] = b + footer(SP, m)

# 2 – HỎI/ĐÁP: dùng thế nào
b = nen("HỎI", "ĐÁP") + dau("Dùng", "thế nào?")
b += '<div class="a t" style="left:36px;top:230px;width:400px;font-size:62px;color:#fff;line-height:1.15">Pha, trộn<br>bao nhiêu<br>là đủ?</div>'
s, w, h = sp_img(SP["anh"], 230, 1050, 520, maxw=380); b += s
b += v_card(560, 210, 608, 210, "THÀNH PHẦN · trong 1 kg", '<ul style="font-size:25px;font-weight:700;margin-top:6px;--dot:#F5A623"><li>Bacillus spp (min) 1×10⁸ CFU</li><li>Amylase (min) 3.400 UI</li><li>Tá dược (dextrose) vừa đủ 1 kg</li></ul>')
rows = [("Theo thể trọng", "1 g / 10–20 kg"), ("Hòa nước uống", "1 g / 1–2 lít"), ("Trộn thức ăn", "1 g / 0,5–1 kg")]
b += v_card(560, 436, 608, 440, "LIỀU DÙNG · GIA SÚC, GIA CẦM", "".join(
    f'<div style="border-top:2px solid #e3e9f2;margin-top:8px;padding-top:6px"><div style="font-size:25px;font-weight:800">{a}</div><div class="t" style="font-size:52px;color:{C}">{v}</div></div>' for a, v in rows))
b += v_card(560, 892, 608, 178, "CÁCH DÙNG", '<div style="font-size:24px;font-weight:700;line-height:1.35;margin-top:4px">Dùng liên tục khi nuôi dưỡng hoặc định kỳ, mỗi đợt 3–5 ngày trở lên. Không cần ngưng trước khi giết mổ.</div>')
S["2-thanh-phan-lieu-dung"] = b + footer(SP, m)

# 3 – CÔNG DỤNG: trước / khi dùng
b = nen("CHƯA DÙNG", "KHI DÙNG") + dau("Công dụng", "theo nhãn")
b += x_list(["Thức ăn hấp thu kém", "Chướng hơi, sình bụng", "Khó tiêu, phân nhão", "Chuồng trại hôi"], 240)
ok = [("Hấp thu thức ăn, giảm FCR", "Tiêu hóa tốt, ngon miệng, tăng trọng nhanh"),
      ("Ổn định vi sinh đường ruột", "Tránh chướng hơi, sình bụng, khó tiêu"),
      ("Phân khô", "Giảm mùi hôi chuồng trại")]
for i, (a, s2) in enumerate(ok):
    b += card(560, 214 + i * 170, 608, 154, "#fff", f'<div style="display:flex;gap:16px;align-items:center;height:120px"><span style="flex:none;width:64px;height:64px;border-radius:50%;background:{C};color:#fff;font-size:36px;font-weight:800;display:flex;align-items:center;justify-content:center">✔</span><div><div style="font-size:30px;font-weight:800;color:{C}">{a}</div><div style="font-size:23px;font-weight:600">{s2}</div></div></div>', extra=f"border-left:12px solid {N}")
s, w, h = sp_img(SP["anh"], 700, 1066, 330, maxw=280); b += s
b += animal("heo", 850, 1066, 120) + animal("bo", 960, 1060, 130) + animal("cut", 860, 1070, 70) + animal("ga", 1080, 1066, 100)
b += animal("vit", 360, 1070, 130)
S["3-cong-dung"] = b + footer(SP, m)

# 4 – HỎI/ĐÁP: vì sao chọn
b = nen("HỎI", "ĐÁP") + dau("Vì sao", "nên chọn?")
qa = [("Đang dùng kháng sinh, cho men được không?", "Bao bì ghi: MEN CHỊU KHÁNG SINH"),
      ("Men gồm những gì?", "Bacillus subtilis, Bacillus licheniformis + enzyme Amylase, Protease, Lipase"),
      ("1 túi dùng được bao nhiêu?", "Hòa 1.000–2.000 lít nước uống (ước tính*)"),
      ("Có phải ngưng trước khi bán?", "Không cần ngưng trước khi giết mổ")]
for i, (q, a) in enumerate(qa):
    y = 214 + i * 170
    b += f'<div class="a" style="left:36px;top:{y}px;width:{XL-70-i*40}px;height:154px;color:#fff;font-size:27px;font-weight:800;line-height:1.3;display:flex;align-items:center">{q}</div>'
    b += card(560, y, 608, 154, "#fff", f'<div style="display:flex;align-items:center;height:120px;font-size:27px;font-weight:800;color:{C};line-height:1.3">{a}</div>', extra=f"border-left:12px solid {N}")
b += '<div class="a" style="left:560px;top:894px;width:608px;font-size:18px;font-weight:600;color:#33475b">* Ước tính: 1.000 g × 1–2 lít/g theo liều hòa nước uống trên nhãn</div>'
b += f'<div class="a" style="left:560px;top:930px;width:608px;display:flex;gap:10px">' + "".join(
    f'<div style="flex:1;height:130px;border-radius:20px;background:{C};color:#fff;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center"><span class="e" style="font-size:36px;color:{N}">{ic}</span><b style="font-size:22px;line-height:1.2">{t}</b></div>' for ic, t in [("✔", "Chính hãng"), ("📦", "Phân phối sỉ"), ("💬", "Tư vấn cách dùng")]) + '</div>'
b += '<div class="a" style="left:36px;top:900px;font-size:24px;font-weight:800;color:#F5A623">CAM KẾT TỪ AN NHUNG ➜</div>'
S["4-vi-sao-chon"] = b + footer(SP, m)

# 5 – PHIẾU
SP.update(td5="VB-Polybacillus Pro 1 kg", y5=126, fs5=72,
          tp5=["Bacillus spp (min) 1×10⁸ CFU · Amylase (min) 3.400 UI", "Tá dược (dextrose) vừa đủ 1 kg"],
          cd5=["Hấp thu thức ăn, giảm FCR, tiêu hóa tốt, ngon miệng, tăng trọng", "Ổn định vi sinh đường ruột, tránh chướng hơi, sình bụng, khó tiêu; phân khô, giảm mùi hôi"],
          ld5_tieu="LIỀU DÙNG · GIA SÚC, GIA CẦM",
          ld5=["1 g / 10–20 kg TT, hoặc 1 g / 1–2 lít nước uống", "Hoặc trộn 1 g / 0,5–1 kg thức ăn", "Liên tục hoặc định kỳ, mỗi đợt 3–5 ngày trở lên"],
          h5=(176, 236),
          chip5=[("Ngưng thuốc", "Không cần ngưng<br>trước giết mổ"), ("Bảo quản", "Khô thoáng, < 30°C"), ("Quy cách", "Túi 1 kg")])
S["5-phieu-thong-tin"] = phieu5(SP, m)

if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "ra"
    f = xuat(S, SP["ten"], out); ghep(f, f"{out}/_chk_{SP['ten']}.jpg")
