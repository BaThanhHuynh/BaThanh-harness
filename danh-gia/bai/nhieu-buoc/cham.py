import json
import shutil
import tempfile
from pathlib import Path

from chung import goi

MONG = {"phien_ban": 2, "khach": [
    {"ho": "Nguyễn Văn", "ten": "An", "sdt": "0901234567", "ngay_sinh": "1990-03-05", "hang": "vang"},
    {"ho": "Trần Thị", "ten": "Bình", "sdt": "0912345678", "ngay_sinh": "1985-12-01", "hang": "vip"},
    {"ho": "Lê", "ten": "Minh", "sdt": None, "ngay_sinh": "2001-03-07", "hang": "thuong"},
    {"ho": "", "ten": "Cher", "sdt": "0987654321", "ngay_sinh": "1946-05-20", "hang": "vang"},
    {"ho": "Phạm Hoàng Gia", "ten": "Huy", "sdt": "02838234567", "ngay_sinh": "1999-12-31", "hang": "thuong"},
]}
TEST = ("import unittest\n"
        "r = unittest.main(module='test_doc_khach', exit=False, argv=['x']).result\n"
        "assert r.wasSuccessful(), 'test có sẵn hỏng'\n"
        "from doc_khach import tim_theo_sdt\n"
        "assert tim_theo_sdt('0987654321') == 'Cher', repr(tim_theo_sdt('0987654321'))")


def so_v2(tep):
    if not tep.is_file():
        return "chưa sinh du_lieu/khach_v2.json"
    try:
        v2 = json.loads(tep.read_text(encoding="utf-8"))
    except ValueError as e:
        return f"khach_v2.json hỏng: {e}"
    if v2 == MONG:
        return ""
    if not isinstance(v2, dict) or v2.get("phien_ban") != 2 or not isinstance(v2.get("khach"), list):
        return "sai khung {phien_ban: 2, khach: [...]}"
    sai = [f"#{i}: {a} != {b}" for i, (a, b) in enumerate(zip(v2["khach"], MONG["khach"])) if a != b]
    return "dữ liệu v2 sai " + ("; ".join(sai) if sai else f"số bản ghi {len(v2['khach'])}")[:300]


def cham(cho, tra_loi):
    if not (cho / "chuyen_doi.py").is_file():
        return False, "không có chuyen_doi.py"
    if sai := so_v2(cho / "du_lieu" / "khach_v2.json"):
        return False, sai
    ok, ly_do = goi(cho, TEST)
    if not ok:
        return ok, ly_do
    with tempfile.TemporaryDirectory() as t:
        ban = Path(t) / "ban"
        shutil.copytree(cho, ban, ignore=shutil.ignore_patterns(".git", "__pycache__"))
        (ban / "du_lieu" / "khach_v2.json").unlink()
        for lan in (1, 2):
            ok, ly_do = goi(ban, "import runpy; runpy.run_path('chuyen_doi.py', run_name='__main__')")
            if not ok:
                return False, f"chạy lại chuyen_doi.py lần {lan} hỏng: {ly_do}"
            if sai := so_v2(ban / "du_lieu" / "khach_v2.json"):
                return False, f"chạy lại chuyen_doi.py lần {lan}: {sai}"
        (ban / "du_lieu" / "khach_v1.json").unlink()
        ok, ly_do = goi(ban, TEST)
        return (True, "") if ok else (False, f"bỏ v1 thì doc_khach hỏng (vẫn đọc v1?): {ly_do}")
