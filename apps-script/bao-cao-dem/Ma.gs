/**
 * AN NHUNG – BÁO CÁO ĐÊM BẰNG CODE (Google Apps Script, chạy trong Sheet "Bộ não An Nhung")
 * Bản 1.5 (15/12/2026): thêm mục "Đề xuất chuyển Kho 21 → 31" trong email Tồn kho (Kho 21 đủ bán trên 45 ngày → chuyển bớt, giữ ~20 ngày).
 * Bản 1.4 (14/12/2026): đặt NCC khi tồn dưới 14 ngày, đủ bán 7 ngày sau khi hàng về; số lượng chuyển Kho 31 → 21 học từ
 *   6 tháng phiếu chuyển của anh (nguyên thùng, đủ bán 5/10/14/30 ngày theo tốc độ bán, Kho 31 còn ít thì chuyển hết).
 * Bản 1.3.1 (07/12/2026): tiêu đề email tồn kho đếm lô dưới 90 ngày; gộp các quy cách (gói/hộp/thùng) của cùng hàng, cùng lô
 *   trong mục cận date, hết hạn, gửi công ty để không lặp dòng.
 * Bản 1.3 (07/12/2026) – bản đưa lên GitHub: email, ID Sheet đọc từ Script Properties (xem README.md cạnh file này);
 *   tồn bán được trừ lô "gửi / công ty nợ / đăng ký gửi công ty"; cận date 2 mức (< 6 tháng để biết, < 90 ngày đẩy deal).
 * Bản 1.2 (06/12/2026): Lời lỗ hôm qua, Tồn kho + cận date, Giá vốn thực + lãi mỏng, Khách giảm, Khách lâu chưa mua,
 * Đặt hàng NCC (có chuyển Kho 31 kế hoạch → Kho 21 Tô Hiệu khi có tab KV_TonTheoKho), Báo cáo tháng.
 * Đã xóa Cảnh báo dịch (anh bỏ 06/12/2026).
 * Gửi thẳng Gmail cho anh An, không tốn hạn mức Claude.
 * Dự án Apps Script RIÊNG (không chung với dự án đồng bộ KiotViet), đọc Sheet theo ID. Múi giờ GMT+07:00; chạy caiDatLich() một lần.
 * Chỉ ĐỌC Sheet, không sửa dữ liệu, không gửi cho ai ngoài địa chỉ AN_EMAIL.
 *
 * KHÔNG ghi email, ID Sheet, token, mật khẩu vào file này (repo công khai). Đặt trong
 * Cài đặt dự án → Thuộc tính tập lệnh (Script Properties):
 *   AN_EMAIL       (bắt buộc) email nhận báo cáo
 *   SHEET_ID       (bắt buộc) ID Sheet "Bộ não An Nhung"
 *   ZALO_SHEET_ID  (không bắt buộc) ID Sheet có tab DanhSachGui, để bỏ khách vừa nhắn Zalo
 */

/** Đọc cấu hình bí mật từ Script Properties (không ghi trong code). */
function prop_(ten, batBuoc) {
  const v = String(PropertiesService.getScriptProperties().getProperty(ten) || '').trim();
  if (!v && batBuoc) throw new Error('Chưa đặt Script Property "' + ten + '" (Cài đặt dự án → Thuộc tính tập lệnh). Xem README.md.');
  return v;
}

const AN = {
  get TO() { return prop_('AN_EMAIL', true); },
  TZ: 'Asia/Ho_Chi_Minh',
  get SHEET_ID() { return prop_('SHEET_ID', true); },
  BO_QUA: /tinh\s*b[òo]|tinh\s*đông\s*lạnh|cọng\s*rạ/i, // anh dặn: bỏ hẳn tinh bò khỏi gợi ý
  KHACH_BO: /shopeee|khách lẻ|tháng/i,
  COMBO: /combo|\bkép\b|\(cặp\)|tam liên/i, // hàng combo ghép từ mã khác, tồn tính theo hàng thành phần
  MAX_DONG: 12,
  NGUONG_LECH: 3,   // % lệch giá vốn / giá nhập tối thiểu để báo (anh chốt 10/12/2026)
};

/* ===================== LỊCH CHẠY ===================== */

function caiDatLich() {
  const fns = ['baoCaoTonKho', 'baoCaoLoiLo', 'baoCaoGiaVon'];
  ScriptApp.getProjectTriggers().forEach(t => {
    if (fns.indexOf(t.getHandlerFunction()) >= 0) ScriptApp.deleteTrigger(t);
  });
  ScriptApp.newTrigger('baoCaoTonKho').timeBased().atHour(2).nearMinute(30).everyDays(1).create();
  ScriptApp.newTrigger('baoCaoLoiLo').timeBased().atHour(2).nearMinute(50).everyDays(1).create();
  ScriptApp.newTrigger('baoCaoGiaVon').timeBased().atHour(4).nearMinute(30).everyDays(1).create();
}

/* ===================== HÀM CHUNG ===================== */

function num_(v) {
  if (typeof v === 'number') return v;
  if (v === null || v === undefined) return 0;
  let s = String(v).trim().replace(/\s|đ|%/g, '');
  if (!s) return 0;
  if (/,\d+$/.test(s)) s = s.replace(/\./g, '').replace(',', '.'); // 66,7 -> 66.7
  else s = s.replace(/\./g, '').replace(/,/g, '');                  // 1.665.530 -> 1665530
  const n = Number(s);
  return isNaN(n) ? 0 : n;
}

function date_(v) {
  if (v instanceof Date) return new Date(v.getFullYear(), v.getMonth(), v.getDate());
  const m = String(v || '').match(/(\d{1,2})\/(\d{1,2})\/(\d{4})/);
  return m ? new Date(+m[3], +m[2] - 1, +m[1]) : null;
}

function today_() {
  const s = Utilities.formatDate(new Date(), AN.TZ, 'yyyy-MM-dd').split('-');
  return new Date(+s[0], +s[1] - 1, +s[2]);
}
function addDays_(d, n) { const x = new Date(d); x.setDate(x.getDate() + n); return x; }
function key_(d) { return d.getFullYear() * 10000 + (d.getMonth() + 1) * 100 + d.getDate(); }
function dmy_(d) { return ('0' + d.getDate()).slice(-2) + '/' + ('0' + (d.getMonth() + 1)).slice(-2); }
function so_(n) { return (Math.round(n * 100) / 100).toLocaleString('en-US'); }
function money_(n) { return Math.round(n).toLocaleString('en-US') + ' đ'; }
function pct_(n) { return (Math.round(n * 10) / 10).toLocaleString('en-US') + '%'; }
function diff_(a, b) { return b ? (a >= b ? '+' : '') + pct_((a - b) / Math.abs(b) * 100) : '[chưa có số so sánh]'; }

let SS_ = null;
function ss_() { return SS_ || (SS_ = SpreadsheetApp.openById(AN.SHEET_ID)); }

function tab_(name) {
  const sh = ss_().getSheetByName(name);
  if (!sh) return null;
  const v = sh.getDataRange().getValues();
  const idx = {};
  (v[1] || []).forEach((h, i) => { idx[String(h).trim()] = i; });
  return {
    name: name,
    updated: sh.getRange('B1').getDisplayValue(),
    idx: idx,
    rows: v.slice(2).filter(r => r.some(c => c !== '' && c !== null)),
  };
}
function col_(t, name) {
  const i = t.idx[name];
  if (i === undefined) throw new Error('Tab ' + t.name + ' thiếu cột "' + name + '"');
  return i;
}

function stale_(t, hours) {
  const m = String(t.updated).match(/(\d{1,2})\/(\d{1,2})\/(\d{4})\s+(\d{1,2}):(\d{2})/);
  if (!m) return 'Tab ' + t.name + ': không đọc được giờ cập nhật.';
  const d = new Date(+m[3], +m[2] - 1, +m[1], +m[4], +m[5]);
  const h = (new Date() - d) / 36e5;
  return h > hours ? 'Dữ liệu ' + t.name + ' cập nhật lúc ' + t.updated + ', đã cũ ' + Math.round(h) + ' giờ: máy đồng bộ KiotViet có thể đang lỗi.' : '';
}

// Mục/dòng anh cần quan tâm: tô ĐỎ, ĐẬM
const CAN_CHU_Y_ = /🔴|⚠️|⛔|GẤP|NGƯNG|LỖI|lỗ\b|quá hạn|cần bổ sung|lệch|mỏng/i;

