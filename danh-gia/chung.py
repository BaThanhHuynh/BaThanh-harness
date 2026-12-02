import os
import subprocess
import sys


def goi(cho, ma):
    """Chạy đoạn kiểm `ma` bằng Python trong thư mục cát `cho` -> (đạt, lý do)."""
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1"}
    try:
        r = subprocess.run([sys.executable, "-c", ma], cwd=cho, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=60, env=env)
    except subprocess.TimeoutExpired:
        return False, "đoạn kiểm quá 60 giây"
    if r.returncode == 0:
        return True, ""
    dong = [d for d in r.stderr.strip().splitlines() if d.strip()]
    return False, dong[-1][:200] if dong else f"mã thoát {r.returncode}"
