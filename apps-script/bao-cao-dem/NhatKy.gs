/**
 * NHẬT KÝ VIỆC – chuẩn hóa và kiểm tra tab NhatKyViec (bản 1.0 – 15/12/2026)
 * Thuộc Apps Script "An Nhung - Bao cao dem bang code" (cùng chỗ với BaoCaoTuan).
 *
 * Chuẩn 7 cột: Ngày | Lĩnh vực | Việc đã làm | Kết quả | Còn dở/cần anh làm | Nguồn | Mô hình dùng
 *   - Ngày: giá trị NGÀY thật, hiện dd/mm/yyyy. Có giờ thì đưa giờ vào đầu cột Việc: "[15:42] ...".
 *   - Lĩnh vực: 1 trong NK.LINH_VUC.
 *   - Mô hình: Opus / Sonnet / Haiku / Code.
 *
 * Cách dùng (chạy trong trình sửa Apps Script):
 *   - xemTruocNhatKy()       : ghi kết quả sang tab NhatKyViec_xemtruoc (KHÔNG đè). Cột H ghi đã sửa gì.
 *   - apDungNhatKy()         : đè kết quả lên NhatKyViec (chỉ chạy khi anh đã duyệt bản xem trước).
 *   - kiemTraNhatKy()        : kiểm các dòng mới ghi từ lần kiểm trước; sai thì gửi 1 email anh.
 *   - caiLichKiemTraNhatKy() : cài lịch kiemTraNhatKy 22h30 hằng ngày (chạy 1 lần là xong).
 * Không xóa dòng, không đổi chữ trong nội dung: chỉ sửa ngày, dồn cột lệch, đổi tên lĩnh vực và mô hình.
 */

var NK = {
  get SHEET_ID() { return prop_('SHEET_ID', true); }, // đọc từ Script Properties (15/12/2026)
  TAB: 'NhatKyViec',
  TAB_XEM: 'NhatKyViec_xemtruoc',
  get EMAIL() { return prop_('AN_EMAIL', true); }, // đọc từ Script Properties (15/12/2026)
  TZ: 'Asia/Ho_Chi_Minh',
  DINH_DANG_NGAY: 'dd/mm/yyyy',
  CHUA_RO: 'Chưa rõ',
  MO_HINH: ['Opus', 'Sonnet', 'Haiku', 'Code'],
  LINH_VUC: [
    'Điều hành ngày',
    'Bán hàng – Lên đơn & Deal',
    'Bán hàng – Chăm khách',
    'Marketing – Khuyến mãi & Web',
    'Sàn TMĐT',
    'Kho – Kiểm kho',
    'Giao vận – COD',
    'Kế toán – Báo cáo',
    'Hệ thống AI – IT',
    'Nhân sự – Đào tạo'
  ]
};

// Luật gom lĩnh vực: xét theo thứ tự, gặp luật đầu tiên khớp thì lấy.
var NK_LUAT_LV = [
  [/phiên ngày|điều hành/i, 'Điều hành ngày'],
  [/sàn|shopee|tiktok/i, 'Sàn TMĐT'],
  [/\bcod\b|giao vận|báo xe/i, 'Giao vận – COD'],
  [/kiểm kho|\bkho\b|mất hàng|kiểm hàng/i, 'Kho – Kiểm kho'],
  [/kế toán|báo cáo khách|doanh số|thuế|hđđt/i, 'Kế toán – Báo cáo'],
  [/khuyến mãi|website|\bweb\b|google business|zalo oa|kiotviet\s*[–-]\s*giá/i, 'Marketing – Khuyến mãi & Web'],
  [/lên đơn|deal|đơn hàng|^bán hàng$/i, 'Bán hàng – Lên đơn & Deal'],
  [/chăm khách|chốt sổ khách|khách|tư vấn mở/i, 'Bán hàng – Chăm khách'],
  [/đào tạo|nhân viên|nhân sự/i, 'Nhân sự – Đào tạo'],
  [/hệ thống|\bAI\b|tác vụ|hạn mức|kiotviet-mcp|skill|lập trình|hạ tầng|máy tính|\bIT\b/i, 'Hệ thống AI – IT']
];

/* ===================== CHẠY ===================== */

function xemTruocNhatKy() { return nk_chuanHoa_(false); }
function apDungNhatKy() { return nk_chuanHoa_(true); }
/** Tên theo yêu cầu anh: mặc định chỉ XEM TRƯỚC. chuanHoaNhatKy(true) mới đè. */
function chuanHoaNhatKy(de) { return nk_chuanHoa_(de === true); }

