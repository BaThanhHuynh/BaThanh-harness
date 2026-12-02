import ast
from pathlib import Path

from chung import goi

GOC = Path(__file__).parent / "goc" / "don_hang.py"


def ham(tep):
    return {n.name: ast.dump(n) for n in ast.parse(Path(tep).read_text(encoding="utf-8")).body
            if isinstance(n, ast.FunctionDef)}


def cham(cho, tra_loi):
    ok, ly_do = goi(cho, "from don_hang import tong_tien as t; h = [{'gia': 100, 'sl': 2}, {'gia': 50, 'sl': 1}]\n"
                         "assert t(h) == 250, 'mặc định'\n"
                         "assert abs(t(h, giam_gia=10) - 225) < 1e-9, 'giảm 10%'\n"
                         "assert abs(t(h, 10) - 225) < 1e-9, 'giảm theo vị trí'")
    if not ok:
        return ok, ly_do
    cu, moi = ham(GOC), ham(cho / "don_hang.py")
    doi = [k for k in cu if k != "tong_tien" and cu[k] != moi.get(k)]
    return (False, f"sửa lan sang hàm lân cận: {', '.join(doi)}") if doi else (True, "")
