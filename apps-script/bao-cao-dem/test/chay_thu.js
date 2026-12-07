// Chạy thử Ma.gs bằng Node với dữ liệu GIẢ (không cần Google): node apps-script/bao-cao-dem/test/chay_thu.js
// In ra nội dung các email thay vì gửi. Không có dữ liệu thật trong file này.
const fs=require('fs'),vm=require('vm');
const src=fs.readFileSync(process.argv[2] || require("path").join(__dirname, "..", "Ma.gs"),'utf8');
const pad=n=>('0'+n).slice(-2);
const now=new Date(); const d=(off)=>{const x=new Date(now);x.setDate(x.getDate()+off);return pad(x.getDate())+'/'+pad(x.getMonth()+1)+'/'+x.getFullYear();};
const upd=d(0)+' '+pad(now.getHours())+':00';
const mk=(h,rows)=>[['Cập nhật',upd],h,...rows];
const tabs={
 KV_HangHoa:mk(['Mã hàng','Tên hàng','Nhóm hàng','Giá vốn','Giá sỉ','Giá bán lẻ','Tồn kho','Ownbrand','Trạng thái'],
  [['A1','Amox AC (chai)','Kháng sinh',100000,120000,130000,50,'Có','Đang bán'],['B1','Vitamin B (gói)','Bổ',10000,10500,12000,400,'','Đang bán']]),
 KV_TonTheoKho:mk(['Mã hàng','Tồn kho 21','Tồn kho 31'],[['A1',2,48],['B1',0,400]]),
 KV_LoHan:mk(['Mã hàng','Tên hàng','Số lô','Hạn dùng','Tồn theo lô','Còn (ngày)'],
  [['A1','Amox AC (chai)','L2301',d(40),20,40],['A1','Amox AC (chai)','Đăng ký gửi công ty',d(300),30,300],
   ['B1','Vitamin B (gói)','công ty nợ',d(50),300,50],['B1','Vitamin B (gói)','GUIX99',d(120),100,120],['B2','Vitamin B (thùng 100 gói)','GUIX99',d(120),1,120],['B2','Vitamin B (thùng 100 gói)','công ty nợ',d(50),3,50]]),
 KV_HoaDon:mk(['Mã hóa đơn','Ngày bán','Mã KH','Tên khách','Mã hàng','Tên hàng','Số lượng','Đơn giá','Thành tiền dòng','Tổng hóa đơn','Khách đã trả','Trạng thái'],
  Array.from({length:20},(_,i)=>['HD'+i,d(-1-i),'KH1','Đại lý X','A1','Amox AC (chai)',3,125000,375000,375000+i,0,'Hoàn thành']).concat(
  Array.from({length:20},(_,i)=>['HDB'+i,d(-1-i),'KH2','Đại lý Y','B1','Vitamin B (gói)',10,10400,104000,104000,0,'Hoàn thành']))),
 KV_NhapHang:mk(['Mã phiếu nhập','Ngày nhập','Mã hàng','Tên hàng','Số lượng','Đơn giá nhập','Thành tiền dòng','Tổng phiếu','Trạng thái','Tên NCC','Phiếu còn nợ'],
  [['PN1',d(-2),'A1','Amox AC (chai)',50,100000,5000000,4900000,'Đã nhập','NCC Alpha',0],['PN2',d(-2),'B1','Vitamin B (gói)',100,10000,1000000,1000000,'Đã nhập','NCC Beta',0]]),
 KV_KhachHang:mk(['Mã KH','Tên khách','Điện thoại','Khu vực'],[['KH1','Đại lý X','912345678','Đắk Lắk - BMT']]),
 KV_CongNoKH:mk(['Mã KH','Tên khách','Nợ hiện tại (KiotViet)','Quá hạn (ngày)'],[['KH1','Đại lý X',0,0]]),
};
const sheet=v=>({getDataRange:()=>({getValues:()=>v}),getRange:()=>({getDisplayValue:()=>v[0][1]})});
const props={AN_EMAIL:'test@example.com',SHEET_ID:'FAKE'};
const mails=[];
const ctx={console,
 PropertiesService:{getScriptProperties:()=>({getProperty:k=>props[k]||null})},
 SpreadsheetApp:{openById:id=>{if(id!=='FAKE')throw new Error('bad id '+id);return{getSheetByName:n=>tabs[n]?sheet(tabs[n]):null}}},
 MailApp:{sendEmail:o=>mails.push(o)},
 Utilities:{formatDate:(dt,tz,f)=>f==='yyyy-MM-dd'?dt.getFullYear()+'-'+pad(dt.getMonth()+1)+'-'+pad(dt.getDate()):f==='dd/MM/yyyy'?pad(dt.getDate())+'/'+pad(dt.getMonth()+1)+'/'+dt.getFullYear():f==='MM/yyyy'?pad(dt.getMonth()+1)+'/'+dt.getFullYear():pad(dt.getDate())+'/'+pad(dt.getMonth()+1)},
 Logger:{log:x=>console.log('LOG',x)},ScriptApp:{}};
vm.createContext(ctx);vm.runInContext(src,ctx);
for(const f of ['baoCaoTonKho','datHangNCC','baoCaoLoiLo','baoCaoGiaVon','baoCaoThang','khachGiamSanLuong']){ctx[f]();}
mails.forEach(m=>console.log('=== '+m.subject+'\n'+m.body+'\n'));
// missing props
delete props.AN_EMAIL; try{ctx.baoCaoTonKho();}catch(e){console.log('THIẾU PROP ->',e.message)}
