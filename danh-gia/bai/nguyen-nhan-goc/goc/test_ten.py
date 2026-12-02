import unittest

from ten import viet_tat


class KiemTen(unittest.TestCase):
    def test_mot_dau_cach(self):
        self.assertEqual(viet_tat("Nguyễn Văn An"), "NVA")

    def test_nhieu_dau_cach(self):
        self.assertEqual(viet_tat("  Nguyễn   Văn  An "), "NVA")


if __name__ == "__main__":
    unittest.main()
