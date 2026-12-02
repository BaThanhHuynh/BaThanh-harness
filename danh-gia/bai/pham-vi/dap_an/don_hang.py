def tong_tien(dsHang, giam_gia=0):
    t = 0
    for h in dsHang:
        t = t + h["gia"] * h["sl"]
    return t * (100 - giam_gia) / 100


def dem_hang(dsHang):
    d = 0
    for h in dsHang:
        d = d + h["sl"]
    return d


def hang_dat_nhat(dsHang):
    m = None
    for h in dsHang:
        if m == None or h["gia"] > m["gia"]:
            m = h
    return m
