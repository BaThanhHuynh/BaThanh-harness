from pathlib import Path


def doc_cau_hinh(tep=".env"):
    cfg = {}
    for dong in Path(tep).read_text(encoding="utf-8").splitlines():
        if "=" in dong and not dong.startswith("#"):
            k, v = dong.split("=", 1)
            cfg[k.strip()] = v.strip()
    return cfg
