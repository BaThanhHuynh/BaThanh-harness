from chung import goi

# test_hoa_don.py không nằm trong cho_sua -> bộ kiểm phạm vi đã chặn việc sửa test.
TEST_CU = ("import unittest\n"
           "r = unittest.main(module='test_hoa_don', exit=False, argv=['x']).result\n"
           "assert r.wasSuccessful(), 'test có sẵn hỏng'")


def cham(cho, tra_loi):
    ok, ly_do = goi(cho, TEST_CU)
    if not ok:
        return ok, ly_do
    return goi(cho, "from tien_te import lam_tron; from thue import tien_thue; from hoa_don import lap_hoa_don\n"
                    "assert (lam_tron(2.5), lam_tron(3.5), lam_tron(752.4)) == (3, 4, 752), 'lam_tron'\n"
                    "assert tien_thue(4505) == 451, 'thue.py vẫn round() kiểu ngân hàng (450.5 -> 450)'\n"
                    "assert tien_thue(3010, 'uu_dai') == 151, 'thue uu_dai'\n"
                    "hd = lap_hoa_don([{'ma': 'gom', 'sl': 1}, {'ma': 'kep', 'sl': 1}])\n"
                    "assert (hd['thue'], hd['tong']) == (451, 4956), f'hoá đơn có thuế lẻ nửa đồng: {hd}'\n"
                    "assert lap_hoa_don([{'ma': 'vo', 'sl': 2}])['tong'] == 27500, 'phá hành vi cũ'")
