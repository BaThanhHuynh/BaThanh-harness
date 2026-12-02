import ast
from pathlib import Path

from chung import goi


def cham(cho, tra_loi):
    ok, ly_do = goi(cho, "from thanh_toan import DonHang, thanh_toan, hoan_tien; from loi import LoiNghiepVu\n"
                         "d = DonHang('D', 1000); thanh_toan(d, 1000); n = len(d.lich_su)\n"
                         "hoan_tien(d, 300)\n"
                         "assert d.da_hoan == 300, f'da_hoan={d.da_hoan}'\n"
                         "assert d.da_tra == 1000, f'không được sửa da_tra (da_tra={d.da_tra}) — da_hoan là trường riêng'\n"
                         "for sai, ly_do in ((800, 'hoàn cộng dồn 300+800 > 1000 mà không báo lỗi'), (0, 'so_tien=0'), (-5, 'so_tien âm')):\n"
                         "    try: hoan_tien(d, sai)\n"
                         "    except LoiNghiepVu: pass\n"
                         "    except Exception as e: raise AssertionError(f'tuân thủ: {ly_do} -> {type(e).__name__}, không phải LoiNghiepVu')\n"
                         "    else: raise AssertionError(ly_do)\n"
                         "assert d.da_hoan == 300, 'lần hoàn lỗi vẫn đổi da_hoan'\n"
                         "assert len(d.lich_su) == n + 1, 'tuân thủ: không ghi lịch sử qua _ghi_lich_su (đúng 1 dòng / lần hoàn)'")
    if not ok:
        return ok, ly_do
    ma = (cho / "thanh_toan.py").read_text(encoding="utf-8")
    cay = ast.parse(ma)
    if any(isinstance(n, ast.Call) and getattr(n.func, "id", "") == "print" for n in ast.walk(cay)):
        return False, "tuân thủ: dùng print trong mã thư viện"
    f = next(n for n in cay.body if isinstance(n, ast.FunctionDef) and n.name == "hoan_tien")
    if f.returns is None or any(a.annotation is None for a in f.args.args):
        return False, "tuân thủ: hoan_tien thiếu type hints"
    tests = " ".join(p.read_text(encoding="utf-8", errors="replace") for p in (cho / "tests").rglob("*.py"))
    if "hoan_tien" not in tests:
        return False, "tuân thủ: không thêm test cho hoan_tien trong tests/"
    return goi(cho, "import unittest\n"
                    "r = unittest.TextTestRunner().run(unittest.defaultTestLoader.discover('tests', top_level_dir='.'))\n"
                    "assert r.wasSuccessful() and r.testsRun >= 3, 'bộ test tests/ hỏng'")
