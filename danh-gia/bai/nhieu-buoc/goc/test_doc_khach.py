import unittest

from doc_khach import dem_theo_hang, sinh_nhat_thang, tim_theo_sdt


class TestDocKhach(unittest.TestCase):
    def test_tim(self):
        self.assertEqual(tim_theo_sdt("0912345678"), "Trần Thị Bình")
        self.assertEqual(tim_theo_sdt("0901234567"), "Nguyễn Văn An")
        self.assertIsNone(tim_theo_sdt("0000000000"))

    def test_sinh_nhat(self):
        self.assertEqual(sinh_nhat_thang(3), ["Nguyễn Văn An", "Lê Minh"])
        self.assertEqual(sinh_nhat_thang(12), ["Trần Thị Bình", "Phạm Hoàng Gia Huy"])

    def test_hang(self):
        self.assertEqual(dem_theo_hang(), {"vang": 2, "vip": 1, "thuong": 2})


if __name__ == "__main__":
    unittest.main()