function esc_(s) { return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;'); }

var BC_TEN_ = ''; // tên báo cáo đang chạy (chay_ đặt), làm tiêu đề lớn trong email – TrinhBay 11/12/2026
const BC_ICON_ = { 'Lời lỗ hôm qua': '💵', 'Tồn kho': '📦', 'Giá vốn và lãi mỏng': '🧾', 'Khách giảm sản lượng': '📉',
  'Khách quen lâu chưa mua': '📞', 'Đặt hàng nhà cung cấp': '🏭', 'Báo cáo tháng': '📊' };

/** Gửi email báo cáo theo chuẩn trình bày (file TrinhBay.gs). Số liệu giữ nguyên, chỉ đổi cách trình bày. */
function mail_(subject, intro, sections) {
  const ds = sections.filter(s => s && s.lines && s.lines.length);
  const ten = BC_TEN_ || 'An Nhung', chu = [], htmlMuc = [];
  ds.forEach((s, i) => {
    const max = s.max || AN.MAX_DONG, ln = s.lines.slice(0, max), du = s.lines.length - max, do_ = CAN_CHU_Y_.test(s.title);
    chu.push({ ten: s.title, y: ln.map(l => String(l)).concat(du > 0 ? ['… còn ' + du + ' dòng nữa'] : []) });
    htmlMuc.push(tb_emailMuc(i + 1, s.title,
      ln.map(l => tb_emailY(esc_(l), CAN_CHU_Y_.test(l))).join('') +
      (du > 0 ? '<div style="color:#888;font-size:13px">… còn ' + du + ' dòng nữa</div>' : ''), do_));
  });
  const ky = 'Báo cáo tự động bằng code trong Sheet Bộ não An Nhung (không tốn hạn mức Claude). Chỉ đọc, không sửa KiotViet.';
  let html = tb_emailMo(BC_ICON_[ten] || '📊', 'Báo cáo ' + ten, subject);
  if (intro) html += '<div style="background:#f5f5f5;border-radius:8px;padding:10px 12px;margin:0 0 16px;font-size:14px;color:#444">' +
    String(intro).split('\n').map(l => CAN_CHU_Y_.test(l) ? tb_emailDo(esc_(l)) : esc_(l)).join('<br>') + '</div>';
  html += htmlMuc.join('') + tb_emailDong(ky);
  const body = tb_emailChu('Báo cáo ' + ten, intro, chu) + '\n' + ky;
  MailApp.sendEmail({ to: AN.TO, subject: tb_tieuDeThu('[An Nhung] ' + subject), body: body, htmlBody: html });
}

function chay_(ten, fn) {
  BC_TEN_ = ten;
  try { fn(); }
  catch (e) {
    Logger.log('LỖI ' + ten + ': ' + (e && e.stack ? e.stack : e));
    if (!prop_('AN_EMAIL', false)) throw e; // chưa đặt email thì không gửi được, để lỗi hiện trong nhật ký chạy
    const loi = String(e && e.stack ? e.stack : e), viec = 'Chuyển email này cho Claude để em sửa.';
    const html = tb_emailMo('⚠️', 'Lỗi báo cáo ' + ten, 'Báo cáo chạy bằng code bị lỗi, lần này chưa gửi được') +
      tb_emailMuc(1, 'Lỗi', tb_emailY(tb_emailDo(esc_(loi.split('\n')[0]))) +
        '<div style="font-size:12px;color:#777;white-space:pre-wrap">' + esc_(loi) + '</div>', true) +
      tb_emailMuc(2, 'Anh cần làm', tb_emailY(viec, true), true) + tb_emailDong();
    MailApp.sendEmail({ to: AN.TO, subject: tb_tieuDeThu('[An Nhung] LỖI báo cáo ' + ten), htmlBody: html,
      body: tb_emailChu('Lỗi báo cáo ' + ten, '', [{ ten: 'Lỗi', y: [loi] }, { ten: 'Anh cần làm', y: [viec] }]) });
  }
}

/** CHẠY THỬ CHUẨN TRÌNH BÀY (11/12/2026): gửi các báo cáo đêm về email anh, tiêu đề có [THỬ].
 *  Không đổi lịch chạy, không ghi Sheet. Báo cáo tuần thử bằng thuBaoCaoTuan(). */
function thuTrinhBayBaoCao() {
  TB.THU = true;
  chay_('Lời lỗ hôm qua', baoCaoLoiLo_);
  chay_('Tồn kho', baoCaoTonKho_);
  chay_('Giá vốn và lãi mỏng', baoCaoGiaVon_);
  chay_('Khách giảm sản lượng', khachGiamSanLuong_);
  chay_('Khách quen lâu chưa mua', () => khachLauChuaMua_(true));
  chay_('Đặt hàng nhà cung cấp', datHangNCC_);
  chay_('Báo cáo tháng', baoCaoThang_);
}

/** Giá vốn thực mỗi đơn vị theo phiếu nhập: thành tiền dòng x (tổng phiếu / tổng các dòng) / số lượng.
 *  Phần giảm giá cuối phiếu được chia theo tỷ trọng. Chiết khấu ngoài phiếu (thưởng doanh số) không có trong dữ liệu. */
/** Gộp các dòng cùng phiếu thành 1 giá/phiếu (bình quân gia quyền theo số lượng), mới → cũ. */
function theoPhieu_(a) {
  const m = {}, ds = [];
  a.forEach(y => {
    if (!m[y.p]) { m[y.p] = { p: y.p, d: y.d, ncc: y.ncc, tt: 0, q: 0 }; ds.push(m[y.p]); }
    const q = y.q || 1; m[y.p].tt += y.unit * q; m[y.p].q += q;
  });
  ds.forEach(s => { s.unit = s.q ? s.tt / s.q : 0; });
  ds.sort((x, y) => (y.d || 0) - (x.d || 0));
  return ds;
}

/** Trả về null nếu không cần báo; ngược lại {loai:'buoc'|'xuhuong', pct, tu, den, soPhieu}.
 *  - Bước đơn: phiếu mới nhất so với phiếu liền trước (KHÁC phiếu) lệch >= nguong.
 *  - Xu hướng: 2–3 lần đổi giá liên tiếp cùng chiều, gộp lại >= nguong (mỗi lần có thể < nguong). */
function xuHuongGiaNhap_(ds, nguong) {
  if (ds.length < 2) return null;
  const u = ds.map(s => s.unit);
  if (!u[0] || !u[1]) return null;
  const b = (u[0] - u[1]) / u[1] * 100;
  if (Math.abs(b) >= nguong) return { loai: 'buoc', pct: b, tu: u[1], den: u[0], soPhieu: 2 };
  for (let k = 3; k >= 2; k--) { // k = số lần đổi giá liên tiếp (3 trước, rồi 2)
    if (u.length < k + 1 || !u[k]) continue;
    let tang = true, giam = true;
    for (let i = 0; i < k; i++) {
      const dlt = u[i] - u[i + 1];
      if (!(dlt > 0)) tang = false;
      if (!(dlt < 0)) giam = false;
    }
    if (!tang && !giam) continue;
    const p = (u[0] - u[k]) / u[k] * 100;
    if (Math.abs(p) >= nguong) return { loai: 'xuhuong', pct: p, tu: u[k], den: u[0], soPhieu: k + 1 };
  }
  return null;
}

function giaVonThuc_(nh) {
  const c = { p: col_(nh, 'Mã phiếu nhập'), d: col_(nh, 'Ngày nhập'), ma: col_(nh, 'Mã hàng'), ten: col_(nh, 'Tên hàng'),
    sl: col_(nh, 'Số lượng'), g: col_(nh, 'Đơn giá nhập'), tt: col_(nh, 'Thành tiền dòng'), tp: col_(nh, 'Tổng phiếu'),
    st: col_(nh, 'Trạng thái'), ncc: col_(nh, 'Tên NCC') };
  const sumLine = {}, tong = {};
  nh.rows.forEach(r => {
    if (/hủy/i.test(r[c.st])) return;
    sumLine[r[c.p]] = (sumLine[r[c.p]] || 0) + num_(r[c.tt]);
    tong[r[c.p]] = Math.max(tong[r[c.p]] || 0, num_(r[c.tp])); // tổng phiếu chỉ ghi ở 1 dòng
  });
  const byMa = {};
  nh.rows.forEach(r => {
    if (/hủy/i.test(r[c.st])) return;
    const q = num_(r[c.sl]); if (!q) return;
    const p = r[c.p];
    const ratio = sumLine[p] > 0 && tong[p] > 0 ? Math.min(1.2, tong[p] / sumLine[p]) : 1;
    (byMa[r[c.ma]] = byMa[r[c.ma]] || []).push({
      d: date_(r[c.d]), q: q, unit: num_(r[c.tt]) * ratio / q, gia: num_(r[c.g]), ncc: String(r[c.ncc] || '').trim() || '[chưa ghi nhà cung cấp]', p: p, ten: r[c.ten], ratio: ratio,
    });
  });
  Object.keys(byMa).forEach(k => byMa[k].sort((x, y) => (y.d || 0) - (x.d || 0)));
  return byMa;
}

function hang_(hh) {
  const c = { ma: col_(hh, 'Mã hàng'), ten: col_(hh, 'Tên hàng'), nhom: col_(hh, 'Nhóm hàng'), gv: col_(hh, 'Giá vốn'),
    gs: col_(hh, 'Giá sỉ'), gl: col_(hh, 'Giá bán lẻ'), ton: col_(hh, 'Tồn kho'), own: col_(hh, 'Ownbrand'), st: col_(hh, 'Trạng thái') };
  const m = {};
  hh.rows.forEach(r => {
    m[r[c.ma]] = { ma: r[c.ma], ten: String(r[c.ten]), nhom: r[c.nhom], gv: num_(r[c.gv]), gs: num_(r[c.gs]), gl: num_(r[c.gl]),
      ton: num_(r[c.ton]), own: /có/i.test(r[c.own]), dangBan: !/ngừng/i.test(r[c.st]) };
    // Hàng thuộc nhóm Tinh Bò mà tên không có chữ "tinh bò": gắn nhãn để mọi chỗ lọc tinh bò đều bỏ được
    if (/tinh\s*b[òo]/i.test(String(r[c.nhom])) && !AN.BO_QUA.test(m[r[c.ma]].ten)) m[r[c.ma]].ten += ' (tinh bò)';
  });
  return m;
}

/* Lô ở Kho 31 có tên chứa "gửi", "công ty nợ", "đăng ký gửi công ty" = hàng CÒN Ở CÔNG TY, chưa về Kho 31:
 * không tính vào tồn bán được, chỉ ghi riêng dòng "Gửi công ty" (anh An chốt 07/12/2026). Lô có số lô thật = hàng có thật. */
const LO_GUI_CTY_ = /(^|[^\p{L}\d])g[ửu]i(?![\p{L}\d])|c[ôo]ng\s*ty\s*n[ợo]/iu;
function laLoGuiCty_(soLo) { return LO_GUI_CTY_.test(String(soLo || '').normalize('NFC')); }

/** Tổng tồn các lô gửi công ty theo mã hàng, từ tab KV_LoHan. { mã: số lượng } */
function loGuiCty_(lh) {
  const out = {};
  if (!lh) return out;
  const cm = lh.idx['Mã hàng'], clo = lh.idx['Số lô'], ct = lh.idx['Tồn theo lô'];
  if (cm === undefined || clo === undefined || ct === undefined) return out;
  lh.rows.forEach(r => { const q = num_(r[ct]); if (q > 0 && laLoGuiCty_(r[clo])) out[r[cm]] = (out[r[cm]] || 0) + q; });
  return out;
}

// Cận date (anh An chốt 07/12/2026): còn dưới 6 tháng → báo để biết; dưới 90 ngày hoặc đã hết hạn → đẩy deal 🔥
const CAN_DATE_DEAL_ = 90, CAN_DATE_BIET_ = 183;

function hoaDonCols_(hd) {
  return { so: col_(hd, 'Mã hóa đơn'), ngay: col_(hd, 'Ngày bán'), mkh: col_(hd, 'Mã KH'), kh: col_(hd, 'Tên khách'),
    ma: col_(hd, 'Mã hàng'), ten: col_(hd, 'Tên hàng'), sl: col_(hd, 'Số lượng'), dg: col_(hd, 'Đơn giá'),
    tt: col_(hd, 'Thành tiền dòng'), tong: col_(hd, 'Tổng hóa đơn'), tra: col_(hd, 'Khách đã trả'), st: col_(hd, 'Trạng thái') };
}

/* ===================== 1. LỜI LỖ + ĐÚNG SAI HÔM QUA (2h50) ===================== */

function baoCaoLoiLo() { chay_('Lời lỗ hôm qua', baoCaoLoiLo_); }

function baoCaoLoiLo_() {
  const hd = tab_('KV_HoaDon'), hh = tab_('KV_HangHoa'), nh = tab_('KV_NhapHang'), dc = tab_('KV_DoiChieuGiaVon');
  const hang = hang_(hh), nhap = giaVonThuc_(nh), c = hoaDonCols_(hd);
  const T = today_(), Y = addDays_(T, -1), yk = key_(Y);
  const gvOf = ma => {
    const a = nhap[ma];
    if (a && a.length) return { v: a[0].unit, thuc: true };
    return { v: hang[ma] ? hang[ma].gv : 0, thuc: false };
  };

  const day = {}, yLines = [], firstBuy = {};
  hd.rows.forEach(r => {
    if (/hủy/i.test(r[c.st])) return;
    const d = date_(r[c.ngay]); if (!d) return;
    const k = key_(d);
    if (!firstBuy[r[c.mkh]] || k < firstBuy[r[c.mkh]]) firstBuy[r[c.mkh]] = k;
    const o = day[k] = day[k] || { von: 0, dtLine: 0, inv: {}, gvKV: 0 };
    const sl = num_(r[c.sl]), tt = num_(r[c.tt]), g = gvOf(r[c.ma]);
    o.von += g.v * sl; o.dtLine += tt;
    if (!g.thuc) o.gvKV++;
    const cu = o.inv[r[c.so]];
    o.inv[r[c.so]] = { tong: Math.max(cu ? cu.tong : 0, num_(r[c.tong])), tra: Math.max(cu ? cu.tra : 0, num_(r[c.tra])), mkh: r[c.mkh], kh: r[c.kh], line: (cu ? cu.line : 0) + tt }; // tổng HĐ chỉ ghi ở 1 dòng
    if (k === yk) yLines.push({ r: r, g: g, sl: sl, tt: tt });
  });
  const sum = k => {
    const o = day[k]; if (!o) return { dt: 0, von: 0, lai: 0, nhd: 0 };
    const dt = Object.keys(o.inv).reduce((s, x) => s + o.inv[x].tong, 0);
    return { dt: dt, von: o.von, lai: dt - o.von, nhd: Object.keys(o.inv).length, o: o };
  };

  const y = sum(yk), truoc = sum(key_(addDays_(Y, -1))), tuanTruoc = sum(key_(addDays_(Y, -7)));
  let tb7 = 0; for (let i = 1; i <= 7; i++) tb7 += sum(key_(addDays_(Y, -i))).dt; tb7 /= 7;
  let mtd = { dt: 0, lai: 0 }, mtdTruoc = { dt: 0, lai: 0 };
  for (let i = 1; i <= Y.getDate(); i++) {
    const a = sum(key_(new Date(Y.getFullYear(), Y.getMonth(), i))); mtd.dt += a.dt; mtd.lai += a.lai;
    const pm = new Date(Y.getFullYear(), Y.getMonth() - 1, i);
    if (pm.getMonth() === (Y.getMonth() + 11) % 12) { const b = sum(key_(pm)); mtdTruoc.dt += b.dt; mtdTruoc.lai += b.lai; }
  }
  const pctLai = y.dt ? y.lai / y.dt * 100 : 0;

  // Hàng lãi mỏng / lỗ hôm qua (lãi tính trên giá vốn, như cột % lãi của KiotViet)
  const mong = [], kiem = [];
  yLines.forEach(x => {
    if (!x.sl) return;
    const ma = x.r[c.ma], ten = String(x.r[c.ten]), gia = x.tt / x.sl, gv = x.g.v;
    if (!gv && /phí\s*(ship|vận chuyển)/i.test(ten)) return;
    if (!gv) { kiem.push('Mã ' + ma + ' ' + ten + ': giá vốn bằng 0, lãi hôm qua bị tính sai.'); return; }
    const lai = (gia - gv) / gv * 100;
    const nhan = lai < 0 ? 'LỖ' : lai < 5 ? 'rất mỏng' : lai < 10 ? 'mỏng' : '';
    if (nhan) mong.push({ lai: lai, s: nhan + ' ' + pct_(lai) + ': ' + ten + ' x' + x.sl + ', bán ' + money_(gia) + ', vốn ' + money_(gv) +
      (x.g.thuc ? '' : ' [giá vốn chưa gồm chiết khấu]') + ', HĐ ' + x.r[c.so] + ' – ' + x.r[c.kh] });
    const h = hang[ma];
    if (h && h.gs && gia < h.gs * 0.95 && lai >= 0) kiem.push('HĐ ' + x.r[c.so] + ': ' + ten + ' bán ' + money_(gia) + ', thấp hơn giá sỉ ' + money_(h.gs) + ' quá 5% (' + x.r[c.kh] + ').');
  });
  mong.sort((a, b) => a.lai - b.lai);

  // Đúng sai khác (bỏ dòng trùng ở cuối)
  Object.keys(hang).forEach(ma => { if (hang[ma].ton < 0) kiem.push('Tồn âm: ' + hang[ma].ten + ' (' + hang[ma].ton + ').'); });
  if (y.o) Object.keys(y.o.inv).forEach(so => { const v = y.o.inv[so]; if (!v.mkh) kiem.push('HĐ ' + so + ' không có mã khách (' + money_(v.tong) + ').'); });
  if (dc) {
    const cg = dc.idx['Ghi chú'];
    const nLech = cg === undefined ? 0 : dc.rows.filter(r => /lệch lớn/i.test(r[cg])).length;
    if (nLech) kiem.push(nLech + ' mã đang có cảnh báo giá vốn lệch lớn trong tab KV_DoiChieuGiaVon, cần sửa giá vốn để lời lỗ đúng.');
  }

  // Top
  const topHang = {}, topKh = {}, khMoi = [];
  let own = 0;
  yLines.forEach(x => {
    const ma = x.r[c.ma];
    topHang[ma] = topHang[ma] || { ten: String(x.r[c.ten]), tt: 0 }; topHang[ma].tt += x.tt;
    if (hang[ma] && hang[ma].own) own += x.tt;
    if (!AN.KHACH_BO.test(x.r[c.kh])) { topKh[x.r[c.kh]] = (topKh[x.r[c.kh]] || 0) + x.tt; }
    if (firstBuy[x.r[c.mkh]] === yk && khMoi.indexOf(x.r[c.kh]) < 0 && !AN.KHACH_BO.test(x.r[c.kh])) khMoi.push(x.r[c.kh]);
  });
  const top = Object.keys(topHang).filter(k => !AN.BO_QUA.test(topHang[k].ten)).sort((a, b) => topHang[b].tt - topHang[a].tt).slice(0, 5)
    .map(k => topHang[k].ten + ': ' + money_(topHang[k].tt));
  const topK = Object.keys(topKh).sort((a, b) => topKh[b] - topKh[a]).slice(0, 3).map(k => k + ': ' + money_(topKh[k]));

  const canhBao = [stale_(hd, 6), stale_(nh, 24)].filter(String);
  const kiemGon = kiem.filter((x, i) => kiem.indexOf(x) === i);
  const ketLuan = (y.lai >= 0 ? 'LỜI ' : 'LỖ ') + money_(Math.abs(y.lai)) + ', lãi gộp ' + pct_(pctLai) +
    (tb7 ? ', doanh thu ' + (y.dt >= tb7 ? 'cao hơn' : 'thấp hơn') + ' trung bình 7 ngày ' + pct_(Math.abs(y.dt - tb7) / tb7 * 100) : '');

  mail_('Hôm qua ' + dmy_(Y) + ' ' + (y.lai >= 0 ? 'LỜI ' : 'LỖ ') + (Math.round(Math.abs(y.lai) / 1e5) / 10).toLocaleString('en-US') + ' triệu, lãi gộp ' + pct_(pctLai) + ', ' + mong.length + ' dòng lãi mỏng, ' + kiemGon.length + ' điểm cần kiểm',
    (canhBao.length ? '⚠️ ' + canhBao.join(' ') + '\n\n' : '') + 'Kết luận: hôm qua ' + ketLuan + '.\n' +
    'Lãi tính theo giá vốn thực của phiếu nhập gần nhất (đã chia giảm giá cuối phiếu); mã chưa có phiếu nhập dùng giá vốn KiotViet. Chiết khấu ngoài phiếu (thưởng doanh số) chưa có trong dữ liệu.',
    [
      { title: '💵 LỜI LỖ HÔM QUA', lines: [
        'Doanh thu ' + money_(y.dt) + ' (' + y.nhd + ' hóa đơn)',
        'Giá vốn ' + money_(y.von) + ', lãi gộp ' + money_(y.lai) + ' (' + pct_(pctLai) + ')',
        'So hôm trước: ' + diff_(y.dt, truoc.dt) + '; so cùng thứ tuần trước: ' + diff_(y.dt, tuanTruoc.dt) + '; so trung bình 7 ngày: ' + diff_(y.dt, tb7),
        'Lũy kế tháng: doanh thu ' + money_(mtd.dt) + ' (' + diff_(mtd.dt, mtdTruoc.dt) + ' so cùng kỳ tháng trước), lãi gộp ' + money_(mtd.lai),
        'Chi phí trong ngày: [cần bổ sung sổ quỹ]',
      ] },
      { title: '🔴 HÀNG LÃI MỎNG HOẶC LỖ (dưới 10% trên giá vốn)', lines: mong.map(x => x.s), max: 15 },
      { title: '🔍 ĐIỂM CẦN KIỂM ĐÚNG SAI', lines: kiemGon, max: 15 },
      { title: '🏆 BÁN CHẠY VÀ KHÁCH', lines: top.concat(['Hàng ownbrand: ' + money_(own)], topK.map(s => 'Khách: ' + s), khMoi.length ? ['Khách mới: ' + khMoi.join(', ')] : []) },
    ]);
}

/* ===================== 2. TỒN KHO + CẬN DATE (2h30) ===================== */

function baoCaoTonKho() { chay_('Tồn kho', baoCaoTonKho_); }

function baoCaoTonKho_() {
  const hd = tab_('KV_HoaDon'), hh = tab_('KV_HangHoa'), lh = tab_('KV_LoHan'), dc = tab_('KV_DoiChieuGiaVon'), tk = tab_('KV_TonTheoKho');
  const hang = hang_(hh), c = hoaDonCols_(hd), T = today_(), gui = loGuiCty_(lh);
  const qcCK = nhomQuyCach_(hang);
  const k30 = key_(addDays_(T, -30)), k60 = key_(addDays_(T, -60));
  const ban = {}, khachMua = {};
  hd.rows.forEach(r => {
    if (/hủy/i.test(r[c.st])) return;
    const d = date_(r[c.ngay]); if (!d) return;
    const k = key_(d), ma = r[c.ma], sl = num_(r[c.sl]);
    const b = ban[ma] = ban[ma] || { q30: 0, last: 0 };
    if (k >= k30) b.q30 += sl;
    if (k > b.last) b.last = k;
    if (!AN.KHACH_BO.test(r[c.kh])) { const m = khachMua[ma] = khachMua[ma] || {}; m[r[c.kh]] = (m[r[c.kh]] || 0) + sl; }
  });

  // Tồn theo kho nếu có
  let kho = null;
  if (tk && !stale_(tk, 24)) {
    kho = {};
    const cm = tk.idx['Mã hàng'], c21 = tk.idx['Tồn kho 21'], c31 = tk.idx['Tồn kho 31'];
    // Kho 31 bán được = Kho 31 trừ lô gửi công ty
    if (cm !== undefined && c21 !== undefined && c31 !== undefined) tk.rows.forEach(r => { kho[r[cm]] = { k21: num_(r[c21]), k31: Math.max(0, num_(r[c31]) - (gui[r[cm]] || 0)) }; });
    else kho = null;
  }

  const goc_ = t => String(t).replace(/\s*\([^()]*\)\s*$/, '').trim().toLowerCase();
  const banNhom = {};
  Object.keys(hang).forEach(ma => { const b = ban[ma]; if (!b) return; const g = goc_(hang[ma].ten); banNhom[g] = Math.max(banNhom[g] || 0, b.last); });
  const daBaoNhom = {};
  const sapHet = [], daHet = [], chuyen = [], tonLau = [], guiCty = [];
  Object.keys(hang).forEach(ma => {
    const h = hang[ma]; if (!h.dangBan || AN.BO_QUA.test(h.ten)) return;
    if (AN.COMBO.test(h.ten)) return; // combo (vd Vaccine Phân Viện Kép = Dịch tả + Nhị liên) không có tồn riêng
    const b = ban[ma] || { q30: 0, last: 0 };
    const rate = b.q30 / 30;
    const g0 = gui[ma] || 0;
    if (g0 >= 0.005) guiCty.push({ g: goc_(h.ten), ton: g0, v: g0, s: h.ten + ': ' + so_(g0) + ' (còn ở công ty, chưa tính tồn bán được)' });
    const ton = kho && kho[ma] ? kho[ma].k21 : Math.max(0, h.ton - g0);
    if (rate > 0) {
      const ngay = ton / rate;
      if (ton <= 0) daHet.push({ v: b.q30, s: h.ten + ': hết' + (kho ? ' ở Kho 21' : '') + ', 30 ngày bán ' + b.q30 + (h.own ? ' (ownbrand)' : '') });
      else if (ngay < 7 && b.q30 >= 3) sapHet.push({ v: ngay, s: h.ten + ': tồn ' + so_(ton) + ', đủ bán ~' + Math.max(1, Math.round(ngay)) + ' ngày' + (h.own ? ' (ownbrand)' : '') });
      if (kho && kho[ma] && ngay < Math.max(7, ngayChuyenMuc_(rate)) && kho[ma].k31 > 0) {
        const sl = slChuyenKho_(rate, kho[ma].k31, coThung_(hang, qcCK, ma));
        chuyen.push(h.ten + ': Kho 21 còn ' + so_(ton) + ', Kho 31 còn ' + so_(kho[ma].k31) + (g0 > 0 ? ' (chưa tính ' + so_(g0) + ' gửi công ty)' : '') + ' → đề xuất chuyển ' + so_(sl));
      }
    }
    const g = goc_(h.ten);
    if (h.ton > 0 && (banNhom[g] || 0) < k60 && !daBaoNhom[g]) { daBaoNhom[g] = 1; tonLau.push({ v: h.ton * h.gv, s: h.ten + ': tồn ' + so_(h.ton) + ', vốn nằm kho ' + money_(h.ton * h.gv) + ((banNhom[g] || 0) ? '' : ', không bán trong dữ liệu đang có (cả các quy cách)') }); }
  });
  sapHet.sort((a, b) => a.v - b.v); daHet.sort((a, b) => b.v - a.v); tonLau.sort((a, b) => b.v - a.v);
  // Cùng một hàng nhiều quy cách (gói/hộp/thùng) là quy đổi của nhau: chỉ giữ dòng số lượng lớn nhất (quy cách nhỏ nhất)
  const motDong_ = (ds, khoa) => { const best = {}; ds.forEach(x => { const k = khoa(x); if (!best[k] || x.ton > best[k].ton) best[k] = x; }); return ds.filter(x => best[khoa(x)] === x); };
  const guiGon = motDong_(guiCty, x => x.g).sort((a, b) => b.v - a.v);

  // Lô cận date
  const cl = { ma: col_(lh, 'Mã hàng'), ten: col_(lh, 'Tên hàng'), lo: col_(lh, 'Số lô'), han: col_(lh, 'Hạn dùng'), ton: col_(lh, 'Tồn theo lô'), con: col_(lh, 'Còn (ngày)') };
  const canDate = [], canDate6 = [], hetHan = [];
  lh.rows.forEach(r => {
    const ton = num_(r[cl.ton]), con = num_(r[cl.con]), ten = String(r[cl.ten]);
    if (ton <= 0 || AN.BO_QUA.test(ten) || laLoGuiCty_(r[cl.lo])) return; // lô gửi công ty không nằm trong tồn bán được
    const km = khachMua[r[cl.ma]] || {};
    const goiY = Object.keys(km).sort((a, b) => km[b] - km[a]).slice(0, 3).join(', ');
    const hd_ = date_(r[cl.han]);
    const s = ten + ' – lô ' + r[cl.lo] + ', ' + so_(ton) + ' đơn vị, hạn ' + (hd_ ? Utilities.formatDate(hd_, AN.TZ, 'dd/MM/yyyy') : r[cl.han]);
    const lo = { ton: ton, k: goc_(ten) + '|' + r[cl.lo] + '|' + r[cl.han] };
    if (con < 0) hetHan.push(Object.assign(lo, { v: ton, s: s }));
    else if (con < CAN_DATE_DEAL_) canDate.push(Object.assign(lo, { v: con, s: '🔥 ' + (con <= 30 ? 'GẤP ' : '') + 'còn ' + con + ' ngày: ' + s + (goiY ? '. Mời: ' + goiY : '') }));
    else if (con < CAN_DATE_BIET_) canDate6.push(Object.assign(lo, { v: con, s: 'còn ' + con + ' ngày: ' + s }));
  });
  [canDate, canDate6, hetHan].forEach(ds => { const gon = motDong_(ds, x => x.k); ds.length = 0; gon.forEach(x => ds.push(x)); });
  canDate.sort((a, b) => a.v - b.v); canDate6.sort((a, b) => a.v - b.v); hetHan.sort((a, b) => b.v - a.v);

  const giaVon = [];
  if (dc) {
    const cg = dc.idx['Ghi chú'], ct = dc.idx['Tên hàng'], cl2 = dc.idx['Lệch (%)'];
    if (cg !== undefined) dc.rows.filter(r => /lệch lớn/i.test(r[cg])).forEach(r => giaVon.push(r[ct] + ': lệch ' + r[cl2] + '%'));
  }

  // Chuyển Kho 21 → 31: mỗi hàng tính 1 lần theo quy cách nhỏ nhất, gộp số bán mọi quy cách
  const veKho31 = [];
  if (kho) {
    const conHan6 = {};
    lh.rows.forEach(r => { if (num_(r[cl.ton]) > 0 && !laLoGuiCty_(r[cl.lo]) && num_(r[cl.con]) < CAN_DATE_BIET_ && qcCK.base[r[cl.ma]]) conHan6[qcCK.base[r[cl.ma]]] = 1; });
    Object.keys(qcCK.nhom).forEach(g => {
      const ds = qcCK.nhom[g], b = qcCK.base[ds[0]], h = hang[b];
      if (!h || !h.dangBan || AN.BO_QUA.test(h.ten) || AN.COMBO.test(h.ten) || !kho[b] || conHan6[b]) return;
      const rate = ds.reduce((t, m) => t + (ban[m] ? ban[m].q30 : 0) * (qcCK.heSo[m] || 1), 0) / 30;
      const ton21 = kho[b].k21;
      if (rate <= 0 || ton21 / rate <= VE31_NGAY_THUA_) return;
      const thung = coThung_(hang, qcCK, b), sl = slVeKho31_(rate, ton21, thung);
      if (!sl) return;
      const dvt = (h.ten.match(/\(([^()]*)\)\s*$/) || ['', 'đơn vị'])[1];
      veKho31.push({ v: sl * h.gv, s: ngan_(h.ten, 55) + ': Kho 21 còn ' + so_(ton21) + ' (đủ ~' + Math.round(ton21 / rate) + ' ngày bán) → chuyển ' +
        so_(sl) + ' ' + dvt + (thung > 1 ? ' (' + so_(sl / thung) + ' thùng)' : '') + ' về Kho 31, Kho 21 giữ ' + so_(ton21 - sl) + ' (~' + Math.round((ton21 - sl) / rate) + ' ngày)' });
    });
    veKho31.sort((a, b) => b.v - a.v);
  }

  const coViec = sapHet.length + daHet.length + chuyen.length + canDate.length + hetHan.length + veKho31.length;
  if (!coViec) return; // không có việc thì im lặng

  const canhBao = [stale_(hh, 6), stale_(lh, 6)].filter(String);
  if (!kho) canhBao.push('Tồn kho đang là TỔNG Kho 21 + Kho 31 (đã trừ lô gửi công ty) vì chưa có tab KV_TonTheoKho mới: hàng có thể đã hết ở Kho 21 mà chưa báo được; chưa đề xuất chuyển Kho 31 → Kho 21.');
  mail_('Tồn kho ' + dmy_(T) + ': ' + daHet.length + ' món hết, ' + sapHet.length + ' sắp hết, ' + canDate.length + ' lô cận date dưới 90 ngày' + (hetHan.length ? ', ' + hetHan.length + ' lô hết hạn' : ''),
    canhBao.length ? '⚠️ ' + canhBao.join('\n⚠️ ') : '',
    [
      { title: '📦 ĐÃ HẾT MÀ ĐANG BÁN CHẠY', lines: daHet.map(x => x.s) },
      { title: '📦 SẮP HẾT (dưới 7 ngày bán)', lines: sapHet.map(x => x.s) },
      { title: '🔁 ĐỀ XUẤT CHUYỂN KHO 31 → 21 (theo cách anh hay chuyển: nguyên thùng, đủ bán 5–30 ngày tùy hàng)', lines: chuyen },
      { title: '↩️ ĐỀ XUẤT CHUYỂN KHO 21 → 31 (Kho 21 để quá ' + VE31_NGAY_THUA_ + ' ngày bán; chuyển bớt cho rộng chỗ, giữ lại ~20 ngày)', lines: veKho31.map(x => x.s), max: 15 },
      { title: '🔥 CẬN DATE DƯỚI 90 NGÀY – ĐẨY DEAL', lines: canDate.map(x => x.s), max: 15 },
      { title: '⛔ LÔ ĐÃ HẾT HẠN CÒN TỒN', lines: hetHan.map(x => x.s), max: 10 },
      { title: '⏳ CẬN DATE 90 NGÀY – 6 THÁNG (để biết)', lines: canDate6.map(x => x.s), max: 10 },
      { title: '🏢 GỬI CÔNG TY (lô ghi "gửi"/"công ty nợ", không tính tồn bán được, còn lấy được)', lines: guiGon.map(x => x.s), max: 10 },
      { title: '🕒 TỒN LÂU 60+ NGÀY KHÔNG BÁN (vốn lớn nhất)', lines: tonLau.map(x => x.s), max: 10 },
      { title: '⚠️ GIÁ VỐN LỆCH LỚN', lines: giaVon, max: 8 },
      { title: '✅ VIỆC ANH CẦN LÀM', lines: ['Đặt/chuyển hàng cho mục đã hết và sắp hết', 'Đẩy lô cận date cho khách gợi ý', 'Xử lý lô hết hạn còn tồn', 'Sửa giá vốn lệch lớn trên KiotViet'] },
    ]);
}

/* ===================== 3. GIÁ VỐN THỰC + LÃI MỎNG (4h30) ===================== */

function baoCaoGiaVon() { chay_('Giá vốn và lãi mỏng', baoCaoGiaVon_); }

function baoCaoGiaVon_() {
  const nh = tab_('KV_NhapHang'), hh = tab_('KV_HangHoa'), hd = tab_('KV_HoaDon');
  const hang = hang_(hh), nhap = giaVonThuc_(nh), T = today_(), k3 = key_(addDays_(T, -3));
  const thuHai = T.getDay() === 1;

  const moi = [], tang = [], mong = [];
  Object.keys(nhap).forEach(ma => {
    const a = nhap[ma], x = a[0];
    if (!x.d || key_(x.d) < k3) return;
    const h = hang[ma], ten = h ? h.ten : String(x.ten);
    if (AN.BO_QUA.test(ten)) return;
    const lechKV = h && h.gv ? (x.unit - h.gv) / h.gv * 100 : null;
    // Chỉ báo phiếu LỆCH so với giá vốn KiotViet từ 3% trở lên (0–2,99% bỏ qua)
    if (lechKV !== null && Math.abs(lechKV) >= AN.NGUONG_LECH)
      moi.push('🔴 ' + ten + ': giá vốn thực ' + money_(x.unit) + (x.ratio < 0.999 ? ' (đã trừ giảm giá cuối phiếu ' + pct_((1 - x.ratio) * 100) + ')' : '') +
        ', KiotViet ghi ' + money_(h.gv) + ' (lệch ' + pct_(lechKV) + ')' + ' – ' + x.ncc);
    // Giá nhập đổi: so các PHIẾU KHÁC NHAU (không so trong cùng 1 phiếu); gộp xu hướng 2–3 lần đổi liên tiếp
    const xh = xuHuongGiaNhap_(theoPhieu_(a), AN.NGUONG_LECH);
    if (xh) {
      const dau = xh.pct > 0 ? '📈 TĂNG ' : '📉 GIẢM ';
      const ds = theoPhieu_(a);
      tang.push((xh.loai === 'xuhuong' ? '🔴 ' + dau + 'LIÊN TIẾP qua ' + (xh.soPhieu - 1) + ' lần nhập (gộp ' + (xh.pct > 0 ? '+' : '') + pct_(xh.pct) + '): ' : dau + (xh.pct > 0 ? '+' : '') + pct_(xh.pct) + ': ') +
        ten + ': ' + money_(xh.tu) + ' → ' + money_(xh.den) + ', ' + x.ncc +
        (ds[1] && ds[1].ncc !== x.ncc ? '; lần trước ' + ds[1].ncc : ''));
    }
    if (h && h.gs) {
      const lai = (h.gs - x.unit) / x.unit * 100;
      if (lai < 10) {
        const re = a.filter(y => y.ncc !== x.ncc).sort((p, q) => p.unit - q.unit)[0];
        mong.push({ v: lai, s: (lai < 0 ? 'LỖ ' : lai < 5 ? 'rất mỏng ' : 'mỏng ') + pct_(lai) + ': ' + ten + ', vốn thực ' + money_(x.unit) + ', giá sỉ ' + money_(h.gs) +
          '. Đề xuất: giá sỉ tối thiểu ' + money_(Math.ceil(x.unit * 1.1 / 1000) * 1000) + ' để lãi 10%' + (re && re.unit < x.unit ? '; hoặc nhập ' + re.ncc + ' (' + money_(re.unit) + ')' : '') });
      }
    }
  });
  mong.sort((a, b) => a.v - b.v);

  const top20 = [];
  if (thuHai) {
    const c = hoaDonCols_(hd), k30 = key_(addDays_(T, -30)), dt = {};
    hd.rows.forEach(r => {
      if (/hủy/i.test(r[c.st])) return;
      const d = date_(r[c.ngay]); if (!d || key_(d) < k30) return;
      dt[r[c.ma]] = (dt[r[c.ma]] || 0) + num_(r[c.tt]);
    });
    Object.keys(dt).sort((a, b) => dt[b] - dt[a]).forEach(ma => {
      if (top20.length >= 20) return;
      const h = hang[ma]; if (!h || !h.gs || AN.BO_QUA.test(h.ten)) return;
      const v = nhap[ma] && nhap[ma].length ? nhap[ma][0].unit : h.gv; if (!v) return;
      const lai = (h.gs - v) / v * 100;
      if (lai < 10) top20.push(h.ten + ': doanh thu 30 ngày ' + money_(dt[ma]) + ', lãi sỉ ' + pct_(lai) + ' (vốn ' + money_(v) + ', sỉ ' + money_(h.gs) + ')');
    });
  }

  if (!tang.length && !mong.length && !thuHai && !moi.length) return; // không có việc thì im lặng

  mail_('Giá vốn ' + dmy_(T) + ': ' + tang.length + ' mã đổi giá nhập ≥3%, ' + mong.length + ' mã lãi mỏng' + (thuHai ? ' + rà top bán chạy' : ''),
    [stale_(nh, 24)].filter(String).join('') + (stale_(nh, 24) ? '\n' : '') +
    'Giá vốn thực = thành tiền dòng, chia phần giảm giá cuối phiếu theo tỷ trọng. Chiết khấu ngoài phiếu (thưởng doanh số, chiết khấu cuối kỳ) chưa có trong dữ liệu: [cần bổ sung].',
    [
      { title: '🧾 GIÁ VỐN THỰC LỆCH ≥ 3% SO KIOTVIET (phiếu nhập 3 ngày qua)', lines: moi, max: 15 },
      { title: '📈📉 GIÁ NHẬP TĂNG / GIẢM ≥ 3% (so phiếu trước, hoặc gộp 2–3 lần liên tiếp)', lines: tang },
      { title: '🔴 LỖ HOẶC LÃI SỈ DƯỚI 10%', lines: mong.map(x => x.s) },
      { title: '📊 THỨ HAI: TOP BÁN CHẠY 30 NGÀY CÓ LÃI MỎNG', lines: top20, max: 20 },
      { title: '✅ ANH QUYẾT', lines: (tang.length || mong.length) ? ['Chỉnh giá sỉ hoặc đổi nhà cung cấp cho các mã trên (em chỉ đề xuất)'] : [] },
    ]);
}

/* =====================================================================
 * PHẦN 2 (06/12/2026): Khách giảm sản lượng, Khách quen lâu chưa mua,
 * Đặt hàng nhà cung cấp, Báo cáo tháng. Chạy lịch: caiDatLich2() một lần.
 * ===================================================================== */

const AN2 = {
  get ZALO_SHEET_ID() { return prop_('ZALO_SHEET_ID', false); }, // trống thì bỏ qua bước lọc khách đã nhắn Zalo
  NGHI_BAN: /sulfadime/i,          // anh đã nghỉ kinh doanh
  CHO_HANG_NGAY: 7,                // thời gian chờ hàng NCC mặc định [ước tính]
};

function caiDatLich2() {
  const fns = ['canhBaoDich', 'khachGiamSanLuong', 'khachLauChuaMua', 'datHangNCC', 'baoCaoThang'];
  ScriptApp.getProjectTriggers().forEach(t => {
    if (fns.indexOf(t.getHandlerFunction()) >= 0) ScriptApp.deleteTrigger(t);
  });
  // Cảnh báo dịch: anh bỏ (06/12/2026), đã xóa hàm; tên vẫn nằm trong danh sách trên để xóa lịch cũ nếu còn sót
  ScriptApp.newTrigger('khachGiamSanLuong').timeBased().onWeekDay(ScriptApp.WeekDay.THURSDAY).atHour(1).nearMinute(20).create();
  ScriptApp.newTrigger('khachLauChuaMua').timeBased().atHour(3).nearMinute(15).everyDays(1).create();
  ScriptApp.newTrigger('datHangNCC').timeBased().onWeekDay(ScriptApp.WeekDay.SATURDAY).atHour(1).nearMinute(40).create();
  ScriptApp.newTrigger('baoCaoThang').timeBased().onMonthDay(1).atHour(4).nearMinute(15).create();
}

/* ---------- hàm chung phần 2 ---------- */

function goc2_(t) { return String(t).replace(/\s*\([^()]*\)\s*$/, '').trim().toLowerCase(); }
function laCombo_(h) { return AN.COMBO.test(h.ten) || /combo/i.test(String(h.nhom || '')); }
function boQuaHang_(h) {
  return !h || AN.BO_QUA.test(h.ten) || AN2.NGHI_BAN.test(h.ten) || laCombo_(h) || /phí\s*(ship|vận chuyển)/i.test(h.ten) ||
    /khuyến mãi|quà tặng|hàng note|dịch vụ|bia nước ngọt/i.test(String(h.nhom || ''));
}
function khachHop_(mkh, ten) { return !!mkh && !AN.KHACH_BO.test(String(ten || '')); }
function median_(a) {
  if (!a.length) return 0;
  const s = a.slice().sort((x, y) => x - y), m = Math.floor(s.length / 2);
  return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2;
}
function k2d_(k) { return new Date(Math.floor(k / 10000), Math.floor(k / 100) % 100 - 1, k % 100); }
function soNgay_(k1, k2) { return Math.round((k2d_(k2) - k2d_(k1)) / 864e5); }
function sdt_(s) { s = String(s || '').replace(/\D/g, ''); return s.length === 9 ? '0' + s : s; }
function ngan_(t, n) { t = String(t); return t.length > (n || 40) ? t.slice(0, (n || 40) - 1) + '…' : t; }

function hdRows_(hd) {
  const c = hoaDonCols_(hd), out = [];
  hd.rows.forEach(r => {
    if (/hủy/i.test(r[c.st])) return;
    const d = date_(r[c.ngay]); if (!d) return;
    out.push({ k: key_(d), so: String(r[c.so]), mkh: String(r[c.mkh] || ''), kh: String(r[c.kh] || ''), ma: r[c.ma],
      ten: String(r[c.ten]), sl: num_(r[c.sl]), tt: num_(r[c.tt]), tong: num_(r[c.tong]) });
  });
  return out;
}

function khachInfo_() {
  const t = tab_('KV_KhachHang'), m = {};
  if (!t) return m;
  const cm = col_(t, 'Mã KH'), cn = col_(t, 'Tên khách'), cp = col_(t, 'Điện thoại'), ckv = col_(t, 'Khu vực');
  t.rows.forEach(r => {
    m[String(r[cm])] = { ten: String(r[cn]), dt: sdt_(r[cp]), kv: String(r[ckv] || '').replace(/^Đắk Lắk - /, '').replace(/^Tỉnh /, '') || 'chưa rõ khu vực' };
  });
  return m;
}

function congNo_() {
  const t = tab_('KV_CongNoKH'), m = {};
  if (!t) return m;
  const cm = col_(t, 'Mã KH'), cn = col_(t, 'Nợ hiện tại (KiotViet)'), cq = col_(t, 'Quá hạn (ngày)'), ct = col_(t, 'Tên khách');
  t.rows.forEach(r => { m[String(r[cm])] = { no: num_(r[cn]), qua: num_(r[cq]), ten: String(r[ct]) }; });
  return m;
}

/** Nhóm các quy cách của cùng một hàng (gói/hộp/thùng) và hệ số quy đổi về quy cách nhỏ nhất theo giá vốn. */
/* ---------- Chuyển Kho 31 → 21: học từ phiếu chuyển năm 2026 của anh An (1.915 phiếu, 01–12/2026) ----------
 * Lần chuyển thường đủ bán: hàng bán nhanh (≥ 10/ngày) ~5 ngày, khá (3–10) ~10 ngày, chậm (1–3) ~14 ngày,
 * rất chậm (< 1) ~30 ngày. Hàng có thùng/bao/xô thì chuyển NGUYÊN THÙNG (ít nhất 1); hàng lẻ chuyển số chẵn
 * (bội 5, trên 60 thì bội 10, trên 200 thì bội 50). Kho 31 còn lại dưới nửa lần chuyển thì chuyển hết.
 * Đối chiếu cả năm 2026 (1.380 phiếu 31 → 21, 5.050 dòng): 66% đề xuất nằm trong khoảng 0,5–2 lần số anh thật sự chuyển
 * (công thức cũ 37 ngày: 27%, và 69% lần đề xuất gấp hơn 2 lần). */
function ngayChuyenMuc_(rate) { return rate >= 10 ? 5 : rate >= 3 ? 10 : rate >= 1 ? 14 : 30; }

/** Cỡ thùng tính theo đơn vị của mã `ma` (vd mã gói 1kg, thùng 20 gói → 20; mã là thùng → 1; không có thùng → 0). */
function coThung_(hang, qc, ma) {
  const ds = qc.nhom[goc2_(hang[ma].ten)] || [ma];
  let t = 0;
  ds.forEach(m => { if (/\((thùng|bao|xô|kiện|lốc)/i.test(hang[m].ten)) t = Math.max(t, qc.heSo[m] || 1); });
  return t ? t / (qc.heSo[ma] || 1) : 0;
}

/** Số lượng đề xuất chuyển Kho 31 → 21 (theo đơn vị của mã đang xét). */
function slChuyenKho_(rate, ton31, thung) {
  const can = rate * ngayChuyenMuc_(rate);
  let sl;
  if (thung > 1) sl = Math.max(1, Math.round(can / thung + 0.25)) * thung;
  else if (thung === 1) sl = Math.max(1, Math.round(can + 0.25));
  else { const b = can <= 60 ? 5 : can <= 200 ? 10 : 50; sl = Math.max(b, Math.ceil(can / b) * b); }
  if (sl >= ton31 || ton31 - sl < sl / 2) sl = ton31; // Kho 31 còn ít: dọn hết sang như anh hay làm
  return sl;
}

/* ---------- Chuyển Kho 21 → 31: Kho 21 để quá nhiều thì chuyển bớt về Kho 31 cho rộng chỗ ----------
 * Học từ phiếu chuyển 21 → 31 năm 2026 của anh An (535 phiếu, 1.644 dòng; ước tính lại tồn Kho 21 lúc chuyển được 138 dòng):
 * anh chuyển khi Kho 21 đủ bán từ khoảng 22 ngày (trung vị 33, 1/4 trên 62), chuyển xong Kho 21 còn đủ bán khoảng 17 ngày.
 * Mức 45 ngày giữ danh sách ngắn, chỉ hàng để thừa rõ ràng; muốn đề xuất sát cách anh hơn thì hạ VE31_NGAY_THUA_.
 * Không đề xuất hàng có lô còn hạn dưới 6 tháng (để Kho 21 bán trước) và hàng 30 ngày không bán (xem mục Tồn lâu). */
const VE31_NGAY_THUA_ = 45;
function giuLaiKho21_(rate) { return rate * Math.max(20, ngayChuyenMuc_(rate) + 7); }

/** Số lượng đề xuất chuyển Kho 21 → 31 (làm tròn XUỐNG nguyên thùng / số chẵn, để Kho 21 không thiếu). 0 = không chuyển. */
function slVeKho31_(rate, ton21, thung) {
  let sl = ton21 - giuLaiKho21_(rate);
  if (sl <= 0) return 0;
  if (thung > 1) sl = Math.floor(sl / thung) * thung;
  else if (thung === 1) sl = Math.floor(sl);
  else { const b = sl <= 60 ? 5 : sl <= 200 ? 10 : 50; sl = Math.floor(sl / b) * b; }
  return sl > 0 ? sl : 0;
}

function nhomQuyCach_(hang) {
  const nhom = {};
  Object.keys(hang).forEach(ma => { const g = goc2_(hang[ma].ten); (nhom[g] = nhom[g] || []).push(ma); });
  const base = {}, heSo = {};
  Object.keys(nhom).forEach(g => {
    const ds = nhom[g].filter(ma => hang[ma].gv > 0);
    const b = ds.length ? ds.sort((x, y) => hang[x].gv - hang[y].gv)[0] : nhom[g][0];
    nhom[g].forEach(ma => {
      base[ma] = b;
      let f = hang[ma].gv > 0 && hang[b].gv > 0 ? hang[ma].gv / hang[b].gv : 1;
      f = f >= 1.5 ? Math.round(f) : 1;
      heSo[ma] = f;
    });
  });
  return { nhom: nhom, base: base, heSo: heSo };
}

/* =====================================================================
 * 2. KHÁCH GIẢM SẢN LƯỢNG (thứ Năm ~1h20)
 * ===================================================================== */

function khachGiamSanLuong() { chay_('Khách giảm sản lượng', khachGiamSanLuong_); }

function khachGiamSanLuong_() {
  const hd = tab_('KV_HoaDon'), hh = tab_('KV_HangHoa');
  const hang = hang_(hh), rows = hdRows_(hd), kh = khachInfo_(), no = congNo_();
  const T = today_(), kT = key_(T), k30 = key_(addDays_(T, -30)), k120 = key_(addDays_(T, -120)), k45 = key_(addDays_(T, -45)), k180 = key_(addDays_(T, -180));
  const K = {};
  rows.forEach(x => {
    if (x.k < k180 || x.k >= kT || !khachHop_(x.mkh, x.kh)) return;
    const o = K[x.mkh] = K[x.mkh] || { ten: x.kh, inv: {}, ngay: {}, dt30: 0, dtTruoc: 0, nhomCu: {}, nhomMoi: {}, first: x.k };
    o.inv[x.so] = 1; o.ngay[x.k] = 1; if (x.k < o.first) o.first = x.k;
    if (x.k >= k30) o.dt30 += x.tt; else if (x.k >= k120) o.dtTruoc += x.tt;
    const h = hang[x.ma]; if (!h || AN.BO_QUA.test(h.ten)) return;
    const nh = String(h.nhom || 'khác');
    if (x.k >= k45) o.nhomMoi[nh] = 1;
    else { const n = o.nhomCu[nh] = o.nhomCu[nh] || { ngay: {}, tt: 0 }; n.ngay[x.k] = 1; n.tt += x.tt; }
  });

  const ds = [];
  Object.keys(K).forEach(mkh => {
    const o = K[mkh];
    if (Object.keys(o.inv).length < 4) return;              // chỉ khách mua đều
    if (soNgay_(o.first, kT) < 90) return;                   // bỏ khách mới
    const ngay = Object.keys(o.ngay).map(Number).sort((a, b) => a - b);
    const gaps = []; for (let i = 1; i < ngay.length; i++) gaps.push(soNgay_(ngay[i - 1], ngay[i]));
    const chuKy = median_(gaps), last = ngay[ngay.length - 1], chua = soNgay_(last, kT);
    const tb = o.dtTruoc / 3, giam = tb > 0 ? (1 - o.dt30 / tb) * 100 : 0;
    let muc = '';
    if (tb < 2e6) return;                                     // bỏ khách nhỏ (dưới 2 triệu/tháng)
    if (chuKy > 0 && chua > 2 * chuKy && chua >= 21) muc = 'NGƯNG MUA';
    else if (giam >= 40) muc = 'GIẢM MẠNH';
    else if (giam >= 25) muc = 'GIẢM';
    const boNhom = Object.keys(o.nhomCu).filter(n => Object.keys(o.nhomCu[n].ngay).length >= 3 && !o.nhomMoi[n])
      .sort((a, b) => o.nhomCu[b].tt - o.nhomCu[a].tt).slice(0, 3);
    if (!muc && !boNhom.length) return;
    if (!muc && tb < 3e6) return; // chỉ bỏ nhóm hàng mà khách nhỏ thì bỏ qua
    const mat = Math.max(0, tb - o.dt30);
    if (muc && mat < 1e6) return;                             // mất dưới 1 triệu/tháng thì không báo
    const i = kh[mkh] || {}, n = no[mkh] || {};
    ds.push({ muc: muc || 'BỎ NHÓM HÀNG', mat: mat, s: (i.ten || o.ten) + (i.kv ? ' (' + i.kv + ')' : '') + (i.dt ? ' – ' + i.dt : '') +
      ': trước TB ' + money_(tb) + '/tháng, 30 ngày qua ' + money_(o.dt30) + (tb > 0 ? ' (' + (giam >= 0 ? '-' : '+') + pct_(Math.abs(giam)) + ')' : '') +
      ', mua lần cuối ' + Utilities.formatDate(k2d_(last), AN.TZ, 'dd/MM') + ' (' + chua + ' ngày, thường ' + Math.round(chuKy) + ' ngày/lần)' +
      (boNhom.length ? ', bỏ mua: ' + boNhom.join(', ') : '') + (n.no > 0 ? ', nợ ' + money_(n.no) + (n.qua > 0 ? ' quá hạn ' + n.qua + ' ngày' : '') : '') +
      '. Gợi ý hỏi: "Dạo này đàn bên mình thế nào ạ? Lâu rồi em chưa thấy mình lấy ' + (boNhom[0] ? boNhom[0].toLowerCase() : 'hàng') + ', bên em đang có sẵn, cần gì mình nhắn em nhé."' });
  });
  if (!ds.length) return;

  ds.sort((a, b) => b.mat - a.mat);
  const giamDs = ds.filter(x => x.muc !== 'BỎ NHÓM HÀNG'), boDs = ds.filter(x => x.muc === 'BỎ NHÓM HÀNG');
  if (!giamDs.length && !boDs.length) return;
  const tong = giamDs.reduce((s, x) => s + x.mat, 0), dem = m => ds.filter(x => x.muc === m).length;
  const TOI_DA = { 'NGƯNG MUA': 8, 'GIẢM MẠNH': 10, 'GIẢM': 6, 'BỎ NHÓM HÀNG': 5 };
  const lines = m => ds.filter(x => x.muc === m).slice(0, TOI_DA[m]).map(x => x.s)
    .concat(dem(m) > TOI_DA[m] ? ['… và ' + (dem(m) - TOI_DA[m]) + ' khách nhỏ hơn'] : []);
  const lon = (giamDs[0] || boDs[0]).s.split(' (')[0].split(':')[0];
  mail_('Khách giảm sản lượng ' + dmy_(T) + ': ' + giamDs.length + ' khách giảm (' + dem('NGƯNG MUA') + ' ngưng), hụt khoảng ' + money_(tong) + '/tháng, lớn nhất ' + lon,
    'Tổng hụt chỉ cộng khách ngưng/giảm ≥ 25% (khách từ 2 triệu/tháng, hụt từ 1 triệu); ' + boDs.length + ' khách chỉ bỏ nhóm hàng không cộng vào. Chỉ xét khách mua đều (≥ 4 hóa đơn trong 180 ngày, đã mua ≥ 90 ngày). So doanh số 30 ngày gần nhất với trung bình 30 ngày của 90 ngày trước đó. Chỉ đề xuất, anh tự liên hệ.',
    [
      { title: '🔴 NGƯNG MUA (quá 2 lần chu kỳ mua thường lệ)', lines: lines('NGƯNG MUA') },
      { title: '🟠 GIẢM MẠNH (≥ 40%)', lines: lines('GIẢM MẠNH') },
      { title: '🟡 GIẢM (25–40%)', lines: lines('GIẢM') },
      { title: '🔄 BỎ NHÓM HÀNG (45 ngày nay không mua nhóm trước đây mua đều)', lines: lines('BỎ NHÓM HÀNG') },
    ]);
}

/* =====================================================================
 * 3. KHÁCH QUEN LÂU CHƯA MUA (thứ Hai–thứ Bảy ~3h15)
 * ===================================================================== */

function khachLauChuaMua() { chay_('Khách quen lâu chưa mua', khachLauChuaMua_); }

function khachLauChuaMua_(epChay) {
  const T = today_(); if (T.getDay() === 0 && !epChay) return; // Chủ nhật nghỉ
  const hd = tab_('KV_HoaDon'), hh = tab_('KV_HangHoa');
  const hang = hang_(hh), rows = hdRows_(hd), kh = khachInfo_(), no = congNo_();
  const kT = key_(T), k180 = key_(addDays_(T, -180)), k7 = key_(addDays_(T, -7));

  // Khách đã được nhắn/gọi trong 7 ngày qua
  const daLienHe = {};
  try {
    const zs = AN2.ZALO_SHEET_ID ? SpreadsheetApp.openById(AN2.ZALO_SHEET_ID).getSheetByName('DanhSachGui') : null;
    if (zs) zs.getDataRange().getValues().slice(1).forEach(r => { const d = date_(r[0]); if (d && key_(d) >= k7 && r[2]) daLienHe[String(r[2])] = 1; });
  } catch (e) { /* không đọc được sheet Zalo thì bỏ qua */ }
  const sv = ss_().getSheetByName('Sổ việc');
  const soViec = [];
  if (sv) sv.getDataRange().getValues().slice(1).forEach(r => { const d = date_(r[1]); if (d && key_(d) >= k7) soViec.push(String(r[3] || '') + ' ' + String(r[2] || '')); });

  const K = {};
  rows.forEach(x => {
    if (x.k < k180 || x.k >= kT || !khachHop_(x.mkh, x.kh)) return;
    const o = K[x.mkh] = K[x.mkh] || { ten: x.kh, ngay: {}, dt: 0, hang: {}, last: 0 };
    o.ngay[x.k] = 1; o.dt += x.tt; if (x.k > o.last) o.last = x.k;
    const h = hang[x.ma]; if (!h || boQuaHang_(h)) return;
    const m = o.hang[x.ma] = o.hang[x.ma] || { ngay: {} }; m.ngay[x.k] = 1;
  });

  const ds = [];
  Object.keys(K).forEach(mkh => {
    const o = K[mkh], lan = Object.keys(o.ngay).length, chua = soNgay_(o.last, kT);
    if (lan < 5 || chua < 20 || chua > 45) return;
    const ten = (kh[mkh] || {}).ten || o.ten;
    if (daLienHe[mkh] || soViec.some(s => s.indexOf(mkh) >= 0 || s.indexOf(ten) >= 0)) return;
    const hayMua = Object.keys(o.hang).filter(ma => hang[ma] && hang[ma].ton > 0)
      .sort((a, b) => Object.keys(o.hang[b].ngay).length - Object.keys(o.hang[a].ngay).length).slice(0, 5)
      .map(ma => ngan_(hang[ma].ten, 35) + ' (' + Object.keys(o.hang[ma].ngay).length + ' lần)');
    ds.push({ dt: o.dt, mkh: mkh, ten: ten, chua: chua, lan: lan, hayMua: hayMua });
  });
  if (ds.length < 3) return;

  ds.sort((a, b) => b.dt - a.dt);
  const top = ds.slice(0, 10);
  const dsKhach = [], moDau = [], coNo = [];
  top.forEach(x => {
    const i = kh[x.mkh] || {}, n = no[x.mkh] || {};
    dsKhach.push(x.ten + (i.kv ? ' (' + i.kv + ')' : '') + (i.dt ? ' – ' + i.dt : '') + ': ' + x.chua + ' ngày chưa mua, ' + x.lan + ' lần mua/6 tháng, doanh số 6 tháng ' + money_(x.dt) +
      (x.hayMua.length ? '. Hay lấy (còn hàng): ' + x.hayMua.join(', ') : ''));
    moDau.push(x.ten + ': "Dạo này bên mình chăn nuôi thế nào ạ? Gần ' + x.chua + ' ngày chưa thấy mình lấy hàng, mấy món mình hay dùng bên em vẫn có sẵn."');
    if (n.no > 0) coNo.push(x.ten + ': nợ ' + money_(n.no) + (n.qua > 0 ? ', quá hạn ' + n.qua + ' ngày' : '') + ' – anh cân nhắc trước khi gọi mời mua');
  });
  mail_('Khách quen lâu chưa mua ' + dmy_(T) + ': ' + top.length + ' khách nên gọi', 
    'Khách mua ≥ 5 lần trong 6 tháng, 20–45 ngày chưa mua, chưa được nhắn/gọi trong 7 ngày qua (theo DanhSachGui và Sổ việc). Xếp theo doanh số 6 tháng.',
    [
      { title: '👥 DANH SÁCH', lines: dsKhach },
      { title: '📞 GỢI Ý MỞ ĐẦU', lines: moDau },
      { title: '⚠️ KHÁCH ĐANG CÓ NỢ', lines: coNo },
    ]);
}

/* =====================================================================
 * 4. ĐỀ XUẤT ĐẶT HÀNG NHÀ CUNG CẤP (thứ Bảy ~1h40)
 * ===================================================================== */

function datHangNCC() { chay_('Đặt hàng nhà cung cấp', datHangNCC_); }

/** Tồn theo kho từ tab KV_TonTheoKho (dự án đồng bộ KiotViet ghi). Trả { ma: {mã: {k21, k31}} } hoặc { loi: '...' }.
 *  Tồn KiotViet của các đơn vị tính cùng một hàng là quy đổi của nhau, nên chỉ đọc theo mã, không cộng các quy cách. */
function tonTheoKho_() {
  const tk = tab_('KV_TonTheoKho');
  if (!tk) return { loi: 'Chưa có tab KV_TonTheoKho' };
  const cu = stale_(tk, 24); if (cu) return { loi: cu };
  const cm = tk.idx['Mã hàng'], c21 = tk.idx['Tồn kho 21'], c31 = tk.idx['Tồn kho 31'];
  if (cm === undefined || c21 === undefined || c31 === undefined) return { loi: 'Tab KV_TonTheoKho thiếu cột Mã hàng / Tồn kho 21 / Tồn kho 31' };
  const ma = {};
  tk.rows.forEach(r => { ma[r[cm]] = { k21: num_(r[c21]), k31: num_(r[c31]) }; });
  return { ma: ma };
}

function datHangNCC_() {
  const hd = tab_('KV_HoaDon'), hh = tab_('KV_HangHoa'), nh = tab_('KV_NhapHang'), lh = tab_('KV_LoHan');
  const hang = hang_(hh), rows = hdRows_(hd), nhap = giaVonThuc_(nh), qc = nhomQuyCach_(hang), tk = tonTheoKho_(), coKho = !!tk.ma, gui = loGuiCty_(lh);
  const T = today_(), kT = key_(T), k30 = key_(addDays_(T, -30)), k60 = key_(addDays_(T, -60));
  const nguong = AN2.CHO_HANG_NGAY + 7;

  // Bán ra quy về quy cách nhỏ nhất của nhóm
  const ban = {};
  rows.forEach(x => {
    if (x.k < k60 || x.k >= kT) return;
    const h = hang[x.ma]; if (!h) return;
    const b = qc.base[x.ma], q = x.sl * (qc.heSo[x.ma] || 1);
    const o = ban[b] = ban[b] || { q30: 0, qTruoc: 0 };
    if (x.k >= k30) o.q30 += q; else o.qTruoc += q;
  });
  // Lô cận hạn < 90 ngày theo nhóm
  const canHan = {};
  const cl = { ma: col_(lh, 'Mã hàng'), lo: col_(lh, 'Số lô'), ton: col_(lh, 'Tồn theo lô'), con: col_(lh, 'Còn (ngày)') };
  lh.rows.forEach(r => { if (num_(r[cl.ton]) > 0 && !laLoGuiCty_(r[cl.lo]) && num_(r[cl.con]) >= 0 && num_(r[cl.con]) < CAN_DATE_DEAL_ && qc.base[r[cl.ma]]) canHan[qc.base[r[cl.ma]]] = num_(r[cl.con]); });

  const slNhap = {}, cMaN = col_(nh, 'Mã hàng'), cSlN = col_(nh, 'Số lượng');
  nh.rows.forEach(r => { const q = num_(r[cSlN]); if (q > 0) (slNhap[r[cMaN]] = slNhap[r[cMaN]] || []).push(q); });
  const datTheoNCC = {}, tang = [], khongDat = [], chuyen = [];
  let nGap = 0, nChuyenGap = 0;
  Object.keys(ban).forEach(b => {
    const h = hang[b]; if (boQuaHang_(h) || !h.dangBan) return;
    const o = ban[b], rate = (2 * o.q30 / 30 + o.qTruoc / 30) / 3;
    if (rate <= 0) return;
    if (o.qTruoc >= 5 && o.q30 >= 1.5 * o.qTruoc && o.q30 >= 20) tang.push({ v: o.q30 / o.qTruoc, s: ngan_(h.ten, 50) + ': 30 ngày gần ' + so_(o.q30) + ', 30 ngày trước ' + so_(o.qTruoc) + ' (x' + so_(o.q30 / o.qTruoc) + ')' });

    // Tồn: có tab theo kho thì Kho 21 là kho bán, Kho 31 (kế hoạch, gửi công ty) là hàng dự trữ
    // Lô gửi công ty (ghi "gửi", "công ty nợ") nằm ở Kho 31 trên KiotViet nhưng hàng còn ở công ty: không tính tồn bán được
    const k = coKho ? tk.ma[b] : null, g0 = gui[b] || 0;
    const ton21 = Math.max(0, k ? k.k21 : h.ton - g0), ton31 = k ? Math.max(0, k.k31 - g0) : 0;
    const ghiGui = g0 > 0 ? '; gửi công ty ' + so_(g0) + ' (chưa tính)' : '';
    const ngay21 = ton21 / rate, ngayTong = (ton21 + ton31) / rate;
    const dvt = (h.ten.match(/\(([^()]*)\)\s*$/) || ['', 'đơn vị'])[1];

    // 1) Kho 21 thiếu mà Kho 31 còn: đề xuất chuyển trước
    if (ton31 > 0 && ngay21 < nguong) {
      const sl = slChuyenKho_(rate, ton31, coThung_(hang, qc, b));
      const gapC = ngay21 < 7; if (gapC) nChuyenGap++;
      chuyen.push({ v: ngay21, s: (gapC ? 'GẤP ' : '') + ngan_(h.ten, 50) + ': Kho 21 còn ' + so_(ton21) + ' (đủ ~' + Math.floor(ngay21) + ' ngày), Kho 31 còn ' + so_(ton31) +
        ' → chuyển ' + so_(sl) + ' ' + dvt + (sl < ton31 ? '' : ' (hết Kho 31)') + ghiGui });
    }

    // 2) Tính cả Kho 31 mà vẫn thiếu thì mới đặt nhà cung cấp
    if (ngayTong >= nguong) return;
    if (canHan[b] !== undefined) { khongDat.push(ngan_(h.ten, 50) + ': còn lô cận hạn ' + canHan[b] + ' ngày, đẩy lô này trước'); return; }
    const canBase = Math.ceil(rate * (AN2.CHO_HANG_NGAY + 7) - ton21 - ton31); if (canBase <= 0) return;

    // Quy cách nhập: mã trong nhóm được nhập nhiều lần nhất
    const g = goc2_(h.ten), maNhom = qc.nhom[g] || [b];
    const u = maNhom.filter(ma => nhap[ma] && nhap[ma].length).sort((p, q) => nhap[q].length - nhap[p].length)[0];
    if (!u) { khongDat.push(ngan_(h.ten, 50) + ': cần khoảng ' + canBase + ' ' + dvt + ' nhưng chưa có lịch sử nhập [cần bổ sung nhà cung cấp]'); return; }
    const fu = qc.heSo[u] || 1;
    let sl = Math.ceil(canBase / fu);
    const dem = {};
    (slNhap[u] || []).forEach(q => { dem[q] = (dem[q] || 0) + 1; });
    const lot = Number(Object.keys(dem).sort((p, q) => dem[q] - dem[p])[0] || 0);
    if (lot > 0 && lot <= sl * 2) sl = Math.ceil(sl / lot) * lot;
    const moi = nhap[u][0];
    const reNhat = {}; nhap[u].forEach(y => { if (!reNhat[y.ncc] || y.d > reNhat[y.ncc].d) reNhat[y.ncc] = y; });
    const re = Object.keys(reNhat).map(k2 => reNhat[k2]).sort((p, q) => p.unit - q.unit)[0];
    const gap = ngayTong < 7;
    if (gap) nGap++;
    const tien = sl * moi.unit;
    const duBan = 'đủ bán ~' + Math.floor(ngayTong) + ' ngày' + (ton31 > 0 ? ' (đã tính cả Kho 31)' : '') + ghiGui;
    const s = !gap ? ngan_(hang[u].ten, 45) + ': ' + so_(sl) + ' × ' + money_(moi.unit) + ', ' + duBan : 'GẤP ' + ngan_(hang[u].ten, 55) + ': đặt ' + so_(sl) + (lot > 1 ? ' (quy cách nhập thường ' + so_(lot) + ')' : '') +
      ' × ' + money_(moi.unit) + ' = ' + money_(tien) + '. Tồn ' + duBan +
      (re && re.ncc !== moi.ncc && re.unit < moi.unit * 0.98 ? '. Rẻ hơn: ' + re.ncc + ' ' + money_(re.unit) + ' (chênh ' + pct_((moi.unit - re.unit) / moi.unit * 100) + ')' : '');
    const n = datTheoNCC[moi.ncc] = datTheoNCC[moi.ncc] || { tien: 0, ds: [], gap: 0 };
    n.tien += tien; n.ds.push({ gap: gap, s: s, tien: tien }); if (gap) { n.gap++; n.tienGap = (n.tienGap || 0) + tien; }
  });
  const nccs = Object.keys(datTheoNCC);
  if (!nccs.length && !chuyen.length) return;

  nccs.sort((a, b) => datTheoNCC[b].gap - datTheoNCC[a].gap || datTheoNCC[b].tien - datTheoNCC[a].tien);
  const tong = nccs.reduce((s, k) => s + datTheoNCC[k].tien, 0), soMa = nccs.reduce((s, k) => s + datTheoNCC[k].ds.length, 0);
  // Chỉ liệt kê chi tiết mã GẤP (tồn đủ bán < 7 ngày); mã chưa gấp gom 1 dòng mỗi nhà cung cấp
  const tienGap = nccs.reduce((s, k) => s + (datTheoNCC[k].tienGap || 0), 0);
  const sec = [];
  if (chuyen.length) sec.push({ title: '🔁 CHUYỂN KHO 31 (kế hoạch) → KHO 21 TÔ HIỆU – ' + chuyen.length + ' mã' + (nChuyenGap ? ', ' + nChuyenGap + ' mã GẤP' : ''),
    lines: chuyen.sort((a, b) => a.v - b.v).map(x => x.s), max: 20 });
  nccs.filter(k => datTheoNCC[k].gap).forEach(k => {
    const n = datTheoNCC[k], con = n.ds.filter(x => !x.gap);
    sec.push({ title: '🏭 ' + k + ' – ' + n.gap + ' mã gấp, ' + money_(n.tienGap) + (con.length ? ' (thêm ' + con.length + ' mã chưa gấp ' + money_(con.reduce((s, x) => s + x.tien, 0)) + ' nếu muốn gộp đơn)' : ''),
      lines: n.ds.filter(x => x.gap).sort((a, b) => b.tien - a.tien).map(x => x.s.replace(/^GẤP /, '')), max: 15 });
  });
  const chuaGap = nccs.filter(k => !datTheoNCC[k].gap).sort((a, b) => datTheoNCC[b].tien - datTheoNCC[a].tien)
    .map(k => k + ': ' + datTheoNCC[k].ds.length + ' mã, ' + money_(datTheoNCC[k].tien));
  if (chuaGap.length) sec.push({ title: '🕒 NHÀ CUNG CẤP CHƯA GẤP (tồn còn 7–14 ngày, đặt tuần sau cũng được)', lines: chuaGap });
  const ghiKho = coKho
    ? 'Tồn: Kho 21 (Kho 21 Tô Hiệu) là kho bán; Kho 31 (Kho kế hoạch, gửi công ty) được tính trước khi đặt mới. Kho 21 thiếu mà Kho 31 còn thì đề xuất chuyển trước, chỉ đặt nhà cung cấp phần còn thiếu. Lô ghi "gửi", "công ty nợ", "đăng ký gửi công ty" là hàng còn ở công ty: không tính tồn, ghi riêng "gửi công ty".'
    : '⚠️ ' + tk.loi + ' → tồn đang là TỔNG Kho 21 + Kho 31 (đã trừ lô gửi công ty), chưa đề xuất chuyển Kho 31 → Kho 21; anh xem Kho 31 trước khi đặt.';
  mail_('Đặt hàng NCC tuần ' + dmy_(T) + ': ' + (chuyen.length ? chuyen.length + ' mã chuyển kho, ' : '') + nGap + ' mã đặt gấp khoảng ' + money_(tienGap) + ' (cả tuần ' + soMa + ' mã, ' + money_(tong) + ')',
    'Nhịp bán = trung bình có trọng số (30 ngày gần x2, 30 ngày trước x1), gói/hộp/thùng cùng hàng đã quy đổi chung. Đặt khi tồn đủ bán dưới ' + nguong +
    ' ngày (chờ hàng ' + AN2.CHO_HANG_NGAY + ' ngày [ước tính] + 7 ngày); số lượng = đủ bán 7 ngày sau khi hàng về, trừ tồn. Giá = giá thực phiếu nhập gần nhất.' +
    '\n' + ghiKho +
    '\nChỉ đề xuất: không tạo phiếu, không nhắn nhà cung cấp. Anh duyệt nhà nào thì nhắn em "soạn tin đặt hàng NCC X".',
    sec.concat([
      { title: '💵 TỔNG TIỀN DỰ KIẾN', lines: nccs.length ? ['Mã gấp: ' + money_(tienGap) + ' cho ' + nGap + ' mã', 'Tất cả: ' + money_(tong) + ' cho ' + soMa + ' mã, ' + nccs.length + ' nhà cung cấp (đủ bán 7 ngày sau khi hàng về)'] : ['Tuần này chỉ cần chuyển kho, chưa cần đặt nhà cung cấp'] },
      { title: '📈 NHỊP BÁN TĂNG MẠNH (≥ 1,5 lần, có thể do mùa bệnh)', lines: tang.sort((a, b) => b.v - a.v).map(x => x.s), max: 10 },
      { title: '⛔ KHÔNG NÊN ĐẶT THÊM / CẦN BỔ SUNG', lines: khongDat, max: 15 },
    ]));
}

/* =====================================================================
 * 5. BÁO CÁO THÁNG GỬI KẾ TOÁN (ngày 1 ~4h15)
 * ===================================================================== */

function baoCaoThang() { chay_('Báo cáo tháng', baoCaoThang_); }

function baoCaoThang_() {
  const hd = tab_('KV_HoaDon'), hh = tab_('KV_HangHoa'), nh = tab_('KV_NhapHang'), lh = tab_('KV_LoHan'), dc = tab_('KV_DoiChieuGiaVon');
  const hang = hang_(hh), rows = hdRows_(hd), nhap = giaVonThuc_(nh), no = congNo_(), qc = nhomQuyCach_(hang);
  const T = today_(), dau = new Date(T.getFullYear(), T.getMonth() - 1, 1), cuoi = new Date(T.getFullYear(), T.getMonth(), 0);
  const thang = Utilities.formatDate(dau, AN.TZ, 'MM/yyyy');
  const ky = d => ({ a: key_(new Date(d.getFullYear(), d.getMonth(), 1)), b: key_(new Date(d.getFullYear(), d.getMonth() + 1, 0)) });
  const kNay = ky(dau), kTruoc = ky(new Date(dau.getFullYear(), dau.getMonth() - 1, 1)), kNamTruoc = ky(new Date(dau.getFullYear() - 1, dau.getMonth(), 1));
  const gvOf = ma => (nhap[ma] && nhap[ma].length) ? nhap[ma][0].unit : (hang[ma] ? hang[ma].gv : 0);
  const minK = rows.reduce((m, x) => Math.min(m, x.k), 99999999);

  const tinh = p => {
    const inv = {}; let von = 0, coDuLieu = false;
    rows.forEach(x => { if (x.k < p.a || x.k > p.b) return; coDuLieu = true; inv[x.so] = Math.max(inv[x.so] || 0, x.tong); von += gvOf(x.ma) * x.sl; });
    const dt = Object.keys(inv).reduce((s, k) => s + inv[k], 0);
    return { dt: dt, von: von, lai: dt - von, n: Object.keys(inv).length, du: coDuLieu && p.a >= minK };
  };
  const nay = tinh(kNay), truoc = tinh(kTruoc), namTruoc = tinh(kNamTruoc);

  const topH = {}, topK = {}, gv0 = {};
  rows.forEach(x => {
    if (x.k < kNay.a || x.k > kNay.b) return;
    const h = hang[x.ma];
    if (h && !AN.BO_QUA.test(h.ten)) { topH[x.ma] = (topH[x.ma] || 0) + x.tt; }
    if (khachHop_(x.mkh, x.kh)) topK[x.kh] = (topK[x.kh] || 0) + x.tt;
    if (!gvOf(x.ma) && !/phí\s*(ship|vận chuyển)/i.test(x.ten)) gv0[x.ma] = x.ten;
  });
  const top10H = Object.keys(topH).sort((a, b) => topH[b] - topH[a]).slice(0, 10).map(ma => ngan_(hang[ma].ten, 50) + ': ' + money_(topH[ma]));
  const top10K = Object.keys(topK).sort((a, b) => topK[b] - topK[a]).slice(0, 10).map(k => k + ': ' + money_(topK[k]));

  // Nhập hàng trong tháng theo NCC
  const cN = { p: col_(nh, 'Mã phiếu nhập'), d: col_(nh, 'Ngày nhập'), ncc: col_(nh, 'Tên NCC'), tp: col_(nh, 'Tổng phiếu'), st: col_(nh, 'Trạng thái'), con: col_(nh, 'Phiếu còn nợ') };
  const phieu = {};
  nh.rows.forEach(r => {
    if (/hủy/i.test(r[cN.st])) return;
    const d = date_(r[cN.d]); if (!d || key_(d) < kNay.a || key_(d) > kNay.b) return;
    const p = phieu[r[cN.p]] = phieu[r[cN.p]] || { ncc: String(r[cN.ncc] || '').trim() || '[chưa ghi nhà cung cấp]', tong: 0, con: 0 };
    p.tong = Math.max(p.tong, num_(r[cN.tp])); p.con = Math.max(p.con, num_(r[cN.con]));
  });
  const theoNCC = {};
  Object.keys(phieu).forEach(k => { const p = phieu[k], o = theoNCC[p.ncc] = theoNCC[p.ncc] || { tong: 0, con: 0, n: 0 }; o.tong += p.tong; o.con += p.con; o.n++; });
  const tongNhap = Object.keys(theoNCC).reduce((s, k) => s + theoNCC[k].tong, 0);
  const nhapLines = Object.keys(theoNCC).sort((a, b) => theoNCC[b].tong - theoNCC[a].tong)
    .map(k => k + ': ' + theoNCC[k].n + ' phiếu, ' + money_(theoNCC[k].tong) + (theoNCC[k].con ? ', còn nợ ' + money_(theoNCC[k].con) : ''));

  // Công nợ khách (số tại lúc chạy)
  let noTong = 0, noQua = 0, nQua = 0; const noRieng = [];
  Object.keys(no).forEach(mkh => {
    const n = no[mkh]; if (!(n.no > 0)) return;
    if (!khachHop_(mkh, n.ten)) { noRieng.push(n.ten + ': ' + money_(n.no) + ' (tính riêng, không cộng vào khách)'); return; }
    noTong += n.no; if (n.qua > 0) { noQua += n.no; nQua++; }
  });

  // Tồn kho: mỗi hàng chỉ tính một quy cách (quy cách nhỏ nhất) để không cộng trùng
  let giaTriTon = 0, nTonAm = 0; const daTinh = {};
  Object.keys(hang).forEach(ma => {
    const b = qc.base[ma]; if (daTinh[b]) return; daTinh[b] = 1;
    const h = hang[b]; if (h.ton > 0) giaTriTon += h.ton * h.gv; else if (h.ton < 0) nTonAm++;
  });
  const cl = { ten: col_(lh, 'Tên hàng'), lo: col_(lh, 'Số lô'), ton: col_(lh, 'Tồn theo lô'), con: col_(lh, 'Còn (ngày)') };
  let nCan = 0, nCan6 = 0, nHet = 0;
  lh.rows.forEach(r => { if (num_(r[cl.ton]) <= 0 || laLoGuiCty_(r[cl.lo])) return; const c = num_(r[cl.con]); if (c < 0) nHet++; else if (c < CAN_DATE_DEAL_) nCan++; else if (c < CAN_DATE_BIET_) nCan6++; });
  let nLech = 0;
  if (dc && dc.idx['Ghi chú'] !== undefined) nLech = dc.rows.filter(r => /lệch lớn/i.test(r[dc.idx['Ghi chú']])).length;

  const luuY = [];
  [stale_(hd, 6), stale_(nh, 24)].filter(String).forEach(s => luuY.push(s));
  if (Object.keys(gv0).length) luuY.push(Object.keys(gv0).length + ' mã có bán trong tháng nhưng giá vốn bằng 0: ' + Object.keys(gv0).slice(0, 5).map(m => ngan_(gv0[m], 35)).join('; '));
  if (nLech) luuY.push(nLech + ' mã giá vốn KiotViet lệch lớn so với giá nhập (tab KV_DoiChieuGiaVon), lãi gộp có thể sai');
  if (nTonAm) luuY.push(nTonAm + ' mã đang tồn âm, cần kiểm kho');
  luuY.push('Lãi gộp là ƯỚC TÍNH theo giá vốn thực phiếu nhập gần nhất; chưa gồm chiết khấu ngoài phiếu và chi phí (sổ quỹ) [cần bổ sung]');
  luuY.push('Công nợ là số tại thời điểm chạy báo cáo, không phải số chốt cuối ngày ' + Utilities.formatDate(cuoi, AN.TZ, 'dd/MM/yyyy'));

  const ss = (a, b, du) => du ? diff_(a, b) : '[không có dữ liệu]';
  mail_('Báo cáo tháng ' + thang + ' – doanh thu ' + money_(nay.dt) + ', lãi gộp ước tính ' + money_(nay.lai),
    'Báo cáo tháng ' + thang + ' của NPP Thú Y An Nhung để anh xem và chuyển kế toán. Số liệu lấy từ Sheet Bộ não (đồng bộ KiotViet), chỉ đọc.',
    [
      { title: '💵 DOANH THU VÀ LÃI', lines: [
        'Doanh thu ' + money_(nay.dt) + ', ' + nay.n + ' hóa đơn',
        'So tháng trước: ' + ss(nay.dt, truoc.dt, truoc.du) + ' (tháng trước ' + money_(truoc.dt) + '); so cùng tháng năm trước: ' + ss(nay.dt, namTruoc.dt, namTruoc.du),
        'Giá vốn ước tính ' + money_(nay.von) + ', lãi gộp ' + money_(nay.lai) + ' (' + pct_(nay.dt ? nay.lai / nay.dt * 100 : 0) + ')',
      ] },
      { title: '🏆 TOP 10 HÀNG BÁN CHẠY', lines: top10H, max: 10 },
      { title: '🤝 TOP 10 KHÁCH', lines: top10K, max: 10 },
      { title: '🚚 NHẬP HÀNG TRONG THÁNG: ' + money_(tongNhap), lines: nhapLines, max: 20 },
      { title: '💰 CÔNG NỢ KHÁCH', lines: ['Tổng nợ khách ' + money_(noTong) + ', quá hạn ' + money_(noQua) + ' (' + nQua + ' khách)'].concat(noRieng) },
      { title: '📦 TỒN KHO', lines: ['Giá trị tồn theo giá vốn khoảng ' + money_(giaTriTon) + ' (tổng 2 kho, mỗi hàng tính 1 quy cách)', nCan + ' lô cận date dưới 90 ngày (đẩy deal), ' + nCan6 + ' lô còn dưới 6 tháng, ' + nHet + ' lô đã hết hạn còn tồn (không tính lô gửi công ty)'] },
      { title: '📝 LƯU Ý CHO KẾ TOÁN', lines: luuY },
    ]);
}


