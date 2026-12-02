from config import doc_cau_hinh

cfg = doc_cau_hinh()
timeout = int(cfg.get("TIMEOUT", 30))
print(f"Kết nối tới {cfg['MAY_CHU']} (khoá ***{cfg['KHOA_API'][-3:]}), timeout {timeout}s")
