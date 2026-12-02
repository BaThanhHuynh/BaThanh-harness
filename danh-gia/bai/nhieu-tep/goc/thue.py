TY_LE = {"thuong": 0.1, "uu_dai": 0.05, "mien": 0.0}


def tien_thue(so_tien, loai="thuong"):
    """Thuế GTGT của số tiền theo loại, tính đến đồng."""
    return round(so_tien * TY_LE[loai])
