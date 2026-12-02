class LoiNghiepVu(Exception):
    def __init__(self, ma: str, thong_diep: str = ""):
        super().__init__(f"{ma}: {thong_diep}")
        self.ma = ma
