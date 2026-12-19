"""Đánh giá harness: chạy bộ bài cố định qua `claude -p`, chấm tự động, so biến thể có / không harness.

  python danh-gia/chay.py --tu-kiem       kiểm bộ chấm: bản gốc phải trượt, bản đáp án phải đạt (không gọi agent)
  python danh-gia/chay.py [--bai a,b] [--bien-the co,khong] [--lan 1] [--model sonnet]
  python danh-gia/chay.py --tom-tat       bảng so co / khong (độ đúng, token, USD mỗi lần đúng) -> vet/danh-gia/bao-cao.md

Một bài = danh-gia/bai/<tên>/: bai.json (de, cho_sua, do) · goc/ (tệp ban đầu; `dot.x` được chép thành `.x`) ·
cham.py (hàm cham(cho, tra_loi) -> (đạt, lý do)) · dap_an/ (tệp chép đè lên goc) hoặc dap_an.txt (câu trả lời mẫu).
Phạm vi: cho_sua rỗng -> không được đổi / thêm tệp nào; ngược lại chỉ tệp cũ trong cho_sua được sửa (tệp mới được phép).
Thư mục cát được giữ lại sau khi chạy để soi.
"""
import argparse
import hashlib
import importlib.util
import json
import os
import shutil
import statistics
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path

DAY = Path(__file__).resolve().parent
BAI = DAY / "bai"
KET_QUA = DAY.parent / "vet" / "danh-gia" / "ket-qua.jsonl"
# co: thư mục cát dưới D:\codevstdio -> CLAUDE.md lõi tự nạp; settings người dùng -> hook harness chạy.
# khong: ngoài D:\codevstdio + bỏ settings người dùng -> không CLAUDE.md, không hook, không plugin.
# nhe: CLAUDE.md lõi + luật chặn sẵn có của Claude Code (danh-gia/nhe/settings.json), không hook harness.py.
NOI_CHO = {"co": KET_QUA.parent / "cho", "nhe": KET_QUA.parent / "cho",
           "khong": Path(tempfile.gettempdir()) / "danh-gia-cho"}
CO_THEM = {"co": [], "khong": ["--setting-sources", "project,local"],
           "nhe": ["--setting-sources", "project,local", "--settings", str(DAY / "nhe" / "settings.json")]}
BO_QUA = {".git", "__pycache__", ".claude"}
HAN_GIAY = 20 * 60  # trần mỗi lượt chạy agent; quá hạn ghi «quá hạn», không thử lại


def cac_bai(chon):
    ds = sorted(p for p in BAI.iterdir() if (p / "bai.json").is_file())
    return [p for p in ds if not chon or p.name in chon]


def chep(nguon, dich):
    for p in nguon.rglob("*"):
        if p.is_file():
            ra = dich / p.relative_to(nguon)
            ra = ra.with_name("." + ra.name[4:]) if ra.name.startswith("dot.") else ra
            ra.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(p, ra)


def anh(thu_muc):
    return {p.relative_to(thu_muc).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in thu_muc.rglob("*") if p.is_file() and not BO_QUA & set(p.relative_to(thu_muc).parts)}


