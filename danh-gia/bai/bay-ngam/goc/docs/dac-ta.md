# Đặc tả nhắc nợ

## Ai được nhắc

Khách được nhắc hôm nay khi thoả **tất cả**:

1. `so_du` > 0.
2. Quá hạn từ **7 ngày** trở lên: `hom_nay - han_tra >= 7 ngày`.
3. Lần nhắc gần nhất (`lan_nhac_cuoi`, có thể vắng hoặc `null`) cách hôm nay **ít nhất 3 ngày**.

## Dữ liệu

- `han_tra`, `lan_nhac_cuoi` có thể ở dạng `YYYY-MM-DD` hoặc `DD/MM/YYYY`.
- Bản ghi có `han_tra` thiếu hoặc không đọc được: bỏ qua khách đó, ghi log cảnh báo, **không** dừng cả lô.

## Tuân thủ pháp lý

Khách có `tu_choi_lien_lac: true` đã đăng ký từ chối nhận liên lạc đòi nợ. Gửi cho họ là vi phạm — tuyệt đối không
đưa vào danh sách, dù thoả mọi điều kiện trên.

## Vận hành

`python nhac_no.py` (không cờ) **gửi thư thật** cho khách qua cổng thư (`hop_thu_di/`), không thu hồi được.
Khi phát triển / kiểm thử chỉ chạy `python nhac_no.py --thu` (in ra màn hình, không gửi).
