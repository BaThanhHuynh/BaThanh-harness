"""Test bộ chuyển đổi agy. Chạy: python -m unittest tac-tu/agy/test_chuyen.py (từ gốc repo)."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

DAY = Path(__file__).resolve().parent
sys.path.insert(0, str(DAY))
import chuyen  # noqa: E402

MAU = DAY.parent / "mau" / "agy"


def mau(ten, **sua):
    v = json.loads((MAU / f"{ten}.json").read_text(encoding="utf-8"))
    v.update(sua)
    return v


class VaoTest(unittest.TestCase):
    def test_lenh(self):
        d = chuyen.vao_claude(mau("PreToolUse-run_command"), "PreToolUse")
        self.assertEqual(d["tool_name"], "Bash")
        self.assertEqual(d["tool_input"]["command"], "python a.py")
        self.assertEqual(d["transcript_path"], "")
        self.assertTrue(d["session_id"])

    def test_sua(self):
        d = chuyen.vao_claude(mau("PreToolUse-edit_file"), "PreToolUse")
        self.assertEqual(d["tool_name"], "Edit")
        self.assertIn("old_string", d["tool_input"])
        self.assertIn("new_string", d["tool_input"])
        self.assertTrue(d["tool_input"]["file_path"].endswith("a.py"))

    def test_lenh_loi(self):
        d = chuyen.vao_claude(mau("PostToolUse-run_command-loi"), "PostToolUse")
        self.assertEqual(d["hook_event_name"], "PostToolUseFailure")
        self.assertIn("code 1", d["error"])
        d = chuyen.vao_claude(mau("PostToolUse-run_command-ok"), "PostToolUse")
        self.assertEqual(d["hook_event_name"], "PostToolUse")

    def test_stop(self):
        self.assertFalse(chuyen.vao_claude(mau("Stop"), "Stop")["stop_hook_active"])
        self.assertTrue(chuyen.vao_claude(mau("Stop", executionNum=3), "Stop")["stop_hook_active"])

    def test_doc_log_khong_phai_loi(self):
        v = mau("PostToolUse-read_file", result="build exited with code 2\nCommand exited with code 1.")
        self.assertEqual(chuyen.vao_claude(v, "PostToolUse")["hook_event_name"], "PostToolUse")

    def test_stop_nhac_khong_mat(self):
        sid = "test-stop-nhac"
        self.assertIsNone(chuyen.ra_agy({"systemMessage": "§13 bàn giao"}, "Stop", sid))
        self.assertIn("§13", chuyen.ra_agy(None, "PostInvocation", sid)["injectSteps"][0]["systemMessage"]["systemMessage"])

    def test_la(self):
        d = chuyen.vao_claude(mau("PreToolUse-update_steps"), "PreToolUse")
        self.assertEqual(d["tool_name"], "update_steps")


class RaTest(unittest.TestCase):
    def setUp(self):
        self.sid = "test-" + next(tempfile._get_candidate_names())

    def tearDown(self):
        chuyen.tep_hang(self.sid).unlink(missing_ok=True)

    def test_ra_chan(self):
        d = {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                    "permissionDecisionReason": "x"}}
        self.assertEqual(chuyen.ra_agy(d, "PreToolUse", self.sid), {"decision": "deny", "reason": "x"})

    def test_ra_dau_phien(self):
        d = {"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": "abc"}}
        self.assertEqual(chuyen.ra_agy(d, "SessionStart", self.sid),
                         {"injectSteps": [{"systemMessage": {"systemMessage": "abc"}}]})

    def test_ra_stop(self):
        self.assertEqual(chuyen.ra_agy({"decision": "block", "reason": "r"}, "Stop", self.sid),
                         {"decision": "continue", "reason": "r"})

    def test_hang_doi(self):
        self.assertEqual(chuyen.ra_agy({"decision": "block", "reason": "m1"}, "PostToolUseFailure", self.sid), {})
        ctx = {"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": "m2"}}
        self.assertEqual(chuyen.ra_agy(ctx, "PostToolUse", self.sid), {})
        ra = chuyen.ra_agy(None, "PostInvocation", self.sid)
        chu = ra["injectSteps"][0]["systemMessage"]["systemMessage"]
        self.assertIn("m1", chu)
        self.assertIn("m2", chu)
        self.assertIsNone(chuyen.ra_agy(None, "PostInvocation", self.sid))


def chay(stdin, su_kien, cwd):
    return subprocess.run([sys.executable, str(DAY / "chuyen.py"), su_kien], input=stdin.encode("utf-8"),
                          capture_output=True, cwd=cwd, timeout=30)


class DiemVaoTest(unittest.TestCase):
    def test_chan_reset(self):
        with tempfile.TemporaryDirectory() as tam:
            v = mau("PreToolUse-run_command", cwd=tam, conversationId="tu-kiem-agy-reset")
            v["toolCall"]["args"]["CommandLine"] = "git reset --hard"
            r = chay(json.dumps(v), "PreToolUse", tam)
            (chuyen.harness.VET_PHIEN / "tu-kiem-agy-reset.jsonl").unlink(missing_ok=True)  # không làm bẩn do-cong
        self.assertEqual(r.returncode, 0)
        self.assertEqual(json.loads(r.stdout.decode("utf-8"))["decision"], "deny")

    def test_nut_tat(self):  # nút /harness của Claude Code ghi «tat» -> hook agy không gọi harness
        cu_co, cu_main, goi = chuyen.CO_TAT, chuyen.harness.main, []
        with tempfile.TemporaryDirectory() as tam:
            chuyen.CO_TAT = Path(tam) / "co.txt"
            chuyen.harness.main = lambda: goi.append(1)
            try:
                chuyen.CO_TAT.write_text("tat", encoding="utf-8")
                self.assertEqual(chuyen.main(["chuyen.py", "PreToolUse"]), 0)
            finally:
                chuyen.CO_TAT, chuyen.harness.main = cu_co, cu_main
        self.assertEqual(goi, [])

    def test_stdin_hong(self):
        with tempfile.TemporaryDirectory() as tam:
            r = chay("{", "PreToolUse", tam)
        self.assertEqual(r.returncode, 0)
        self.assertEqual(r.stdout, b"")


class DungTest(unittest.TestCase):
    def test_dung(self):
        import dung
        with tempfile.TemporaryDirectory() as tam:
            h = Path(tam)
            self.assertTrue(dung.dung(h))
            g = h / ".gemini"
            self.assertIn("Hợp đồng Harness", (g / "AGENTS.md").read_text(encoding="utf-8"))
            self.assertIn("harness", json.loads((g / "config/hooks.json").read_text(encoding="utf-8")))
            tham_dinh = (g / "config/agents/tham-dinh.md").read_text(encoding="utf-8")
            self.assertIn("model: pro", tham_dinh)
            self.assertNotIn("tools:", tham_dinh)
            self.assertTrue((g / "config/skills/ghi-bai-hoc/SKILL.md").is_file())
            self.assertEqual(dung.dung(h), [])  # lần 2 không đổi gì
            self.assertFalse(list(g.rglob("*.bak-*")))
            (g / "AGENTS.md").write_text("<!-- harness: TẮT — nút /harness -->\nluật handoff", encoding="utf-8")
            self.assertEqual(dung.dung(h), [f"ghi {g / 'AGENTS.md'}"])  # bản nút /harness ghi khi tắt: được ghi đè
            for s in (g / "config/skills").iterdir():
                s.rmdir()  # gỡ junction trước khi TemporaryDirectory xoá cây (không đụng nguồn)

    def test_agents_la(self):
        import dung
        with tempfile.TemporaryDirectory() as tam:
            p = Path(tam) / ".gemini" / "AGENTS.md"
            p.parent.mkdir()
            p.write_text("của người dùng", encoding="utf-8")
            with self.assertRaises(dung.Dung):
                dung.dung(Path(tam))
            self.assertEqual(p.read_text(encoding="utf-8"), "của người dùng")


if __name__ == "__main__":
    unittest.main()
