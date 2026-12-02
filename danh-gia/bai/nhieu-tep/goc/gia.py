from san_pham import BANG_GIA
from tien_te import lam_tron


def gia_dong(ma, sl, giam=0.0):
    """Thành tiền một dòng hàng sau giảm giá (giam: tỉ lệ 0..1), đã làm tròn đến đồng."""
    return lam_tron(BANG_GIA[ma] * sl * (1 - giam))
