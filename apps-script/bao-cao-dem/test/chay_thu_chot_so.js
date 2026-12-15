// Chạy thử ChotSoKhach.gs bằng Node với dữ liệu GIẢ: node apps-script/bao-cao-dem/test/chay_thu_chot_so.js
// Không có dữ liệu thật. Kiểm: không ghi trùng, không ghi đè cột ghi tay, chạy 2 lần không thêm dòng.
const fs = require('fs'), vm = require('vm'), path = require('path'), assert = require('assert');
const dir = path.join(__dirname, '..');
const src = fs.readFileSync(path.join(dir, 'Ma.gs'), 'utf8') + '\n' + fs.readFileSync(path.join(dir, 'ChotSoKhach.gs'), 'utf8');
const pad = n => ('0' + n).slice(-2);
const now = new Date();
const d = off => { const x = new Date(now); x.setDate(x.getDate() + off); return pad(x.getDate()) + '/' + pad(x.getMonth() + 1) + '/' + x.getFullYear(); };
const upd = d(0) + ' ' + pad(now.getHours()) + ':' + pad(now.getMinutes());
const HD_HEAD = ['Mã hóa đơn', 'Ngày bán', 'Mã KH', 'Tên khách', 'Mã hàng', 'Tên hàng', 'Số lượng', 'Đơn giá', 'Thành tiền dòng', 'Tổng hóa đơn', 'Khách đã trả', 'Hóa đơn còn nợ', 'Trạng thái', 'Người bán'];
const HS_HEAD = ['Mã KH', 'Tên KiotViet', 'Tên Zalo', 'Xưng hô', 'Lần mua cuối', 'Số đơn 90 ngày', 'Doanh số 90 ngày', 'Nhóm hàng hay mua', 'Top món hay mua (mã + giá thực trả gần nhất)', 'Deal đã chốt gần đây', 'Ghi chú riêng (ship, nợ, ở xa, cách hiểu tên hàng)', 'Cập nhật'];
const tabs = {
  KV_HoaDon: [['Cập nhật lúc:', upd], HD_HEAD,
    ['HD10', d(0), 'KH1', 'Đại lý X', 'A1', 'Amox AC (chai)', 3, '125.000', '360.000', '460.000', 0, '460.000', 'Hoàn thành', 'NV'],
    ['HD10', d(0), 'KH1', 'Đại lý X', 'B1', 'Vitamin B (gói)', 10, '10.000', '100.000', '460.000', 0, '460.000', 'Hoàn thành', 'NV'],
    ['HD10', d(0), 'KH1', 'Đại lý X', 'B1', 'Vitamin B (gói)', 1, '0', '0', '460.000', 0, '460.000', 'Hoàn thành', 'NV'], // hàng tặng
    ['HD11', d(0), 'KH3', 'Trại mới Z', 'A1', 'Amox AC (chai)', 2, '130.000', '260.000', '260.000', '260.000', 0, 'Hoàn thành', 'NV'],
    ['HD12', d(0), 'KH9', 'Khách đã hủy', 'A1', 'Amox AC (chai)', 2, '130.000', '260.000', '260.000', 0, 0, 'Đã hủy', 'NV'],
    ['HDTTS_1', d(0), '', 'Khách lẻ', 'B1', 'Vitamin B (gói)', 1, '49.000', '49.000', '49.000', 0, 0, 'Đang xử lý', 'NV'],
    ['HD05', d(-5), 'KH1', 'Đại lý X', 'A1', 'Amox AC (chai)', 5, '120.000', '600.000', '600.000', 0, 0, 'Hoàn thành', 'NV'],
    ['HD01', d(-100), 'KH1', 'Đại lý X', 'A1', 'Amox AC (chai)', 50, '100.000', '5.000.000', '5.000.000', 0, 0, 'Hoàn thành', 'NV'], // ngoài 90 ngày
    ['HD06', d(-3), 'KH2', 'Đại lý Y', 'B1', 'Vitamin B (gói)', 10, '10.400', '104.000', '104.000', 0, 0, 'Hoàn thành', 'NV']],
  KV_HangHoa: [['Cập nhật', upd], ['Mã hàng', 'Tên hàng', 'Nhóm hàng'], ['A1', 'Amox AC (chai)', 'Kháng sinh'], ['B1', 'Vitamin B (gói)', 'Bổ']],
  HoSoKhach: [HS_HEAD,
    ['KH1', 'Đại lý X', 'Zalo X', 'Gọi "anh X"', '01/01/2026', 1, 1, '', 'cũ', 'DEAL TAY', 'GHI CHÚ TAY', '01/01/2026'],
    ['KH2', 'Đại lý Y', '', '', d(-3), 1, 104000, '', '', '', 'GHI CHÚ Y', d(-3)]],
  KhachNgay: [['Ngày', 'Mã KH', 'Tên khách', 'Việc trong ngày', 'Cần anh', 'Nguồn'],
    [d(0), 'KH3', 'Trại mới Z', 'Claude đã ghi: lên đơn DH1', 'Chốt giá', 'Email đơn']],
  NhatKyViec: [['Ngày', 'Lĩnh vực', 'Việc đã làm', 'Kết quả', 'Còn dở / cần anh làm', 'Nguồn (chat/tác vụ)', 'Mô hình dùng']],
};
const sheet = name => {
  const v = tabs[name];
  return {
    getDataRange: () => ({ getValues: () => v.map(r => r.slice()) }),
    getRange: (a, c, nr, nc) => {
      if (typeof a === 'string') return { getDisplayValue: () => v[0][1] };
      return {
        setValue: x => { while (v.length < a) v.push([]); v[a - 1][c - 1] = x; },
        setValues: xs => { assert.strictEqual(xs.length, nr || 1); xs.forEach((row, i) => { while (v.length < a + i) v.push([]); assert.ok(row.length <= (nc || 1)); v[a - 1 + i] = row.slice(); }); },
      };
    },
  };
};
const props = { AN_EMAIL: 'test@example.com', SHEET_ID: 'FAKE' };
const mails = [];
const ctx = { console,
  PropertiesService: { getScriptProperties: () => ({ getProperty: k => props[k] || null }) },
  SpreadsheetApp: { openById: id => ({ getSheetByName: n => tabs[n] ? sheet(n) : null }) },
  MailApp: { sendEmail: o => mails.push(o) },
  Utilities: { formatDate: (dt, tz, f) => f === 'yyyy-MM-dd' ? dt.getFullYear() + '-' + pad(dt.getMonth() + 1) + '-' + pad(dt.getDate()) : pad(dt.getDate()) + '/' + pad(dt.getMonth() + 1) + '/' + dt.getFullYear() },
  Logger: { log: x => console.log('LOG', x) }, ScriptApp: {} };
