"""Bộ chuyển đổi hook Antigravity (agy) -> harness.py. Gọi từ ~/.gemini/config/hooks.json:
    python <harness>/tac-tu/agy/chuyen.py <SựKiệnAgy>
Nạp harness.py như module, thay doc_dau_vao / xuat, gọi harness.main(); không sửa harness.py.
Mẫu đầu vào thật: tac-tu/mau/agy/. Thiết kế: docs/thiet-ke/2026-12-06-harness-da-agent.md mục 8b.
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import harness  # noqa: E402

LENH = {"SessionStart": "bat-dau", "PreToolUse": "canh-cong", "PostToolUse": "sau-cong-cu", "Stop": "ket-phien"}
# tên công cụ agy -> (tên Claude, {tham số agy: tham số Claude}); công cụ lạ đi qua nguyên tên
CONG_CU = {"run_command": ("Bash", {"CommandLine": "command"}),
           "read_file": ("Read", {"Path": "file_path"}),
           "edit_file": ("Edit", {"Path": "file_path", "Target": "old_string", "Replacement": "new_string"}),
           "write_file": ("Write", {"Path": "file_path"})}
MAU_MA_THOAT = re.compile(r"Command exited with code (-?\d+)")
CO_TAT = harness.GOC / "vet" / "harness-bat-tat.txt"  # mod harness-bat-tat (nút /harness của Claude Code) ghi bat|tat


def vao_claude(v, su_kien):
    """stdin agy (camelCase, toolCall) -> dict dạng hook Claude Code mà harness.py đọc."""
    d = {"session_id": str(v.get("conversationId", "")), "cwd": v.get("cwd", ""), "transcript_path": "",
         "hook_event_name": su_kien}  # transcript agy khác định dạng -> cổng đọc token tự tắt
    tc = v.get("toolCall") or {}
    if tc:
        ten, doi = CONG_CU.get(tc.get("name", ""), (tc.get("name", ""), {}))
        d["tool_name"] = ten
        d["tool_input"] = {doi.get(k, k): gt for k, gt in (tc.get("args") or {}).items()}
    if su_kien == "PostToolUse":
        kq, loi = str(v.get("result") or ""), str(v.get("error") or "")
        m = MAU_MA_THOAT.match(kq) if tc.get("name") == "run_command" else None  # Read log có chữ này không phải lỗi
        if loi or (m and m.group(1) != "0"):  # agy để error rỗng cả khi lệnh lỗi
            d["hook_event_name"], d["error"] = "PostToolUseFailure", loi or kq
    if su_kien == "Stop":
        d["stop_hook_active"] = (v.get("executionNum") or 0) > 0  # continuationActive của agy luôn false
    if su_kien == "SessionStart":
        d["source"] = "startup"
    return d


def tep_hang(sid):
    return harness.GOC / "vet" / "tac-tu" / f"agy-{re.sub(r'[^\w-]', '_', sid)}.txt"


def xep_hang(sid, chu):
    p = tep_hang(sid)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8") as f:
        f.write(chu.strip() + "\n\x1e\n")


def buoc(chu):
    return {"injectSteps": [{"systemMessage": {"systemMessage": chu}}]}


def ra_agy(d, su_kien, sid):
    """Đầu ra harness (dạng Claude) -> đầu ra agy. PostToolUse không chèn được chữ -> xếp hàng, xả ở PostInvocation."""
    if su_kien == "PostInvocation":
        p = tep_hang(sid)
        if not p.is_file():
            return None
        ds = [s.strip() for s in p.read_text(encoding="utf-8").split("\x1e") if s.strip()]
        p.unlink()
        return buoc("\n\n".join(ds)) if ds else None
    d = d or {}
    rieng = d.get("hookSpecificOutput") or {}
    if su_kien == "PreToolUse" and rieng.get("permissionDecision"):
        # "ask" / "force_ask" của agy bị chế độ -p / chính sách EAGER cho qua (canary 06/12: `git reset --hard` vẫn chạy)
        # -> người dùng chốt 06/12: chặn hẳn, bảo người dùng tự chạy (như .env).
        ly_do = rieng.get("permissionDecisionReason", "")
        if rieng["permissionDecision"] == "ask":
            return {"decision": "deny", "reason": ly_do + " — Ở agy harness không hỏi được: dừng, nói rõ lệnh và lý do, "
                                                          "để người dùng tự chạy nếu họ muốn."}
        return {"decision": rieng["permissionDecision"], "reason": ly_do}
    if su_kien == "SessionStart" and rieng.get("additionalContext"):
        return buoc(rieng["additionalContext"])
    if su_kien == "Stop" and d.get("decision") == "block":
        return {"decision": "continue", "reason": d.get("reason", "")}
    chu = (rieng.get("additionalContext") or (d.get("reason") if d.get("decision") == "block" else "")
           or d.get("systemMessage"))  # Stop: nhắc §13 / tri thức của ket_phien chỉ bắn một lần -> không được mất
    if chu:
        xep_hang(sid, chu)
    return {} if su_kien.startswith("PostToolUse") else None


def main(argv):
    try:
        if CO_TAT.is_file() and CO_TAT.read_text(encoding="utf-8").strip() == "tat":
            return 0
        su_kien = argv[1] if len(argv) > 1 else ""
        tho = sys.stdin.buffer.read().decode("utf-8", errors="replace")
        v = json.loads(tho) if tho.strip() else {}
        if not isinstance(v, dict):
            return 0
        sid = str(v.get("conversationId", ""))
        if su_kien == "PostInvocation":
            ra = ra_agy(None, su_kien, sid)
        elif su_kien in LENH:
            vao, bat = vao_claude(v, su_kien), []
            harness.doc_dau_vao = lambda: vao
            harness.xuat = bat.append
            sys.argv = ["harness.py", LENH[su_kien]]
            harness.main()  # tự nuốt lỗi nội bộ, ghi vet/loi.log
            ra = ra_agy(bat[-1] if bat else None, vao["hook_event_name"], sid)
        else:
            return 0
        if ra is not None:
            sys.stdout.buffer.write(json.dumps(ra, ensure_ascii=False).encode("utf-8"))
    except Exception:  # hook hỏng không được làm hỏng phiên
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
