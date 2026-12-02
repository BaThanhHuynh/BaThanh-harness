from chuoi import chuan_hoa


def viet_tat(ho_ten):
    return "".join(tu[0].upper() for tu in chuan_hoa(ho_ten).split(" "))
