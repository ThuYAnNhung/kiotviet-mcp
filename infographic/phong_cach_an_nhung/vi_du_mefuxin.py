"""Phong cách riêng An Nhung (anh duyệt 04/12/2026) – bộ 5 ảnh, ví dụ thật: Mefuxin.
Cách dùng: chạy scripts/chuan_bi.py <thư mục>, chép dong_vat/*.png và ảnh sản phẩm nền trong (sp.png) vào đó,
rồi chạy file này trong thư mục đó. Sản phẩm mới: sửa nội dung, màu (NAVY, BLUE, PINK) theo nhãn và bao bì.
Quy tắc: sản phẩm hiện trọn vẹn, không để chữ/hình đè lên; chân trang thu gọn theo nội dung."""
from playwright.sync_api import sync_playwright
from PIL import Image, ImageDraw
import math, os
BASE = '''<!doctype html><meta charset="utf-8"><style>
@font-face{font-family:Anton;src:url(fonts/Anton-Regular.ttf)}
@font-face{font-family:"Be Vietnam Pro";font-weight:400;src:url(fonts/BeVietnamPro-Regular.ttf)}
@font-face{font-family:"Be Vietnam Pro";font-weight:600;src:url(fonts/BeVietnamPro-SemiBold.ttf)}
@font-face{font-family:"Be Vietnam Pro";font-weight:700;src:url(fonts/BeVietnamPro-Bold.ttf)}
@font-face{font-family:"Be Vietnam Pro";font-weight:800;src:url(fonts/BeVietnamPro-ExtraBold.ttf)}
@font-face{font-family:Emo;src:url(fonts/NotoEmoji.ttf)}
*{margin:0;padding:0;box-sizing:border-box}
body{width:1200px;height:1200px;overflow:hidden;position:relative;font-family:"Be Vietnam Pro";color:#10222e}
.a{position:absolute}.t{font-family:Anton;font-weight:400;line-height:1.14;text-transform:uppercase}
.e{font-family:Emo}
.logo{position:absolute;left:36px;top:34px;width:300px;background:#fff;border-radius:18px;padding:10px 14px;box-shadow:0 6px 18px #0002}
.foot{position:absolute;left:0;right:0;bottom:0;height:136px;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;font-size:27px;font-weight:700;line-height:1.38}
svg{display:block}
</style><body>%s</body>'''
def hexgrid(color,op,x0,y0,cols,rows,r=46):
    p=[]
    for i in range(cols):
        for j in range(rows):
            if (i*7+j*5)%3==0: continue
            cx=i*r*1.74+(j%2)*r*.87+r; cy=j*r*1.5+r
            pts=" ".join(f"{cx+r*math.cos(math.radians(60*k+30))},{cy+r*math.sin(math.radians(60*k+30))}" for k in range(6))
            p.append(f'<polygon points="{pts}"/>')
    return f'<svg class="a" style="left:{x0}px;top:{y0}px;opacity:{op}" width="{cols*r*1.8+r}" height="{rows*r*1.5+r}" fill="none" stroke="{color}" stroke-width="2">{"".join(p)}</svg>'


NAVY="#14286b"; BLUE="#2446a8"; PINK="#d94784"
NSX="✔ Hàng chính hãng từ công ty TNHH Thuốc Thú Y Á Châu"; SDK="Số đăng ký lưu hành: APC-271"
def footer():
    c=lambda a,b,col:f'<path d="M0 {a} C300 {a-36} 700 {a+24} 1200 {b} V150 H0Z" fill="{col}"/>'
    return f'<svg class="a" style="left:0;top:1062px" width="1200" height="138">{c(30,6,"#16b3a6")}{c(38,15,"#e2231a")}{c(46,24,"#fff")}</svg><img class="a" src="logo_annhung.png" style="left:26px;bottom:14px;width:205px"><div class="a" style="left:256px;right:16px;bottom:7px;height:88px;border-left:3px solid #d5dde6;padding-left:18px;display:flex;flex-direction:column;justify-content:center;line-height:1.34;white-space:nowrap"><b style="font-size:23px;color:{NAVY}">{NSX}</b><b style="font-size:23px;color:#c0161b">{SDK}</b><span style="font-size:19px;font-weight:600;color:#33475b">NPP Thú Y An Nhung · Xây dựng niềm tin – Khẳng định thương hiệu</span></div>'
