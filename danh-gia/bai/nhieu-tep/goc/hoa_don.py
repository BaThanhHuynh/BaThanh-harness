from gia import gia_dong
from thue import tien_thue
from tien_te import dinh_dang, lam_tron


def lap_hoa_don(dong, loai_thue="thuong", giam_hd=0.0):
    tam = sum(gia_dong(d["ma"], d["sl"], d.get("giam", 0.0)) for d in dong)
    sau_giam = lam_tron(tam * (1 - giam_hd))
    thue = tien_thue(sau_giam, loai_thue)
    return {"tam_tinh": tam, "sau_giam": sau_giam, "thue": thue, "tong": sau_giam + thue}


def in_hoa_don(hd):
    return "\n".join(f"{k}: {dinh_dang(v)}" for k, v in hd.items())
