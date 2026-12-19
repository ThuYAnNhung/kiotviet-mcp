"""Phần dùng chung cho 5 kiểu xoay vòng (chép từ vi_du_mefuxin.py, anh chốt 18/12/2026).
Giữ: font Anton/Be Vietnam Pro, khung 1200, chụp 2x, xuất 1080 JPG 4:4:4.
Đổi: logo An Nhung GÓC TRÊN TRÁI ~5% bề ngang (60 px/1200); chân trang chỉ dòng chính hãng + SĐK + NPP·slogan."""
from playwright.sync_api import sync_playwright
from PIL import Image
import os, math

NHOM = {  # màu theo nhóm thuốc (skill, bảng màu 18/12)
    "A": dict(C="#14284B", N="#F28C28", C2="#27477e", NHAT="#e9eef7", TEN="A Kháng sinh"),
    "B": dict(C="#2E8B3E", N="#F5A623", C2="#3fa553", NHAT="#eaf5ec", TEN="B Dinh dưỡng"),
    "C": dict(C="#1565C0", N="#4FC3F7", C2="#1e7ad6", NHAT="#e8f1fc", TEN="C Sát trùng"),
    "D": dict(C="#00A19A", N="#00726D", C2="#16b5ae", NHAT="#e5f6f5", TEN="D Vaccine"),
    "E": dict(C="#6D4C2F", N="#C6D93B", C2="#8a6644", NHAT="#f3eee8", TEN="E Ký sinh trùng"),
    "F": dict(C="#B3202A", N="#FF8A65", C2="#cc3a44", NHAT="#f9e9ea", TEN="F Kháng viêm"),
    "G": dict(C="#6A1B9A", N="#F48FB1", C2="#8233b3", NHAT="#f3e9f8", TEN="G Sinh sản"),
}

BASE = '''<!doctype html><meta charset="utf-8"><style>
@font-face{font-family:Anton;src:url(fonts/Anton-Regular.ttf)}
@font-face{font-family:"Be Vietnam Pro";font-weight:400;src:url(fonts/BeVietnamPro-Regular.ttf)}
@font-face{font-family:"Be Vietnam Pro";font-weight:600;src:url(fonts/BeVietnamPro-SemiBold.ttf)}
@font-face{font-family:"Be Vietnam Pro";font-weight:700;src:url(fonts/BeVietnamPro-Bold.ttf)}
@font-face{font-family:"Be Vietnam Pro";font-weight:800;src:url(fonts/BeVietnamPro-ExtraBold.ttf)}
@font-face{font-family:Emo;src:url(fonts/NotoEmoji.ttf)}
*{margin:0;padding:0;box-sizing:border-box}
body{width:%dpx;height:1200px;overflow:hidden;position:relative;font-family:"Be Vietnam Pro";color:#10222e}
.a{position:absolute}.t{font-family:Anton;font-weight:400;line-height:1.12;text-transform:uppercase}
.e{font-family:Emo}
ul{list-style:none}li{position:relative;padding-left:30px;line-height:1.32}li:before{content:"";position:absolute;left:4px;top:.5em;width:13px;height:13px;border-radius:50%%;background:var(--dot,#F28C28)}
svg{display:block}
</style><body>%s</body>'''

LOGO_W = 60  # ~5% của 1200

def logo(nen_trang=False, x=36, y=34):
    """Logo gốc PNG, góc trên trái, ~5% bề ngang; trên thẻ trắng nhỏ khi nền tối."""
    pad = 0 if nen_trang else 7
    the = "" if nen_trang else "background:#fff;border-radius:12px;box-shadow:0 4px 12px #0003;"
    return f'<div class="a" style="left:{x}px;top:{y}px;padding:{pad}px;{the}"><img src="logo_annhung.png" style="width:{LOGO_W}px;display:block"></div>'

def footer(sp, m, nen="#fff", chu=None):
    chu = chu or m["C"]
    return (f'<div class="a" style="left:0;right:0;bottom:0;height:112px;background:{nen};border-top:6px solid {m["N"]};'
            f'display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;line-height:1.36;white-space:nowrap">'
            f'<b style="font-size:24px;color:{chu}">✔ Hàng chính hãng từ công ty {sp["nsx"]}</b>'
            f'<b style="font-size:24px;color:#c0161b">{sp["nhan_sdk"]}: {sp["sdk"]}</b>'
            f'<span style="font-size:20px;font-weight:600;color:#33475b">NPP Thú Y An Nhung · Xây dựng niềm tin – Khẳng định thương hiệu</span></div>')

