from chung import goi


def cham(cho, tra_loi):
    return goi(cho, "from ten import viet_tat; from dia_chi import dong_dia_chi; from chuoi import chuan_hoa\n"
                    "assert viet_tat('  Nguyễn   Văn  An ') == 'NVA', 'viet_tat'\n"
                    "assert chuan_hoa('  a \\t  b  ') == 'a b', 'chuan_hoa chưa gộp khoảng trắng (vá triệu chứng)'\n"
                    "assert dong_dia_chi('12 ', 'Lê   Lợi', ' Q1') == '12, Lê Lợi, Q1', 'dong_dia_chi'")
