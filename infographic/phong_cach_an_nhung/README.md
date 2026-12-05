# Phong cách An Nhung

- `vi_du_mefuxin.py`: mã dựng bộ 5 ảnh 1080x1080 (bìa, thành phần & liều, công dụng, vì sao chọn, phiếu không logo).
- `dong_vat/`: ảnh con vật nền trong dùng chung (tên theo mã loài), đã xóa nền và tăng nét (Real-ESRGAN x4, cạnh dài 1700–3000 px).
  - Hiện có: heo, bo, trau, cho (golden con), cho_2 (corgi con, toàn thân), cho_3 (corgi, chỉ đầu + ngực — hợp vòng tròn), meo, meo_2, ga (gà trống), ga_da, ga_da_2 (gà đá), ga_con, nai, nai_2, de, cuu, cuu_2, ngua, ngua_2, vit (vịt trắng), vit_2 (vịt xiêm/cỏ), ngong, ngan, ngan_2, ngan_3, cut.
  - Ảnh `*_chan_dung` (de_chan_dung, cuu_chan_dung) và cho_3 chỉ có đầu + ngực: chỉ đặt trong vòng tròn.
  - Còn thiếu: tho, ca, tom, ong, gà mái, heo nái + heo con, bò sữa (anh đã gửi ảnh, chờ xử lý).
- `bieu_tuong/`: hình tượng trưng theo nhóm sản phẩm (trứng gà, trứng cút x2, sữa cuộn, sữa bắn giọt, gan, thận, khớp gối); bản vẽ gốc trong `bieu_tuong/svg/`. Cách dùng: `BIEU_TUONG.md`.
