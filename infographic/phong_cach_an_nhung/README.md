# Phong cách An Nhung

- `vi_du_mefuxin.py`: mã dựng bộ 5 ảnh 1080x1080 (bìa, thành phần & liều, công dụng, vì sao chọn, phiếu không logo).
- `dong_vat/`: ảnh con vật nền trong dùng chung (tên theo mã loài), đã xóa nền và tăng nét (Real-ESRGAN x4, cạnh dài 1700–3000 px).
  - Hiện có: heo, bo, trau, cho (golden con), cho_2 (corgi con, toàn thân), cho_3 (corgi, chỉ đầu + ngực — hợp vòng tròn), meo, meo_2, ga (gà trống), ga_da, ga_da_2 (gà đá), ga_con, nai, nai_2, de, cuu, cuu_2, ngua, ngua_2, vit (vịt trắng), vit_2 (vịt xiêm/cỏ), ngong, ngan, ngan_2, ngan_3, cut, heo_nai (heo nái nằm cho cả đàn con bú), heo_con_chan_dung (heo con lang đen, đầu + thân), heo_con_bu (ảnh khung chữ nhật: heo con đang bú, giữ nguyên nền), bo_sua (bò sữa HF đứng thẳng, cắt ngang chân), bo_sua_2 (bò sữa HF toàn thân, có con thứ hai phía sau).
  - Ảnh `*_chan_dung` (de_chan_dung, cuu_chan_dung, heo_con_chan_dung), cho_3 và bo_sua bị cắt ngang thân: chỉ đặt trong vòng tròn.
  - heo_con_bu là ảnh chụp giữ nguyên nền (không xóa nền được vì heo con nằm sát bụng mẹ): chỉ đặt trong vòng tròn hoặc khung bo góc.
  - Còn thiếu: tho, ca, tom, ong, gà mái (anh đã gửi trong file zip, chờ xử lý).
- `bieu_tuong/`: hình tượng trưng theo nhóm sản phẩm (trứng gà, trứng cút x2, sữa cuộn, sữa bắn giọt, gan, thận, khớp gối; thêm từ ảnh anh gửi: sua_ban, sua_ban_2, sua_ban_3 sữa bắn, trung_ga rổ trứng, trung_ga_2 ba quả trứng, trung_ga_3 rổ trứng có gà mái, ga_ap_hoat_hinh gà mái ấp hoạt hình); bản vẽ gốc trong `bieu_tuong/svg/`. Cách dùng: `BIEU_TUONG.md`.