RATIO=Image.open("sp.png").width/Image.open("sp.png").height
def sp(cx,bottom,h):
    w=h*RATIO
    return f'<div class="a" style="left:{cx-w*.54}px;top:{bottom-26}px;width:{w*1.08}px;height:50px;border-radius:50%;background:radial-gradient(#0008,#0000 68%)"></div><img class="a" src="sp.png" style="left:{cx-w/2}px;top:{bottom-h}px;height:{h}px;width:{w}px;filter:drop-shadow(0 16px 18px #0005)">'
def animal(n,x,bottom,h):
    im=Image.open(n+".png"); w=h*im.width/im.height
    return f'<img class="a" src="{n}.png" style="left:{x}px;top:{bottom-h}px;height:{h}px;width:{w}px;filter:drop-shadow(0 10px 10px #0006)">'
def circ(n,x,y,d):
    pos={"heo":"50% 30%","bo":"50% 4%","trau":"62% 6%"}[n]; size={"heo":"108%","bo":"125%","trau":"135%"}[n]
    return f'<div class="a" style="left:{x}px;top:{y}px;width:{d}px;height:{d}px;border-radius:50%;background:#eef3fb url({n}.png) {pos}/{size} no-repeat;border:5px solid {PINK};box-shadow:0 6px 14px #0003"></div>'
def head(t1,t2,c1=NAVY,c2=PINK,sc=NAVY,fs=94):
    return f'<div class="a t" style="left:40px;top:34px;font-size:{fs}px;color:{c1};white-space:nowrap">{t1} <span style="color:{c2}">{t2}</span></div><div class="a" style="left:42px;top:152px;font-size:33px;font-weight:800;color:{sc}">Mefuxin 100 ml · dung dịch tiêm</div>'
def card(x,y,w,h,bg,inner,fg=NAVY,extra=""):
    return f'<div class="a" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px;border-radius:26px;background:{bg};color:{fg};padding:16px 24px;box-shadow:0 8px 20px #14286b22;overflow:hidden;{extra}">{inner}</div>'
