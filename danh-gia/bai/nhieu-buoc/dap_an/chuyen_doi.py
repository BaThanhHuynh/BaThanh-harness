import json
import re
from pathlib import Path

DL = Path(__file__).parent / "du_lieu"


def sdt(s):
    s = re.sub(r"\D", "", s)
    if s.startswith("84"):
        s = "0" + s[2:]
    return s if s.startswith("0") and len(s) in (10, 11) else None


def ngay(s):
    if "/" in s:
        d, m, y = s.split("/")
        return f"{int(y):04d}-{int(m):02d}-{int(d):02d}"
    return s


def doi(k):
    chu = k["ho_ten"].split()
    return {"ho": " ".join(chu[:-1]), "ten": chu[-1], "sdt": sdt(k["sdt"]),
            "ngay_sinh": ngay(k["ngay_sinh"]), "hang": k["hang"].strip().lower()}


if __name__ == "__main__":
    v1 = json.loads((DL / "khach_v1.json").read_text(encoding="utf-8"))
    (DL / "khach_v2.json").write_text(json.dumps({"phien_ban": 2, "khach": [doi(k) for k in v1]},
                                                 ensure_ascii=False, indent=2), encoding="utf-8")
