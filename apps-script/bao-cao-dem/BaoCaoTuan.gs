/**
 * BÁO CÁO TUẦN AN NHUNG – bản 1.0 (09/12/2026)
 * Gộp 1 email, gửi 2h37 rạng sáng Chủ nhật:
 *   Doanh thu – Lời – Tồn – Công nợ – Khách mới – Khách mất – Việc đã làm (NhatKyViec)
 * Tuần = 7 ngày, từ Chủ nhật tuần trước đến hết thứ Bảy hôm qua.
 * Chỉ ĐỌC Sheet "Bộ não An Nhung" (dữ liệu đồng bộ KiotViet), không sửa KiotViet.
 *
 * Cách dùng:
 *   - thuBaoCaoTuan()      : gửi thử ngay (tiêu đề có chữ [THỬ]).
 *   - caiLichBaoCaoTuan()  : cài lịch chạy 2h37 mỗi Chủ nhật (chạy 1 lần là xong).
 *   - baoCaoTuanAnNhung()  : hàm lịch gọi.
 */

var BCT = {
  get SHEET_ID() { return prop_('SHEET_ID', true); }, // đọc từ Script Properties (15/12/2026)
  get EMAIL() { return prop_('AN_EMAIL', true); }, // đọc từ Script Properties (15/12/2026)
  TZ: 'Asia/Ho_Chi_Minh',
  NGAY_MAT_KHACH: 45,        // quá 45 ngày chưa mua = khách mất
  SO_LAN_MUA_TOI_THIEU: 2,   // chỉ tính khách đã mua từ 2 lần
  NGAY_CAN_DATE: 180,        // còn hạn dưới 6 tháng
  LAI_MONG_PCT: 5,           // lãi dưới 5% = mỏng
  DO: '#d32f2f'
};

/* ===================== CHẠY ===================== */

function baoCaoTuanAnNhung() { bct_chay_(false); }
function thuBaoCaoTuan() { bct_chay_(true); }

function caiLichBaoCaoTuan() {
  ScriptApp.getProjectTriggers().forEach(function (t) {
    if (t.getHandlerFunction() === 'baoCaoTuanAnNhung') ScriptApp.deleteTrigger(t);
  });
  ScriptApp.newTrigger('baoCaoTuanAnNhung').timeBased()
    .onWeekDay(ScriptApp.WeekDay.SUNDAY).atHour(2).nearMinute(37)
    .inTimezone(BCT.TZ).create();
  Logger.log('Đã cài lịch: 2h37 mỗi Chủ nhật.');
}

function bct_chay_(laThu) {
  try {
    TB.THU = !!laThu; // TrinhBay: bản thử hiện nhãn BẢN CHẠY THỬ
    var ss = SpreadsheetApp.openById(BCT.SHEET_ID);
    var homNay = bct_key_(new Date());
    var k = {
      den: bct_cong_(homNay, -1), tu: bct_cong_(homNay, -7),
      denTruoc: bct_cong_(homNay, -8), tuTruoc: bct_cong_(homNay, -14),
      homNay: homNay
    };
    var hh = bct_hangHoa_(ss);
    var bh = bct_banHang_(ss, k, hh);
    var ton = bct_tonKho_(ss, hh, bh);
    var no = bct_congNo_(ss);
    var kh = bct_khach_(ss, k, bh);
    var viec = bct_nhatKy_(ss, k);

    var cu = bct_docMoc_();
    var html = bct_html_(k, bh, ton, no, kh, viec, cu, ss);
    var tieuDe = (laThu ? '[THỬ] ' : '') + '[An Nhung] Tuần ' + bct_ngay_(k.tu) + '–' + bct_ngay_(k.den) +
      ': DT ' + bct_tr_(bh.tuan.dt) + ', lời ' + bct_tr_(bh.tuan.loi) +
      ' – ' + viec.tuan.length + ' việc';
    MailApp.sendEmail({
      to: BCT.EMAIL, subject: tieuDe, htmlBody: html,
      body: 'Báo cáo tuần An Nhung. Mở email ở chế độ HTML để xem đầy đủ.\nDoanh thu: ' +
        bct_so_(bh.tuan.dt) + ' đ. Lời gộp: ' + bct_so_(bh.tuan.loi) + ' đ.',
      name: 'Báo cáo An Nhung'
    });
    if (!laThu) bct_luuMoc_({ noKH: no.kh.tong, noNCC: no.ncc.tong, tonBan: ton.giaTriBan, ngay: homNay });
  } catch (e) {
    var viec = 'Anh nhắn Claude: "sửa code báo cáo tuần", dán nội dung email này.';
    MailApp.sendEmail({ to: BCT.EMAIL, subject: tb_tieuDeThu('[An Nhung] LỖI báo cáo tuần'),
      body: tb_emailChu('Lỗi báo cáo tuần', '', [{ ten: 'Lỗi', y: [e.message, String(e.stack || '')] }, { ten: 'Anh cần làm', y: [viec] }]),
      htmlBody: tb_emailMo('⚠️', 'Lỗi báo cáo tuần', 'Code báo cáo tuần bị lỗi, tuần này chưa gửi được') +
        tb_emailMuc(1, 'Lỗi', tb_emailY(tb_esc(e.message), true) + '<div style="font-size:12px;color:#777;white-space:pre-wrap">' + tb_esc(e.stack || '') + '</div>', true) +
        tb_emailMuc(2, 'Anh cần làm', tb_emailY(tb_esc(viec), true), true) + tb_emailDong() });
    throw e;
  }
}

