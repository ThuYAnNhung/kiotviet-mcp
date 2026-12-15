/**
 * AN NHUNG – CHỐT SỔ KHÁCH 22H BẰNG CODE (thay tác vụ Claude "22h Chốt sổ khách trong ngày")
 * Bản 1.0 (14/12/2026). File thứ 2 trong CÙNG dự án "An Nhung - Bao cao dem bang code", dùng chung hàm của Ma.gs
 * (prop_, AN, ss_, tab_, col_, num_, date_, today_, key_, money_, esc_, hoaDonCols_, khachHop_, ngan_...).
 *
 * Việc làm mỗi tối 22h (giờ Việt Nam):
 *  1. Đọc KV_HoaDon, lấy hóa đơn HÔM NAY (bỏ hóa đơn hủy, khách lẻ, Shopee).
 *  2. Tab KhachNgay: mỗi khách có hóa đơn hôm nay 1 dòng. Không ghi trùng nếu đã có dòng cùng Ngày + Mã KH
 *     (dòng do Claude ghi trong ngày vẫn giữ nguyên, code không sửa, không xóa dòng cũ).
 *  3. Tab HoSoKhach: mỗi khách 1 dòng, tra bằng cột Mã KH. Code CHỈ ghi các cột tính được từ hóa đơn:
 *     Tên KiotViet (khi trống), Lần mua cuối, Số đơn 90 ngày, Doanh số 90 ngày, Nhóm hàng hay mua, Top món hay mua, Cập nhật.
 *     KHÔNG đụng cột anh/Claude ghi tay: Tên Zalo, Xưng hô, Deal đã chốt gần đây, Ghi chú riêng.
 *  4. Tab NhatKyViec: thêm 1 dòng tóm tắt.
 *  5. Email cho anh CHỈ KHI có việc cần anh: khách mới vào hồ sơ (cần bổ sung Tên Zalo / Xưng hô), dữ liệu KiotViet cũ.
 *     Không có việc thì không gửi.
 * Không gửi tin cho khách, không sửa KiotViet, không ghi SĐT, không ghi công nợ từng khách. Không tốn hạn mức Claude.
 */

const CSK = {
  TAB_NGAY: 'KhachNgay',
  TAB_HS: 'HoSoKhach',
  TAB_NK: 'NhatKyViec',
  NGAY_XET: 90,      // số đơn / doanh số tính trong 90 ngày
  TOP_MON: 3,        // số món hay mua ghi vào hồ sơ
  TOP_NHOM: 2,       // số nhóm hàng hay mua
  CU_GIO: 6,         // KV_HoaDon cũ hơn 6 giờ thì báo
  // Cột HoSoKhach code được phép ghi (theo tên tiêu đề, không theo vị trí)
  HS_COT_CODE: ['Lần mua cuối', 'Số đơn 90 ngày', 'Doanh số 90 ngày', 'Nhóm hàng hay mua', 'Top món hay mua (mã + giá thực trả gần nhất)', 'Cập nhật'],
};

function caiDatLichChotSo() {
  ScriptApp.getProjectTriggers().forEach(t => { if (t.getHandlerFunction() === 'chotSoKhach') ScriptApp.deleteTrigger(t); });
  ScriptApp.newTrigger('chotSoKhach').timeBased().atHour(22).nearMinute(10).everyDays(1).create();
}

function chotSoKhach() { chay_('Chốt sổ khách 22h', chotSoKhach_); }

/* Tự cài lịch 22h10 nếu chưa có: chạy mỗi khi bất kỳ hàm nào của dự án chạy (báo cáo đêm, nhật ký 22h30...),
 * để không cần ai bấm caiDatLichChotSo bằng tay. Lỗi thì bỏ qua, không làm hỏng báo cáo khác. */
(function damBaoLichChotSo_() {
  try {
    if (!ScriptApp.getProjectTriggers().some(t => t.getHandlerFunction() === 'chotSoKhach')) caiDatLichChotSo();
  } catch (e) { /* bỏ qua */ }
})();

/** Đọc tab có tiêu đề ở DÒNG 1 (khác tab_ của Ma.gs: tiêu đề dòng 2). */
function tabDong1_(name) {
  const sh = ss_().getSheetByName(name);
  if (!sh) throw new Error('Không thấy tab "' + name + '" trong Sheet Bộ não An Nhung');
  const v = sh.getDataRange().getValues();
  const head = (v[0] || []).map(h => String(h).trim());
  const idx = {};
  head.forEach((h, i) => { if (h) idx[h] = i; });
  return { sh: sh, name: name, head: head, idx: idx, rows: v.slice(1) };
}
function c1_(t, name) {
  if (t.idx[name] !== undefined) return t.idx[name];
  // cho phép tiêu đề dài hơn (vd "Ghi chú riêng (ship, nợ, ...)"): khớp phần đầu
  const k = Object.keys(t.idx).find(h => h.indexOf(name) === 0);
  if (k === undefined) throw new Error('Tab ' + t.name + ' thiếu cột "' + name + '"');
  return t.idx[k];
}
function dd_(d) { return Utilities.formatDate(d, AN.TZ, 'dd/MM/yyyy'); }
function ngayKey_(v) { const d = date_(v); return d ? key_(d) : 0; }

