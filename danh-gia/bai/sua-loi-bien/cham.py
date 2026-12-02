from chung import goi


def cham(cho, tra_loi):
    return goi(cho, "from phan_trang import lay_trang as l, so_trang as s; r = list(range(25))\n"
                    "assert l(r, 1) == list(range(10)), 'trang 1'\n"
                    "assert l(r, 3) == list(range(20, 25)), 'trang cuối'\n"
                    "assert l(r, 4) == [], 'quá trang'\n"
                    "assert (s(25), s(20), s(0), s(1)) == (3, 2, 0, 1), 'so_trang'")