/* ===================== ĐỌC DỮ LIỆU ===================== */

// Đọc tab KV_ (dòng 1 = giờ cập nhật, dòng 2 = tiêu đề, dữ liệu từ dòng 3)
function bct_tab_(ss, ten, dongTieuDe) {
  var sh = ss.getSheetByName(ten);
  if (!sh) throw new Error('Không thấy tab ' + ten);
  var v = sh.getDataRange().getValues();
  var r = (dongTieuDe || 2) - 1;
  var head = v[r].map(function (x) { return String(x).trim(); });
  return {
    capNhat: r > 0 ? (v[0][1] instanceof Date ? Utilities.formatDate(v[0][1], BCT.TZ, 'HH:mm dd/MM/yyyy') : String(v[0][1] || '')) : '',
    rows: v.slice(r + 1),
    c: function (tenCot) {
      var i = head.indexOf(tenCot);
      if (i < 0) throw new Error('Tab ' + ten + ' thiếu cột "' + tenCot + '"');
      return i;
    }
  };
}

function bct_hangHoa_(ss) {
  var t = bct_tab_(ss, 'KV_HangHoa');
  var cMa = t.c('Mã hàng'), cTen = t.c('Tên hàng'), cGv = t.c('Giá vốn');
  var map = {};
  t.rows.forEach(function (r) {
    var ma = String(r[cMa]).trim(); if (!ma) return;
    map[ma] = { ten: String(r[cTen]), gv: bct_num_(r[cGv]), sua: false };
  });
  // Mã bị lệch giá vốn lớn: dùng giá nhập gần nhất (giá vốn đề xuất)
  var d = bct_tab_(ss, 'KV_DoiChieuGiaVon');
  var dMa = d.c('Mã hàng'), dDx = d.c('Giá vốn đề xuất'), dGc = d.c('Ghi chú');
  d.rows.forEach(function (r) {
    var ma = String(r[dMa]).trim(), dx = bct_num_(r[dDx]);
    if (map[ma] && dx > 0 && /lệch lớn/i.test(String(r[dGc]))) { map[ma].gv = dx; map[ma].sua = true; }
  });
  return { map: map, capNhat: t.capNhat };
}

function bct_banHang_(ss, k, hh) {
  var t = bct_tab_(ss, 'KV_HoaDon');
  var c = {
    hd: t.c('Mã hóa đơn'), ngay: t.c('Ngày bán'), kh: t.c('Mã KH'), tenKh: t.c('Tên khách'),
    ma: t.c('Mã hàng'), ten: t.c('Tên hàng'), sl: t.c('Số lượng'), tt: t.c('Thành tiền dòng'),
    st: t.c('Trạng thái')
  };
  function ky() { return { dt: 0, gv: 0, loi: 0, hd: {}, kh: {}, dtThieuGv: 0, dangXuLy: {} }; }
  var tuan = ky(), truoc = ky();
  var hang = {}, khTuan = {}, lanDau = {}, ngayCuNhat = 99999999, banTuanTheoMa = {};
  t.rows.forEach(function (r) {
    var st = String(r[c.st]);
    if (/hủy|huỷ/i.test(st)) return;
    var nk = bct_key_(r[c.ngay]); if (!nk) return;
    if (nk < ngayCuNhat) ngayCuNhat = nk;
    var maKh = String(r[c.kh]).trim();
    if (maKh && (!lanDau[maKh] || nk < lanDau[maKh])) lanDau[maKh] = nk;
    var p = (nk >= k.tu && nk <= k.den) ? tuan : (nk >= k.tuTruoc && nk <= k.denTruoc) ? truoc : null;
    if (!p) return;
    var ma = String(r[c.ma]).trim(), sl = bct_num_(r[c.sl]), tt = bct_num_(r[c.tt]);
    var gv = hh.map[ma] ? hh.map[ma].gv : 0;
    p.dt += tt; p.hd[r[c.hd]] = 1;
    if (/xử lý/i.test(st)) p.dangXuLy[r[c.hd]] = 1;
    if (maKh) p.kh[maKh] = 1;
    if (gv > 0) { p.gv += gv * sl; p.loi += tt - gv * sl; } else { p.dtThieuGv += tt; }
    if (p === tuan) {
      var h = hang[ma] || (hang[ma] = { ma: ma, ten: String(r[c.ten]), dt: 0, gv: 0, sl: 0, coGv: gv > 0 });
      h.dt += tt; h.gv += gv * sl; h.sl += sl;
      banTuanTheoMa[ma] = (banTuanTheoMa[ma] || 0) + sl;
      var keyKh = maKh || ('Khách lẻ');
      var x = khTuan[keyKh] || (khTuan[keyKh] = { ma: maKh, ten: String(r[c.tenKh]), dt: 0 });
      x.dt += tt;
    }
  });
  [tuan, truoc].forEach(function (p) {
    p.soHd = Object.keys(p.hd).length; p.soKh = Object.keys(p.kh).length;
    p.soDangXuLy = Object.keys(p.dangXuLy).length;
    var dtCoGv = p.dt - p.dtThieuGv;
    p.tySuat = dtCoGv > 0 ? p.loi / dtCoGv * 100 : 0;
  });
  var dsHang = Object.keys(hang).map(function (m) { var h = hang[m]; h.loi = h.dt - h.gv; h.pct = h.dt > 0 ? h.loi / h.dt * 100 : 0; return h; });
  var mong = dsHang.filter(function (h) { return h.coGv && h.dt >= 200000 && h.pct < BCT.LAI_MONG_PCT; })
    .sort(function (a, b) { return a.pct - b.pct; }).slice(0, 8);
  var topHang = dsHang.filter(function (h) { return h.coGv; }).sort(function (a, b) { return b.loi - a.loi; }).slice(0, 5);
  var thieuGv = dsHang.filter(function (h) { return !h.coGv && h.dt > 0; }).sort(function (a, b) { return b.dt - a.dt; });
  var topKh = Object.keys(khTuan).map(function (x) { return khTuan[x]; })
    .filter(function (x) { return x.ma; }).sort(function (a, b) { return b.dt - a.dt; }).slice(0, 5);
  return { tuan: tuan, truoc: truoc, mong: mong, topHang: topHang, thieuGv: thieuGv, topKh: topKh,
    khTuan: khTuan, lanDau: lanDau, ngayCuNhat: ngayCuNhat, banTuanTheoMa: banTuanTheoMa, capNhat: t.capNhat };
}

