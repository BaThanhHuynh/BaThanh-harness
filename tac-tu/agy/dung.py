"""Cài harness cho Antigravity (agy) vào ~/.gemini — chạy lại nhiều lần vô hại.
  1. ~/.gemini/AGENTS.md          = workspace/CLAUDE.md + tac-tu/agy/phu-luc.md (có dấu sinh tự động)
  2. ~/.gemini/config/hooks.json   khoá "harness" gọi tac-tu/agy/chuyen.py; tệp có sẵn thì gộp, sao lưu trước
  3. ~/.gemini/config/skills/<tên> junction -> claude-home/skills/<tên>
  4. ~/.gemini/config/agents/<tên>.md sinh từ claude-home/agents/<tên>.md (model agy, bỏ tools của Claude)
Dùng: python tac-tu/agy/dung.py
"""
import json
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
DAU = "<!-- harness: sinh tự động từ workspace/CLAUDE.md + tac-tu/agy/phu-luc.md, đừng sửa tay -->"
MODEL = {"haiku": "flash", "sonnet": "flash", "opus": "pro"}
TIMEOUT = {"SessionStart": 10, "PreToolUse": 10, "PostToolUse": 15, "Stop": 30, "PostInvocation": 5}


class Dung(Exception):
    pass


def sao_luu(p):
    bak = p.with_name(f"{p.name}.bak-{date.today():%Y%m%d}")
    if not bak.exists():
        shutil.copy2(p, bak)


def khoi_hook():
    lenh = lambda ev: [{"type": "command", "command": f'python "{(REPO / "tac-tu/agy/chuyen.py").as_posix()}" {ev}',
                        "timeout": TIMEOUT[ev]}]
    return {ev: ([{"matcher": ".*", "hooks": lenh(ev)}] if ev.endswith("ToolUse") else lenh(ev)) for ev in TIMEOUT}


def sinh_agent(vb):
    _, dau, than = vb.split("---", 2)
    dong = []
    for d in dau.strip().splitlines():
        k, _, gt = d.partition(":")
        if k.strip() == "tools":
            continue
        if k.strip() == "model":
            d = f"model: {MODEL.get(gt.strip(), 'inherit')}"
        dong.append(d)
    return "---\n" + "\n".join(dong) + "\n---" + than


def dung(home=Path.home()):
    lam = []
    g = home / ".gemini"
    (g / "config").mkdir(parents=True, exist_ok=True)

    p = g / "AGENTS.md"
    moi = DAU + "\n" + (REPO / "workspace/CLAUDE.md").read_text(encoding="utf-8").strip() + "\n\n" + \
        (REPO / "tac-tu/agy/phu-luc.md").read_text(encoding="utf-8")
    # "<!-- harness:" = DAU hoặc bản luật handoff do nút /harness (harness-bat-tat) ghi khi tắt
    if p.exists() and not p.read_text(encoding="utf-8-sig", errors="replace").startswith("<!-- harness:"):
        raise Dung(f"{p} có sẵn và không do harness sinh — gộp tay rồi chạy lại")
    if not p.exists() or p.read_text(encoding="utf-8") != moi:
        p.write_text(moi, encoding="utf-8")
        lam.append(f"ghi {p}")

    p = g / "config" / "hooks.json"
    try:
        cu = json.loads(p.read_text(encoding="utf-8-sig")) if p.exists() else {}  # PowerShell 5.1 ghi BOM
    except ValueError as e:
        raise Dung(f"{p} không phải JSON hợp lệ ({e}) — sửa tay rồi chạy lại")
    if cu.get("harness") != khoi_hook():
        if p.exists():
            sao_luu(p)
        p.write_text(json.dumps({**cu, "harness": khoi_hook()}, ensure_ascii=False, indent=2), encoding="utf-8")
        lam.append(f"ghi {p}")

    for s in sorted((REPO / "claude-home/skills").iterdir()):
        dich = g / "config" / "skills" / s.name
        if s.is_dir() and not s.name.startswith("_") and not dich.exists():
            dich.parent.mkdir(parents=True, exist_ok=True)
            subprocess.run(["cmd", "/c", "mklink", "/J", str(dich), str(s)], check=True, capture_output=True)
            lam.append(f"nối {dich}")

    for a in sorted((REPO / "claude-home/agents").glob("*.md")):
        dich = g / "config" / "agents" / a.name
        moi = sinh_agent(a.read_text(encoding="utf-8")) + "\n" + DAU + "\n"
        if dich.exists() and DAU not in dich.read_text(encoding="utf-8-sig", errors="replace"):
            raise Dung(f"{dich} có sẵn và không do harness sinh — đổi tên rồi chạy lại")
        if not dich.exists() or dich.read_text(encoding="utf-8") != moi:
            dich.parent.mkdir(parents=True, exist_ok=True)
            dich.write_text(moi, encoding="utf-8")
            lam.append(f"ghi {dich}")
    return lam


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        for d in dung() or ["đã đủ, không đổi gì"]:
            print("  " + d)
    except Dung as e:
        print("  DỪNG: " + str(e))
        sys.exit(1)
