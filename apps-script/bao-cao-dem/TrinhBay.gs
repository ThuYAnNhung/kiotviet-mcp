/**
 * TRÌNH BÀY CHUẨN AN NHUNG – bản 1.0 (11/12/2026)
 * Theo skill "chuan-trinh-bay-van-ban-gui-di" anh An chốt 11/12/2026.
 * Chỉ lo PHẦN CHỮ của email và tin Zalo / Zalo OA. Không tính số liệu, không gửi gì, không đổi lịch chạy.
 *
 * EMAIL (HTML): tiêu đề VIẾT HOA + in đậm + icon; tên mục VIẾT HOA, đánh số; ý con thụt vào, có "▸";
 *   việc anh cần quan tâm chữ ĐỎ, ĐẬM; mỗi mục một khung, đọc tốt trên điện thoại.
 * ZALO / ZALO OA (chữ thường): không dùng dấu **; tiêu đề VIẾT HOA + icon; tên mục VIẾT HOA;
 *   ý con dạng "   ▸ ..."; cách 1 dòng giữa các mục.
 * Chạy thử: đặt TB.THU = true (các hàm thu...() đã làm sẵn) → tiêu đề email có chữ [THỬ].
 */
var TB = {
  THU: false,
  DO: '#c62828',
  XANH: '#1565c0',
  NEN_TIEU_DE: '#0e5a3a'
};

/* ---------- chung ---------- */
function tb_hoa(s) { return String(s == null ? '' : s).toLocaleUpperCase('vi-VN'); }
function tb_esc(s) { return String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;'); }
function tb_boSao(s) { return String(s == null ? '' : s).replace(/\*\*/g, ''); }
/** Tên mục: phần chính VIẾT HOA, phần trong ngoặc cuối (ghi chú) giữ chữ thường. */
function tb_tachTen(s) {
  var m = String(s).match(/^(.*?)\s*(\([^()]*\))\s*$/);
  return m ? { ten: tb_hoa(m[1]), chuThich: m[2] } : { ten: tb_hoa(s), chuThich: '' };
}
/** Thêm [THỬ] vào tiêu đề email khi đang chạy thử. */
function tb_tieuDeThu(subject) {
  subject = String(subject);
  return TB.THU && subject.indexOf('[THỬ]') < 0 ? '[THỬ] ' + subject : subject;
}

/* ---------- EMAIL (HTML) ---------- */
/** Mở thân email + khung tiêu đề lớn. */
function tb_emailMo(icon, tieuDe, phuDe) {
  return '<div style="font-family:Arial,sans-serif;font-size:15px;line-height:1.6;color:#222;max-width:620px;margin:0 auto">' +
    '<div style="background:' + TB.NEN_TIEU_DE + ';color:#fff;border-radius:10px;padding:14px 16px;margin:0 0 16px">' +
    '<div style="font-size:19px;font-weight:bold;letter-spacing:.3px">' + (icon ? icon + ' ' : '') + tb_esc(tb_hoa(tieuDe)) + '</div>' +
    (phuDe ? '<div style="font-size:13px;opacity:.92;margin-top:4px">' + tb_esc(phuDe) + '</div>' : '') +
    (TB.THU ? '<div style="font-size:12px;margin-top:6px;background:#fff3cd;color:#7a5b00;display:inline-block;padding:2px 8px;border-radius:6px">BẢN CHẠY THỬ</div>' : '') +
    '</div>';
}
/** Một mục: "1. TÊN MỤC" + các ý con đã thụt vào. noiDung là HTML. chuY = true thì khung và tên mục ĐỎ. */
function tb_emailMuc(stt, tieuDe, noiDung, chuY) {
  var t = tb_tachTen(tieuDe), mau = chuY ? TB.DO : TB.XANH;
  return '<div style="border:1px solid ' + (chuY ? '#e57373' : '#ddd') + ';border-left:5px solid ' + mau +
    ';border-radius:8px;padding:10px 12px;margin:0 0 16px">' +
    '<div style="font-weight:bold;font-size:16px;color:' + mau + '">' + (stt ? stt + '. ' : '') + tb_esc(t.ten) + '</div>' +
    (t.chuThich ? '<div style="font-size:13px;color:#777">' + tb_esc(t.chuThich) + '</div>' : '') +
    '<div style="margin-top:8px;padding-left:12px">' + noiDung + '</div></div>';
}
/** Một ý con (HTML đã an toàn). chuY = true thì ĐỎ, ĐẬM. */
function tb_emailY(html, chuY) {
  return '<div style="margin:0 0 8px;padding-left:16px;text-indent:-16px">▸ ' + (chuY ? tb_emailDo(html) : html) + '</div>';
}
function tb_emailDo(html) { return '<b style="color:' + TB.DO + '">' + html + '</b>'; }
/** Đóng thân email, kèm dòng ghi chú nhỏ. */
function tb_emailDong(ghiChu) {
  return (ghiChu ? '<div style="font-size:12px;color:#999;margin-top:6px">' + tb_esc(ghiChu) + '</div>' : '') + '</div>';
}
/** Bản chữ thường cho email (phần body khi không mở được HTML). muc: [{ten, y:[...]}] */
function tb_emailChu(tieuDe, moDau, muc) {
  var o = [tb_hoa(tieuDe), ''];
  if (moDau) o.push(String(moDau), '');
  muc.forEach(function (m, i) {
    o.push((i + 1) + '. ' + tb_tachTen(m.ten).ten);
    (m.y || []).forEach(function (y) { o.push('   ▸ ' + y); });
    o.push('');
  });
  return o.join('\n');
}

/* ---------- ZALO / ZALO OA (chữ thường) ---------- */
/**
 * o = { icon, tieuDe, moDau:[dòng], muc:[{icon, ten, y:[ý con]}], ketLoi:[dòng], soMuc:true/false }
 * Trả về chữ thường: tiêu đề VIẾT HOA + icon; tên mục VIẾT HOA; ý con "   ▸ ..."; cách 1 dòng giữa các mục.
 */
function tb_zalo(o) {
  var out = [];
  if (o.tieuDe) out.push((o.icon ? o.icon + ' ' : '') + tb_hoa(o.tieuDe), '');
  (o.moDau || []).forEach(function (l) { out.push(l); });
  if (o.moDau && o.moDau.length) out.push('');
  (o.muc || []).forEach(function (m, i) {
    var dau = o.soMuc ? (i + 1) + '. ' : (m.icon ? m.icon + ' ' : '');
    out.push(dau + (o.soMuc && m.icon ? m.icon + ' ' : '') + tb_hoa(m.ten));
    (m.y || []).forEach(function (y) { out.push('   ▸ ' + y); });
    out.push('');
  });
  (o.ketLoi || []).forEach(function (l) { out.push(l); });
  while (out.length && out[out.length - 1] === '') out.pop();
  return tb_boSao(out.join('\n'));
}
