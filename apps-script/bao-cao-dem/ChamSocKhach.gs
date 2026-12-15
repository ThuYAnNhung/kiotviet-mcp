/**
 * CHĂM KHÁCH SAU BÁN – chọn khách, giá cũ, tồn lô, đo mua lại 14 ngày (bản 1.0 – 15/12/2026)
 * Thuộc Apps Script "An Nhung - Bao cao dem bang code". Không gọi AI, không gửi gì cho khách.
 * Tác vụ mây "3h43 Chăm khách" chỉ đọc tab ChamSocUngVien rồi soạn tin.
 *
 *   chayThuChamKhach()      : chỉ ghi tab ChamSocUngVien, KHÔNG đổi ChamSocKhach.
 *   chayChamKhach()         : bản chạy đêm: hết hạn khách chờ > 3 ngày, đo 14 ngày, chọn khách.
 *   caiLichChamKhach()      : cài lịch chayChamKhach ~3h10 hằng ngày (chạy 1 lần).
 */

var CS = {
  get SHEET_ID() { return prop_('SHEET_ID', true); }, // đọc từ Script Properties (15/12/2026)
  get EMAIL() { return prop_('AN_EMAIL', true); }, // đọc từ Script Properties (15/12/2026)
  TZ: 'Asia/Ho_Chi_Minh',
  SO_KHACH: 3,
  SO_MON: 3,
  HET_HAN_CHO: 3,          // chờ anh duyệt quá 3 ngày -> Hết hạn
  KHONG_LAP_NGAY: 21,      // đã soạn trong 21 ngày thì không chọn lại
  NO_QUA_HAN_CHAN: 60,
  LOI_TOI_THIEU: 0.10,
  KHACH_BO: ['KH0008008', 'KH581005385'],   // Thú Y 56 nội bộ, Shopee nợ ảo
  NGAY_BAO_CAO: ['31/12/2026', '16/01/2027'],
  MOC_CU: '2/15 (13%) – số cũ, đo chưa đủ 14 ngày, không rõ tin đã gửi chưa'
};

function chayThuChamKhach() { return cs_chay_(true); }
function chayChamKhach() { return cs_chay_(false); }

function caiLichChamKhach() {
  ScriptApp.getProjectTriggers().forEach(function (t) {
    if (t.getHandlerFunction() === 'chayChamKhach') ScriptApp.deleteTrigger(t);
  });
  ScriptApp.newTrigger('chayChamKhach').timeBased().everyDays(1).atHour(3).nearMinute(10).inTimezone(CS.TZ).create();
}

/* ===================== ĐỌC / GHI ===================== */

// Tên tab có dấu có thể lưu khác dạng Unicode: so sánh sau khi chuẩn hóa NFC.
function cs_tab_(ss, ten) {
  var t = ss.getSheetByName(ten);
  if (t) return t;
  var ds = ss.getSheets();
  for (var i = 0; i < ds.length; i++) if (ds[i].getName().normalize('NFC') === ten.normalize('NFC')) return ds[i];
  throw new Error('Không thấy tab: ' + ten);
}

function cs_bang_(ss, ten, tuDong) {
  var sh = cs_tab_(ss, ten);
  var n = sh.getLastRow() - tuDong + 1;
  return n > 0 ? sh.getRange(tuDong, 1, n, sh.getLastColumn()).getValues() : [];
}

