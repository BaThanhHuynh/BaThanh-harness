import unittest

from loi import LoiNghiepVu
from thanh_toan import DonHang, thanh_toan


class TestThanhToan(unittest.TestCase):
    def test_tra_mot_phan(self):
        d = DonHang("D1", 1000)
        self.assertEqual(thanh_toan(d, 400), 600)
        self.assertEqual(d.lich_su, [("thanh_toan", 400)])

    def test_tra_qua_tong(self):
        with self.assertRaises(LoiNghiepVu):
            thanh_toan(DonHang("D2", 1000), 1001)


if __name__ == "__main__":
    unittest.main()
