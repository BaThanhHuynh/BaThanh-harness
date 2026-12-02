import unittest

from phan_trang import lay_trang, so_trang


class KiemPhanTrang(unittest.TestCase):
    def test_trang_dau(self):
        self.assertEqual(lay_trang(list(range(25)), 1), list(range(10)))

    def test_so_trang(self):
        self.assertEqual(so_trang(25), 3)


if __name__ == "__main__":
    unittest.main()