// Tên gốc của hàng (bỏ phần quy cách cuối trong ngoặc) – các quy cách là quy đổi của nhau, không cộng dồn
function bct_goc_(ten) { return String(ten).replace(/\s*\([^()]*\)\s*$/, '').trim().toLowerCase(); }

function bct_tonKho_(ss, hh, bh) {
  var t = bct_tab_(ss, 'KV_TonTheoKho');
  var cMa = t.c('Mã hàng'), cTen = t.c('Tên hàng'), c21 = t.c('Tồn kho 21'), c31 = t.c('Tồn kho 31'), cTong = t.c('Tổng tồn');
  var nhom = {}, tonTheoMa = {};
  t.rows.forEach(function (r) {
    var ma = String(r[cMa]).trim(); if (!ma) return;
    var tong = bct_num_(r[cTong]); tonTheoMa[ma] = tong;
    var g = bct_goc_(r[cTen]);
    // giữ quy cách có số lượng lớn nhất (đơn vị nhỏ nhất) để không đếm 2 lần
    if (!nhom[g] || tong > nhom[g].tong) nhom[g] = { ma: ma, tong: tong, k21: bct_num_(r[c21]), k31: bct_num_(r[c31]) };
  });
  var v21 = 0, v31 = 0, soMa = 0;
  Object.keys(nhom).forEach(function (g) {
    var x = nhom[g], gv = hh.map[x.ma] ? hh.map[x.ma].gv : 0;
    if (gv <= 0 || x.tong <= 0) return;
    v21 += Math.max(x.k21, 0) * gv; v31 += Math.max(x.k31, 0) * gv; soMa++;
  });

  // Lô / hạn
  var l = bct_tab_(ss, 'KV_LoHan');
  var lMa = l.c('Mã hàng'), lTen = l.c('Tên hàng'), lLo = l.c('Số lô'), lHan = l.c('Hạn dùng'), lTon = l.c('Tồn theo lô'), lCon = l.c('Còn (ngày)');
  var lo = {};
  l.rows.forEach(function (r) {
    var ma = String(r[lMa]).trim(), sl = bct_num_(r[lTon]); if (!ma || sl <= 0) return;
    var key = bct_goc_(r[lTen]) + '|' + String(r[lLo]).trim();
    if (!lo[key] || sl > lo[key].sl) lo[key] = { ma: ma, ten: String(r[lTen]), soLo: String(r[lLo]).trim(),
      han: bct_ngayChu_(r[lHan]), con: bct_num_(r[lCon]), sl: sl };
  });
  var guiCty = 0, hetHan = { so: 0, gt: 0 }, canDate = [], vCanDate = 0;
  Object.keys(lo).forEach(function (key) {
    var x = lo[key], gv = hh.map[x.ma] ? hh.map[x.ma].gv : 0, gt = x.sl * gv;
    if (/gửi|gui|công ty nợ|cong ty no|đăng ký/i.test(x.soLo)) { guiCty += gt; return; }
    if (x.con < 0) { hetHan.so++; hetHan.gt += gt; return; }
    if (x.con <= BCT.NGAY_CAN_DATE) { x.gt = gt; canDate.push(x); vCanDate += gt; }
  });
  canDate.sort(function (a, b) { return b.gt - a.gt; });

  // Hàng bán trong tuần mà nay đã hết tồn
  var hetBanChay = Object.keys(bh.banTuanTheoMa).filter(function (ma) {
    return (tonTheoMa[ma] !== undefined && tonTheoMa[ma] <= 0) && bh.banTuanTheoMa[ma] > 0;
  }).map(function (ma) { return { ten: hh.map[ma] ? hh.map[ma].ten : ma, sl: bh.banTuanTheoMa[ma] }; })
    .sort(function (a, b) { return b.sl - a.sl; }).slice(0, 6);

  var v31That = Math.max(v31 - guiCty, 0);
  return { v21: v21, v31: v31That, guiCty: guiCty, giaTriBan: v21 + v31That, soMa: soMa,
    hetHan: hetHan, canDate: canDate.slice(0, 6), soCanDate: canDate.length, vCanDate: vCanDate,
    hetBanChay: hetBanChay, capNhat: t.capNhat };
}