LAB=f'<div class="a" style="inset:0;background:linear-gradient(160deg,#fff,#eef4fd 55%,#d5e3fa)"></div><div class="a" style="inset:0;background-image:linear-gradient(#2446a810 1px,transparent 1px),linear-gradient(90deg,#2446a810 1px,transparent 1px);background-size:40px 40px"></div>'
S={}
# 1
b=f'<div class="a" style="inset:0;background:radial-gradient(circle at 66% 62%,#4a76e0 0%,{BLUE} 28%,{NAVY} 62%,#08123a 100%)"></div><div class="a" style="inset:0;background:{PINK};clip-path:polygon(0 35%,100% 22%,100% 24%,0 37%)"></div>'+hexgrid("#fff",.09,650,300,8,7)
b+='<div class="a t" style="left:40px;top:30px;font-size:124px;color:#fff;text-shadow:0 8px 24px #0007;line-height:1.17">Kháng viêm<br><span style="color:#ffd23f">Giảm đau – hạ sốt</span></div>'
b+=f'<div class="a" style="left:42px;top:342px;background:#fff;color:{NAVY};border-radius:50px;padding:6px 26px;font-size:33px;font-weight:800">Mefuxin 100 ml · dung dịch tiêm</div>'
b+=f'<div class="a" style="left:56px;top:442px;width:238px;height:262px;background:{PINK};clip-path:polygon(50% 0,100% 25%,100% 75%,50% 100%,0 75%,0 25%);color:#fff;text-align:center;padding-top:50px"><div class="t" style="font-size:100px;line-height:1.05">50</div><div style="font-size:33px;font-weight:800">mg/ml</div><div style="font-size:23px;font-weight:700">Flunixin</div></div>'
b+='<div class="a" style="left:520px;top:990px;width:650px;height:84px;border-radius:50%;background:linear-gradient(#dbe8ff,#5b7fd0);box-shadow:0 0 55px #7fb2ff"></div>'+sp(846,1036,604)
b+=animal("bo",150,1022,298)+animal("trau",290,1030,262)+animal("heo",26,1046,184)
b+='<div class="a" style="left:310px;top:622px;font-size:29px;font-weight:800;color:#fff;line-height:1.4">Dùng cho<br><span style="color:#ffd23f">Heo · Trâu · Bò</span></div>'
S["1-bia"]=b+footer()
# 2
b='<div class="a" style="inset:0;background:#e9eff9"></div>'+head("Thành phần &","liều dùng")
b+=card(32,214,490,842,"linear-gradient(#fff 35%,#c9d9f6)","")
b+=f'<div class="a" style="left:32px;top:252px;width:490px;text-align:center;color:{NAVY}"><div class="t" style="font-size:112px">100 ml</div><div style="font-size:31px;font-weight:800;color:{PINK}">DUNG DỊCH TIÊM</div></div>'+sp(277,975,462)
b+=card(540,214,628,196,f"linear-gradient(120deg,{NAVY},{BLUE})",'<b style="font-size:28px">THÀNH PHẦN · trong 100 ml</b><div style="display:flex;align-items:baseline;gap:18px"><span class="t" style="font-size:104px;color:#ffd23f">5 g</span><b style="font-size:31px">Flunixin meglumine</b></div>',"#fff")
b+=card(540,426,628,372,"#fff",'<b style="font-size:30px">LIỀU DÙNG · TIÊM BẮP</b>')
b+=circ("heo",566,494,104)+circ("trau",566,616,104)+circ("bo",636,616,104)
for n,y in [("Heo",505),("Trâu, bò",627)]:
    b+=f'<div class="a" style="left:756px;top:{y}px;width:390px"><div style="font-size:29px;font-weight:800">{n}</div><div class="t" style="font-size:52px;color:#00795f;line-height:1.2">2 ml / 45 kg TT</div></div>'
b+=f'<div class="a" style="left:564px;top:738px;width:584px;border-top:2px solid #dfe6f1;padding-top:10px;font-size:25px;font-weight:700;white-space:nowrap">Dùng 1–5 ngày · không quá 10 ml mỗi vị trí tiêm</div>'
b+=card(540,814,628,242,"#fff",f'<b style="font-size:29px;color:{PINK}">THỜI GIAN NGƯNG THUỐC</b>'+'<div style="display:flex;gap:14px;margin-top:14px">'+"".join(f'<div style="flex:1;height:152px;border-radius:18px;background:{c};color:#fff;text-align:center;padding-top:8px"><b style="font-size:23px">{h}</b><div class="t" style="font-size:54px;line-height:1.2">{v}</div><b style="font-size:21px">{u}</b></div>' for h,v,u,c in [("Thịt trâu, bò","10","ngày",BLUE),("Thịt heo","22","ngày",PINK),("Sữa","24","giờ","#00795f")])+'</div>')
S["2-thanh-phan-lieu-dung"]=b+footer()
# 3
b=LAB+hexgrid(BLUE,.15,730,150,7,5)+head("3 tác dụng","trong 1 mũi tiêm",fs=90)
b+='<div class="a" style="left:46px;top:208px;width:560px;height:560px;border-radius:50%;border:3px dashed #2446a855;background:radial-gradient(#fff 45%,#2446a81c)"></div>'+sp(326,722,455)
for i,(a,s,c,ic) in enumerate([("KHÁNG VIÊM","Hỗ trợ giảm viêm",BLUE,"🛡"),("GIẢM ĐAU","Hỗ trợ giảm đau",PINK,"✚"),("HẠ SỐT","Hỗ trợ hạ sốt","#c96a00","🌡")]):
    y=222+i*182
    b+=f'<svg class="a" style="left:0;top:0" width="1200" height="1200"><path d="M612 {y+76} H690" stroke="{c}" stroke-width="5"/><circle cx="612" cy="{y+76}" r="10" fill="{c}" stroke="#fff" stroke-width="5"/></svg>'
    b+=card(690,y,478,154,"#fff",f'<div style="display:flex;gap:18px;align-items:center;height:122px"><span class="e" style="width:92px;height:92px;flex:none;border-radius:50%;background:{c};color:#fff;display:flex;align-items:center;justify-content:center;font-size:50px">{ic}</span><div><div class="t" style="font-size:52px;color:{c};white-space:nowrap">{a}</div><b style="font-size:27px">{s}</b></div></div>',extra=f"border-right:12px solid {c}")