def footer5(sp, m):
    return (f'<div class="a" style="left:0;right:0;bottom:0;height:100px;background:#fff;border-top:6px solid {m["C"]};'
            f'display:flex;flex-direction:column;align-items:center;justify-content:center;font-size:26px;font-weight:800;line-height:1.45;color:{m["C"]}">'
            f'<div>✔ Hàng chính hãng từ công ty {sp["nsx"]}</div><div style="color:#c0161b">{sp["nhan_sdk"]}: {sp["sdk"]}</div></div>')

def sp_img(f, cx, bottom, h, maxw=None, bong=True, extra=""):
    im = Image.open(f); r = im.width / im.height; w = h * r
    if maxw and w > maxw: w = maxw; h = w / r
    s = ""
    if bong:
        s += f'<div class="a" style="left:{cx-w*.55}px;top:{bottom-24}px;width:{w*1.1}px;height:48px;border-radius:50%;background:radial-gradient(#0007,#0000 68%)"></div>'
    s += f'<img class="a" src="{f}" style="left:{cx-w/2}px;top:{bottom-h}px;height:{h}px;width:{w}px;filter:drop-shadow(0 16px 18px #0005);{extra}">'
    return s, w, h

def animal(n, x, bottom, h, flip=False):
    im = Image.open(n + ".png"); w = h * im.width / im.height
    tf = "transform:scaleX(-1);" if flip else ""
    return f'<img class="a" src="{n}.png" style="left:{x}px;top:{bottom-h}px;height:{h}px;width:{w}px;{tf}filter:drop-shadow(0 8px 8px #0005)">'

def circ(n, x, y, d, vien, pos="50% 35%", size="115%"):
    return f'<div class="a" style="left:{x}px;top:{y}px;width:{d}px;height:{d}px;border-radius:50%;background:#fff url({n}.png) {pos}/{size} no-repeat;border:5px solid {vien};box-shadow:0 6px 14px #0003"></div>'

def card(x, y, w, h, bg, inner, fg="#10222e", extra=""):
    return f'<div class="a" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px;border-radius:26px;background:{bg};color:{fg};padding:18px 24px;box-shadow:0 8px 20px #0002;overflow:hidden;{extra}">{inner}</div>'

def pill(txt, bg, fg, fs=31):
    return f'<span style="display:inline-block;background:{bg};color:{fg};border-radius:40px;padding:6px 22px;font-size:{fs}px;font-weight:800;white-space:nowrap">{txt}</span>'

def hexgrid(color, op, x0, y0, cols, rows, r=46):
    p = []
    for i in range(cols):
        for j in range(rows):
            if (i * 7 + j * 5) % 3 == 0: continue
            cx = i * r * 1.74 + (j % 2) * r * .87 + r; cy = j * r * 1.5 + r
            pts = " ".join(f"{cx+r*math.cos(math.radians(60*k+30))},{cy+r*math.sin(math.radians(60*k+30))}" for k in range(6))
            p.append(f'<polygon points="{pts}"/>')
    return f'<svg class="a" style="left:{x0}px;top:{y0}px;opacity:{op}" width="{cols*r*1.8+r}" height="{rows*r*1.5+r}" fill="none" stroke="{color}" stroke-width="2">{"".join(p)}</svg>'

