def lay_trang(ds, trang, co=10):
    """Phần tử của trang `trang` (đánh số từ 1), mỗi trang `co` phần tử."""
    bat_dau = (trang - 1) * co
    return ds[bat_dau:bat_dau + co]


def so_trang(n, co=10):
    """Số trang cần để chứa `n` phần tử."""
    return -(-n // co)