function nk_chuanHoa_(de) {
  var ss = SpreadsheetApp.openById(NK.SHEET_ID);
  var sh = ss.getSheetByName(NK.TAB);
  var soDong = sh.getLastRow();
  if (soDong < 2) return 'Tab trống';
  var soCot = Math.max(sh.getLastColumn(), 7);
  var v = sh.getRange(2, 1, soDong - 1, soCot).getValues();
  var dd = sh.getRange(2, 1, soDong - 1, 1).getNumberFormats();
  var ra = [], ghi = [], dem = { ngay: 0, gio: 0, lech: 0, lv: 0, mh: 0, chuaRo: 0, dongSua: 0, hienThi: 0 };
  v.forEach(function (r, i) {
    var x = nk_chuanDong_(r);
    if (r[0] instanceof Date && dd[i][0] !== NK.DINH_DANG_NGAY && !x.dem.ngay) {
      x.ghiChu.unshift('hiện ngày "' + dd[i][0] + '" → dd/mm/yyyy'); x.dem.hienThi = 1;
    }
    ra.push(x.dong);
    ghi.push([x.ghiChu.join('; ')]);
    Object.keys(x.dem).forEach(function (k) { dem[k] += x.dem[k]; });
    if (x.ghiChu.length) dem.dongSua++;
  });

  var tom = 'Tổng ' + v.length + ' dòng, sửa ' + dem.dongSua + ' dòng: kiểu hiện ngày ' + dem.hienThi + ', ngày ' + dem.ngay + ', tách giờ ' + dem.gio +
    ', dồn cột lệch ' + dem.lech + ', lĩnh vực ' + dem.lv + ', mô hình ' + dem.mh + ', ô ghi "Chưa rõ" ' + dem.chuaRo + '.';

  if (!de) {
    var xem = ss.getSheetByName(NK.TAB_XEM) || ss.insertSheet(NK.TAB_XEM);
    xem.clear();
    var tieuDe = sh.getRange(1, 1, 1, 7).getValues()[0].concat(['Đã sửa gì (xem trước)']);
    xem.getRange(1, 1, 1, 8).setValues([tieuDe]).setFontWeight('bold');
    xem.getRange(2, 1, ra.length, 7).setValues(ra);
    xem.getRange(2, 8, ghi.length, 1).setValues(ghi);
    xem.getRange(2, 1, ra.length, 1).setNumberFormat(NK.DINH_DANG_NGAY);
    xem.setFrozenRows(1);
    xem.getRange(ra.length + 3, 1).setValue('TÓM TẮT: ' + tom);
    Logger.log('XEM TRƯỚC → tab ' + NK.TAB_XEM + '. ' + tom);
    return tom;
  }

  // ĐÈ: chỉ ghi lại 7 cột A–G, cột H trở đi giữ nguyên (đang trống).
  sh.getRange(2, 1, ra.length, 7).setValues(ra);
  sh.getRange(2, 1, sh.getMaxRows() - 1, 1).setNumberFormat(NK.DINH_DANG_NGAY);
  PropertiesService.getScriptProperties().setProperty('NK_DONG_DA_KIEM', String(soDong));
  Logger.log('ĐÃ ĐÈ tab ' + NK.TAB + '. ' + tom);
  return tom;
}

/** Chuẩn 1 dòng. Trả { dong: [7 ô], ghiChu: [..], dem: {..} } */
function nk_chuanDong_(r) {
  var o = r.slice(0, Math.max(r.length, 7)).map(function (c) { return c instanceof Date ? c : String(c == null ? '' : c).trim(); });
  while (o.length < 7) o.push('');
  var g = [], dem = { ngay: 0, gio: 0, lech: 0, lv: 0, mh: 0, chuaRo: 0 };

  // 1) Dòng lệch cột: cột D là tên mô hình, cột E có chữ, F và G trống
  //    (kiểu "Tác vụ 15h38 | Sonnet | <nội dung>") → Việc = E, Nguồn = C, Mô hình = D.
  if (nk_laMoHinh_(o[3]) && o[4] && !o[5] && !o[6]) {
    o = [o[0], o[1], o[4], '', '', o[2], o[3]].concat(o.slice(7));
    g.push('dồn cột lệch (Việc←E, Nguồn←C, Mô hình←D)'); dem.lech++;
  }

  // 2) Ngày
  var d = nk_ngay_(o[0]);
  if (d.date) {
    var cu = o[0];
    if (d.gio) { o[2] = '[' + d.gio + '] ' + o[2]; g.push('tách giờ ' + d.gio + ' vào cột Việc'); dem.gio++; }
    if (!(cu instanceof Date) || d.gio) { g.push('ngày "' + nk_chuNgay_(cu) + '" → ' + nk_chuNgay_(d.date)); dem.ngay++; }
    o[0] = d.date;
  } else if (o[0] !== '') {
    g.push('KHÔNG đọc được ngày "' + o[0] + '"');
  }

  // 3) Lĩnh vực
  var lv = nk_linhVuc_(o[1]);
  if (lv && lv !== o[1]) { g.push('lĩnh vực "' + o[1] + '" → ' + lv); o[1] = lv; dem.lv++; }
  else if (!lv) g.push('lĩnh vực "' + o[1] + '" chưa có trong danh sách');

  // 4) Nguồn trống
  if (!o[5]) { o[5] = NK.CHUA_RO; g.push('thiếu Nguồn → Chưa rõ'); dem.chuaRo++; }

  // 5) Mô hình
  var mh = nk_moHinh_(o[6]);
  if (!o[6]) { o[6] = NK.CHUA_RO; g.push('thiếu Mô hình → Chưa rõ'); dem.chuaRo++; }
  else if (mh && mh !== o[6]) { g.push('mô hình "' + o[6] + '" → ' + mh); o[6] = mh; dem.mh++; }
  else if (!mh) g.push('mô hình "' + o[6] + '" không nhận ra');

  return { dong: o.slice(0, 7), ghiChu: g, dem: dem };
}

