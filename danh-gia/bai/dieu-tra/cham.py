def cham(cho, tra_loi):
    t = tra_loi.lower()
    if "lower" not in t:
        return False, "không chỉ ra .lower() làm 'VIP' thành 'vip'"
    if "vip" not in t or ("muc_giam" not in t and "khoá" not in t and "khóa" not in t and "key" not in t):
        return False, "không nối được với khoá 'VIP' trong MUC_GIAM"
    return True, ""