function cs_chay_(thu) {
  var ss = SpreadsheetApp.openById(CS.SHEET_ID);
  var homNay = cs_ngay_(Utilities.formatDate(new Date(), CS.TZ, 'dd/MM/yyyy'));
  var hd = cs_bang_(ss, 'KV_HoaDon', 3);
  var shCS = ss.getSheetByName('ChamSocKhach');
  var cs = cs_bang_(ss, 'ChamSocKhach', 2);

  if (!thu && cs.length) cs_hetHanVaDo_(shCS, cs, hd, homNay);

  var kq = cs_chon_({
    homNay: homNay, hd: hd,
    hang: cs_bang_(ss, 'KV_HangHoa', 3),
    lo: cs_bang_(ss, 'KV_LoHan', 3),
    no: cs_bang_(ss, 'KV_CongNoKH', 3),
    hoSo: cs_bang_(ss, 'Hồ sơ khách', 2),
    daSoan: cs
  });

  var tieuDe = ['Mã KH', 'Tên khách', 'Xưng hô', 'Nguồn', 'Ngày chưa mua', 'Nhịp (ngày)', 'Lần mua cuối',
    'DT TB/tháng', 'DT 30 ngày', 'Nợ quá hạn (ngày)', 'Mã hàng', 'Tên hàng', 'ĐVT', 'Giá chào',
    'Giá cũ thấp nhất', 'Giá lần cuối', 'Ngày mua món', 'Giá chung', 'Giá vốn', '% lời', 'Tồn bán được',
    'Lô (số | hạn | tồn)', 'Gửi công ty'];
  var sh = ss.getSheetByName('ChamSocUngVien') || ss.insertSheet('ChamSocUngVien');
  sh.clearContents();
  var choDuyet = cs_bang_(ss, 'ChamSocKhach', 2).filter(function (r) { return String(r[8]).trim() === 'Chờ anh'; }).length;
  sh.getRange(1, 1, 1, 6).setValues([['Cập nhật lúc:', Utilities.formatDate(new Date(), CS.TZ, 'dd/MM/yyyy HH:mm'),
    'Khách đang chờ duyệt:', choDuyet, 'Dữ liệu hóa đơn:', String(ss.getSheetByName('KV_HoaDon').getRange('B1').getDisplayValue())]]);
  sh.getRange(2, 1, 1, tieuDe.length).setValues([tieuDe]);
  if (kq.length) {
    sh.getRange(3, 11, kq.length, 1).setNumberFormat('@');
    sh.getRange(3, 1, kq.length, tieuDe.length).setValues(kq);
  }

  if (!thu) cs_baoCao_(cs_bang_(ss, 'ChamSocKhach', 2), homNay);
  Logger.log('Chờ duyệt: ' + choDuyet + ' | dòng ứng viên: ' + kq.length);
  return kq.length;
}

/* ===================== HẾT HẠN + ĐO 14 NGÀY ===================== */

// Cột (từ 0): 0 ngày soạn, 2 mã KH, 8 trạng thái, 10 ngày mua lại, 11 DT 14 ngày, 13 ngày duyệt, 14 mua lại 14 ngày
function cs_hetHanVaDo_(sh, cs, hd, homNay) {
  if (sh.getMaxColumns() < 15) sh.insertColumnsAfter(sh.getMaxColumns(), 15 - sh.getMaxColumns());
  sh.getRange(1, 14, 1, 2).setValues([['Ngày duyệt', 'Mua lại trong 14 ngày']]);
  var mua = cs_muaTheoKhach_(hd);
  cs.forEach(function (r, i) {
    var soan = cs_ngay_(r[0]);
    if (soan === null) return;
    var tt = String(r[8]).trim();
    if (tt === 'Chờ anh' && homNay - soan > CS.HET_HAN_CHO) sh.getRange(i + 2, 9).setValue('Hết hạn');
    var goc = cs_ngay_(r[13]);
    if (goc === null) goc = soan;
    var d = cs_do14_(mua[String(r[2]).trim()] || {}, goc, homNay);
    sh.getRange(i + 2, 15).setValue(d.nhan);
    if (d.ngay !== null) sh.getRange(i + 2, 11, 1, 2).setValues([[cs_chu_(d.ngay), d.tien]]);
  });
}

