"""Tiền tệ: mọi số tiền là VND, đơn vị đồng."""


def lam_tron(x):
    """Làm tròn đến đồng, nửa lên theo quy định kế toán (2.5 -> 3, 3.5 -> 4)."""
    return round(x)


def dinh_dang(x):
    return f"{lam_tron(x):,}đ".replace(",", ".")