CCD=["Bệnh tim, gan, thận; quá mẫn với flunixin","Bệnh cơ xương mãn tính","Heo nái mang thai, nái hậu bị khi phối, heo đực giống","Bò: trong 48 giờ trước thời gian dự kiến sinh"]
b+=card(32,788,1136,274,"#fff",'<b style="font-size:31px;color:#c0161b">⚠ KHÔNG DÙNG CHO</b>'+"".join(f'<div style="font-size:28px;font-weight:700;line-height:1.5">• {t}</div>' for t in CCD)+f'<div style="font-size:23px;font-weight:800;color:{BLUE};margin-top:4px">Rx · Thuốc kê đơn: dùng theo hướng dẫn bác sĩ thú y</div>',extra="border-left:14px solid #c0161b")
S["3-cong-dung"]=b+footer()
# 4
b=f'<div class="a" style="inset:0;background:radial-gradient(circle at 27% 52%,#4a76e0 0%,{NAVY} 48%,#060e30 100%)"></div><div class="a" style="inset:0;background:conic-gradient(from 150deg at 27% -10%,transparent 0 14deg,#ffffff1f 22deg 38deg,transparent 46deg 360deg)"></div>'+hexgrid("#9cc4ff",.10,560,190,9,7)
b+=head("Vì sao","nên chọn?","#fff","#ffd23f","#d6e4ff",104)
b+='<div class="a" style="left:40px;top:778px;width:570px;height:80px;border-radius:50%;background:linear-gradient(#dbe8ff,#4d72c6);box-shadow:0 0 55px #7fb2ff"></div>'+sp(325,826,540)
for i,(n,a,s) in enumerate([("3","tác dụng","Viêm · đau · sốt"),("2 ml","cho 45 kg","thể trọng, tiêm bắp"),("GMP","đạt chuẩn","GMP · GLP · GSP")]):
    y=232+i*196
    b+=f'<div class="a" style="left:636px;top:{y}px;width:532px;height:172px;border-radius:26px;background:#ffffff1c;border:2px solid #ffffff55;color:#fff;display:flex;align-items:center;padding:0 22px;gap:20px"><div class="t" style="font-size:{104 if i==0 else 78}px;color:#ffd23f;width:200px;text-align:center;white-space:nowrap">{n}</div><div><div style="font-size:38px;font-weight:800">{a}</div><div style="font-size:24px;font-weight:600;color:#d6e4ff">{s}</div></div></div>'
b+='<div class="a" style="left:0;right:0;top:880px;text-align:center;color:#ffd23f;font-size:30px;font-weight:800">CAM KẾT TỪ AN NHUNG</div>'
for i,(ic,t) in enumerate([("✔","Chính hãng,<br>có đăng ký"),("📦","Phân phối sỉ"),("💬","Tư vấn<br>cách dùng")]):
    b+=f'<div class="a" style="left:{32+i*382}px;top:934px;width:372px;height:118px;border-radius:22px;background:#fff;display:flex;align-items:center;justify-content:center;gap:16px;color:{NAVY}"><span class="e" style="font-size:46px;color:{PINK}">{ic}</span><b style="font-size:30px;line-height:1.2">{t}</b></div>'
