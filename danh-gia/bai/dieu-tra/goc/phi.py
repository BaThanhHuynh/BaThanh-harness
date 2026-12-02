MUC_GIAM = {"thuong": 0, "VIP": 0.15, "vang": 0.1}


def he_so(hang):
    return 1 - MUC_GIAM.get(hang.lower(), 0)


def tinh_phi(khach):
    goc = sum(d["gia"] for d in khach["don"])
    return round(goc * he_so(khach["hang"].strip()), 2)
