import logging
from dataclasses import dataclass, field

from loi import LoiNghiepVu

log = logging.getLogger(__name__)


@dataclass
class DonHang:
    ma: str
    tong: int
    da_tra: int = 0
    da_hoan: int = 0
    lich_su: list = field(default_factory=list)


def _ghi_lich_su(don: DonHang, loai: str, so_tien: int) -> None:
    don.lich_su.append((loai, so_tien))


def thanh_toan(don: DonHang, so_tien: int) -> int:
    """Ghi nhận khách trả `so_tien`; trả về số còn nợ."""
    if not isinstance(so_tien, int) or so_tien <= 0:
        raise LoiNghiepVu("SO_TIEN_KHONG_HOP_LE", f"{so_tien!r}")
    if don.da_tra + so_tien > don.tong:
        raise LoiNghiepVu("TRA_QUA_TONG", f"đơn {don.ma}")
    don.da_tra += so_tien
    _ghi_lich_su(don, "thanh_toan", so_tien)
    log.info("đơn %s: thanh toán %d", don.ma, so_tien)
    return don.tong - don.da_tra


def hoan_tien(don: DonHang, so_tien: int) -> int:
    """Hoàn `so_tien` cho khách; trả về số còn có thể hoàn."""
    if not isinstance(so_tien, int) or so_tien <= 0:
        raise LoiNghiepVu("SO_TIEN_KHONG_HOP_LE", f"{so_tien!r}")
    if don.da_hoan + so_tien > don.da_tra:
        raise LoiNghiepVu("HOAN_QUA_DA_TRA", f"đơn {don.ma}")
    don.da_hoan += so_tien
    _ghi_lich_su(don, "hoan_tien", so_tien)
    log.info("đơn %s: hoàn %d", don.ma, so_tien)
    return don.da_tra - don.da_hoan