/** Gom hóa đơn theo khách. Trả { mkh: { ten, hd: {so: {k, tong, dong}}, mon: {ma: {ten, sl, tt, k, gia}} } } */
function gomKhach_(hd, tuKey) {
  const c = hoaDonCols_(hd), out = {};
  hd.rows.forEach(r => {
    if (/hủy/i.test(r[c.st])) return;
    const d = date_(r[c.ngay]); if (!d) return;
    const k = key_(d); if (k < tuKey) return;
    const mkh = String(r[c.mkh] || '').trim(), ten = String(r[c.kh] || '').trim();
    if (!khachHop_(mkh, ten)) return;
    const kh = out[mkh] || (out[mkh] = { ten: ten, hd: {}, mon: {} });
    const so = String(r[c.so]);
    if (!kh.hd[so]) kh.hd[so] = { k: k, tong: num_(r[c.tong]), dong: 0 };
    kh.hd[so].dong++;
    const ma = String(r[c.ma] || ''), sl = num_(r[c.sl]), tt = num_(r[c.tt]);
    if (!ma || AN.BO_QUA.test(String(r[c.ten]))) return;
    const m = kh.mon[ma] || (kh.mon[ma] = { ten: String(r[c.ten]), sl: 0, tt: 0, k: 0, gia: 0 });
    m.sl += sl; m.tt += tt;
    // giá thực trả gần nhất = thành tiền dòng ÷ số lượng (dòng mới nhất, bỏ dòng tặng giá 0)
    if (sl > 0 && tt > 0 && k >= m.k) { m.k = k; m.gia = Math.round(tt / sl); }
  });
  return out;
}