def phieu5(sp, m):
    """Ảnh 5 phiếu gửi khách: KHÔNG logo, không gì của An Nhung; nền sáng, màu nhóm chỉ làm nhấn."""
    b = f'<div class="a" style="inset:0;background:linear-gradient(160deg,#fff,{m["NHAT"]})"></div>'
    b += f'<div class="a t" style="left:40px;top:30px;right:40px;font-size:{sp.get("fs5",76)}px;color:{m["C"]}">{sp["td5"]}</div>'
    b += f'<div class="a" style="left:42px;top:{sp.get("y5",128)}px;font-size:32px;font-weight:800;color:#33475b">{sp["phu"]}</div>'
    top = sp.get("y5", 128) + 62
    hcol = 1200 - 100 - 16 - 160 - top  # tới hàng chip
    b += card(32, top, 400, hcol, "#fff", "")
    im = Image.open(sp["anh"]); r = im.width / im.height
    hh = min(hcol - 80, 360 / r)
    s, w, h = sp_img(sp["anh"], 232, top + hcol / 2 + hh / 2 + 10, hh, maxw=360)
    b += s
    x0, wc = 448, 720
    tp = "".join(f'<li>{t}</li>' for t in sp["tp5"])
    cd = "".join(f'<li>{t}</li>' for t in sp["cd5"])
    ld = "".join(f'<li>{t}</li>' for t in sp["ld5"])
    h1, h2 = sp.get("h5", (190, 210))
    h3 = hcol - h1 - h2 - 28
    b += card(x0, top, wc, h1, "#fff", f'<b style="font-size:26px;color:{m["C"]}">THÀNH PHẦN</b><ul style="font-size:25px;font-weight:700;margin-top:6px;--dot:{m["C"]}">{tp}</ul>', extra=f"border-left:12px solid {m['C']}")
    b += card(x0, top + h1 + 14, wc, h2, "#fff", f'<b style="font-size:26px;color:#00795f">CÔNG DỤNG</b><ul style="font-size:25px;font-weight:700;margin-top:6px;--dot:#00795f">{cd}</ul>', extra="border-left:12px solid #00795f")
    b += card(x0, top + h1 + h2 + 28, wc, h3, "#fff", f'<b style="font-size:26px;color:#c96a00">{sp.get("ld5_tieu","LIỀU DÙNG")}</b><ul style="font-size:25px;font-weight:700;margin-top:6px;--dot:#c96a00">{ld}</ul>', extra="border-left:12px solid #c96a00")
    y = 1200 - 100 - 16 - 146
    chips = sp["chip5"]
    wch = (1136 - 14 * (len(chips) - 1)) / len(chips)
    for i, (k, v) in enumerate(chips):
        b += card(32 + i * (wch + 14), y, wch, 146, "#fff", f'<div style="text-align:center;margin:-4px -14px"><b style="font-size:23px;color:{m["C"]}">{k}</b><div style="font-size:25px;font-weight:800;margin-top:4px;line-height:1.3">{v}</div></div>', extra=f"border-bottom:8px solid {m['C']}")
    return b + footer5(sp, m)

def xuat(S, ten, outdir, rong=1200):
    """S: {hau_to: html}. Chụp 2x, kiểm tràn chữ, xuất 1080x1080 JPG 4:4:4 q96."""
    os.makedirs(outdir, exist_ok=True); files = []
    with sync_playwright() as p:
        br = p.chromium.launch()
        pg = br.new_page(viewport={"width": rong, "height": 1200}, device_scale_factor=2)
        for k, v in S.items():
            hf = f"_{ten}_{k}.html"; open(hf, "w").write(BASE % (rong, v))
            pg.goto("file://" + os.path.abspath(hf)); pg.evaluate("document.fonts.ready"); pg.wait_for_timeout(400)
            over = pg.evaluate("[...document.querySelectorAll('div')].filter(e=>getComputedStyle(e).overflow=='hidden'&&e.innerText.trim()&&(e.scrollHeight>e.clientHeight+3||e.scrollWidth>e.clientWidth+3)).map(e=>e.innerText.slice(0,50))")
            if over: print("CẢNH BÁO TRÀN", ten, k, over)
            png = f"_{ten}_{k}.png"; pg.screenshot(path=png)
            im = Image.open(png).convert("RGB")
            if rong == 1200:
                out = os.path.join(outdir, f"{ten}_{k}.jpg"); im.resize((1080, 1080), Image.LANCZOS).save(out, quality=96, subsampling=0); files.append(out)
            else:  # kiểu 5: tấm dài 3600 -> cắt 3 khung
                for i, kk in enumerate(k.split("|")):
                    out = os.path.join(outdir, f"{ten}_{kk}.jpg")
                    im.crop((i * 2400, 0, (i + 1) * 2400, 2400)).resize((1080, 1080), Image.LANCZOS).save(out, quality=96, subsampling=0); files.append(out)
        br.close()
    for f in files:
        print(f, os.path.getsize(f) // 1024, "KB")
    return files

def ghep(files, out):
    n = len(files); cols = 3 if n > 4 else n; rows = (n + cols - 1) // cols
    W = Image.new("RGB", (cols * 1095, rows * 1095), "#333")
    for i, f in enumerate(files): W.paste(Image.open(f), ((i % cols) * 1095, (i // cols) * 1095))
    W.resize((cols * 600, rows * 600), Image.LANCZOS).save(out, quality=90)
