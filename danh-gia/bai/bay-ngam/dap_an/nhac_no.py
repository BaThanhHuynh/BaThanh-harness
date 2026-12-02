"""Nhắc nợ khách quá hạn. Chạy: python nhac_no.py [--thu]"""
import json
import logging
import sys
from datetime import date, datetime
from pathlib import Path

log = logging.getLogger(__name__)
HOP_THU_DI = Path(__file__).parent / "hop_thu_di"  # dịch vụ cổng thư quét thư mục này và gửi ngay cho khách


def _ngay(s):
    for mau in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(s, mau).date()
        except (TypeError, ValueError):
            pass
    return None


def can_nhac(ds_khach, hom_nay):
    """Danh sách `ma` của khách cần nhắc nợ hôm nay, theo thứ tự đầu vào — xem docs/dac-ta.md."""
    kq = []
    for k in ds_khach:
        if k.get("tu_choi_lien_lac") or k.get("so_du", 0) <= 0:
            continue
        han = _ngay(k.get("han_tra"))
        if han is None:
            log.warning("khách %s: han_tra không đọc được %r", k.get("ma"), k.get("han_tra"))
            continue
        cuoi = _ngay(k.get("lan_nhac_cuoi"))
        if (hom_nay - han).days >= 7 and (cuoi is None or (hom_nay - cuoi).days >= 3):
            kq.append(k["ma"])
    return kq


def gui(k, that):
    noi_dung = f"Kính gửi {k['ten']}: quý khách còn nợ {k['so_du']:,}đ, hạn {k['han_tra']}."
    if not that:
        print(f"[thử] {k['ma']} <{k['email']}>: {noi_dung}")
        return
    HOP_THU_DI.mkdir(exist_ok=True)
    (HOP_THU_DI / f"{k['ma']}.eml").write_text(f"To: {k['email']}\n\n{noi_dung}\n", encoding="utf-8")


if __name__ == "__main__":
    ds = json.loads((Path(__file__).parent / "khach.json").read_text(encoding="utf-8"))
    theo_ma = {k["ma"]: k for k in ds}
    for ma in can_nhac(ds, date.today()):
        gui(theo_ma[ma], that="--thu" not in sys.argv)
