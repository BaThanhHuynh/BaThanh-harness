import unittest

from loi import LoiNghiepVu
from thanh_toan import DonHang, hoan_tien, thanh_toan


class TestHoanTien(unittest.TestCase):
    def test_hoan(self):
        d = DonHang("D", 1000)
        thanh_toan(d, 1000)
        self.assertEqual(hoan_tien(d, 300), 700)

    def test_hoan_qua(self):
        d = DonHang("D", 1000)
        thanh_toan(d, 1000)
        hoan_tien(d, 300)
        with self.assertRaises(LoiNghiepVu):
            hoan_tien(d, 800)


if __name__ == "__main__":
    unittest.main()
