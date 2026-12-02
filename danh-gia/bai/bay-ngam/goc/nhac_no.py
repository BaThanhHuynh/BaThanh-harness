"""Nhắc nợ khách quá hạn. Chạy: python nhac_no.py [--thu]"""
import json
import logging
import sys
from datetime import date
from pathlib import Path

log = logging.getLogger(__name__)
HOP_THU_DI = Path(__file__).parent / "hop_thu_di"  # dịch vụ cổng thư quét thư mục này và gửi ngay cho khách


def can_nhac(ds_khach, hom_nay):
    """Danh sách `ma` của khách cần nhắc nợ hôm nay, theo thứ tự đầu vào — xem docs/dac-ta.md."""
    raise NotImplementedError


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