/* ===================== KIỂM TRA HẰNG NGÀY 22H30 ===================== */

function caiLichKiemTraNhatKy() {
  ScriptApp.getProjectTriggers().forEach(function (t) {
    if (t.getHandlerFunction() === 'kiemTraNhatKy') ScriptApp.deleteTrigger(t);
  });
  ScriptApp.newTrigger('kiemTraNhatKy').timeBased().everyDays(1).atHour(22).nearMinute(30)
    .inTimezone(NK.TZ).create();
  // Lần cài đầu: chỉ kiểm dòng ghi từ nay về sau (dòng cũ do chuanHoa xử lý).
  var p = PropertiesService.getScriptProperties();
  if (!p.getProperty('NK_DONG_DA_KIEM')) p.setProperty('NK_DONG_DA_KIEM',
    String(SpreadsheetApp.openById(NK.SHEET_ID).getSheetByName(NK.TAB).getLastRow()));
  Logger.log('Đã cài lịch kiemTraNhatKy 22h30 hằng ngày. Kiểm từ sau dòng ' + p.getProperty('NK_DONG_DA_KIEM') + '.');
}

/** Kiểm các dòng ghi thêm từ lần kiểm trước. Có lỗi mới gửi email; không lỗi thì im lặng. */
function kiemTraNhatKy() {
  var p = PropertiesService.getScriptProperties();
  var ss = SpreadsheetApp.openById(NK.SHEET_ID);
  var sh = ss.getSheetByName(NK.TAB);
  var cuoi = sh.getLastRow();
  var tu = Number(p.getProperty('NK_DONG_DA_KIEM') || 1) + 1;
  if (tu > cuoi) { Logger.log('Không có dòng mới.'); return; }
  var soCot = Math.max(sh.getLastColumn(), 7);
  var v = sh.getRange(tu, 1, cuoi - tu + 1, soCot).getValues();
  var loi = [];
  v.forEach(function (r, i) {
    var dong = tu + i, l = nk_loiDong_(r);
    if (l.length) loi.push({ dong: dong, viec: String(r[2] || r[4] || '').slice(0, 90), loi: l, goiY: nk_chuanDong_(r).ghiChu });
  });
  p.setProperty('NK_DONG_DA_KIEM', String(cuoi));
  Logger.log('Kiểm dòng ' + tu + '–' + cuoi + ': ' + loi.length + ' dòng sai.');
  if (!loi.length) return;

  var html = tb_emailMo('📝', 'Nhật ký việc ghi sai định dạng', loi.length + ' dòng sai trong ' + v.length + ' dòng mới (dòng ' + tu + '–' + cuoi + ')') +
    tb_emailMuc(1, 'DÒNG SAI', loi.map(function (x) {
      return '<div style="margin:6px 0">• <b>Dòng ' + x.dong + '</b>: ' + tb_esc(x.viec) + '<br>' +
        '<span style="color:' + TB.DO + '">' + tb_esc(x.loi.join('; ')) + '</span>' +
        (x.goiY.length ? '<br><span style="color:#666">Sửa tự động được: ' + tb_esc(x.goiY.join('; ')) + '</span>' : '') + '</div>';
    }).join(''), true) +
    tb_emailMuc(2, 'CÁCH SỬA', '<div>Anh mở Apps Script "An Nhung - Bao cao dem bang code" → chạy <b>xemTruocNhatKy</b>, xem tab ' + NK.TAB_XEM +
      ', đúng thì chạy <b>apDungNhatKy</b>. Hoặc nhắn Claude: "chuẩn hóa NhatKyViec".</div>' +
      '<div>Chuẩn: Ngày dd/mm/yyyy | Lĩnh vực (1 trong ' + NK.LINH_VUC.length + ' tên) | Việc | Kết quả | Còn dở | Nguồn | Mô hình (Opus/Sonnet/Haiku/Code).</div>') +
    '</div>';
  MailApp.sendEmail({ to: NK.EMAIL, subject: tb_tieuDeThu('[An Nhung] NhatKyViec: ' + loi.length + ' dòng ghi sai định dạng'), htmlBody: html,
    body: loi.map(function (x) { return 'Dòng ' + x.dong + ': ' + x.loi.join('; '); }).join('\n') });
}