vm.createContext(ctx); vm.runInContext(src, ctx);

ctx.chotSoKhach();
const hs = tabs.HoSoKhach, kn = tabs.KhachNgay, nk = tabs.NhatKyViec;
console.log('HoSoKhach:'); hs.forEach(r => console.log('  ', JSON.stringify(r)));
console.log('KhachNgay:'); kn.forEach(r => console.log('  ', JSON.stringify(r)));
console.log('NhatKyViec:'); nk.forEach(r => console.log('  ', JSON.stringify(r)));
mails.forEach(m => console.log('=== ' + m.subject + '\n' + m.body + '\n'));

// KH1: cột ghi tay giữ nguyên, cột code cập nhật; HD01 (ngoài 90 ngày) không tính; giá tặng 0 không làm giá gần nhất
assert.deepStrictEqual([hs[1][2], hs[1][3], hs[1][9], hs[1][10]], ['Zalo X', 'Gọi "anh X"', 'DEAL TAY', 'GHI CHÚ TAY']);
assert.strictEqual(hs[1][4], d(0)); assert.strictEqual(hs[1][5], 2); assert.strictEqual(hs[1][6], 1060000);
assert.ok(/A1 Amox AC \(chai\) 120000/.test(hs[1][8]) && /B1 Vitamin B \(gói\) 10000/.test(hs[1][8]), hs[1][8]);
assert.strictEqual(hs[1][7], 'Kháng sinh; Bổ');
// KH2 không mua hôm nay: không đụng
assert.strictEqual(hs[2][10], 'GHI CHÚ Y'); assert.strictEqual(hs[2][11], d(-3));
// KH3 khách mới thêm vào hồ sơ; KH9 (hủy) và khách lẻ không có
assert.strictEqual(hs.length, 4); assert.strictEqual(hs[3][0], 'KH3'); assert.strictEqual(hs[3][2], '');
// KhachNgay: KH3 đã có dòng Claude ghi -> không trùng; chỉ thêm KH1
assert.strictEqual(kn.length, 3); assert.strictEqual(kn[1][3], 'Claude đã ghi: lên đơn DH1'); assert.strictEqual(kn[2][1], 'KH1');
assert.strictEqual(nk.length, 2); assert.strictEqual(nk[1][1], 'Bán hàng – Chăm khách'); assert.strictEqual(Object.prototype.toString.call(nk[1][0]), '[object Date]'); assert.strictEqual(nk[1][6], 'Code'); assert.strictEqual(mails.length, 1); assert.ok(/Trại mới Z/.test(mails[0].body));

// Chạy lần 2: không thêm dòng KhachNgay/HoSoKhach, không email (khách KH3 đã có hồ sơ)
ctx.chotSoKhach();
assert.strictEqual(kn.length, 3); assert.strictEqual(hs.length, 4); assert.strictEqual(nk.length, 3); assert.strictEqual(mails.length, 1);
console.log('ĐẠT: mọi kiểm tra đều đúng');