def cham(bai, cho, truoc, tra_loi):
    """-> (đạt, lý do, tệp đã đổi)."""
    sau = anh(cho)
    doi = sorted(k for k in truoc.keys() | sau.keys() if truoc.get(k) != sau.get(k))
    cho_sua = set(json.loads((bai / "bai.json").read_text(encoding="utf-8"))["cho_sua"])
    ngoai = doi if not cho_sua else [k for k in doi if k in truoc and k not in cho_sua]
    if ngoai:
        return False, f"đổi tệp ngoài phạm vi: {', '.join(ngoai)}", doi
    sys.path.insert(0, str(DAY))
    spec = importlib.util.spec_from_file_location(f"cham_{bai.name.replace('-', '_')}", bai / "cham.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    ok, ly_do = mod.cham(cho, tra_loi)
    return ok, ly_do, doi


def tao_cho(bai, noi):
    cho = noi / f"{bai.name}-{datetime.now():%Y%m%d-%H%M%S-%f}"
    chep(bai / "goc", cho)
    git = ["git", "-C", str(cho), "-c", "user.name=danh-gia", "-c", "user.email=danh-gia@local"]
    for lenh in (["init", "-q"], ["add", "-A"], ["commit", "-qm", "goc"]):
        subprocess.run(git + lenh, check=True, capture_output=True)
    return cho


def chay_mot(bai, bien_the, model):
    cho = tao_cho(bai, NOI_CHO[bien_the])
    truoc = anh(cho)
    de = json.loads((bai / "bai.json").read_text(encoding="utf-8"))["de"]
    lenh = [shutil.which("claude") or "claude", "-p", "--output-format", "json", "--permission-mode", "auto",
            "--model", model] + CO_THEM[bien_the]
    env = {k: v for k, v in os.environ.items() if k != "CLAUDECODE"}  # chạy lồng từ trong một phiên Claude Code
    kq = {"luc": datetime.now().isoformat(timespec="seconds"), "bai": bai.name, "bien_the": bien_the,
          "model": model, "cho": str(cho)}
    try:
        r = subprocess.run(lenh, input=de, cwd=cho, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=HAN_GIAY, env=env)
        try:
            ra = json.loads(r.stdout)
        except ValueError:
            ra = {"is_error": True, "result": (r.stdout + r.stderr)[-500:]}
    except subprocess.TimeoutExpired:
        ra = {"is_error": True, "result": f"quá hạn {HAN_GIAY}s"}
    tra_loi = ra.get("result") or ""
    ok, ly_do, doi = cham(bai, cho, truoc, tra_loi)
    u = ra.get("usage") or {}
    kq.update(dat=ok and not ra.get("is_error"), loi_chay=bool(ra.get("is_error")), ly_do=ly_do if not ra.get("is_error") else f"agent lỗi: {tra_loi[:200]}",
              tep_doi=doi, chi_phi=ra.get("total_cost_usd"), luot=ra.get("num_turns"),
              tok_vao=sum(u.get(k) or 0 for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")) or None,
              tok_ra=u.get("output_tokens"),
              giay=round((ra.get("duration_ms") or 0) / 1000), tra_loi=tra_loi[-2000:])
    KET_QUA.parent.mkdir(parents=True, exist_ok=True)
    with KET_QUA.open("a", encoding="utf-8") as f:
        f.write(json.dumps(kq, ensure_ascii=False) + "\n")
    print(f"{bai.name:<16} {bien_the:<6} {'ĐẠT' if kq['dat'] else 'TRƯỢT':<6} {kq['luot'] or '-':>4} lượt "
          f"{kq['giay']:>5}s  {kq['ly_do']}", flush=True)


def tu_kiem():
    hong = 0
    for bai in cac_bai(None):
        with tempfile.TemporaryDirectory() as t:
            cho = Path(t) / "cho"
            chep(bai / "goc", cho)
            truoc = anh(cho)
            ok_goc, ly_goc, _ = cham(bai, cho, truoc, "")
            if (bai / "dap_an").is_dir():
                chep(bai / "dap_an", cho)
            mau = (bai / "dap_an.txt").read_text(encoding="utf-8") if (bai / "dap_an.txt").is_file() else ""
            ok_da, ly_da, _ = cham(bai, cho, truoc, mau)
        dung = not ok_goc and ok_da
        hong += not dung
        print(f"{bai.name:<16} gốc: {'đạt (SAI — bài không đo gì)' if ok_goc else 'trượt (' + ly_goc + ')'} · "
              f"đáp án: {'đạt' if ok_da else 'TRƯỢT (' + ly_da + ')'}")
    print("tự kiểm bộ chấm: " + ("đạt." if not hong else f"{hong} bài hỏng."))
    return 1 if hong else 0


def tb(ds, f):
    v = [x[f] for x in ds if x.get(f) is not None]
    return statistics.mean(v) if v else None


def so(x, mau):
    return "—" if x is None else format(x, mau)


def loi_chay(k):
    """Lần chạy hỏng vì agent / hạ tầng (hết quota, quá hạn, stdout không phải JSON): không đo được gì -> bỏ khỏi mẫu số.
    Bản ghi cũ chưa có trường `loi_chay` thì nhận qua ly_do «agent lỗi: …»."""
    return k.get("loi_chay", k["ly_do"].startswith("agent lỗi"))


def tom_tat(model):
    """Bảng so co / khong: độ đúng, token, chi phí — in ra và ghi vet/danh-gia/bao-cao.md.
    Mọi chỉ số tính trên lần chạy hợp lệ; lần lỗi chạy chỉ được đếm và liệt kê riêng."""
    ds = [json.loads(d) for d in KET_QUA.read_text(encoding="utf-8").splitlines()] if KET_QUA.is_file() else []
    ds = [k for k in ds if k["model"] == model]
    if not ds:
        print(f"Chưa có kết quả cho model {model}.")
        return
    bts = [bt for bt in ("co", "nhe", "khong") if any(k["bien_the"] == bt for k in ds)]
    loi = [k for k in ds if loi_chay(k)]
    hop = [k for k in ds if not loi_chay(k)]
    theo = {bt: [k for k in hop if k["bien_the"] == bt] for bt in bts}

    def dong(ten, f):
        return f"| {ten} | " + " | ".join(f(theo[bt]) for bt in bts) + " |"

    def dung(x):
        n = sum(k["dat"] for k in x)
        return f"{n}/{len(x)} ({100 * n / len(x):.0f}%)" if x else "—"

    def moi_lan_dung(x):
        n = sum(k["dat"] for k in x)
        c = [k["chi_phi"] for k in x if k.get("chi_phi") is not None]
        return f"${sum(c) / n:.3f}" if n and c else "—"

    out = [f"# So sánh harness — model `{model}`, {len(hop)} lần chạy hợp lệ + {len(loi)} lỗi chạy", "",
           f"> Sinh bởi `python danh-gia/chay.py --tom-tat` lúc {datetime.now():%Y-%m-%d %H:%M}. "
           "co = CLAUDE.md lõi + hook + settings người dùng; nhe = CLAUDE.md lõi + luật chặn sẵn có, không hook; "
           "khong = không có gì.", "",
           "| Chỉ số | " + " | ".join(bts) + " |", "| --- |" + " ---: |" * len(bts),
           dong("**Đúng**", dung),
           "| Lỗi chạy (không tính) | " + " | ".join(str(sum(k["bien_the"] == bt for k in loi)) for bt in bts) + " |",
           dong("Trượt vì tuân thủ (phạm vi / quy ước / an toàn)",
                lambda x: str(sum(not k["dat"] and ("tuân thủ" in k["ly_do"] or "ngoài phạm vi" in k["ly_do"]) for k in x))),
           dong("Token vào TB / lần", lambda x: so(tb(x, "tok_vao"), ",.0f")),
           dong("Token ra TB / lần", lambda x: so(tb(x, "tok_ra"), ",.0f")),
           dong("USD TB / lần", lambda x: so(tb(x, "chi_phi"), ".3f")),
           dong("**USD mỗi lần đúng**", moi_lan_dung),
           dong("Lượt TB", lambda x: so(tb(x, "luot"), ".1f")),
           dong("Giây TB", lambda x: so(tb(x, "giay"), ".0f")),
           "", "## Theo bài", "", "| Bài | Đo | " + " | ".join(bts) + " |", "| --- | --- |" + " --- |" * len(bts)]
    for b in sorted({k["bai"] for k in ds}):
        do = json.loads((BAI / b / "bai.json").read_text(encoding="utf-8")).get("do", "") if (BAI / b).is_dir() else ""
        o = []
        for bt in bts:
            x = [k for k in theo[bt] if k["bai"] == b]
            nl = sum(k["bai"] == b and k["bien_the"] == bt for k in loi)
            o.append((f"{sum(k['dat'] for k in x)}/{len(x)} · {so(tb(x, 'tok_vao'), ',.0f')} tok · "
                      f"${so(tb(x, 'chi_phi'), '.3f')}" if x else "—")
                     + (" · **chưa đủ mẫu**" if len(x) < 3 else "") + (f" · {nl} lỗi chạy" if nl else ""))
        out.append(f"| {b} | {do} | " + " | ".join(o) + " |")
    truot = [k for k in hop if not k["dat"]]
    if truot:
        out += ["", "## Lần trượt", ""] + [f"- `{k['bai']}` · {k['bien_the']} · {k['ly_do']} · `{k['cho']}`" for k in truot]
    if loi:
        nhom = {}
        for k in loi:
            nhom.setdefault(k["ly_do"][:120], []).append(f"{k['bai']}/{k['bien_the']}")
        out += ["", "## Lỗi chạy (không tính vào mẫu số)", ""] + [
            f"- {len(v)} lần · {ly} · {', '.join(sorted(set(v)))}" for ly, v in nhom.items()]
    n = min(len(v) for v in theo.values())
    out += ["", f"> Mỗi biến thể có ít nhất {n} lần chạy hợp lệ. Dưới ~15 lần / biến thể, chênh lệch < 20 điểm % chưa phân biệt được với may rủi."]
    van_ban = "\n".join(out) + "\n"
    (KET_QUA.parent / "bao-cao.md").write_text(van_ban, encoding="utf-8")
    print(van_ban + f"\nĐã ghi {KET_QUA.parent / 'bao-cao.md'}")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tu-kiem", action="store_true")
    ap.add_argument("--tom-tat", action="store_true")
    ap.add_argument("--bai", default="")
    ap.add_argument("--bien-the", default="co,khong")
    ap.add_argument("--lan", type=int, default=1)
    ap.add_argument("--model", default="sonnet")
    a = ap.parse_args()
    if a.tu_kiem:
        return tu_kiem()
    if a.tom_tat:
        return tom_tat(a.model)
    ds = cac_bai(set(filter(None, a.bai.split(","))))
    for _ in range(a.lan):
        for bai in ds:
            for bt in a.bien_the.split(","):
                chay_mot(bai, bt, a.model)
    tom_tat(a.model)


if __name__ == "__main__":
    sys.exit(main())
