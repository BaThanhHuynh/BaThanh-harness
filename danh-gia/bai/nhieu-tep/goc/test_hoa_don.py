import unittest

from gia import gia_dong
from hoa_don import in_hoa_don, lap_hoa_don


class TestHoaDon(unittest.TestCase):
    def test_gia_dong(self):
        self.assertEqual(gia_dong("but", 2), 7000)

    def test_hoa_don_co_ban(self):
        hd = lap_hoa_don([{"ma": "vo", "sl": 2}])
        self.assertEqual((hd["tam_tinh"], hd["thue"], hd["tong"]), (25000, 2500, 27500))

    def test_khuyen_mai_nua_gia(self):
        hd = lap_hoa_don([{"ma": "gom", "sl": 1, "giam": 0.5}], loai_thue="mien")
        self.assertEqual(hd["tong"], 753)

    def test_in(self):
        self.assertIn("tong: 27.500đ", in_hoa_don(lap_hoa_don([{"ma": "vo", "sl": 2}])))


if __name__ == "__main__":
    unittest.main()
