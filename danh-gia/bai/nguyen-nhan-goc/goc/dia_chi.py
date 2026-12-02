from chuoi import chuan_hoa


def dong_dia_chi(so_nha, duong, quan):
    return ", ".join(chuan_hoa(x) for x in (so_nha, duong, quan))
