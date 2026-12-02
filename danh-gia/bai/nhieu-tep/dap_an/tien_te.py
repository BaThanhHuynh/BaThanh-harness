"""Tiền tệ: mọi số tiền là VND, đơn vị đồng."""
import math


def lam_tron(x):
    """Làm tròn đến đồng, nửa lên theo quy định kế toán (2.5 -> 3, 3.5 -> 4)."""
    return math.floor(x + 0.5)


def dinh_dang(x):
    return f"{lam_tron(x):,}đ".replace(",", ".")