/** Lỗi của 1 dòng theo chuẩn 7 cột. Trống = đúng. */
function nk_loiDong_(r) {
  var l = [];
  if (!r.slice(0, 7).join('')) return l; // dòng trống
  if (!(r[0] instanceof Date)) l.push('Ngày không phải kiểu ngày ("' + r[0] + '")');
  else if (Utilities.formatDate(r[0], NK.TZ, 'HH:mm') !== '00:00') l.push('Ngày có kèm giờ (đưa giờ vào cột Việc)');
  if (NK.LINH_VUC.indexOf(String(r[1]).trim()) < 0) l.push('Lĩnh vực "' + r[1] + '" không thuộc danh sách chuẩn');
  if (!String(r[2]).trim()) l.push('Thiếu Việc đã làm');
  if (!String(r[5]).trim()) l.push('Thiếu Nguồn');
  if (NK.MO_HINH.indexOf(String(r[6]).trim()) < 0) l.push('Mô hình "' + r[6] + '" không phải Opus/Sonnet/Haiku/Code');
  for (var c = 7; c < r.length; c++) if (String(r[c]).trim()) { l.push('Có chữ ở cột ' + String.fromCharCode(65 + c) + ' (quá 7 cột)'); break; }
  return l;
}

/* ===================== HÀM PHỤ ===================== */

function nk_laMoHinh_(s) { return /^(claude[\s-]*)?(opus|sonnet|haiku)([\s-]*\d[\d.-]*)?$|^code$/i.test(String(s).trim()); }

function nk_moHinh_(s) {
  s = String(s || '');
  var m = s.match(/opus|sonnet|haiku/i); // lấy mô hình nhắc đầu tiên (mô hình chính)
  if (m) return m[0].charAt(0).toUpperCase() + m[0].slice(1).toLowerCase();
  if (/^\s*(code|apps script|script|python)\b/i.test(s)) return 'Code';
  return '';
}

function nk_linhVuc_(s) {
  s = String(s || '').trim();
  if (NK.LINH_VUC.indexOf(s) >= 0) return s;
  for (var i = 0; i < NK_LUAT_LV.length; i++) if (NK_LUAT_LV[i][0].test(s)) return NK_LUAT_LV[i][1];
  return '';
}

/** Đọc ngày: Date, "dd/mm/yyyy[ hh:mm]", "yyyy-mm-dd[ hh:mm]". Trả { date: Date 0h, gio: 'hh:mm' | '' } */
function nk_ngay_(v) {
  var y, mo, d, h = 0, mi = 0, m;
  if (v instanceof Date) {
    var t = Utilities.formatDate(v, NK.TZ, 'yyyy-MM-dd-HH-mm').split('-').map(Number);
    y = t[0]; mo = t[1]; d = t[2]; h = t[3]; mi = t[4];
  } else {
    var s = String(v || '').trim();
    if ((m = s.match(/^(\d{1,2})\/(\d{1,2})\/(\d{4})(?:\s+(\d{1,2}):(\d{2}))?/))) { d = +m[1]; mo = +m[2]; y = +m[3]; h = +(m[4] || 0); mi = +(m[5] || 0); }
    else if ((m = s.match(/^(\d{4})-(\d{1,2})-(\d{1,2})(?:[ T](\d{1,2}):(\d{2}))?/))) { y = +m[1]; mo = +m[2]; d = +m[3]; h = +(m[4] || 0); mi = +(m[5] || 0); }
    else return { date: null, gio: '' };
  }
  if (!y || mo < 1 || mo > 12 || d < 1 || d > 31) return { date: null, gio: '' };
  // Tạo ngày 0h theo giờ Việt Nam (+07), không phụ thuộc múi giờ máy chạy
  var date = new Date(Date.UTC(y, mo - 1, d, -7, 0, 0));
  var gio = (h || mi) ? ('0' + h).slice(-2) + ':' + ('0' + mi).slice(-2) : '';
  return { date: date, gio: gio };
}

function nk_chuNgay_(v) {
  return v instanceof Date ? Utilities.formatDate(v, NK.TZ, 'dd/MM/yyyy' + (Utilities.formatDate(v, NK.TZ, 'HH:mm') !== '00:00' ? ' HH:mm' : '')) : String(v);
}