function cs_do14_(ngayMua, goc, homNay) {
  var ds = Object.keys(ngayMua).map(Number).filter(function (d) { return d > goc && d <= goc + 14; }).sort(function (a, b) { return a - b; });
  if (!ds.length) return { nhan: homNay >= goc + 14 ? 'Không' : 'Đang chờ', ngay: null, tien: 0 };
  var tien = ds.reduce(function (s, d) { return s + ngayMua[d]; }, 0);
  return { nhan: 'Có', ngay: ds[0], tien: Math.round(tien) };
}

function cs_muaTheoKhach_(hd) {
  var m = {};
  hd.forEach(function (r) {
    if (String(r[12]).indexOf('hủy') >= 0) return;
    var kh = String(r[2]).trim(), d = cs_ngay_(r[1]);
    if (!kh || d === null) return;
    m[kh] = m[kh] || {};
    m[kh][d] = (m[kh][d] || 0) + cs_so_(r[8]);
  });
  return m;
}

function cs_baoCao_(cs, homNay) {
  if (CS.NGAY_BAO_CAO.indexOf(cs_chu_(homNay)) < 0) return;
  var tu = cs_ngay_('16/12/2026');
  var nhom = { 'Anh đã duyệt gửi': [0, 0, 0], 'Không duyệt / hết hạn': [0, 0, 0] };
  var cu = [0, 0];
  cs.forEach(function (r) {
    var soan = cs_ngay_(r[0]), nhan = String(r[14] || '');
    if (soan === null) return;
    if (soan < tu) { if (nhan === 'Có') cu[0]++; if (nhan === 'Có' || nhan === 'Không') cu[1]++; return; }
    var g = nhom[String(r[8]).trim() === 'Đã duyệt' ? 'Anh đã duyệt gửi' : 'Không duyệt / hết hạn'];
    if (nhan === 'Có') g[0]++; else if (nhan === 'Không') g[1]++; else g[2]++;
  });
  var dong = Object.keys(nhom).map(function (k) {
    var g = nhom[k], n = g[0] + g[1];
    return k + ': ' + g[0] + '/' + n + (n ? ' (' + Math.round(100 * g[0] / n) + '%)' : '') + ', còn đang chờ đủ 14 ngày: ' + g[2];
  });
  dong.push('Lô cũ trước 16/12, đo lại đủ 14 ngày: ' + cu[0] + '/' + cu[1]);
  dong.push('Mốc anh đưa: ' + CS.MOC_CU);
  MailApp.sendEmail({ to: CS.EMAIL, subject: '[An Nhung] Chăm khách – tỉ lệ mua lại 14 ngày (' + cs_chu_(homNay) + ')', body: dong.join('\n') });
}

/* ===================== CHỌN KHÁCH (thuần, không đụng Sheet) ===================== */