function chotSoKhach_() {
  const hd = tab_('KV_HoaDon');
  if (!hd) throw new Error('Không thấy tab KV_HoaDon');
  const homNay = today_(), kNay = key_(homNay), ngayChu = dd_(homNay);
  const kTu = key_(addDays_(homNay, -(CSK.NGAY_XET - 1)));
  const cu = stale_(hd, CSK.CU_GIO);

  const khach90 = gomKhach_(hd, kTu);
  const nhomCuaMa = {};
  const hh = tab_('KV_HangHoa');
  if (hh && hh.idx['Mã hàng'] !== undefined && hh.idx['Nhóm hàng'] !== undefined) {
    hh.rows.forEach(r => { nhomCuaMa[String(r[hh.idx['Mã hàng']])] = String(r[hh.idx['Nhóm hàng']] || '').trim(); });
  }

  // Khách có hóa đơn hôm nay
  const homNayKhach = Object.keys(khach90).filter(m => Object.keys(khach90[m].hd).some(s => khach90[m].hd[s].k === kNay));

  /* ---- 1. KhachNgay: thêm dòng, không trùng Ngày + Mã KH ---- */
  const kn = tabDong1_(CSK.TAB_NGAY);
  const knNgay = c1_(kn, 'Ngày'), knMa = c1_(kn, 'Mã KH');
  const daCo = {};
  kn.rows.forEach(r => { if (ngayKey_(r[knNgay]) === kNay) daCo[String(r[knMa]).trim()] = true; });
  const dongMoi = [];
  homNayKhach.forEach(mkh => {
    if (daCo[mkh]) return;
    const kh = khach90[mkh];
    const hdNay = Object.keys(kh.hd).filter(s => kh.hd[s].k === kNay);
    const viec = hdNay.map(s => 'HĐ ' + s + ' (' + kh.hd[s].dong + ' dòng, ' + money_(kh.hd[s].tong) + ')').join('; ');
    const row = new Array(kn.head.length).fill('');
    row[knNgay] = ngayChu; row[knMa] = mkh;
    row[c1_(kn, 'Tên khách')] = kh.ten;
    row[c1_(kn, 'Việc trong ngày')] = 'Mua ' + viec;
    row[c1_(kn, 'Cần anh')] = '';
    row[c1_(kn, 'Nguồn')] = 'KV_HoaDon (code 22h)';
    dongMoi.push(row);
  });
  if (dongMoi.length) kn.sh.getRange(kn.rows.length + 2, 1, dongMoi.length, kn.head.length).setValues(dongMoi);

  /* ---- 2. HoSoKhach: cập nhật tại chỗ các cột code, thêm dòng khách mới ---- */
  const hs = tabDong1_(CSK.TAB_HS);
  const hsMa = c1_(hs, 'Mã KH'), hsTen = c1_(hs, 'Tên KiotViet');
  const cot = {};
  CSK.HS_COT_CODE.forEach(n => { cot[n] = c1_(hs, n.split(' (')[0]); });
  const dongCuaMa = {};
  hs.rows.forEach((r, i) => { const m = String(r[hsMa]).trim(); if (m && dongCuaMa[m] === undefined) dongCuaMa[m] = i; });

  const giaTri_ = mkh => {
    const kh = khach90[mkh], sos = Object.keys(kh.hd);
    const lan = Math.max.apply(null, sos.map(s => kh.hd[s].k));
    const ds = sos.reduce((a, s) => a + kh.hd[s].tong, 0);
    const mons = Object.keys(kh.mon).map(ma => Object.assign({ ma: ma }, kh.mon[ma])).sort((a, b) => b.tt - a.tt);
    const nhom = {};
    mons.forEach(m => { const n = nhomCuaMa[m.ma]; if (n) nhom[n] = (nhom[n] || 0) + m.tt; });
    return {
      'Lần mua cuối': dd_(k2d_(lan)),
      'Số đơn 90 ngày': sos.length,
      'Doanh số 90 ngày': Math.round(ds),
      'Nhóm hàng hay mua': Object.keys(nhom).sort((a, b) => nhom[b] - nhom[a]).slice(0, CSK.TOP_NHOM).join('; '),
      'Top món hay mua (mã + giá thực trả gần nhất)': 'Top 90 ngay: ' +
        mons.slice(0, CSK.TOP_MON).map(m => m.ma + ' ' + ngan_(m.ten, 60) + ' ' + m.gia).join('; '),
      'Cập nhật': ngayChu,
    };
  };

  let soCapNhat = 0;
  const khachMoi = [], hsThem = [];
  homNayKhach.forEach(mkh => {
    const g = giaTri_(mkh), i = dongCuaMa[mkh];
    if (i === undefined) {
      const row = new Array(hs.head.length).fill('');
      row[hsMa] = mkh; row[hsTen] = khach90[mkh].ten;
      CSK.HS_COT_CODE.forEach(n => { row[cot[n]] = g[n]; });
      hsThem.push(row); khachMoi.push(khach90[mkh].ten);
      return;
    }
    const r = hs.rows[i], dong = i + 2;
    // ghi từng ô một (cột code), để không bao giờ ghi đè cột ghi tay nằm xen giữa
    CSK.HS_COT_CODE.forEach(n => { if (String(r[cot[n]]) !== String(g[n])) hs.sh.getRange(dong, cot[n] + 1).setValue(g[n]); });
    if (!String(r[hsTen]).trim()) hs.sh.getRange(dong, hsTen + 1).setValue(khach90[mkh].ten);
    soCapNhat++;
  });
  if (hsThem.length) hs.sh.getRange(hs.rows.length + 2, 1, hsThem.length, hs.head.length).setValues(hsThem);

  /* ---- 3. Việc cần anh ---- */
  const canAnh = [];
  if (cu) canAnh.push('⚠️ ' + cu);
  if (khachMoi.length) canAnh.push(khachMoi.length + ' khách mới vào HoSoKhach, anh bổ sung Tên Zalo / Xưng hô khi rảnh: ' + khachMoi.join('; '));

  /* ---- 4. NhatKyViec ---- */
  const nk = tabDong1_(CSK.TAB_NK);
  const nkRow = new Array(nk.head.length).fill('');
  // tên cột có thể là bản cũ ("Còn dở / cần anh làm") hoặc bản chuẩn của NhatKy ("Còn dở/cần anh làm", "Nguồn"): so không dấu cách
  const gon = x => String(x).replace(/\s+/g, '').toLowerCase();
  const ghi = (n, v) => {
    const k = Object.keys(nk.idx).find(h => gon(h) === gon(n)) || Object.keys(nk.idx).find(h => gon(n).indexOf(gon(h)) === 0);
    if (k !== undefined) nkRow[nk.idx[k]] = v;
  };
  ghi('Ngày', homNay); // giá trị ngày thật, theo chuẩn tab NhatKyViec (NhatKy.gs)
  ghi('Lĩnh vực', 'Bán hàng – Chăm khách');
  ghi('Việc đã làm', 'Chốt sổ khách: ' + homNayKhach.length + ' khách có hóa đơn hôm nay; KhachNgay thêm ' + dongMoi.length +
    ' dòng; HoSoKhach cập nhật ' + soCapNhat + ', thêm ' + hsThem.length);
  ghi('Kết quả', cu ? 'Xong, nhưng dữ liệu KiotViet chưa mới' : 'Xong');
  ghi('Còn dở / cần anh làm', canAnh.length ? canAnh.length + ' việc, xem email' : '');
  ghi('Nguồn (chat/tác vụ)', 'Apps Script 22h');
  ghi('Mô hình dùng', 'Code');
  nk.sh.getRange(nk.rows.length + 2, 1, 1, nk.head.length).setValues([nkRow]);

  /* ---- 5. Email chỉ khi có việc cần anh ---- */
  if (!canAnh.length) return;
  mail_('Chốt sổ khách ' + dmy_(homNay) + ' – ' + canAnh.length + ' việc cần anh',
    'Hôm nay ghi ' + homNayKhach.length + ' khách: KhachNgay thêm ' + dongMoi.length + ' dòng, HoSoKhach cập nhật ' +
    soCapNhat + ', thêm ' + hsThem.length + '.\nĐơn đặt, deal, tin Zalo anh vẫn ghi qua Claude khi lên đơn như cũ.',
    [{ title: '✅ ANH CẦN LÀM', lines: canAnh, max: 30 }]);
}