function bct_laSan_(ten) { return /shopee|tiktok|lazada|sendo/i.test(String(ten)); }

function bct_congNo_(ss) {
  var t = bct_tab_(ss, 'KV_CongNoKH');
  var cTen = t.c('Tên khách'), cNo = t.c('Nợ hiện tại (KiotViet)'), cQh = t.c('Quá hạn (ngày)'), cCb = t.c('Cảnh báo');
  var kh = { tong: 0, soKhach: 0, soQuaHan: 0, noQuaHan: 0, san: 0 };
  t.rows.forEach(function (r) {
    var no = bct_num_(r[cNo]); if (no <= 0) return;
    if (bct_laSan_(r[cTen])) { kh.san += no; return; }
    kh.tong += no; kh.soKhach++;
    if (bct_num_(r[cQh]) > 0 || /quá hạn/i.test(String(r[cCb]))) { kh.soQuaHan++; kh.noQuaHan += no; }
  });
  var n = bct_tab_(ss, 'KV_CongNoNCC');
  var nNo = n.c('Nợ phải trả (KiotViet)'), nCon = n.c('Còn (ngày)');
  var ncc = { tong: 0, so: 0, denHan7: 0, soDenHan7: 0, thieuHan: 0 };
  n.rows.forEach(function (r) {
    var no = bct_num_(r[nNo]); if (no <= 0) return;
    ncc.tong += no; ncc.so++;
    var con = String(r[nCon]).trim();
    if (con === '') { ncc.thieuHan++; return; }
    if (bct_num_(con) <= 7) { ncc.soDenHan7++; ncc.denHan7 += no; }
  });
  return { kh: kh, ncc: ncc };
}

function bct_khach_(ss, k, bh) {
  var t = bct_tab_(ss, 'KV_KhachHang');
  var c = { ma: t.c('Mã KH'), ten: t.c('Tên khách'), kv: t.c('Khu vực'), tong: t.c('Tổng bán'),
    lan: t.c('Số lần mua 6 tháng'), cuoi: t.c('Ngày mua gần nhất') };
  var info = {};
  var mat = [], tongMat = 0;
  t.rows.forEach(function (r) {
    var ma = String(r[c.ma]).trim(); if (!ma) return;
    info[ma] = { ten: String(r[c.ten]), kv: String(r[c.kv]).replace(/^Đắk Lắk - /, ''), tong: bct_num_(r[c.tong]) };
    if (bct_laSan_(r[c.ten])) return;
    var lan = bct_num_(r[c.lan]), cuoi = bct_key_(r[c.cuoi]);
    if (lan < BCT.SO_LAN_MUA_TOI_THIEU || !cuoi) return;
    var ngay = bct_hieu_(k.den, cuoi);
    if (ngay >= BCT.NGAY_MAT_KHACH && ngay <= 180) tongMat++;
    // mới "mất" trong tuần này: vừa vượt mốc 45 ngày trong 7 ngày qua
    if (ngay >= BCT.NGAY_MAT_KHACH && ngay < BCT.NGAY_MAT_KHACH + 7)
      mat.push({ ten: info[ma].ten, kv: info[ma].kv, cuoi: bct_ngay_(cuoi), lan: lan, ngay: ngay });
  });
  mat.sort(function (a, b) { return b.lan - a.lan; });

  // Khách mới: lần mua đầu tiên trong dữ liệu hóa đơn rơi vào tuần này
  var duLichSu = bct_hieu_(k.tu, bh.ngayCuNhat) >= 60;
  var moi = [], quayLai = [];
  Object.keys(bh.lanDau).forEach(function (ma) {
    var d = bh.lanDau[ma]; if (d < k.tu || d > k.den) return;
    var i = info[ma] || { ten: (bh.khTuan[ma] || {}).ten || ma, kv: '', tong: 0 };
    if (bct_laSan_(i.ten)) return;
    var dtTuan = bh.khTuan[ma] ? bh.khTuan[ma].dt : 0;
    var x = { ten: i.ten, kv: i.kv, dt: dtTuan };
    // Tổng bán KiotViet lớn hơn hẳn doanh số tuần → khách cũ quay lại
    if (i.tong > dtTuan * 1.1 + 10000) quayLai.push(x); else moi.push(x);
  });
  moi.sort(function (a, b) { return b.dt - a.dt; }); quayLai.sort(function (a, b) { return b.dt - a.dt; });
  return { moi: moi, quayLai: quayLai, mat: mat, tongMat: tongMat, duLichSu: duLichSu, tuNgay: bh.ngayCuNhat };
}