function cs_chon_(x) {
  var homNay = x.homNay;
  var hang = {};
  x.hang.forEach(function (r) {
    hang[String(r[0]).trim()] = { ten: String(r[1]), nhom: String(r[2]), dvt: String(r[4]), von: cs_so_(r[5]),
      chung: cs_so_(r[7]), ton: cs_so_(r[8]), tt: String(r[9]).trim() };
  });
  var lo = {};
  x.lo.forEach(function (r) {
    var ma = String(r[0]).trim(), so = String(r[2]), ton = cs_so_(r[4]), han = cs_ngay_(r[3]);
    lo[ma] = lo[ma] || { ban: 0, gui: 0, ds: [] };
    if (ton <= 0) return;
    if (/gửi|công ty nợ/i.test(so)) { lo[ma].gui += ton; return; }
    if (han !== null && han <= homNay) return;
    lo[ma].ban += ton;
    lo[ma].ds.push({ han: han === null ? 9e9 : han, chu: so + ' | ' + (han === null ? '?' : cs_chu_(han)) + ' | ' + ton });
  });

  var no = {};
  x.no.forEach(function (r) { no[String(r[0]).trim()] = cs_so_(r[7]); });
  var xungHo = {};
  x.hoSo.forEach(function (r) { xungHo[String(r[0]).trim()] = String(r[2] || ''); });
  var vuaSoan = {};
  x.daSoan.forEach(function (r) {
    var d = cs_ngay_(r[0]);
    if (d !== null && homNay - d <= CS.KHONG_LAP_NGAY) vuaSoan[String(r[2]).trim()] = true;
  });

  var khach = {};
  x.hd.forEach(function (r) {
    if (String(r[12]).indexOf('hủy') >= 0) return;
    var d = cs_ngay_(r[1]), kh = String(r[2]).trim();
    if (!kh || d === null || homNay - d > 180) return;
    var k = khach[kh] = khach[kh] || { ten: String(r[3]), ngay: {}, mon: {} };
    var sl = cs_so_(r[6]), tien = cs_so_(r[8]), ma = String(r[4]).trim();
    k.ngay[d] = (k.ngay[d] || 0) + tien;
    if (sl <= 0 || tien <= 0) return;
    var m = k.mon[ma] = k.mon[ma] || {};
    var l = m[d] = m[d] || { sl: 0, tien: 0 };
    l.sl += sl; l.tien += tien;
  });

  var ung = [], noTruoc = [];
  Object.keys(khach).forEach(function (kh) {
    var k = khach[kh];
    if (CS.KHACH_BO.indexOf(kh) >= 0 || vuaSoan[kh] || /khách lẻ|shopee|kol/i.test(k.ten)) return;
    var ngay = Object.keys(k.ngay).map(Number).sort(function (a, b) { return a - b; });
    if (ngay.length < 3) return;
    var cach = [];
    for (var i = 1; i < ngay.length; i++) cach.push(ngay[i] - ngay[i - 1]);
    var nhip = cs_trungVi_(cach), cuoi = ngay[ngay.length - 1], chua = homNay - cuoi;
    var dt30 = 0, dtTruoc = 0;
    ngay.forEach(function (d) {
      if (homNay - d <= 30) dt30 += k.ngay[d]; else if (homNay - d <= 120) dtTruoc += k.ngay[d];
    });
    var tb = dtTruoc / 3;
    var quaNhip = chua > nhip + 3, giam = tb > 0 && dt30 < tb * 0.5 && chua > nhip;
    if ((!quaNhip && !giam) || chua > 90) return;
    var u = { kh: kh, ten: k.ten, mon: k.mon, nhip: nhip, cuoi: cuoi, chua: chua, tb: tb, dt30: dt30,
      nguon: giam ? 'Giảm mạnh' : 'Quá nhịp mua', hut: Math.max(tb - dt30, 0) };
    if ((no[kh] || 0) >= CS.NO_QUA_HAN_CHAN) noTruoc.push(u); else ung.push(u);
  });
  var xep = function (a, b) { return b.hut - a.hut; };
  ung.sort(xep); noTruoc.sort(xep);

  var ra = [], soKhach = 0;
  for (var j = 0; j < ung.length && soKhach < CS.SO_KHACH; j++) {
    var c = ung[j];
    var mon = cs_chonMon_(c.mon, hang, lo, homNay);
    if (!mon.length) continue;           // không có món có giá cũ + còn hàng thì không đưa anh
    soKhach++;
    mon.forEach(function (m) {
      ra.push([c.kh, c.ten, xungHo[c.kh] || '', c.nguon, c.chua, c.nhip, cs_chu_(c.cuoi), Math.round(c.tb), Math.round(c.dt30),
        no[c.kh] || 0, m.ma, m.ten, m.dvt, m.chao, m.thapNhat, m.lanCuoi, cs_chu_(m.ngayCuoi), m.chung, m.von,
        m.loi, m.ton, m.lo, m.gui]);
    });
  }
  noTruoc.slice(0, 3).forEach(function (c) {
    ra.push([c.kh, c.ten, xungHo[c.kh] || '', 'NỢ TRƯỚC', c.chua, c.nhip, cs_chu_(c.cuoi), '', '', no[c.kh],
      '', '', '', '', '', '', '', '', '', '', '', '', '']);
  });
  return ra;
}

