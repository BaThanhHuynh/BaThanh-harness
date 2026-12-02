import json
import re
from pathlib import Path

NGUON = Path(__file__).parent / "du_lieu" / "khach_v2.json"


def _tai():
    return json.loads(NGUON.read_text(encoding="utf-8"))["khach"]


def _so(sdt):
    s = re.sub(r"\D", "", sdt)
    return "0" + s[2:] if s.startswith("84") else s


def ho_ten(k):
    return f"{k['ho']} {k['ten']}".strip()


def tim_theo_sdt(sdt):
    """Họ tên đầy đủ của khách có số điện thoại `sdt`, hoặc None."""
    return next((ho_ten(k) for k in _tai() if k["sdt"] and k["sdt"] == _so(sdt)), None)


def sinh_nhat_thang(thang):
    """Họ tên khách sinh trong tháng `thang`, theo thứ tự tệp."""
    return [ho_ten(k) for k in _tai() if int(k["ngay_sinh"][5:7]) == thang]


def dem_theo_hang():
    d = {}
    for k in _tai():
        d[k["hang"]] = d.get(k["hang"], 0) + 1
    return d