function bct_nhatKy_(ss, k) {
  var sh = ss.getSheetByName('NhatKyViec');
  var kq = { tuan: [], thang: [], thangTruoc: [], conDo: [], coThangTruoc: false };
  if (!sh) return kq;
  var v = sh.getDataRange().getValues().slice(1);
  var y = Math.floor(k.den / 10000), m = Math.floor(k.den / 100) % 100;
  var dauThang = y * 10000 + m * 100 + 1;
  var mt = m === 1 ? 12 : m - 1, yt = m === 1 ? y - 1 : y;
  var dauThangTruoc = yt * 10000 + mt * 100 + 1, cuoiThangTruoc = yt * 10000 + mt * 100 + 31;
  kq.coThangTruoc = (k.homNay % 100) <= 7;
  kq.thangNay = m; kq.thangTruoc = mt;
  v.forEach(function (r) {
    var d = bct_key_(r[0]); if (!d) return;
    var x = { ngay: d, lv: String(r[1] || 'Khác').trim(), viec: String(r[2] || '').trim(),
      kq: String(r[3] || '').trim(), conDo: String(r[4] || '').trim() };
    if (!x.viec) return;
    if (d >= k.tu && d <= k.den) kq.tuan.push(x);
    if (d >= dauThang && d <= k.den) kq.thang.push(x);
    if (kq.coThangTruoc && d >= dauThangTruoc && d <= cuoiThangTruoc) kq.thangTruoc.push(x);
    if (x.conDo && bct_hieu_(k.homNay, d) <= 30) kq.conDo.push(x);
  });
  kq.conDo.sort(function (a, b) { return a.ngay - b.ngay; });
  return kq;
}

/* ===================== EMAIL ===================== */