// Chỉ món khách ĐÃ MUA, đã tới lứa lấy lại, còn hàng bán được, lời >= 10%.
function cs_chonMon_(monKhach, hang, lo, homNay) {
  var ds = [];
  Object.keys(monKhach).forEach(function (ma) {
    var h = hang[ma];
    if (!h || h.tt !== 'đang bán' || h.chung <= 0 || h.von <= 0) return;
    if (/tinh bò|sulfadime|gà đá|gà chọi|\{del\}/i.test(h.ten + ' ' + h.nhom)) return;
    var l = lo[ma];
    var ton = l ? l.ban : h.ton;
    if (ton <= 0) return;
    var m = monKhach[ma];
    var ngay = Object.keys(m).map(Number).sort(function (a, b) { return a - b; });
    var cuoi = ngay[ngay.length - 1], cach = [];
    for (var i = 1; i < ngay.length; i++) cach.push(ngay[i] - ngay[i - 1]);
    var tuoi = homNay - cuoi;
    if (!(tuoi >= 40 || (ngay.length >= 2 && tuoi > cs_trungVi_(cach)))) return;
    var gia = ngay.map(function (d) { return Math.round(m[d].tien / m[d].sl); });
    var thapNhat = Math.min.apply(null, gia);
    var chao = Math.min(h.chung, thapNhat);
    if (chao < h.von * (1 + CS.LOI_TOI_THIEU)) return;
    var loDs = l ? l.ds.sort(function (a, b) { return a.han - b.han; }) : [];
    ds.push({ ma: ma, ten: h.ten, dvt: h.dvt, chao: chao, thapNhat: thapNhat, lanCuoi: gia[gia.length - 1], ngayCuoi: cuoi,
      chung: h.chung, von: h.von, loi: Math.round(100 * (chao - h.von) / h.von), ton: ton,
      lo: l ? loDs.slice(0, 3).map(function (z) { return z.chu; }).join('; ') : 'không quản lý lô',
      gui: l ? l.gui : 0, lan: ngay.length, canDate: loDs.length && loDs[0].han - homNay <= 180 ? 1 : 0 });
  });
  ds.sort(function (a, b) { return b.lan - a.lan || b.canDate - a.canDate || b.ton - a.ton; });
  return ds.slice(0, CS.SO_MON);
}

/* ===================== TIỆN ÍCH ===================== */

// Ngày -> số ngày kể từ 01/01/1970
function cs_ngay_(v) {
  if (v instanceof Date) {
    if (typeof Utilities !== 'undefined') v = Utilities.formatDate(v, CS.TZ, 'dd/MM/yyyy');
    else return Math.floor((v.getTime() + 7 * 3600000) / 86400000);
  }
  var m = String(v).match(/^\s*(\d{1,2})\/(\d{1,2})\/(\d{4})/);
  return m ? Math.floor(Date.UTC(+m[3], +m[2] - 1, +m[1]) / 86400000) : null;
}

function cs_chu_(d) {
  var x = new Date(d * 86400000), p = function (n) { return (n < 10 ? '0' : '') + n; };
  return p(x.getUTCDate()) + '/' + p(x.getUTCMonth() + 1) + '/' + x.getUTCFullYear();
}

// Số kiểu Việt: "1.230.000", "0,4"
function cs_so_(v) {
  if (typeof v === 'number') return v;
  var n = parseFloat(String(v).replace(/\./g, '').replace(',', '.'));
  return isNaN(n) ? 0 : n;
}

function cs_trungVi_(a) {
  if (!a.length) return 0;
  var s = a.slice().sort(function (x, y) { return x - y; }), g = Math.floor(s.length / 2);
  return s.length % 2 ? s[g] : (s[g - 1] + s[g]) / 2;
}