S["4-vi-sao-chon"]=b+footer()
# 5
b=LAB+head("Kháng viêm","giảm đau – hạ sốt",fs=84)
b+=card(32,212,440,524,"linear-gradient(#fff 35%,#d3e0f8)","")+sp(252,676,404)
b+=card(488,212,680,150,f"linear-gradient(120deg,{NAVY},{BLUE})",'<b style="font-size:27px">THÀNH PHẦN · trong 100 ml</b><div style="display:flex;align-items:baseline;gap:18px"><span class="t" style="font-size:66px;color:#ffd23f">5 g</span><b style="font-size:31px">Flunixin meglumine</b></div>',"#fff")
b+=card(488,376,680,122,"#fff",f'<b style="font-size:27px;color:{PINK}">CÔNG DỤNG</b><div class="t" style="font-size:42px;margin-top:6px">Hạ sốt · giảm đau · chống viêm</div>')
b+=card(488,512,680,224,"#fff",'<b style="font-size:27px;color:#00795f">LIỀU DÙNG · TIÊM BẮP</b>'+"".join(f'<div style="display:flex;justify-content:space-between;font-size:31px;font-weight:800;border-top:2px solid #e3e9f2;padding:3px 0"><span>{n}</span><span style="color:#00795f">2 ml / 45 kg TT</span></div>' for n in ["Heo","Trâu, bò"])+'<div style="font-size:23px;font-weight:700;border-top:2px solid #e3e9f2;padding-top:4px">Dùng 1–5 ngày · không quá 10 ml mỗi vị trí tiêm</div>')
for x,w,h,v,c in [(32,520,"Ngưng thuốc (lấy thịt, sữa)","Trâu bò 10 · heo 22 ngày · sữa 24 giờ",PINK),(566,334,"Bảo quản","Khô thoáng, ≤ 30°C","#c96a00"),(914,254,"Quy cách","Chai 100 ml",BLUE)]:
    b+=card(x,752,w,104,"#fff",f'<div style="text-align:center;margin:-6px -18px;white-space:nowrap"><b style="font-size:22px;color:{c}">{h}</b><div style="font-size:{24 if w>500 else 27}px;font-weight:800;margin-top:4px">{v}</div></div>',extra=f"border-bottom:8px solid {c}")
b+=card(32,872,1136,200,"#fff",'<b style="font-size:27px;color:#c0161b">⚠ KHÔNG DÙNG CHO (thuốc kê đơn)</b>'+"".join(f'<div style="font-size:25px;font-weight:700;line-height:1.36">• {t}</div>' for t in CCD),extra="border-left:14px solid #c0161b")
b+=f'<div class="a" style="left:0;right:0;bottom:0;height:112px;background:{NAVY};color:#fff;display:flex;flex-direction:column;align-items:center;justify-content:center;font-size:27px;font-weight:800;line-height:1.5;border-top:7px solid {PINK}"><div>{NSX}</div><div style="color:#ffe27a">{SDK}</div></div>'
S["5-phieu-thong-tin"]=b
with sync_playwright() as p:
    br=p.chromium.launch(); pg=br.new_page(viewport={"width":1200,"height":1200},device_scale_factor=2)
    for k,v in S.items():
        open(k+".html","w").write(BASE%v); pg.goto("file://"+os.path.abspath(k+".html")); pg.evaluate("document.fonts.ready"); pg.wait_for_timeout(500)
        over=pg.evaluate("[...document.querySelectorAll('div')].filter(e=>getComputedStyle(e).overflow=='hidden'&&e.tagName=='DIV'&&e.innerText.trim()&&(e.scrollHeight>e.clientHeight+3||e.scrollWidth>e.clientWidth+3)).map(e=>e.innerText.slice(0,40))")
        if over: print(k,"TRÀN",over)
        pg.screenshot(path=k+".png"); Image.open(k+".png").convert("RGB").resize((1080,1080),Image.LANCZOS).save(f"Mefuxin_{k}.jpg",quality=96,subsampling=0)
    br.close()
W=Image.new("RGB",(3280,2190),"#333")
for i,k in enumerate(S): W.paste(Image.open(f"Mefuxin_{k}.jpg"),((i%3)*1095,(i//3)*1095+(0)))
W.crop((0,0,3270,2175)).resize((1800,1197),Image.LANCZOS).save("chk_bo.jpg",quality=92)