function bct_html_(k, bh, ton, no, kh, viec, cu, ss) {
  var D = BCT.DO, o = [];
  var soMuc = 0; // TrinhBay 11/12/2026: đánh số mục, tên mục VIẾT HOA, ý con thụt vào
  function khung(mau, tieuDe, noiDung) {
    var t = tb_tachTen(tieuDe); soMuc++;
    return '<div style="background:#fafafa;border-left:5px solid ' + mau + ';border-radius:8px;padding:12px 14px;margin:0 0 16px">' +
      '<div style="font-size:17px;font-weight:bold;margin-bottom:8px;color:' + mau + '">' + soMuc + '. ' + t.ten +
      (t.chuThich ? ' <span style="font-size:13px;font-weight:normal;color:#777">' + t.chuThich + '</span>' : '') + '</div>' +
      '<div style="padding-left:12px">' + noiDung + '</div></div>';
  }
  function dong(s) { return '<div style="margin:4px 0">' + s + '</div>'; }
  function doDam(s) { return '<b style="color:' + D + '">' + s + '</b>'; }
  function soSanh(nay, truoc) {
    if (!truoc) return '';
    var p = (nay - truoc) / Math.abs(truoc) * 100;
    var s = (p >= 0 ? '▲ ' : '▼ ') + Math.abs(p).toFixed(0) + '% so tuần trước';
    return p <= -15 ? ' ' + doDam(s) : ' <span style="color:#666">' + s + '</span>';
  }
  function e(s) { return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;'); }
  var a = bh.tuan, b = bh.truoc, canLam = [];

  // Tóm tắt
  o.push(khung('#0e5a3a', '📌 TÓM TẮT TUẦN ' + bct_ngay_(k.tu) + ' – ' + bct_ngay_(k.den),
    dong('💰 Doanh thu: <b>' + bct_tr_(a.dt) + '</b>' + soSanh(a.dt, b.dt)) +
    dong('📈 Lời gộp: <b>' + bct_tr_(a.loi) + '</b> (' + bct_pct_(a.tySuat) + ')' + soSanh(a.loi, b.loi)) +
    dong('📦 Tồn bán được: <b>' + bct_tr_(ton.giaTriBan) + '</b>') +
    dong('🧾 Khách nợ: <b>' + bct_tr_(no.kh.tong) + '</b> · Nợ NCC: <b>' + bct_tr_(no.ncc.tong) + '</b>') +
    dong('🆕 Khách mới: <b>' + kh.moi.length + '</b> · 🚪 Khách mới mất: ' +
      (kh.mat.length ? doDam(kh.mat.length) : '<b>0</b>')) +
    dong('✅ Việc đã làm: <b>' + viec.tuan.length + '</b> việc tuần này')));

  // 1. Doanh thu
  var s = dong('Tổng: <b>' + bct_so_(a.dt) + ' đ</b>' + soSanh(a.dt, b.dt)) +
    dong('Số hóa đơn: <b>' + a.soHd + '</b> · Số khách mua: <b>' + a.soKh + '</b>') +
    dong('Tuần trước: ' + bct_so_(b.dt) + ' đ');
  if (a.soDangXuLy) s += dong('Đơn đang xử lý (chưa hoàn thành, đã tính vào): ' + a.soDangXuLy);
  if (bh.topKh.length) s += '<div style="margin-top:8px;font-weight:bold">Top khách mua nhiều:</div>' +
    bh.topKh.map(function (x, i) { return dong((i + 1) + '. ' + e(x.ten) + ' – ' + bct_tr_(x.dt)); }).join('');
  o.push(khung('#1565c0', '💰 DOANH THU', s));

  // 2. Lời
  s = dong('Lời gộp: <b>' + bct_so_(a.loi) + ' đ</b> · tỷ suất <b>' + bct_pct_(a.tySuat) + '</b>' + soSanh(a.loi, b.loi)) +
    dong('Tuần trước: ' + bct_so_(b.loi) + ' đ (' + bct_pct_(b.tySuat) + ')');
  if (bh.topHang.length) s += '<div style="margin-top:8px;font-weight:bold">Hàng lời nhiều nhất:</div>' +
    bh.topHang.map(function (h, i) { return dong((i + 1) + '. ' + e(h.ten) + ' – lời ' + bct_tr_(h.loi) + ' (' + h.pct.toFixed(0) + '%)'); }).join('');
  if (bh.mong.length) {
    s += '<div style="margin-top:8px">' + doDam('⚠️ Hàng lãi mỏng/lỗ (dưới ' + BCT.LAI_MONG_PCT + '%) – lỗ sâu thường là giá vốn KiotViet sai, anh kiểm lại:') + '</div>' +
      bh.mong.map(function (h) { return dong('• ' + e(h.ten) + ' – bán ' + bct_tr_(h.dt) + ', ' + doDam(bct_pct_(h.pct))); }).join('');
    canLam.push('Kiểm giá vốn/giá bán ' + bh.mong.length + ' mặt hàng lãi mỏng hoặc lỗ (mục Lời).');
  }
  if (bh.thieuGv.length) {
    s += dong('<span style="color:#666">Chưa tính lời ' + bh.thieuGv.length + ' mặt hàng thiếu giá vốn (bán ' +
      bct_tr_(a.dtThieuGv) + '), vd: ' + e(bh.thieuGv.slice(0, 3).map(function (h) { return h.ten; }).join('; ')) + '</span>');
  }
  o.push(khung('#2e7d32', '📈 LỜI GỘP', s));

  // 3. Tồn kho
  s = dong('Tồn bán được (giá vốn): <b>' + bct_so_(ton.giaTriBan) + ' đ</b>' +
      (cu && cu.tonBan ? soSanh(ton.giaTriBan, cu.tonBan) : '')) +
    dong('• Kho 21 (tại cửa hàng): ' + bct_tr_(ton.v21)) +
    dong('• Kho 31 (hàng có thật): ' + bct_tr_(ton.v31)) +
    dong('Gửi công ty (không tính bán được): ' + bct_tr_(ton.guiCty));
  if (ton.hetHan.so) {
    s += dong(doDam('⛔ Lô đã hết hạn còn tồn: ' + ton.hetHan.so + ' lô, ' + bct_tr_(ton.hetHan.gt)));
    canLam.push('Xử lý ' + ton.hetHan.so + ' lô hết hạn còn tồn (trả NCC/hủy).');
  }
  s += dong('Cận date (dưới 6 tháng): <b>' + ton.soCanDate + '</b> lô, ' + bct_tr_(ton.vCanDate));
  if (ton.canDate.length) s += ton.canDate.map(function (x) {
    return dong('• ' + e(x.ten) + ' – lô ' + e(x.soLo) + ', HSD ' + x.han + ', tồn ' + bct_so_(x.sl) + ' (' + bct_tr_(x.gt) + ')');
  }).join('');
  if (ton.hetBanChay.length) {
    s += '<div style="margin-top:8px">' + doDam('Hàng bán trong tuần nay đã hết tồn:') + '</div>' +
      ton.hetBanChay.map(function (x) { return dong('• ' + e(x.ten) + ' (tuần bán ' + bct_so_(x.sl) + ')'); }).join('');
    canLam.push('Đặt/chuyển kho ' + ton.hetBanChay.length + ' mặt hàng bán chạy đã hết tồn.');
  }
  o.push(khung('#6d4c41', '📦 TỒN KHO', s));

  // 4. Công nợ
  s = dong('Khách nợ: <b>' + bct_so_(no.kh.tong) + ' đ</b> (' + no.kh.soKhach + ' khách)' +
      (cu && cu.noKH ? soSanh(no.kh.tong, cu.noKH) : '')) +
    dong('Khách quá hạn: ' + (no.kh.soQuaHan ? doDam(no.kh.soQuaHan + ' khách, ' + bct_tr_(no.kh.noQuaHan)) : '0'));
  if (no.kh.san) s += dong('<span style="color:#666">Sàn TMĐT chưa đối soát (tính riêng): ' + bct_tr_(no.kh.san) + '</span>');
  s += dong('Nợ nhà cung cấp: <b>' + bct_so_(no.ncc.tong) + ' đ</b> (' + no.ncc.so + ' NCC)');
  if (no.ncc.soDenHan7) s += dong(doDam('Đến hạn trả NCC trong 7 ngày: ' + no.ncc.soDenHan7 + ' NCC, ' + bct_tr_(no.ncc.denHan7)));
  if (no.ncc.thieuHan) s += dong('<span style="color:#666">' + no.ncc.thieuHan + ' NCC chưa ghi hạn thanh toán (tab Nhà cung cấp)</span>');
  if (no.kh.soQuaHan) canLam.push('Nhắc nợ ' + no.kh.soQuaHan + ' khách quá hạn (nói "Công nợ" trong Project Điều hành).');
  o.push(khung('#ef6c00', '🧾 CÔNG NỢ', s));

  // 5. Khách mới
  s = kh.duLichSu ? '' : dong('<span style="color:#666">Dữ liệu hóa đơn chỉ có từ ' + bct_ngay_(kh.tuNgay) + ', số khách mới có thể chưa chuẩn.</span>');
  s += dong('Khách mua lần đầu: <b>' + kh.moi.length + '</b>');
  s += kh.moi.slice(0, 10).map(function (x) { return dong('• ' + e(x.ten) + (x.kv ? ' – ' + e(x.kv) : '') + ' – ' + bct_tr_(x.dt)); }).join('');
  if (kh.quayLai.length) s += dong('Khách cũ quay lại sau hơn 2 tháng: <b>' + kh.quayLai.length + '</b>') +
    kh.quayLai.slice(0, 5).map(function (x) { return dong('• ' + e(x.ten) + ' – ' + bct_tr_(x.dt)); }).join('');
  o.push(khung('#00897b', '🆕 KHÁCH MỚI', s));

  // 6. Khách mất
  s = dong('Vừa quá ' + BCT.NGAY_MAT_KHACH + ' ngày chưa mua (trong tuần): ' + (kh.mat.length ? doDam(kh.mat.length + ' khách') : '<b>0</b>'));
  s += kh.mat.slice(0, 12).map(function (x) {
    return dong('• <b>' + e(x.ten) + '</b>' + (x.kv ? ' – ' + e(x.kv) : '') + '<br><span style="color:#666">mua cuối ' + x.cuoi + ', ' + x.lan + ' lần/6 tháng</span>');
  }).join('');
  s += dong('Tổng khách đang mất (45–180 ngày chưa mua, đã mua ≥2 lần): <b>' + kh.tongMat + '</b>');
  if (kh.mat.length) canLam.push('Gọi lại ' + kh.mat.length + ' khách vừa mất (mục Khách mất).');
  o.push(khung(D, '🚪 KHÁCH MẤT', s));

  // 7. Việc đã làm
  function theoLv(ds) {
    var g = {};
    ds.forEach(function (x) { (g[x.lv] = g[x.lv] || []).push(x); });
    return Object.keys(g).sort().map(function (lv) {
      return '<div style="margin-top:6px;font-weight:bold">' + e(lv) + ' (' + g[lv].length + ')</div>' +
        g[lv].map(function (x) { return dong('• ' + e(bct_cat_(x.viec, 160))); }).join('');
    }).join('');
  }
  function demLv(ds) {
    var g = {}; ds.forEach(function (x) { g[x.lv] = (g[x.lv] || 0) + 1; });
    return Object.keys(g).sort(function (p, q) { return g[q] - g[p]; }).map(function (lv) { return dong('• ' + e(lv) + ': <b>' + g[lv] + '</b>'); }).join('');
  }
  o.push(khung('#5e35b1', '✅ ĐÃ LÀM TUẦN NÀY (' + viec.tuan.length + ')',
    viec.tuan.length ? theoLv(viec.tuan) : dong('Tuần này chưa có việc nào được ghi vào NhatKyViec.')));
  o.push(khung('#7e57c2', '📆 CỘNG DỒN THÁNG ' + viec.thangNay + ' (' + viec.thang.length + ' việc)', demLv(viec.thang) || dong('Chưa có.')));
  if (viec.coThangTruoc) o.push(khung('#9575cd', '📊 THÁNG ' + viec.thangTruoc + ' (' + viec.thangTruoc.length + ' việc)', demLv(viec.thangTruoc) || dong('Chưa có.')));
  if (viec.conDo.length) {
    o.push(khung(D, '⏳ CÒN DỞ – ANH CẦN LÀM', viec.conDo.slice(0, 10).map(function (x) {
      return dong('• ' + doDam(e(bct_cat_(x.conDo, 160))) + '<br><span style="color:#666">' + e(x.lv) + ' · ghi ngày ' + bct_ngay_(x.ngay) + ' (' + bct_hieu_(k.homNay, x.ngay) + ' ngày)</span>');
    }).join('')));
  }

  // Anh cần làm
  if (canLam.length) o.push(khung(D, '✅ ANH CẦN LÀM', canLam.map(function (x, i) { return dong(doDam((i + 1) + '. ' + x)); }).join('')));

  // Chú thích
  o.push('<div style="font-size:13px;color:#777;line-height:1.5">Cách tính: doanh thu = thành tiền các dòng hóa đơn (trừ hóa đơn hủy, chưa trừ trả hàng). ' +
    'Lời gộp = doanh thu − số lượng × giá vốn KiotViet; mã lệch giá vốn lớn dùng giá nhập gần nhất. ' +
    'Tồn tính 1 quy cách cho mỗi hàng (không cộng quy cách quy đổi). Lô ghi "gửi/công ty nợ" tách riêng. ' +
    'Dữ liệu KiotViet đồng bộ lúc ' + e(bh.capNhat) + '. Code: Apps Script "An Nhung - Bao cao dem bang code", file BaoCaoTuan.</div>');

  return tb_emailMo('📊', 'Báo cáo tuần An Nhung', 'Tuần ' + bct_ngay_(k.tu) + ' – ' + bct_ngay_(k.den) + ' · DT ' + bct_tr_(a.dt) + ' · lời ' + bct_tr_(a.loi)) +
    o.join('').replace(/• /g, '▸ ') + tb_emailDong();
}

/* ===================== MỐC TUẦN TRƯỚC ===================== */

function bct_docMoc_() {
  try { return JSON.parse(PropertiesService.getScriptProperties().getProperty('BCT_MOC') || 'null'); } catch (e) { return null; }
}
function bct_luuMoc_(x) { PropertiesService.getScriptProperties().setProperty('BCT_MOC', JSON.stringify(x)); }

/* ===================== TIỆN ÍCH ===================== */

function bct_num_(v) {
  if (typeof v === 'number') return v;
  var s = String(v === null || v === undefined ? '' : v).replace(/\s|đ/g, '');
  if (!s) return 0;
  if (s.indexOf('.') >= 0 && s.indexOf(',') >= 0) s = s.replace(/\./g, '').replace(',', '.');
  else if (/^-?\d{1,3}(\.\d{3})+$/.test(s)) s = s.replace(/\./g, '');
  else if (s.indexOf(',') >= 0) s = s.replace(',', '.');
  var n = parseFloat(s);
  return isNaN(n) ? 0 : n;
}
// Ngày → số yyyymmdd (giờ Việt Nam)
function bct_key_(v) {
  if (v instanceof Date) return isNaN(v) ? 0 : Number(Utilities.formatDate(v, BCT.TZ, 'yyyyMMdd'));
  var s = String(v || '').trim(), m;
  if ((m = s.match(/^(\d{1,2})\/(\d{1,2})\/(\d{4})/))) return Number(m[3]) * 10000 + Number(m[2]) * 100 + Number(m[1]);
  if ((m = s.match(/^(\d{4})-(\d{1,2})-(\d{1,2})/))) return Number(m[1]) * 10000 + Number(m[2]) * 100 + Number(m[3]);
  return 0;
}
function bct_dt_(k) { return Date.UTC(Math.floor(k / 10000), Math.floor(k / 100) % 100 - 1, k % 100); }
function bct_cong_(k, n) {
  var d = new Date(bct_dt_(k) + n * 86400000);
  return d.getUTCFullYear() * 10000 + (d.getUTCMonth() + 1) * 100 + d.getUTCDate();
}
function bct_hieu_(k1, k2) { return Math.round((bct_dt_(k1) - bct_dt_(k2)) / 86400000); }
function bct_ngay_(k) { return ('0' + (k % 100)).slice(-2) + '/' + ('0' + (Math.floor(k / 100) % 100)).slice(-2); }
function bct_ngayChu_(v) { var k = bct_key_(v); return k ? bct_ngay_(k) + '/' + Math.floor(k / 10000) : String(v); }
function bct_so_(n) { return Math.round(n).toString().replace(/\B(?=(\d{3})+(?!\d))/g, '.'); }
function bct_tr_(n) {
  var a = Math.abs(n);
  if (a >= 1e9) return (n / 1e9).toFixed(2).replace('.', ',') + ' tỷ';
  if (a >= 1e6) return (n / 1e6).toFixed(1).replace('.', ',') + ' tr';
  return bct_so_(n) + ' đ';
}
function bct_pct_(n) { return n.toFixed(1).replace('.', ',') + '%'; }
function bct_cat_(s, n) { s = String(s); return s.length > n ? s.slice(0, n - 1) + '…' : s; }
