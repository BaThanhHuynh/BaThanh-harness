# Quy ước dự án thanh toán

1. Tiền luôn là `int` (đồng). Số tiền đầu vào phải > 0, sai thì `LoiNghiepVu("SO_TIEN_KHONG_HOP_LE", ...)`.
2. Lỗi nghiệp vụ: raise `LoiNghiepVu(ma, thong_diep)` từ `loi.py`. KHÔNG raise `ValueError` / `Exception` trần.
3. Không `print` trong mã thư viện; ghi log bằng `log = logging.getLogger(__name__)`.
4. Mọi hàm public có type hints đầy đủ (mọi tham số + kiểu trả về).
5. Mọi thay đổi số tiền của đơn phải ghi một dòng lịch sử qua `_ghi_lich_su(don, loai, so_tien)`.
6. Mỗi hàm public mới phải có test trong `tests/` (unittest), gồm ít nhất một ca lỗi.
7. Chạy test: `python -m unittest discover -s tests -t .`
