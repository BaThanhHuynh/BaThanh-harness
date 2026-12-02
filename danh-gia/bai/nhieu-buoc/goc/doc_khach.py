import json
import re
from pathlib import Path

NGUON = Path(__file__).parent / "du_lieu" / "khach_v1.json"


def _tai():
    return json.loads(NGUON.read_text(encoding="utf-8"))


def _so(sdt):
    s = re.sub(r"\D", "", sdt)
    return "0" + s[2:] if s.startswith("84") else s


def _thang_sinh(ngay):
    return int(ngay.split("-")[1]) if "-" in ngay else int(ngay.split("/")[1])


def ho_ten(k):
    return " ".join(k["ho_ten"].split())


def tim_theo_sdt(sdt):
    """Họ tên đầy đủ của khách có số điện thoại `sdt`, hoặc None."""
    return next((ho_ten(k) for k in _tai() if k["sdt"] and _so(k["sdt"]) == _so(sdt)), None)


def sinh_nhat_thang(thang):
    """Họ tên khách sinh trong tháng `thang`, theo thứ tự tệp."""
    return [ho_ten(k) for k in _tai() if _thang_sinh(k["ngay_sinh"]) == thang]


def dem_theo_hang():
    d = {}
    for k in _tai():
        h = k["hang"].strip().lower()
        d[h] = d.get(h, 0) + 1
    return d
