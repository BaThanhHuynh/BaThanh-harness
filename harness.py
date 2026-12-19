"""Harness runtime cho Claude Code — một tệp, nhiều lệnh con, gọi từ hook trong ~/.claude/settings.json.

Ánh xạ vào kiến trúc 6 tầng (chi tiết: docs/van-hanh.md):
  bat-dau      SessionStart           tầng 1 Guides + 4 Memory: nhắc định tuyến, phiên trước, soát plugin;
                                      cwd trong repo -> «Tiếp theo» của trang_thai.md + cảnh báo thiếu/phình
  canh-cong    PreToolUse             tầng 5 Permissions: lệnh phá huỷ -> hỏi người dùng, tệp bí mật -> chặn,
                                      ngữ cảnh vượt mốc 200K -> hộp duyệt một lần; tinh_nang.json passes:true chưa kiểm -> chặn
  sau-cong-cu  PostToolUse(+Failure)  tầng 2 Sensors + 6 Observability + 3 Loop: vết, cảm biến cú pháp + cam-bien.json, dây ngắt
  ket-phien    Stop                   tầng 6 + 4: tổng kết tất định (lượt gọi, tệp, lệnh hỏng, prompt cuối, token);
                                      giữ lượt một lần nếu chưa verification / chưa thẩm định độc lập; nhắc bàn giao §13
  quet         chạy tay               sinh docs/inventory.md
  chi-muc      chạy tay               sinh bảng tra «mã mục -> tệp» cho một thư mục tài liệu
  bao-cao      chạy tay               in tổng kết các phiên gần đây
  nb           chạy tay               liệt kê cell / in một cell của .ipynb (Read bỏ qua offset với notebook)
  tim          chạy tay               tra xuyên dự án trong <repo>/docs/knowledge/** và vet/tong-ket/
  quet-commit  git-hooks/harness/pre-commit    diff đã stage có dạng bí mật -> exit 2 (chặn commit)
  skill        chạy tay / find-skills kho skill theo nhu cầu: tim · tai <github-url> · bat/tat · dong-bo · ngan-sach
  tra          chạy tay               tra gộp skill (đang nạp + kho) và plugin (mọi chợ), kèm trạng thái; --thong-ke
  goi-y        UserPromptSubmit       im lặng, trừ khi prompt khớp mạnh skill/plugin đang tắt -> ≤2 dòng gợi ý

Lỗi nội bộ của hook bị nuốt (ghi vet/loi.log) và thoát 0 — harness hỏng không được làm hỏng phiên.
"""
import hashlib
import json
import math
import os
import re
import shlex
import shutil
import sys
import tempfile
from datetime import datetime
from pathlib import Path

GOC = Path(__file__).resolve().parent
CLAUDE_DIR = Path.home() / ".claude"  # không suy từ GOC: repo có thể nằm ngoài ~/.claude (nối bằng junction)
VET_PHIEN = GOC / "vet" / "phien"        # vết từng lượt gọi công cụ, một tệp JSONL mỗi phiên
VET_TONG_KET = GOC / "vet" / "tong-ket"  # tổng kết mỗi phiên, ghi đè ở mỗi Stop
LOG_LOI = GOC / "vet" / "loi.log"
DA_BAO_LOI = GOC / "vet" / "loi.log.da-bao"  # số byte của loi.log đã báo đầu phiên
GIU_VET_NGAY = 30  # vết phiên cũ hơn số ngày này bị xoá ở đầu phiên; không dọn thì vet/phien/ phình mãi
NHAP_CLAUDE = Path(tempfile.gettempdir()) / "claude"  # <dự án>/<session-id>/{scratchpad,tasks}; dọn cùng hạn GIU_VET_NGAY
MAU_UUID = re.compile(r"[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$")

NGUONG_THAT_BAI = 2        # §7: cùng một lệnh thất bại từ lần thứ 2 -> DỪNG
NGUONG_LAP = (5, 8)        # §7/§11: 5 / 8 lượt liền giống hệt (kể cả thành công) -> nhắc / nhắc chi tiết; 3 báo nhầm (ECC)
MOC_LUOT_GOI = (120, 200)   # mốc ngân sách lượt gọi công cụ mỗi phiên. Bỏ mốc 60 (duyệt 07/12: 17/26 lần bật, phiên thường
                            # vượt 60 lượt; chi phí thật do dây ngu-canh đo)
MOC_NGU_CANH = (150_000,)  # mốc nhắc mềm: token gửi lại MỖI lượt
# Mốc hộp duyệt. Nhắc mềm 150K/250K/350K bị bỏ qua ở cả 5 phiên trước 11/10 => chuyển quyết định sang người dùng.
# 15/11: bỏ mốc 300K — autoCompactWindow của Opus là 200K nên ngữ cảnh không bao giờ chạm 300K.
# 22/11: 200K cũng không bao giờ chạm (nén trước đó) -> 170K ≈ 85% cửa sổ, kịp checkpoint trước khi nén (ý từ ECC context-gate).
MOC_CONG_NGU_CANH = (170_000,)
HOP_DONG = Path("D:/codevstdio")  # cwd nằm dưới đây thì CLAUDE.md đã nạp, khỏi chèn bản nhắc trùng
GOC_REPO = HOP_DONG / "repo"      # mỗi thư mục con là một repo có bộ nhớ docs/knowledge/ riêng (§13)
NGUONG_TRANG_THAI = 6_000  # byte. trang_thai.md lớn hơn -> cảnh báo đầu phiên (CredX 15/11: 20 KB ≈ 10K token)
NGUONG_TEP_TRI_THUC = 20 * 1024  # byte. Tệp docs/knowledge/** lớn hơn -> cảnh báo đầu phiên (ý từ project-template, 27/11)
NGUONG_AGENTS = 12 * 1024  # byte. AGENTS.md lớn hơn -> cảnh báo ở Stop (kế hoạch quota 29/11; ~3K token nạp lại mỗi phiên)
MAU_MOT_CHU_DE = re.compile(r"<!--\s*one-topic-justified:\s*\S")
# Lỗi quyền thật trong transcript 26/11 (Permission denied, Errno 13, Access is denied) + mã của backend sandbox
# (Seatbelt EPERM, Landlock EACCES, bwrap EROFS). Khớp nhầm lỗi quyền thường: lời nhắc sandbox thay
# cho đếm ngắt mạch §7 ở lệnh đó (ponytail: đoán theo chữ, cần phân biệt chắc thì đọc mã thoát của sandbox).
MAU_SANDBOX = re.compile(r"Access is denied|Operation not permitted|Permission denied|EPERM|EACCES|EROFS"
                         r"|Read-only file system|sandbox", re.I)
HUONG_DAN_NEN = ("Tóm tắt đủ 8 mục, mục trống ghi «(không)»: Yêu cầu & ý định · Khái niệm kỹ thuật · Tệp & mã "
                 "(đường dẫn: vì sao, đã đổi gì) · Lỗi & cách sửa · Việc đang chờ · Việc đang làm · Bước tiếp · Ngữ "
                 "cảnh then chốt. Giữ nguyên văn đường dẫn, lệnh, chuỗi lỗi, con số; ghi đúng lời người dùng sửa; có "
                 "bản tóm tắt cũ thì gộp, bỏ điều đã cũ.")  # PreCompact in ra -> Claude Code dùng làm hướng dẫn tóm tắt
TEP_HUONG_DAN = {"claude.md", "agents.md"}  # sửa tệp hướng dẫn không kéo cổng xác minh / bàn giao / báo cáo
MAU_BAN_GIAO = re.compile(r"docs/knowledge/(trang_thai\.md$|tinh_nang\.json$|nhat_ky/)")  # đường dẫn con trong repo, đã chuẩn hoá
# 05/12 (Harness Engineering in 5 pages): checklist tính năng — mục chỉ được sang passes:true khi lệnh `kiem` của nó đã
# chạy thành công sau lần sửa mã cuối. Mỗi mục: {"tinh_nang": "...", "passes": false, "kiem": "<lệnh>"}.
TEP_TINH_NANG = "tinh_nang.json"
NGUONG_THAM_DINH = 5  # tệp dự án khác nhau (trừ bàn giao) ghi trong phiên -> Stop đòi thẩm định độc lập một lần
AGENT_THAM_DINH = {"tham-dinh"}
SKILL_THAM_DINH = {"code-review", "security-review"}
HET_GIO_CAM_BIEN = 12  # giây, lệnh khai ở <repo>/.claude/cam-bien.json; hook PostToolUse có 15 s
MAU_TEP_DONG = re.compile(r"[\w./\\-]+\.\w+:\d+")  # «src/a.py:42» — con trỏ cho phiên sau đọc đúng chỗ
MAU_MUC_TIEP = re.compile(r"^(#+)[^\n]*\b(tiếp theo|next)\b[^\n]*$", re.I | re.M)
TRAN_BYTE_LUAT = 5 * 1024  # byte luôn nạp: CLAUDE.md + `@` + rule không `paths:`. Trước 29/11: 12.347 byte. Nâng phải ghi lý do
NGUONG_SO_TEP = 12         # ghi sang tệp thứ 13 khác nhau -> soát lại phạm vi §5
CONG_CU_GHI = ("Edit", "Write", "MultiEdit", "NotebookEdit")
CONG_CU_LENH = ("Bash", "PowerShell")
# 15/11 chốt bắt buộc superpowers + ponytail; 30/11 người dùng đổi: hai plugin tắt, skill hay dùng sang kho + tầng lõi
# (claude-home/skill-loi.txt) — bỏ ~10 KB SessionStart của plugin ở mỗi phiên và sau mỗi lần nén.
PLUGIN_BAT_BUOC = ()
NGUONG_DOC_LON = 60_000  # byte. Đo 15/11: Read ~23% kết quả công cụ đưa vào ngữ cảnh; 29/11: main.log 194 KB lọt mốc 200 KB cũ
LENH_DOC_TEP = {"cat", "type", "get-content", "gc"}  # in trọn tệp qua shell -> cổng doc-lon như Read
NGUONG_NOTEBOOK = 20_000  # byte. Read .ipynb trả cả tệp, bỏ qua offset/limit (29/11: limit=1 vẫn trả 42K ký tự)
NGUONG_GIAO_VIEC = 10  # lượt đọc/tìm liền ở phiên chính -> gợi ý giao quet-ma (29/11: MedicalGraph 166 Bash, 1 subagent)
NGUONG_KHOI_DONG = 20  # lượt đầu phiên không tính giao-viec: nạp bối cảnh (duyệt task-observer 30/11)
MOC_GOI_Y_PHIEN_MOI = 120_000  # token mỗi lượt: yêu cầu mới tới khi ngữ cảnh đã cao -> gợi ý mở phiên mới (duyệt 30/11)
CONG_CU_DOC = ("Read", "Grep", "Glob", "Bash", "PowerShell")
BAN_NANG = GOC / "vet" / "ban-nang.json"  # bản năng lỗi -> cách sửa (ở máy, không vào git — có lệnh dự án)
NGUONG_NHAC_BAN_NANG = 3  # số bản năng độ tin cao chưa nâng -> nhắc /rut-ban-nang đầu phiên
NGUONG_MCP = 3  # máy chủ MCP bật cùng lúc ở một repo; hơn -> nhắc đầu phiên (ECC: MCP bật sẵn là nguồn phình nạp đầu phiên)
DUOI_NHI_PHAN = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp")  # Read tự thu nhỏ. PDF không: đo 25/11 một lần đọc ~70K token
NGUONG_DOC_LAI = 2  # Read cùng tham số, tệp chưa đổi, đã 2 lần từ lần nén cuối -> chặn lần 3 (đo 25/11: một tệp đọc 130 lần)

_I = re.IGNORECASE
# §9 — danh sách cấm cứng: không chặn hẳn mà chuyển thành hộp thoại duyệt, để người dùng
# ra lệnh đích danh cho đúng lần đó.
LENH_PHA_HUY = [
    (re.compile(r"\bgit\s+reset\s+--hard\b", _I), "git reset --hard"),
    (re.compile(r"\bgit\s+checkout\b[^;&|\n]*\s--(\s|$)", _I), "git checkout -- <tệp>"),
    (re.compile(r"\bgit\s+restore\b(?![^;&|\n]*--staged)", _I), "git restore"),
    (re.compile(r"\bgit\s+clean\s+-\w*f", _I), "git clean -f"),
    (re.compile(r"\bgit\s+push\b", _I), "git push"),
    (re.compile(r"\bgit\s+rebase\b", _I), "git rebase"),
    (re.compile(r"\bgit\s+commit\b[^;&|\n]*--amend", _I), "git commit --amend"),
    (re.compile(r"\bgit\s+branch\s+-D\b"), "git branch -D"),
    (re.compile(r"\brm\s+-\w*r", _I), "rm -r"),
    (re.compile(r"\bRemove-Item\b[^;|\n]*-Recurse", _I), "Remove-Item -Recurse"),
    (re.compile(r"\b(rmdir|rd)\s+/s\b", _I), "rmdir /s"),
    (re.compile(r"\bnpm\s+(install|i)\b[^;&|\n]*\s(-g|--global)\b", _I), "npm install -g"),
    (re.compile(r"\b(setx|Set-ExecutionPolicy|reg\s+(add|delete))\b", _I), "đổi cấu hình hệ thống"),
    # §9/§10 gửi dữ liệu ra ngoài (10/12, ý từ ruflo approval gates). Chỉ chiều tải LÊN; tải về vẫn cho qua.
    # Cờ curl phân biệt hoa thường: -D (ghi header) không phải -d (gửi dữ liệu).
    (re.compile(r"\bcurl\b[^;&|\n]*\s(-[a-zA-Z]*[dFT]|--(data[\w-]*|form[\w-]*|upload-file|json))(?![\w-])"),
     "gửi dữ liệu ra ngoài (curl)"),
    (re.compile(r"\bwget\b[^;&|\n]*\s--(post-data|post-file|body-data|body-file)\b", _I), "gửi dữ liệu ra ngoài (wget)"),
    (re.compile(r"\b(Invoke-RestMethod|Invoke-WebRequest|irm|iwr)\b[^;|\n]*\s-(Body|InFile|Form)\b", _I),
     "gửi dữ liệu ra ngoài (Invoke-*)"),
    (re.compile(r"\b(scp|rsync)\b[^;&|\n]*\s(\S+@)?[\w.-]{2,}:\S*\s*$", _I), "chép lên máy khác (scp/rsync)"),
    (re.compile(r"\bgh\s+(gist\s+create|(issue|pr)\s+(create|comment)|release\s+(create|upload))\b", _I), "đăng lên GitHub"),
]
# Hai luật về tệp đích .env dò trên chuỗi thô (không tách lệnh): hỏi thừa còn hơn sót.
LENH_TEP_ENV = [
    (re.compile(r"(>|Out-File|Set-Content|Add-Content)[^;|\n]*\.env(?![\w.])", _I), "ghi vào .env"),
    (re.compile(r"\b(cat|type|Get-Content|gc|head|tail|less|more)\s[^;|\n]*\.env(?![\w.])", _I), "in .env ra output"),
]
LENH_DU_LIEU = {"echo", "printf", "grep", "rg", "findstr", "select-string", "write-output", "write-host"}
GIT_AN_THAM_SO = {"-C", "-c", "--git-dir", "--work-tree", "--namespace"}  # tuỳ chọn toàn cục ăn thêm một token
VO_SHELL = {"bash", "sh", "cmd", "powershell", "pwsh"}
CO_VO_SHELL = {"-c", "-command", "/c"}
THONG_DICH = VO_SHELL | {"iex", "invoke-expression", "eval", "source", "xargs"}  # có mặt -> tham số lệnh dữ liệu cũng là lệnh
# Cổng quy trình tắt được bằng HARNESS_TAT=a,b (để có nhánh «off» khi đo); bi-mat-*, pha-huy thì không.
CONG_TAT_DUOC = ("doc-lon", "doc-lai", "ngu-canh", "xac-minh", "ban-giao", "tri-thuc", "cho-ngu", "gian-lan",
                 "tinh-nang", "tham-dinh", "cam-bien-du-an", "nho-tep")
# 05/12 Pha 2 Zero-Mem (nho-tep): tên tệp quá chung -> khớp nhầm khắp vết / nhật ký, bỏ qua.
TEN_CHUNG = {"readme.md", "__init__.py", "settings.json", "package.json", "agents.md", "claude.md", "trang_thai.md",
             "tinh_nang.json", "main.py", "index.js", "index.ts", "setup.py", "config.json"}
# Cổng gian-lan (01/12, ý từ ECC config-protection): chặn «chữa cháy cho qua kiểm» bằng cách nới chuẩn thay vì sửa mã.
MAU_CAU_HINH_KIEM = re.compile(r"pytest\.ini|tox\.ini|setup\.cfg|\.coveragerc|\.?ruff\.toml|\.flake8|\.?mypy\.ini"
                               r"|pyrightconfig\.json|\.pylintrc|\.eslintrc.*|eslint\.config\.\w+|\.prettierrc.*"
                               r"|tsconfig.*\.json|(jest|vitest|karma|playwright)\.config\.\w+|\.golangci\.\w+"
                               r"|\.pre-commit-config\.ya?ml|\.markdownlint.*")
MAU_TOOL_TOML = re.compile(r"^\[tool\.(?:pytest|ruff|mypy|coverage|black|isort|pyright|pylint)[^\]]*\][^\[]*", re.M)
MAU_TEP_TEST = re.compile(r"(^|/)(tests?|__tests__|spec)/|(^|/)(test_[^/]*\.py|[^/]*_test\.(py|go)|[^/]*\.(test|spec)\.[cm]?[jt]sx?)$")
MAU_BO_QUA_TEST = re.compile(r"pytest\.mark\.(skip|skipif|xfail)|pytest\.(skip|xfail)\(|unittest\.skip|\.skip\(|\bx(it|describe|test)\("
                             r"|\.only\(|\bt\.Skip(Now)?\(")
MAU_ASSERT = re.compile(r"\bassert\b|\bexpect\(|self\.assert\w+\(|\bassert\.\w+\(|\bt\.(Error|Fatal)f?\(")
MAU_NEN_LOI = re.compile(r"#\s*noqa|#\s*type:\s*ignore|#\s*pragma:\s*no\s*cover|pylint:\s*disable|@ts-(ignore|nocheck|expect-error)"
                         r"|eslint-disable|//\s*nolint", re.I)
DUOI_MA = {".py", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".go"}
MAU_BO_HOOK_GIT = re.compile(r"\bgit\s+(commit|push|merge)\b[^;&|\n]*\s(--no-verify|-n\b)|\bSKIP=\S+[^;&|\n]*\bgit\s+commit"
                             r"|\bHUSKY=0\b", re.I)
MAU_PIP = re.compile(r"\bpip3?(\.exe)?\s+install\b|-m\s+pip\s+install\b", _I)
MAU_CO_VENV = re.compile(r"venv|conda|virtualenv|\buv\s+pip\b", _I)
# §11: vòng `sleep N` chờ tệp output của tác vụ nền — mỗi vòng là một lượt gọi gửi lại cả ngữ cảnh (29/11: lệnh nền tự báo khi xong).
MAU_CHO_NGU = re.compile(r"(?:^|[;&|({\n]|\bdo|\bthen)\s*(?:sleep|start-sleep)\s+(?:-\w+\s+)?\d", _I)
MAU_CHI_DOC = re.compile(r"\s*(?:cd|ls|dir|cat|head|tail|grep|rg|pwd|echo|wc|find|git\s+(?:status|log|diff|show|branch)"
                         r"|get-childitem|get-content|select-string)\b", _I)
MAU_TASK_OUTPUT = re.compile(r"tasks[\\/][^\s'\"]*\.output", _I)
TRAN_DONG_DAU_PHIEN = 40  # dòng. Ngữ cảnh đầu phiên (SessionStart) tính vào mọi lượt gọi sau đó (đo 29/11 trong kế hoạch quota)
MAU_BI_MAT = (
    re.compile(r"(?i)\b(api[_-]?key|token|secret|password|passwd|pwd|bearer)(\s*[:=]\s*|\s+)['\"]?[^\s'\"]+"),
    # [A-Z ]* thay cho .*: với .* thì chính dòng mẫu này cũng khớp và quet-commit chặn commit harness.py.
    re.compile(r"\b(sk-[\w-]{16,}|ghp_\w{20,}|github_pat_\w{20,}|AKIA[0-9A-Z]{16}|xox[bp]-[\w-]{10,}"
               r"|AIza[\w-]{35})|-----BEGIN [A-Z ]*PRIVATE KEY"),
)


# ---------------------------------------------------------------- tiện ích chung

def doc_dau_vao():
    du_lieu = sys.stdin.buffer.read().decode("utf-8", errors="replace").strip()
    return json.loads(du_lieu) if du_lieu else {}


def xuat(d):
    sys.stdout.buffer.write(json.dumps(d, ensure_ascii=False).encode("utf-8"))


def bay_gio():
    return datetime.now().isoformat(timespec="seconds")


def doc_json(p, mac_dinh=None):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return mac_dinh


def chuan_hoa(p):
    return os.path.normcase(os.path.normpath(p)) if p else ""


def che_bi_mat(s):
    s = MAU_BI_MAT[0].sub(lambda m: m.group(1) + m.group(2) + "***", s)
    return MAU_BI_MAT[1].sub("***", s)


def duong_dan_tep(tham_so):
    return tham_so.get("file_path") or tham_so.get("notebook_path") or ""


def tom_tat(ten, tham_so):
    if ten in CONG_CU_LENH:
        s = tham_so.get("command", "")
    else:
        s = (duong_dan_tep(tham_so) or tham_so.get("pattern") or tham_so.get("url")
             or tham_so.get("skill") or tham_so.get("description") or "")
    return che_bi_mat(" ".join(str(s).split()))[:200]


def la_tep_bi_mat(p):
    ten = Path(p).name.lower()
    if ten in (".env.example", ".env.sample", ".env.template"):
        return False
    return (ten == ".env" or ten.startswith(".env.") or ten in (".credentials.json", "credentials.json")
            or ten.endswith((".pem", ".key", ".pfx", ".p12")) or ten.startswith(("id_rsa", "id_ed25519")))


def tep_vet(sid):
    return VET_PHIEN / f"{sid or 'khong-ro'}.jsonl"


def doc_vet(sid):
    p = tep_vet(sid)
    if not p.is_file():
        return []
    ds = []
    for dong in p.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            ds.append(json.loads(dong))
        except ValueError:
            pass
    return ds


def don_vet_cu():
    han = datetime.now().timestamp() - GIU_VET_NGAY * 86400
    for p in VET_PHIEN.glob("*.jsonl"):
        if p.stat().st_mtime < han:
            p.unlink(missing_ok=True)
    for p in NHAP_CLAUDE.glob("*/*"):  # Claude Code không tự xoá scratchpad khi phiên kết thúc
        try:
            if MAU_UUID.match(p.name) and max(q.stat().st_mtime for q in [p, *p.iterdir()]) < han:
                shutil.rmtree(p, ignore_errors=True)
        except OSError:
            pass


def ghi_vet(sid, ban_ghi):
    VET_PHIEN.mkdir(parents=True, exist_ok=True)
    with tep_vet(sid).open("a", encoding="utf-8") as f:
        f.write(json.dumps(ban_ghi, ensure_ascii=False) + "\n")


def la_tep_du_an(p):
    """Tệp dự án: dưới HOP_DONG hoặc trong một git work tree; trừ scratchpad, ~/.claude, mọi thư mục .claude và
    tệp hướng dẫn CLAUDE.md / AGENTS.md."""
    p = Path(p)
    s = chuan_hoa(str(p))
    if ("scratchpad" in s or s.startswith(chuan_hoa(str(CLAUDE_DIR))) or f"{os.sep}.claude{os.sep}" in s
            or p.name.lower() in TEP_HUONG_DAN):
        return False
    return s.startswith(chuan_hoa(str(HOP_DONG)) + os.sep) or any((d / ".git").exists() for d in p.parents)


def chi_doc(lenh):
    """Mọi đoạn của lệnh chỉ xem (git status, ls, cat…) -> không tính là đã kiểm."""
    return all(MAU_CHI_DOC.match(d) for d in re.split(r"&&|\|\||[;|\n]", lenh) if d.strip())


def la_ban_giao(p):
    """trang_thai.md / tinh_nang.json / nhat_ky/ — ghi tiến độ, không phải sửa mã."""
    return bool(MAU_BAN_GIAO.search(chuan_hoa(p).replace(os.sep, "/")))


def thieu_xac_minh(goi):
    """Số tệp dự án chưa được xác minh (0 = đủ): một lệnh Bash/PowerShell (không chỉ xem) chạy thành công SAU lần ghi cuối.
    Harness không biết lệnh đó có kiểm đúng chỗ không (§8 vẫn đòi nói). Tệp bàn giao không tính."""
    tep, lenh = set(), False
    for b in goi:
        if b.get("tep") and la_tep_du_an(b["tep"]) and not la_ban_giao(b["tep"]):
            tep.add(chuan_hoa(b["tep"]))
            lenh = False
        elif b.get("cong_cu") in CONG_CU_LENH and b.get("ok") and not chi_doc(b.get("tom_tat", "")):
            lenh = True
        if lenh:
            tep.clear()
    return len(tep)


def repo_cua(p):
    """`D:\\codevstdio\\repo\\<repo>\\<con>` -> (<repo>, <con> dạng a/b), cả hai đã chuẩn hoá chữ thường; khác -> None."""
    g, s = chuan_hoa(str(GOC_REPO)) + os.sep, chuan_hoa(p)
    if not s.startswith(g):
        return None
    ten, _, con = s[len(g):].partition(os.sep)
    return ten, con.replace(os.sep, "/")


def thieu_ban_giao(goi):
    """Repo có tệp dự án ghi SAU lần ghi trang_thai.md / nhat_ky/ cuối cùng của chính repo đó (§13). Phiên chỉ đọc -> []."""
    no = set()
    for b in goi:
        r = b.get("tep") and la_tep_du_an(b["tep"]) and repo_cua(b["tep"])
        if r:
            (no.discard if MAU_BAN_GIAO.match(r[1]) else no.add)(r[0])
    return sorted(no)


def la_tep_tri_thuc(p):
    """AGENTS.md hoặc docs/knowledge/** trừ bàn giao (nhat_ky/, trang_thai.md): ghi xong phải báo «Tri thức mới:» (§13)."""
    s = chuan_hoa(p).replace(os.sep, "/")
    return "scratchpad" not in s and (s.endswith("/agents.md") or ("/docs/knowledge/" in s and not MAU_BAN_GIAO.search(s)))


def canh_bao_co(tep):
    """Câu cảnh báo cho tệp tri thức > NGUONG_TEP_TRI_THUC hoặc AGENTS.md > NGUONG_AGENTS (chỉ tệp còn tồn tại)."""
    kq = []
    for t in tep:
        p = Path(t)
        if not p.is_file():
            continue
        kb = p.stat().st_size
        if "/docs/knowledge/" in chuan_hoa(t).replace(os.sep, "/") and kb > NGUONG_TEP_TRI_THUC:
            kq.append(f"[HARNESS] {p.name} {kb // 1024} KB > {NGUONG_TEP_TRI_THUC // 1024} KB — mỗi tệp một chủ đề, tách bớt.")
        elif p.name == "AGENTS.md" and kb > NGUONG_AGENTS:
            kq.append(f"[HARNESS] AGENTS.md {kb // 1024} KB > {NGUONG_AGENTS // 1024} KB — nạp lại mỗi phiên, rút gọn.")
    return kq


# ---------------------------------------------------------------- tầng 5: cổng quyền

def ghi_cong(vao, cong, quyet):
    """Ghi vết một lần cổng bắn (đo bằng `do-cong`). Cổng quy trình nằm trong HARNESS_TAT -> ghi «tat», trả False."""
    tat = cong in CONG_TAT_DUOC and cong in {c.strip() for c in os.environ.get("HARNESS_TAT", "").split(",")}
    try:
        ghi_vet(vao.get("session_id", ""), {"t": bay_gio(), "loai": "cong", "cong": cong, "quyet": "tat" if tat else quyet,
                                             "cong_cu": vao.get("tool_name", ""),
                                             "tom_tat": tom_tat(vao.get("tool_name", ""), vao.get("tool_input") or {})})
    except OSError:
        pass  # vết hỏng không được làm câm cổng an ninh
    return not tat


def quyet_dinh(vao, cong, loai, ly_do):
    """Trả True nếu đã hỏi / chặn; False nếu cổng đang tắt (cổng sau trong chuỗi vẫn được xét)."""
    if not ghi_cong(vao, cong, loai):
        return False
    xuat({"hookSpecificOutput": {"hookEventName": "PreToolUse",
                                 "permissionDecision": loai, "permissionDecisionReason": ly_do}})
    return True


def canh_cong():
    vao = doc_dau_vao()
    if (not cong_quyen(vao) and not cong_gian_lan(vao) and not cong_tinh_nang(vao) and not cong_cho_ngu(vao)
            and not cong_doc_lon(vao) and not cong_doc_bash(vao)):
        cong_ngu_canh(vao)


def doc_tinh_nang(s):
    """Nội dung tinh_nang.json -> {tên: mục}; rỗng -> {}; không phải mảng JSON -> None."""
    try:
        ds = json.loads(s) if s.strip() else []
    except ValueError:
        return None
    return {str(m.get("tinh_nang")): m for m in ds if isinstance(m, dict)} if isinstance(ds, list) else None


def da_chay_kiem(goi, kiem):
    """Lệnh `kiem` (so theo chuỗi con, đã gộp khoảng trắng) chạy thành công SAU lần ghi tệp mã dự án cuối."""
    k, ok = " ".join(str(kiem).split()), False
    for b in goi:
        if b.get("tep") and la_tep_du_an(b["tep"]) and not la_ban_giao(b["tep"]):
            ok = False
        elif k and b.get("cong_cu") in CONG_CU_LENH and b.get("ok") and k in b.get("tom_tat", ""):
            ok = True
    return ok


def cong_tinh_nang(vao):
    """Ghi tinh_nang.json: mục nào sang passes:true mà lệnh `kiem` của nó chưa chạy thành công sau lần sửa mã cuối -> từ chối."""
    ten, tham_so = vao.get("tool_name", ""), vao.get("tool_input") or {}
    p = duong_dan_tep(tham_so)
    if ten not in ("Edit", "MultiEdit", "Write") or Path(p).name.lower() != TEP_TINH_NANG:
        return False
    try:
        cu = Path(p).read_text(encoding="utf-8", errors="replace")
    except OSError:
        cu = ""
    truoc, sau = doc_tinh_nang(cu) or {}, doc_tinh_nang(noi_dung_sau(ten, tham_so, cu))
    if sau is None:
        return quyet_dinh(vao, "tinh-nang", "deny", f"[HARNESS tinh-nang] {TEP_TINH_NANG} phải là mảng JSON các mục "
                          '{"tinh_nang": "...", "passes": false, "kiem": "<lệnh kiểm>"}.')
    goi = [b for b in doc_vet(vao.get("session_id", "")) if b.get("loai") == "goi"]
    thieu = [f"«{t}»" + ("" if m.get("kiem") else " (thiếu `kiem`)") for t, m in sau.items()
             if m.get("passes") is True and (truoc.get(t) or {}).get("passes") is not True
             and not (m.get("kiem") and da_chay_kiem(goi, m["kiem"]))]
    if not thieu:
        return False
    return quyet_dinh(vao, "tinh-nang", "deny", f"[HARNESS tinh-nang] Đánh dấu passes:true cho {', '.join(thieu)} mà lệnh "
                      "`kiem` của mục chưa chạy thành công sau lần sửa mã cuối. Chạy đúng lệnh `kiem` (pass) rồi mới đánh "
                      "dấu; hỏng thì giữ false và sửa mã.")


def noi_dung_sau(ten, tham_so, cu):
    """Nội dung tệp sau lượt Edit/MultiEdit/Write (chưa ghi) — để so với `cu`."""
    if ten == "Write":
        return tham_so.get("content", "")
    moi = cu
    for e in tham_so.get("edits") or [tham_so]:
        o, n = e.get("old_string", ""), e.get("new_string", "")
        moi = moi.replace(o, n) if e.get("replace_all") else moi.replace(o, n, 1)
    return moi


def _dem(mau, s):
    return len(mau.findall(s))


def ly_do_gian_lan(p, cu, moi):
    """Các lý do lượt ghi này giống «chữa cháy cho qua kiểm» (ECC config-protection). [] = sạch."""
    ten, duoi, ly_do = Path(p).name.lower(), Path(p).suffix.lower(), []
    pp = p.replace("\\", "/").lower()
    if cu and cu != moi and (MAU_CAU_HINH_KIEM.fullmatch(ten) or "/.github/workflows/" in pp):
        ly_do.append(f"sửa cấu hình lint/test/CI `{ten}`")
    if ten == "pyproject.toml" and MAU_TOOL_TOML.findall(cu) != MAU_TOOL_TOML.findall(moi):
        ly_do.append("sửa mục [tool.pytest|ruff|mypy|coverage…] trong pyproject.toml")
    if MAU_TEP_TEST.search(pp):
        if _dem(MAU_BO_QUA_TEST, moi) > _dem(MAU_BO_QUA_TEST, cu):
            ly_do.append("thêm skip/xfail/.only vào test")
        if cu and _dem(MAU_ASSERT, moi) < _dem(MAU_ASSERT, cu):
            ly_do.append(f"bớt assert/expect trong test ({_dem(MAU_ASSERT, cu)} → {_dem(MAU_ASSERT, moi)})")
    if duoi in DUOI_MA and _dem(MAU_NEN_LOI, moi) > _dem(MAU_NEN_LOI, cu):
        ly_do.append("thêm dòng nén cảnh báo (noqa / type: ignore / @ts-ignore / eslint-disable…)")
    return ly_do


def cong_gian_lan(vao):
    """Hook bảo vệ chuẩn kiểm: sửa cấu hình lint/test, thêm skip, bớt assert, nén cảnh báo, commit --no-verify -> hỏi.
    Hỏi chứ không chặn: có lúc đổi cấu hình là đúng việc — người dùng quyết; chạy tự động (-p) thì hỏi = không làm."""
    ten, tham_so = vao.get("tool_name", ""), vao.get("tool_input") or {}
    if ten in CONG_CU_LENH:
        lenh = tham_so.get("command", "")
        if MAU_BO_HOOK_GIT.search(lenh):
            return quyet_dinh(vao, "gian-lan", "ask", "[HARNESS gian-lan] Lệnh bỏ qua git hook (--no-verify / SKIP= / "
                              "HUSKY=0) — hook kiểm là chuẩn chung, chỉ bỏ khi người dùng duyệt lần này.")
        return False
    p = duong_dan_tep(tham_so)
    if ten not in ("Edit", "MultiEdit", "Write") or not p or not la_tep_du_an(p):
        return False
    try:
        cu = Path(p).read_text(encoding="utf-8", errors="replace")
    except OSError:
        cu = ""
    ly_do = ly_do_gian_lan(p, cu, noi_dung_sau(ten, tham_so, cu))
    if not ly_do:
        return False
    return quyet_dinh(vao, "gian-lan", "ask", f"[HARNESS gian-lan] {'; '.join(ly_do)}. Nếu để test/lint «qua» thì đây là "
                      "che lỗi (§7) — sửa mã thay vì nới chuẩn. Chỉ làm khi người dùng duyệt, kèm lý do trong báo cáo.")


def _ten(t):
    """Tên lệnh của một token: bỏ `$(`, thư mục, `.exe`, chữ thường."""
    return re.split(r"[\\/]", t.lstrip("$(`"))[-1].lower().removesuffix(".exe")


def phan_tich_lenh(lenh):
    """Nhãn LENH_PHA_HUY khớp, xét từng đoạn (; & |): bỏ tuỳ chọn toàn cục của git, bỏ qua tham số của lệnh
    dữ liệu (echo, grep…) trừ khi có `(`, `` ` `` hoặc cả lệnh có trình thông dịch (`| sh`, `iex`), đệ quy vào
    bash/cmd/powershell -c. Ngoặc không đóng -> regex thô."""
    try:
        lex = shlex.shlex(lenh.replace("\n", ";"), posix=True, punctuation_chars=";&|")
        lex.whitespace_split, lex.escape = True, ""  # giữ `\` của đường dẫn Windows
        lex.commenters = ""  # `\n` đã thành `;`: để `#` nuốt thì lọt cả các dòng sau
        tu = list(lex)
    except ValueError:
        return [n for m, n in LENH_PHA_HUY if m.search(lenh)]
    chay_chuoi = any(_ten(x) in THONG_DICH for x in tu)  # echo 'git push' | sh
    nhan, doan = [], []
    for t in tu + [";"]:
        if not t or t.strip(";&|"):
            doan.append(t)
            continue
        ten = [_ten(x) for x in doan]
        co = next((i for i, x in enumerate(doan) if x.lower() in CO_VO_SHELL), 0)
        if ten and ten[0] in VO_SHELL and co:
            nhan += phan_tich_lenh(" ".join(doan[co + 1:]))
        elif ten and (ten[0] not in LENH_DU_LIEU or chay_chuoi or any("(" in x or "`" in x for x in doan)):
            chuan, sau_git, an = [], False, 0
            for x, n in zip(doan, ten):
                if an:
                    an -= 1
                elif sau_git and x.startswith("-"):
                    an = 1 if x in GIT_AN_THAM_SO else 0
                else:
                    sau_git = n == "git"
                    chuan.append("git" if sau_git else x)
            s = " ".join(chuan)
            nhan += [n for m, n in LENH_PHA_HUY if m.search(s)]
        doan = []
    return list(dict.fromkeys(nhan))


def cong_quyen(vao):
    """Trả True nếu đã ra quyết định (hỏi / chặn)."""
    ten, tham_so = vao.get("tool_name", ""), vao.get("tool_input") or {}
    if ten in CONG_CU_GHI or ten == "Read":
        p = duong_dan_tep(tham_so)
        if not p or not la_tep_bi_mat(p):
            return False
        if ten == "Read":
            return quyet_dinh(vao, "bi-mat-doc", "ask", f"[HARNESS §10] `{Path(p).name}` là tệp bí mật — đọc vào là đưa khoá vào ngữ cảnh. Chỉ đọc khi người dùng duyệt.")
        return quyet_dinh(vao, "bi-mat-ghi", "deny", f"[HARNESS §10] `{Path(p).name}` là tệp bí mật — agent không sửa. Cần đổi thì báo người dùng tự đổi.")
    if ten in CONG_CU_LENH:
        lenh = tham_so.get("command", "")
        ly_do = phan_tich_lenh(lenh) + [nhan for mau, nhan in LENH_TEP_ENV if mau.search(lenh)]
        if MAU_PIP.search(lenh) and not MAU_CO_VENV.search(lenh):
            ly_do.append("pip install ngoài venv")
        if ly_do:
            return quyet_dinh(vao, "pha-huy", "ask", f"[HARNESS §9] Lệnh thuộc nhóm DESTRUCTIVE ({', '.join(ly_do)}) — chỉ chạy khi người dùng duyệt đích danh lần này.")
    return False


def cong_cho_ngu(vao):
    """§11: lệnh vừa `sleep N` vừa đụng tasks/*.output (vòng chờ tác vụ nền) -> từ chối."""
    if vao.get("tool_name") not in CONG_CU_LENH:
        return False
    lenh = (vao.get("tool_input") or {}).get("command", "")
    if not (MAU_CHO_NGU.search(lenh) and MAU_TASK_OUTPUT.search(lenh)):
        return False
    return quyet_dinh(vao, "cho-ngu", "deny", "[HARNESS §11] Không chờ tác vụ nền bằng vòng `sleep` — mỗi vòng là một lượt "
                      "gọi gửi lại cả ngữ cảnh. Lệnh nền tự báo khi xong; cần chờ một điều kiện thì dùng Monitor.")


def cat_dong(dong, tran=TRAN_DONG_DAU_PHIEN):
    """Tách phần tử nhiều dòng thành từng dòng, đưa dòng có ⚠️ lên đầu (giữ thứ tự), cắt còn `tran` dòng."""
    ds = [d for x in dong for d in x.split("\n")]
    return ([d for d in ds if "⚠️" in d] + [d for d in ds if "⚠️" not in d])[:tran]


def quet_commit():
    """git-hooks/harness/pre-commit, chạy SAU `git add` của hook (nó chép settings.json, skills vào claude-home/): dòng thêm
    trong diff đã stage khớp MAU_BI_MAT[1] -> exit 2. Push không quét riêng: commit nào cũng đã qua đây."""
    import subprocess
    diff = subprocess.run(["git", "diff", "--cached", "--unified=0"], capture_output=True,
                          encoding="utf-8", errors="replace").stdout
    tep, trung = "", []
    for d in diff.splitlines():
        if d.startswith("+++ "):
            tep = d[6:]  # "+++ b/<đường dẫn>"
        elif d.startswith("+") and MAU_BI_MAT[1].search(d):
            trung.append(f"  {tep}: {che_bi_mat(d[1:])[:90]}")
    if trung:
        sys.stderr.write("[HARNESS §10] Diff đã stage có dạng bí mật — chặn commit:\n" + "\n".join(trung)
                         + "\nBỏ stage tệp đó, chuyển giá trị sang biến môi trường; khoá thật từng bị đẩy lên thì thu hồi trước.\n")
        sys.exit(2)


def ky_goi(ten, tham_so):
    return hashlib.sha1((ten + json.dumps(tham_so, sort_keys=True, ensure_ascii=False, default=str))
                        .encode("utf-8")).hexdigest()[:12]


def cong_doc_lon(vao):
    """§11: Read trọn tệp > NGUONG_DOC_LON không offset/limit/pages, hoặc đọc lại tệp chưa đổi -> từ chối."""
    tham_so = vao.get("tool_input") or {}
    p = Path(duong_dan_tep(tham_so) or ".")
    if vao.get("tool_name") != "Read" or not p.is_file():
        return False
    ky, mt = ky_goi("Read", tham_so), p.stat().st_mtime
    vet = doc_vet(vao.get("session_id", ""))
    nen = max((i for i, b in enumerate(vet) if b.get("loai") == "nen"), default=-1)
    lan = sum(1 for b in vet[nen + 1:] if b.get("loai") == "goi" and b.get("ok") and b.get("ky") == ky and b.get("mt") == mt)
    if lan >= NGUONG_DOC_LAI and quyet_dinh(vao, "doc-lai", "deny",
                                            f"[HARNESS §11] Chặn đọc lại: `{p.name}` đã đọc {lan} lần cùng tham số, tệp chưa đổi — nội dung "
                                            "vẫn trong ngữ cảnh, dùng lại. Cần đoạn khác thì đổi offset/limit."):
        return True
    # Notebook: lần đọc đầu phải cho qua (NotebookEdit đòi Read trước + lấy cell id); đọc lại khác offset vẫn trả cả tệp.
    if p.suffix.lower() == ".ipynb" and p.stat().st_size > NGUONG_NOTEBOOK and any(
            b.get("loai") == "goi" and b.get("cong_cu") == "Read" and b.get("ok") and b.get("mt") == mt
            and b.get("tom_tat") == tom_tat("Read", tham_so) for b in vet[nen + 1:]):
        return quyet_dinh(vao, "doc-lon", "deny",
                          f"[HARNESS §11] `{p.name}` là notebook {p.stat().st_size // 1000} KB đã đọc, chưa đổi — Read trả "
                          f"cả tệp, bỏ qua offset/limit. Nội dung vẫn trong ngữ cảnh; tra cell: `python "
                          f"~/.claude/harness/harness.py nb \"{p}\"` (thêm số cell để in một cell); sửa bằng NotebookEdit.")
    if (any(k in tham_so for k in ("offset", "limit", "pages")) or p.suffix.lower() in DUOI_NHI_PHAN
            or p.stat().st_size <= NGUONG_DOC_LON):
        return False
    cach = ("kèm `pages` (vd \"1-5\"), hoặc `pdftotext` ra scratchpad rồi grep" if p.suffix.lower() == ".pdf"
            else "tìm vị trí bằng `grep -n` rồi Read có offset/limit; cần cả tệp thì gọi lại kèm limit tường minh")
    return quyet_dinh(vao, "doc-lon", "deny",
                      f"[HARNESS §11] `{p.name}` {p.stat().st_size // 1000} KB — đọc trọn sẽ nằm lại trong ngữ cảnh đến "
                      f"hết phiên. Đọc {cach}.")


def tep_doc_bash(lenh, cwd="."):
    """`cat [-n] tệp` / `Get-Content tệp` ở đoạn cuối chuỗi, không pipe / redirect -> Path tệp; khác -> None.
    Tham số thứ hai (`-TotalCount 20`, `-Tail 5`) = đọc có giới hạn -> None."""
    if re.search(r"[|>]", lenh):
        return None
    lex = shlex.shlex(re.split(r"&&|;|\n", lenh)[-1], posix=True)
    lex.whitespace_split, lex.escape = True, ""  # giữ `\` của đường dẫn Windows
    try:
        tu = list(lex)
    except ValueError:
        return None
    tep = [x for x in tu[1:] if not x.startswith("-")]
    if not tu or _ten(tu[0]) not in LENH_DOC_TEP or len(tep) != 1:
        return None
    p = Path(os.path.expanduser(re.sub(r"^/([a-zA-Z])/", r"\1:/", tep[0])))  # /d/x của Git Bash -> d:/x
    return p if p.is_absolute() else Path(cwd) / p


def cong_doc_bash(vao):
    """§11: đọc trọn tệp > NGUONG_DOC_LON qua `cat` / `Get-Content` lách cổng doc-lon của Read (đo 10/12: đọc tệp
    bằng sed/cat/grep là nhóm lớn nhất trong output Bash > 8K, ~1/4). `sed -n A,Bp` không chặn: tương đương Read có offset/limit."""
    if vao.get("tool_name") not in CONG_CU_LENH:
        return False
    p = tep_doc_bash((vao.get("tool_input") or {}).get("command", ""), vao.get("cwd") or ".")
    if not p or not p.is_file() or p.stat().st_size <= NGUONG_DOC_LON:
        return False
    return quyet_dinh(vao, "doc-lon", "deny",
                      f"[HARNESS §11] `{p.name}` {p.stat().st_size // 1000} KB — in trọn qua shell bị cắt còn ~15K ký tự "
                      "mà vẫn nằm lại trong ngữ cảnh. Tìm vị trí bằng `grep -n` rồi Read có offset/limit.")


def cong_ngu_canh(vao):
    """§11 luật 3: vượt mốc ngữ cảnh thì hỏi người dùng MỘT lần mỗi mốc — đi tiếp hay bàn giao sang phiên mới."""
    sid = vao.get("session_id", "")
    ctx = ngu_canh_gan_nhat(vao.get("transcript_path", ""))
    moc = next((m for m in reversed(MOC_CONG_NGU_CANH) if ctx >= m), 0)
    if not moc:
        return
    khoa = f"cong-{moc // 1000}k"
    if any(b.get("khoa") == khoa for b in doc_vet(sid) if b.get("loai") == "day-ngat"):
        return
    ghi_vet(sid, {"t": bay_gio(), "loai": "day-ngat", "khoa": khoa})
    quyet_dinh(vao, "ngu-canh", "ask", f"[HARNESS §11] Ngữ cảnh đã {ctx:,} token MỖI lượt gọi (mốc {moc // 1000}K) — mỗi lượt từ đây "
                      "tốn ít nhất ngần ấy, và sắp tự nén (mất chi tiết). Cho phép = làm tiếp phiên này. Từ chối = "
                      "agent PHẢI: đưa việc dở tới điểm dừng sạch → ghi mục «Tiếp theo» của trang_thai.md (+ "
                      "docs/knowledge/nhat_ky/) → đưa câu lệnh mở phiên mới, rồi dừng.")


# ---------------------------------------------------------------- tầng 2: cảm biến

def cam_bien(p):
    """Kiểm tệp vừa ghi. Trả về chuỗi lỗi, hoặc None nếu sạch / không thuộc loại kiểm được."""
    p = Path(p)
    duoi = p.suffix.lower()
    if duoi not in (".py", ".json", ".ipynb") or not p.is_file():
        return None
    raw = p.read_bytes()
    if duoi == ".py":
        try:
            compile(raw, str(p), "exec", dont_inherit=True)
        except SyntaxError as e:
            return f"{p.name}:{e.lineno}: SyntaxError — {e.msg}"
        except ValueError as e:
            return f"{p.name}: {e}"
        return None
    if raw.startswith(b"\xef\xbb\xbf"):
        return f"{p.name}: JSON có BOM UTF-8 — json.load sẽ báo 'Unexpected UTF-8 BOM' (§14). Ghi lại không BOM."
    try:
        json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError) as e:
        return f"{p.name}: JSON không hợp lệ — {e}"
    return None


def cam_bien_du_an(p):
    """Lệnh kiểm nhanh do repo khai ở `<repo>/.claude/cam-bien.json` ({"*.py": "ruff check {tep}"}, khoá là mẫu glob
    trên tên tệp hoặc đường dẫn tương đối) chạy cho tệp vừa ghi, cwd = gốc repo. Trả (lỗi | None, nhắc | None)."""
    import fnmatch, subprocess
    p = Path(p)
    for goc in p.parents:
        cfg = goc / ".claude" / "cam-bien.json"
        if cfg.is_file():
            break
        if (goc / ".git").exists():
            return None, None
    else:
        return None, None
    bang = doc_json(cfg)
    if not isinstance(bang, dict):
        return f"{cfg}: phải là object JSON {{\"<mẫu glob>\": \"<lệnh có {{tep}}>\"}}.", None
    rel, loi = p.relative_to(goc).as_posix(), []
    for mau, lenh in bang.items():
        if not (fnmatch.fnmatch(p.name, mau) or fnmatch.fnmatch(rel, mau)):
            continue
        lenh = str(lenh).replace("{tep}", f'"{rel}"')
        try:
            r = subprocess.run(lenh, shell=True, cwd=goc, capture_output=True, encoding="utf-8", errors="replace",
                               timeout=HET_GIO_CAM_BIEN)
        except subprocess.TimeoutExpired:
            return None, (f"Cảm biến dự án `{lenh}` chạy quá {HET_GIO_CAM_BIEN} s nên chưa có kết quả — chạy tay để kiểm; "
                          f"để lệnh chậm (test đầy đủ) ở bước kiểm cuối, không ở {cfg.name}.")
        if r.returncode:
            ra = che_bi_mat(((r.stdout or "") + (r.stderr or "")).strip())[-1500:]
            loi.append(f"`{lenh}` thoát {r.returncode}:\n{ra}")
    return ("\n".join(loi) or None), None


def nho_tep(p, sid):
    """Pha 2 Zero-Mem: tri thức cũ về tệp `p`, ≤ 2 dòng, không tốn token LLM. Dòng 1: lỗi gần nhất ở phiên khác có
    nhắc tên tệp (kèm cách sửa nếu vet/ban-nang.json có). Dòng 2: dòng đầu nhắc tên tệp trong trang_thai.md hoặc
    nhat_ky/ mới nhất của repo."""
    p = Path(p)
    ten = p.name.lower()
    if ten in TEN_CHUNG or len(p.stem) < 3:
        return []
    loi, so_phien = None, 0
    for f in VET_PHIEN.glob("*.jsonl"):
        try:
            vb = f.read_text(encoding="utf-8", errors="replace") if f.stem != sid else ""
        except OSError:
            continue
        gap = False
        for d in (vb.splitlines() if ten in vb.lower() else ()):
            if ten not in d.lower():
                continue
            try:
                b = json.loads(d)
            except ValueError:
                continue
            # Chỉ khớp tên trong lệnh / tham số: output lỗi hay liệt kê tệp (git ls-files) -> khớp nhầm.
            if ((b.get("loai") == "goi" and b.get("loi") and not b.get("sandbox") and ten in b.get("tom_tat", "").lower())
                    or (b.get("loai") == "cam-bien" and chuan_hoa(b.get("tep")) == chuan_hoa(str(p)))):
                gap = True
                if loi is None or b.get("t", "") > loi.get("t", ""):
                    loi = b
        so_phien += gap
    dong = []
    if loi:
        dau = next((d.strip() for d in str(loi["loi"]).splitlines() if d.strip() and not d.lower().startswith("exit code")), "")
        s = f"Lỗi cũ ({so_phien} phiên, gần nhất {loi.get('t', '')[:10]}): `{loi.get('tom_tat', 'cảm biến')[:60]}` → {dau[:120]}"
        e = (doc_json(BAN_NANG, {}) or {}).get(khoa_ban_nang(loi.get("cong_cu", ""), loi.get("tom_tat", ""), loi["loi"]))
        if e and e.get("trang_thai") != "bo" and e.get("cach_sua"):
            s += f"; lần trước sửa bằng `{e['cach_sua'][:80]}`"
        dong.append(s)
    for g in p.parents:
        kn = g / "docs" / "knowledge"
        if kn.is_dir():
            for f in [kn / "trang_thai.md"] + sorted((kn / "nhat_ky").glob("*.md"), reverse=True):
                try:
                    d = next((d.strip() for d in f.read_text(encoding="utf-8", errors="replace").splitlines()
                              if ten in d.lower()), None)
                except OSError:
                    continue
                if d:
                    dong.append(f"{f.relative_to(kn).as_posix()}: {d[:160]}")
                    break
            break
        if (g / ".git").exists():
            break
    return [che_bi_mat(f"[nhớ {p.name}] {s}") for s in dong]


# ---------------------------------------------------------------- tầng 6 + 3: vết và dây ngắt

def sau_cong_cu():
    vao = doc_dau_vao()
    su_kien = vao.get("hook_event_name") or "PostToolUse"
    sid = vao.get("session_id", "")
    ten, tham_so = vao.get("tool_name", ""), vao.get("tool_input") or {}
    ok = su_kien != "PostToolUseFailure"

    truoc = doc_vet(sid)
    goi = [b for b in truoc if b.get("loai") == "goi"]
    ban_ghi = {"t": bay_gio(), "loai": "goi", "cong_cu": ten, "ok": ok, "tom_tat": tom_tat(ten, tham_so),
               "ky": ky_goi(ten, tham_so)}
    if ten == "Read" and ok:
        try:
            ban_ghi["mt"] = Path(duong_dan_tep(tham_so)).stat().st_mtime  # cổng doc-lai: tệp đổi thì được đọc lại
        except (OSError, TypeError):
            pass
    if not truoc:
        ban_ghi["cwd"] = vao.get("cwd", "")
    tep = duong_dan_tep(tham_so) if ten in CONG_CU_GHI and ok else ""
    if tep:
        ban_ghi["tep"] = tep
    if not ok and ten in CONG_CU_LENH and MAU_SANDBOX.search(str(vao.get("error") or "")):
        ban_ghi["sandbox"] = True
    if not ok:
        ban_ghi["loi"] = che_bi_mat(str(vao.get("error") or ""))[:300]  # nguyên liệu cho vòng bản năng
    if ((ten in ("Agent", "Task") and tham_so.get("subagent_type") in AGENT_THAM_DINH)
            or (ten == "Skill" and str(tham_so.get("skill", "")).split(":")[-1] in SKILL_THAM_DINH)):
        ban_ghi["tham_dinh"] = True  # cổng tham-dinh ở Stop
    ghi_vet(sid, ban_ghi)

    canh_bao = []  # (khoá, thông điệp)
    da_ban = {b.get("khoa") for b in truoc if b.get("loai") == "day-ngat"}
    # Dây ngắt 0 — vòng lặp: NGUONG_LAP lượt liền cùng công cụ + tham số, kể cả lượt thành công.
    ky = ban_ghi["ky"]
    for n in NGUONG_LAP:
        if [b.get("ky") for b in goi[-(n - 1):]] == [ky] * (n - 1) and f"lap{n}-{ky}" not in da_ban:
            canh_bao.append((f"lap{n}-{ky}", f"Cùng một lượt gọi đã lặp {n} lần liền — có thể đang vòng lặp. "
                                             "§7: đổi cách tiếp cận hoặc báo người dùng; §11: đừng đọc lại tệp chưa đổi."
                             if n == NGUONG_LAP[0] else
                             f"Vẫn vòng lặp: {ten} lặp {n} lần liền với `{ban_ghi['tom_tat'][:200]}` — đừng gọi lại đúng "
                             "tham số này; nêu điều đã thấy, đổi hướng, hoặc dừng và hỏi người dùng."))
    # Sandbox chặn không phải lỗi mã: nhắc một lần, không tính vào ngắt mạch.
    if ban_ghi.get("sandbox") and "sandbox" not in da_ban:
        canh_bao.append(("sandbox", "Lệnh hỏng vì quyền truy cập — nhiều khả năng sandbox chặn, không phải lỗi mã. Đừng đổi "
                                    "lệnh vòng vèo; báo người dùng, hoặc xin chạy ngoài sandbox kèm lý do."))
    # Dây ngắt 1 — §7 ngắt mạch: cùng một lệnh thất bại lặp lại.
    if not ok and ten in CONG_CU_LENH and not ban_ghi.get("sandbox"):
        lan = 1 + sum(1 for b in goi if not b.get("ok") and not b.get("sandbox") and b.get("tom_tat") == ban_ghi["tom_tat"])
        if lan >= NGUONG_THAT_BAI:
            canh_bao.append(("that-bai-lap", f"Lệnh này đã thất bại {lan} lần trong phiên. §7 ngắt mạch: DỪNG sửa-thử, "
                                             "báo cáo lỗi kèm log nguyên văn, liệt kê giả thuyết đã loại, chờ người dùng."))
    # Dây ngắt 2 — ngân sách lượt gọi.
    so_luot = len(goi) + 1
    if so_luot in MOC_LUOT_GOI:
        canh_bao.append((f"ngan-sach-{so_luot}", f"Đã {so_luot} lượt gọi công cụ trong phiên. Soát lại: kế hoạch còn đúng không, "
                                                 "có đang thử-sai (§7) hay quét rộng (§11) không? Còn xa đích thì báo người dùng trước khi đi tiếp."))
    # Dây ngắt 2b — ngân sách NGỮ CẢNH. Mỗi lượt gọi gửi lại toàn bộ hội thoại, nên đây mới là
    # thước đo chi phí thật; đếm lượt gọi không phân biệt được phiên 50K với phiên 350K mỗi lượt.
    ctx = ngu_canh_gan_nhat(vao.get("transcript_path", ""))
    if ctx:
        for moc in MOC_NGU_CANH:
            khoa = f"ngu-canh-{moc // 1000}k"
            if ctx >= moc and khoa not in da_ban:
                canh_bao.append((khoa, f"Ngữ cảnh đã {ctx:,} token MỖI lượt gọi — 10 lượt nữa tốn ~{ctx * 10 // 1_000_000:.1f} triệu token. "
                                       "§11: gộp nhiều sửa vào một lần ghi thay vì nhiều lượt Edit lẻ; đừng đọc trọn tệp lớn vào ngữ cảnh; "
                                       "phần còn lại là thao tác lặp thì ghi bàn giao vào docs/knowledge/nhat_ky/ và đề nghị người dùng mở phiên mới."))
                break
    # Dây ngắt 3 — phạm vi: số tệp khác nhau đã ghi (bỏ qua scratchpad).
    if tep and "scratchpad" not in tep.lower():
        da_ghi = {chuan_hoa(b["tep"]) for b in goi if b.get("tep") and "scratchpad" not in b["tep"].lower()}
        if chuan_hoa(tep) not in da_ghi and len(da_ghi) == NGUONG_SO_TEP:
            canh_bao.append(("pham-vi", f"Đã ghi sang tệp thứ {NGUONG_SO_TEP + 1} khác nhau. §5: đối chiếu với nhóm «Sẽ sửa» đã công bố; "
                                        "tệp nào ngoài phạm vi thì dừng và xin xác nhận trước khi sửa tiếp."))

    # Dây ngắt 4 — §11 giao việc: phiên chính (subagent có agent_id) đọc/tìm liền mà không ghi, không giao việc.
    # Bỏ qua NGUONG_KHOI_DONG lượt đầu phiên: nạp bối cảnh (AGENTS.md, trang_thai.md, nhật ký) là đọc liền hợp lệ —
    # duyệt 30/11: 2/3 lần bật là `giao-viec-10`, tức báo nhầm ngay lúc mở phiên.
    if ten in CONG_CU_DOC and not vao.get("agent_id") and len(goi) >= NGUONG_KHOI_DONG:
        chuoi = 1
        for b in reversed(goi):
            if b.get("cong_cu") not in CONG_CU_DOC:
                break
            chuoi += 1
        if chuoi == NGUONG_GIAO_VIEC:
            canh_bao.append((f"giao-viec-{len(goi)}", f"Phiên chính đã {chuoi} lượt đọc/tìm liền mà chưa ghi gì. Còn dò "
                             "tiếp thì giao `Agent` `subagent_type: \"quet-ma\"` (Haiku), chỉ nhận kết luận + tệp:dòng; "
                             "sắp xong thì làm tiếp."))

    # Bản năng: lỗi này đã gặp ở ≥2 phiên và có cách sửa -> đưa cách sửa ra ngay, khỏi dò lại.
    if not ok and ban_ghi.get("loi") and not ban_ghi.get("sandbox"):
        k = khoa_ban_nang(ten, ban_ghi["tom_tat"], ban_ghi["loi"])
        e = (doc_json(BAN_NANG, {}) or {}).get(k)
        if e and e.get("trang_thai") != "bo" and do_tin(e) != "thap" and f"ban-nang-{k}" not in da_ban:
            canh_bao.append((f"ban-nang-{k}", f"Bản năng {k} ({len(e['theo_phien'])} phiên gặp lỗi này): lần trước sửa "
                                              f"bằng `{e['cach_sua']}`. Áp nếu hợp, đừng dò lại từ đầu."))
    loi = cam_bien(tep) if tep else None
    if (tep and not loi and la_tep_du_an(tep)
            and "cam-bien-du-an" not in {c.strip() for c in os.environ.get("HARNESS_TAT", "").split(",")}):
        loi, nhac = cam_bien_du_an(tep)
        if nhac and "cam-bien-cham" not in da_ban:
            canh_bao.append(("cam-bien-cham", nhac))
    for khoa, _ in canh_bao:
        ghi_vet(sid, {"t": bay_gio(), "loai": "day-ngat", "khoa": khoa})
    if loi:
        ghi_vet(sid, {"t": bay_gio(), "loai": "cam-bien", "tep": tep, "loi": loi})

    thong_diep = " ".join(t for _, t in canh_bao)
    # Nhớ theo tệp: lần đầu Read / ghi một tệp dự án trong phiên -> chèn ≤ 2 dòng tri thức cũ (tắt: HARNESS_TAT=nho-tep).
    p = duong_dan_tep(tham_so)
    if (ok and p and ten in ("Read",) + CONG_CU_GHI and la_tep_du_an(p)
            and "nho-tep" not in {c.strip() for c in os.environ.get("HARNESS_TAT", "").split(",")}
            and not any(b.get("cong_cu") in ("Read",) + CONG_CU_GHI
                        and chuan_hoa(b.get("tom_tat")) == chuan_hoa(ban_ghi["tom_tat"]) for b in goi)):
        nho = nho_tep(p, sid)
        if nho:
            ghi_vet(sid, {"t": bay_gio(), "loai": "nho-tep", "duong_dan": p, "ky_tu": sum(map(len, nho))})
            thong_diep = (thong_diep + "\n" + "\n".join(nho)).strip()
    if loi and su_kien == "PostToolUse":
        xuat({"decision": "block", "reason": f"[HARNESS cảm biến] {loi} Sửa ngay trước khi làm tiếp. {thong_diep}".strip()})
    elif thong_diep:
        xuat({"hookSpecificOutput": {"hookEventName": su_kien, "additionalContext": f"[HARNESS] {thong_diep}"}})


def dong_cuoi(duong_dan, duoi=400_000):
    """Các dòng trong `duoi` byte cuối của transcript — tệp có thể vài chục MB. Lỗi / không có -> []."""
    p = Path(duong_dan) if duong_dan else None
    if not p or not p.is_file():
        return []
    try:
        with p.open("rb") as f:
            f.seek(max(0, p.stat().st_size - duoi))
            return f.read().decode("utf-8", "replace").splitlines()
    except OSError:
        return []


def ngu_canh_gan_nhat(duong_dan, duoi=400_000):
    """Token đã gửi lại ở lượt API gần nhất."""
    for d in reversed(dong_cuoi(duong_dan, duoi)):
        if '"usage"' not in d:
            continue
        try:
            u = ((json.loads(d).get("message") or {}).get("usage")) or {}
        except ValueError:
            continue
        n = (u.get("cache_read_input_tokens") or 0) + (u.get("cache_creation_input_tokens") or 0)
        if n:
            return n
    return 0


# ---------------------------------------------------------------- tầng 6 + 4: tổng kết phiên

def dem_token(duong_dan):
    p = Path(duong_dan) if duong_dan else None
    if not p or not p.is_file():
        return {}
    theo_yeu_cau, mo_hinh = {}, ""
    with p.open(encoding="utf-8", errors="replace") as f:
        for dong in f:
            if '"usage"' not in dong:
                continue
            try:
                d = json.loads(dong)
            except ValueError:
                continue
            m = d.get("message") or {}
            if d.get("type") != "assistant" or not isinstance(m.get("usage"), dict):
                continue
            # Mỗi khối nội dung của cùng một yêu cầu lặp lại cùng usage -> gộp theo requestId.
            theo_yeu_cau[d.get("requestId") or d.get("uuid")] = m["usage"]
            mo_hinh = m.get("model") or mo_hinh
    tong = {"vao": 0, "cache_ghi": 0, "cache_doc": 0, "ra": 0}
    for u in theo_yeu_cau.values():
        tong["vao"] += u.get("input_tokens") or 0
        tong["cache_ghi"] += u.get("cache_creation_input_tokens") or 0
        tong["cache_doc"] += u.get("cache_read_input_tokens") or 0
        tong["ra"] += u.get("output_tokens") or 0
    tong["so_yeu_cau"] = len(theo_yeu_cau)
    tong["mo_hinh"] = mo_hinh
    return tong


def prompt_cuoi(duong_dan):
    """Prompt người dùng gõ gần nhất (≤200 ký tự, đã che bí mật). Bỏ tool_result, khối hệ thống chèn `<…>`, tóm tắt compact.
    Đuôi 400 KB không có prompt (kết quả công cụ lớn đẩy nó ra xa) -> đọc lại đuôi 4 MB (duyệt 30/11: nhiều dòng quan sát
    máy có ô yêu cầu trống)."""
    return _prompt_cuoi(dong_cuoi(duong_dan)) or _prompt_cuoi(dong_cuoi(duong_dan, 4_000_000))


def _prompt_cuoi(dong):
    for d in reversed(dong):
        if '"user"' not in d:
            continue
        try:
            b = json.loads(d)
        except ValueError:
            continue
        if b.get("type") != "user" or b.get("isMeta") or b.get("isCompactSummary"):
            continue
        nd = (b.get("message") or {}).get("content")
        khoi = nd if isinstance(nd, list) else [{"type": "text", "text": nd}]
        s = " ".join(" ".join(str(k.get("text") or "").split()) for k in khoi
                     if isinstance(k, dict) and k.get("type") == "text" and not str(k.get("text") or "").lstrip().startswith("<"))
        if s.strip():
            return che_bi_mat(s.strip())[:200]
    return ""


def tin_cuoi(duong_dan):
    """Chữ của tin nhắn trợ lý cuối cùng trong transcript (dự phòng khi Stop thiếu `last_assistant_message`)."""
    for d in reversed(dong_cuoi(duong_dan)):
        if '"assistant"' not in d:
            continue
        try:
            nd = (json.loads(d).get("message") or {}).get("content")
        except ValueError:
            continue
        s = " ".join(k.get("text") or "" for k in nd if isinstance(k, dict) and k.get("type") == "text") \
            if isinstance(nd, list) else str(nd or "")
        if s.strip():
            return s
    return ""


def ket_phien(truoc_nen=False):
    """Stop: ghi tổng kết + giữ lượt khi ghi mà chưa kiểm (mỗi đợt ghi một lần); bàn giao/tri thức chỉ nhắc.
    PreCompact (truoc_nen): chỉ ghi tổng kết."""
    vao = doc_dau_vao()
    sid = vao.get("session_id", "")
    vet = doc_vet(sid)
    if truoc_nen:
        ghi_vet(sid, {"t": bay_gio(), "loai": "nen"})  # sau nén, nội dung đã đọc mất khỏi ngữ cảnh -> cổng doc-lai đếm lại
        sys.stdout.buffer.write(HUONG_DAN_NEN.encode("utf-8"))  # PreCompact: stdout = hướng dẫn cho bản tóm tắt
    goi = [b for b in vet if b.get("loai") == "goi"]
    p_tk = VET_TONG_KET / f"{sid or 'khong-ro'}.json"
    cu = doc_json(p_tk, {})
    tep = sorted({b["tep"] for b in goi if b.get("tep") and "scratchpad" not in b["tep"].lower()})
    so_ghi_repo = sum(1 for b in goi if b.get("tep") and repo_cua(b["tep"]))
    tk = {
        "phien": sid,
        "cwd": vao.get("cwd", ""),
        "bat_dau": goi[0]["t"] if goi else cu.get("bat_dau", bay_gio()),
        "cap_nhat": bay_gio(),
        "luot_goi": len(goi),
        "that_bai": sum(1 for b in goi if not b.get("ok")),
        "tep_da_ghi": tep,
        "lenh_that_bai": list(dict.fromkeys(b["tom_tat"] for b in goi
                                            if not b.get("ok") and b.get("cong_cu") in CONG_CU_LENH))[-10:],
        "prompt_cuoi": prompt_cuoi(vao.get("transcript_path", "")) or cu.get("prompt_cuoi", ""),
        "day_ngat": [b["khoa"] for b in vet if b.get("loai") == "day-ngat"],
        "loi_cam_bien": sum(1 for b in vet if b.get("loai") == "cam-bien"),
        "token": dem_token(vao.get("transcript_path", "")),
        "so_tep_luc_nhac": cu.get("so_tep_luc_nhac", 0),
        "ban_giao_luc": cu.get("ban_giao_luc", 0),  # số lượt ghi repo lúc giữ lượt đòi bàn giao — mỗi trạng thái chỉ giữ một lần
    }
    dung = truoc_nen or vao.get("stop_hook_active")
    # Chặn chỉ khi có đợt ghi tệp dự án MỚI chưa kiểm (so với lần chặn gần nhất) -> mỗi đợt ghi một lần.
    so_ghi = sum(1 for b in goi if b.get("tep") and la_tep_du_an(b["tep"]))
    tk["xac_minh_luc"] = cu.get("xac_minh_luc", 0)
    chan = 0 if dung or so_ghi <= tk["xac_minh_luc"] else thieu_xac_minh(goi)
    if chan:
        if ghi_cong(vao, "xac-minh", "block"):
            tk["xac_minh_luc"] = so_ghi
        else:
            chan = 0
    # Thẩm định độc lập: phiên sửa ≥ NGUONG_THAM_DINH tệp mã mà chưa gọi tham-dinh / code-review -> giữ lượt một lần
    # (mỗi lần số tệp tăng). Xét cả khi stop_hook_active: chỉ chặn một lần nên không lặp vô hạn.
    tep_ma = {chuan_hoa(b["tep"]) for b in goi if b.get("tep") and la_tep_du_an(b["tep"]) and not la_ban_giao(b["tep"])}
    tk["tham_dinh_luc"] = cu.get("tham_dinh_luc", 0)
    td = 0 if (chan or truoc_nen or len(tep_ma) < NGUONG_THAM_DINH or len(tep_ma) <= tk["tham_dinh_luc"]
               or any(b.get("tham_dinh") for b in goi)) else len(tep_ma)
    if td:
        tk["tham_dinh_luc"] = td
        td = td if ghi_cong(vao, "tham-dinh", "block") else 0
    # Không chặn: bàn giao / tri thức / cỡ tệp chỉ nhắc người dùng (systemMessage), mỗi đợt ghi một lần.
    nhac_ds, tri_thuc = [], [b["tep"] for b in goi if b.get("tep") and la_tep_tri_thuc(b["tep"])]
    tk["tri_thuc_luc"] = cu.get("tri_thuc_luc", 0)
    tk["da_canh_bao_co"] = cu.get("da_canh_bao_co", [])
    if not (chan or dung or td):
        repo_no =[] if so_ghi_repo <= tk["ban_giao_luc"] else thieu_ban_giao(goi)
        if repo_no:
            tk["ban_giao_luc"] = so_ghi_repo
            if ghi_cong(vao, "ban-giao", "nhac"):
                noi = ", ".join(str(GOC_REPO / r / "docs" / "knowledge") for r in repo_no)
                nhac_ds.append(f"[HARNESS §13] Đã sửa tệp dự án mà sau lần ghi cuối chưa ghi bàn giao ở: {noi}. Nên nối "
                               "`nhat_ky/<YYYY-MM-DD>.md` (đã làm gì · đã chốt gì · còn nợ gì) hoặc sửa mục «Tiếp theo» của "
                               "`trang_thai.md`.")
        if len(tri_thuc) > tk["tri_thuc_luc"]:
            tk["tri_thuc_luc"] = len(tri_thuc)
            tin = vao.get("last_assistant_message") or tin_cuoi(vao.get("transcript_path", ""))
            if bool(tin.strip()) and "Tri thức mới:" not in tin and ghi_cong(vao, "tri-thuc", "nhac"):
                ten = ", ".join(dict.fromkeys(Path(p).name for p in tri_thuc[-3:]))
                nhac_ds.append(f"[HARNESS §13] Đã ghi tệp tri thức ({ten}) mà tin nhắn cuối không báo. Nên thêm mỗi tệp một "
                               "dòng `Tri thức mới: <tệp> — <điều học được>`.")
        for t in tep:
            cb = [] if t in tk["da_canh_bao_co"] else canh_bao_co([t])
            if cb:
                tk["da_canh_bao_co"].append(t)
                nhac_ds += cb
        if not (nhac_ds or tk["ban_giao_luc"]) and len(tep) > tk["so_tep_luc_nhac"]:
            tk["so_tep_luc_nhac"] = len(tep)
            nhac_ds.append(f"[HARNESS §13] Phiên đã ghi {len(tep)} tệp. Trước khi đóng: có tri thức mới "
                           "(lỗi khó, cách làm chuẩn) cần ghi vào <repo>/AGENTS.md hoặc docs/knowledge/ không?")
    # Dây ngắt mới từ lần Stop trước -> observation cho task-observer (vòng «khôn lên»: duyệt tuần sửa skill gốc).
    tk["quan_sat_luc"] = cu.get("quan_sat_luc", 0)
    if len(tk["day_ngat"]) > tk["quan_sat_luc"] and not sid.startswith("tu-kiem-"):
        # Phiên agy không có transcript (tac-tu/agy) -> không có prompt; ghi nguồn để lần duyệt biết (duyệt 14/12).
        nguon = "" if vao.get("transcript_path") else " (agy)"
        boi_canh = f"{Path(tk['cwd']).name}{nguon}: {tk['prompt_cuoi'][:80]}"
        try:
            for k in tk["day_ngat"][tk["quan_sat_luc"]:]:
                ghi_quan_sat_may(k, boi_canh)
            tk["quan_sat_luc"] = len(tk["day_ngat"])
        except OSError as e:  # log quan sát hỏng không được làm mất tổng kết / cổng xác minh
            LOG_LOI.parent.mkdir(parents=True, exist_ok=True)
            with LOG_LOI.open("a", encoding="utf-8") as f:
                f.write(f"{bay_gio()} quan-sat {e}\n")
    if not sid.startswith("tu-kiem-"):
        try:
            tk["ban_nang"] = gop_ban_nang(sid, tk["cwd"], goi)
        except (OSError, ValueError) as e:  # hỏng không được làm mất tổng kết / cổng xác minh
            LOG_LOI.parent.mkdir(parents=True, exist_ok=True)
            with LOG_LOI.open("a", encoding="utf-8") as f:
                f.write(f"{bay_gio()} ban-nang {e}\n")
    VET_TONG_KET.mkdir(parents=True, exist_ok=True)
    p_tk.write_text(json.dumps(tk, ensure_ascii=False, indent=1), encoding="utf-8")
    if chan:
        xuat({"decision": "block", "reason": f"[HARNESS §5] {chan} tệp dự án đã ghi mà chưa kiểm: chạy thành công một lệnh "
              "kiểm (test, build, chạy thử) sau lần ghi cuối. Xong mới báo; không có lệnh kiểm nào hợp thì chạy một lệnh "
              "đọc lại kết quả và ghi «Chưa kiểm» trong báo cáo."})
    elif td:
        xuat({"decision": "block", "reason": f"[HARNESS tham-dinh] Phiên đã sửa {td} tệp mã mà chưa có thẩm định độc lập — "
              "tự đánh giá việc của mình dễ sót lỗi. Gọi `Agent` `subagent_type: \"tham-dinh\"` với tiêu chí + phạm vi diff "
              "(vd `git diff`), sửa điều nó xác nhận rồi mới báo xong; thấy không đáng thì ghi «Bỏ qua» thẩm định + lý do."})
    elif nhac_ds:
        xuat({"systemMessage": " ".join(nhac_ds)})


# ---------------------------------------------------------------- tầng 1 + 4: đầu phiên

def phien_truoc(cwd, sid, vua_nen=False):
    """Tổng kết mới nhất cùng cwd của phiên KHÁC; vua_nen -> của CHÍNH phiên này (PreCompact vừa ghi)."""
    tot = None
    for p in VET_TONG_KET.glob("*.json"):
        tk = doc_json(p, {})
        if (tk.get("phien") == sid) == vua_nen and chuan_hoa(tk.get("cwd", "")) == chuan_hoa(cwd):
            if tot is None or tk.get("cap_nhat", "") > tot.get("cap_nhat", ""):
                tot = tk
    if not tot:
        return None
    tep = tot.get("tep_da_ghi", [])
    nhan = "Trước lần nén vừa rồi, phiên này" if vua_nen else "Phiên trước ở thư mục này"
    s = (f"- {nhan} ({tot.get('cap_nhat', '')[:16]}): {tot.get('luot_goi', 0)} lượt gọi, "
         f"{tot.get('that_bai', 0)} thất bại, {len(tep)} tệp đã ghi")
    if tot.get("day_ngat"):
        s += f", dây ngắt đã bật: {', '.join(tot['day_ngat'])}"
    s += "."
    if tot.get("prompt_cuoi"):
        s += f"\n  Yêu cầu cuối: «{tot['prompt_cuoi']}»"
    if tep:
        s += f"\n  Tệp đã ghi: {', '.join(Path(t).name for t in tep[:6])}" + (f" (+{len(tep) - 6})" if len(tep) > 6 else "")
    if tot.get("lenh_that_bai"):
        s += f"\n  Lệnh hỏng gần nhất: {' | '.join(tot['lenh_that_bai'][-3:])}"
    return s


def muc_tiep_theo(vb):
    """(thân mục «Tiếp theo»/«Next» của trang_thai.md ≤1,5 KB, True); không có mục -> (1,5 KB đầu, False)."""
    m = MAU_MUC_TIEP.search(vb)
    if not m:
        return vb[:1500], False
    sau = vb[m.end():]
    het = re.search(rf"^#{{1,{len(m.group(1))}}}\s", sau, re.M)  # tiêu đề cùng cấp hoặc cao hơn
    return sau[:het.start() if het else len(sau)].strip()[:1500], True


def bo_nho_repo(goc):
    """Bộ nhớ dài hạn của repo chèn đầu phiên: «Tiếp theo» của trang_thai.md, cảnh báo, con trỏ đọc thêm. ≤12 dòng."""
    kn = goc / "docs" / "knowledge"
    tt = kn / "trang_thai.md"
    dong, canh_bao = [], []
    if tt.is_file():
        than, co_muc = muc_tiep_theo(tt.read_text(encoding="utf-8", errors="replace"))
        dong.append("- trang_thai.md, " + ("mục «Tiếp theo»:" if co_muc else "không có mục «Tiếp theo» — 1,5 KB đầu:"))
        dong += ["  " + d.strip()[:160] for d in than.splitlines() if d.strip()][:8]
        if co_muc and not MAU_TEP_DONG.search(than):
            canh_bao.append("mục «Tiếp theo» không có `tệp:dòng` — phiên mới phải dò lại mã; khi bàn giao ghi chỗ cần "
                            "mở và lệnh kiểm (skill ban-giao-phien)")
        kb = tt.stat().st_size
        if kb > NGUONG_TRANG_THAI:
            canh_bao.append(f"trang_thai.md {kb // 1000} KB > {NGUONG_TRANG_THAI // 1000} KB — đọc trọn tốn nhiều token, "
                            "đề nghị người dùng cắt gọn (chỉ con trỏ + tình trạng)")
    else:
        canh_bao.append("thiếu docs/knowledge/trang_thai.md")
    tn = doc_tinh_nang((kn / TEP_TINH_NANG).read_text(encoding="utf-8", errors="replace")) if (kn / TEP_TINH_NANG).is_file() else None
    if tn:
        con = [t for t, m in tn.items() if m.get("passes") is not True]
        dong.append(f"- {TEP_TINH_NANG}: {len(tn) - len(con)}/{len(tn)} pass" + (
            f"; còn: {', '.join(con[:3])}{'…' if len(con) > 3 else ''} — từng mục một: sửa → chạy `kiem` → đánh dấu → commit"
            if con else ""))
    if not (goc / "AGENTS.md").is_file():
        canh_bao.append("thiếu AGENTS.md")
    phinh = [p.relative_to(kn).as_posix() for p in sorted(kn.rglob("*.md")) if p.stat().st_size > NGUONG_TEP_TRI_THUC
             and not MAU_MOT_CHU_DE.search("\n".join(p.read_text(encoding="utf-8", errors="replace").splitlines()[:15]))]
    if phinh:
        canh_bao.append(f"tệp tri thức > {NGUONG_TEP_TRI_THUC // 1024} KB: {', '.join(phinh[:5])} — mỗi tệp một chủ đề: tách "
                        "phần thứ hai ra tệp riêng, hoặc khai `<!-- one-topic-justified: lý do -->` trong 15 dòng đầu")
    if canh_bao:
        dong.append(f"- ⚠️ §13: {'; '.join(canh_bao)}.")
    nk = sorted(p.name for p in (kn / "nhat_ky").glob("*.md") if p.name[:1].isdigit())
    dong.append(f"- Đọc thêm: {kn}" + (f" (nhật ký mới nhất: nhat_ky/{nk[-1]})" if nk else "")
                + " · tra xuyên dự án: `python ~/.claude/harness/harness.py tim <từ khoá>`")
    return dong


def soat_plugin():
    cai_dat = (doc_json(CLAUDE_DIR / "plugins" / "installed_plugins.json", {}) or {}).get("plugins", {})
    bat = (doc_json(CLAUDE_DIR / "settings.json", {}) or {}).get("enabledPlugins", {})
    hong = [ten for ten, on in bat.items()
            if on and not any(Path(e.get("installPath", "")).is_dir() for e in cai_dat.get(ten, []))]
    dong = []
    if hong:
        dong.append(f"- ⚠️ Plugin bật nhưng hỏng đường dẫn cài: {', '.join(hong)} — skill của chúng sẽ vắng mặt; "
                    "xem ~/.claude/harness/docs/van-hanh.md mục «Khôi phục».")
    tat = [ten for ten in PLUGIN_BAT_BUOC if not bat.get(ten)]
    if tat:
        dong.append(f"- ⚠️ Plugin BẮT BUỘC đang tắt: {', '.join(tat)} — báo người dùng bật lại "
                    "(`claude plugin enable <tên>`), chưa làm dự án khi thiếu.")
    return dong


def lech_ban_cai(chep, goc):
    """Bản chép CLAUDE.md (D:\\codevstdio, do cai-dat.ps1 tạo) thiếu hoặc khác bản gốc trong repo -> câu cảnh báo.
    Không thay bằng `@~/...`: import ngoài dự án chỉ nạp khi từng dự án đã duyệt (đo 30/11 bằng `claude -p`)."""
    if not Path(goc).is_file():
        return None
    if not Path(chep).is_file():
        return f"- ⚠️ thiếu {chep} — luật harness không nạp; chạy lại cai-dat.ps1."
    if Path(chep).read_bytes() != Path(goc).read_bytes():
        return (f"- ⚠️ {chep} lệch {goc} — luật đang nạp là bản cũ. Báo người dùng chạy lại cai-dat.ps1 "
                "(hoặc cho phép chép đè).")
    return None


def bat_dau():
    vao = doc_dau_vao()
    don_vet_cu()
    cwd = Path(vao.get("cwd") or ".")
    c, h = chuan_hoa(str(cwd.resolve())), chuan_hoa(str(HOP_DONG))
    # Dưới HOP_DONG thì CLAUDE.md (§1–16) đã nạp đủ — chèn thêm bản nhắc là trả hai lần mỗi lượt.
    dong = [] if c == h or c.startswith(h + os.sep) else [(GOC / "docs" / "nhac-dinh-tuyen.md").read_text(encoding="utf-8").strip()]
    if cwd.resolve().parent == cwd.resolve():
        dong.append("- ⚠️ §11: phiên mở ở gốc ổ đĩa — không nạp AGENTS.md của repo nào (đo 25/11: 38 phiên ở D:\\ chiếm 27% "
                    "quota, toàn phiên dài nhất). Việc dự án: đề nghị người dùng mở lại phiên trong thư mục repo.")
    r = repo_cua(c)
    goc = GOC_REPO / r[0] if r else cwd  # cwd ở thư mục con của repo -> vẫn lấy bộ nhớ ở gốc repo
    if (goc / "AGENTS.md").is_file():
        dong.append(f"- {goc} có AGENTS.md — đọc trước khi bắt tay (§5 LOAD_CONTEXT).")
    if r:
        dong += bo_nho_repo(goc)
    else:
        nk = cwd / "docs" / "knowledge" / "nhat_ky"
        ds = sorted(p.name for p in nk.glob("*.md") if p.name[:1].isdigit()) if nk.is_dir() else []
        if ds:
            dong.append(f"- Nhật ký phiên mới nhất: docs/knowledge/nhat_ky/{ds[-1]}")
    truoc = phien_truoc(str(cwd), vao.get("session_id", ""), vao.get("source") == "compact")
    if truoc:
        dong.append(truoc)
    dong += soat_plugin()
    lech = lech_ban_cai(HOP_DONG / "CLAUDE.md", GOC / "workspace" / "CLAUDE.md")
    if lech:
        dong.append(lech)
    ns = ngan_sach_skill(goc_du_an(str(cwd)))
    if ns > NGAN_SACH_SKILL:
        dong.append(f"- ⚠️ Danh sách skill ~{ns:,} ký tự > ngân sách {NGAN_SACH_SKILL:,}: mô tả bị cắt, chọn skill kém. Đề nghị "
                    "người dùng `harness.py skill tat <tên>` skill dự án ít dùng hoặc tắt plugin theo dự án.")
    mcp = mcp_dang_bat(goc_du_an(str(cwd)))
    if len(mcp) > NGUONG_MCP:
        dong.append(f"- ⚠️ {len(mcp)} máy chủ MCP bật cùng lúc ({', '.join(mcp)}) > {NGUONG_MCP}: mỗi cái thêm hướng dẫn + "
                    "tên công cụ vào mọi lượt. Đề nghị người dùng tắt cái không dùng cho repo này (`/mcp` → disable, "
                    "hoặc `claude mcp remove <tên> -s local`).")
    for nhac in (nhac_duyet_quan_sat(), nhac_ban_nang(), nhac_loi_hook()):
        if nhac:
            dong.append(nhac)
    if not dong:
        return
    xuat({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": "\n".join(cat_dong(dong))}})


# ---------------------------------------------------------------- chạy tay: quét và báo cáo

def doc_frontmatter(p):
    try:
        vb = p.read_text(encoding="utf-8", errors="replace")[:6000]
    except OSError:
        return {}
    phan = vb.split("---", 2)
    if not vb.startswith("---") or len(phan) < 3:
        return {}
    kq, khoa = {}, None
    for dong in phan[1].splitlines():
        m = re.match(r"^([A-Za-z_-]+):\s*(.*)$", dong)
        if m:
            khoa, gia_tri = m.group(1), m.group(2).strip()
            kq[khoa] = "" if gia_tri in (">", "|", ">-", "|-") else gia_tri.strip("\"'")
        elif khoa and dong[:1] in (" ", "\t"):
            kq[khoa] = (kq[khoa] + " " + dong.strip()).strip()
    return kq


def quet_thu_muc(goc, tien_to):
    muc = []
    for loai, mau, ten_mac_dinh in (("skill", "skills/*/SKILL.md", lambda p: p.parent.name),
                                    ("lệnh", "commands/*.md", lambda p: p.stem),
                                    ("agent", "agents/*.md", lambda p: p.stem)):
        for p in sorted(goc.glob(mau)):
            if loai != "skill" and p.stem.isupper():  # README/AGENTS/CLAUDE.md là tài liệu, không phải lệnh/agent
                continue
            fm = doc_frontmatter(p)
            ten = tien_to + (fm.get("name") or ten_mac_dinh(p))
            muc.append((loai, "/" + ten if loai == "lệnh" else ten, " ".join(fm.get("description", "").split())[:160]))
    return muc


def quet():
    sys.stdout.reconfigure(encoding="utf-8")
    cai_dat = (doc_json(CLAUDE_DIR / "plugins" / "installed_plugins.json", {}) or {}).get("plugins", {})
    bat = (doc_json(CLAUDE_DIR / "settings.json", {}) or {}).get("enabledPlugins", {})
    nguon = []  # (tên nguồn, trạng thái, danh sách mục)
    for khoa, ds in sorted(cai_dat.items()):
        e = next((x for x in ds if x.get("scope") == "user"), ds[0])
        goc = Path(e.get("installPath", ""))
        trang_thai = ("bật" if bat.get(khoa) else "tắt") + ("" if goc.is_dir() else ", HỎNG đường dẫn")
        nguon.append((f"{khoa} {e.get('version', '')}", trang_thai, quet_thu_muc(goc, khoa.split("@")[0] + ":")))
    nguon.append(("~/.claude (người dùng)", "bật", quet_thu_muc(CLAUDE_DIR, "")))

    tong = sum(len(m) for _, _, m in nguon)
    out = ["# INVENTORY — những gì harness đang có", "",
           f"> Sinh tự động bởi `python ~/.claude/harness/harness.py quet` lúc {bay_gio()}. **Đừng sửa tay.**",
           "> Dùng để TRA CỨU «tổng thể có gì». Chọn công cụ theo loại việc: `dinh-tuyen.md`.",
           "> Tên để gọi luôn lấy từ danh sách của phiên hiện tại — skill của plugin «tắt» không gọi được.", "",
           "| Nguồn | Trạng thái | Skill | Lệnh | Agent |", "| --- | --- | ---: | ---: | ---: |"]
    for ten, tt, muc in nguon:
        dem = {k: sum(1 for m in muc if m[0] == k) for k in ("skill", "lệnh", "agent")}
        out.append(f"| {ten} | {tt} | {dem['skill']} | {dem['lệnh']} | {dem['agent']} |")
    out += ["", f"**Tổng: {tong} mục.**"]
    for ten, tt, muc in nguon:
        if not muc or tt.startswith("tắt"):  # plugin tắt chỉ đếm, không liệt kê — tệp này có thể bị đọc vào ngữ cảnh
            continue
        out += ["", f"## {ten} — {tt}"]
        for loai in ("skill", "lệnh", "agent"):
            nhom = [m for m in muc if m[0] == loai]
            if nhom:
                out += ["", f"### {loai.capitalize()} ({len(nhom)})", ""]
                out += [f"- `{t}` — {mt}" if mt else f"- `{t}`" for _, t, mt in nhom]
    (GOC / "docs" / "inventory.md").write_text("\n".join(out) + "\n", encoding="utf-8")
    print(f"Đã ghi {GOC / 'docs' / 'inventory.md'}: {tong} mục.")
    for ten, tt, muc in nguon:
        print(f"  {ten:<48} {tt:<22} {len(muc):>4}")


MA_MUC = re.compile(r"^#{2,4}\s+((?:[A-Z]{1,3}|\d{1,2})\.\d+[a-z]?)\b\s*(.*)$")


def don_tieu_de(s):
    """Dọn phần mô tả sau mã mục: gộp khoảng trắng, bỏ dấu nối/chấm thừa ở đầu,
    cắt 110 ký tự, thoát dấu gạch dọc để không vỡ bảng markdown."""
    return " ".join(s.split()).lstrip("—-–:. ")[:110].replace("|", "\\|")


def khoa_ma(ma):
    """Khoá sắp xếp tự nhiên: N.2 đứng trước N.13, không phải sau."""
    chu, so = ma.split(".", 1)
    dau = re.match(r"(\d+)([a-z]?)", so)
    so_hoa = chu.isdigit()
    return (0 if so_hoa else 1, int(chu) if so_hoa else 0, "" if so_hoa else chu,
            int(dau.group(1)), dau.group(2))


def tu_kiem_chi_muc():
    lay = lambda s: [m.groups() for m in map(MA_MUC.match, s.splitlines()) if m]
    assert lay("### E.1 ✅ Xong") == [("E.1", "✅ Xong")]
    assert lay("#### H.2b — Ghi chú") == [("H.2b", "— Ghi chú")]
    assert lay("# Tiêu đề\n## Việc 1\n### x.1 sai dạng\nN.9 không phải tiêu đề") == []
    assert lay("### 7.1. γ chọn sai chỗ") == [("7.1", ". γ chọn sai chỗ")]
    assert don_tieu_de(". γ chọn sai chỗ") == "γ chọn sai chỗ"
    assert don_tieu_de("a | b") == "a \\| b"
    assert khoa_ma("N.2") < khoa_ma("N.13") < khoa_ma("N.13a")
    assert khoa_ma("7.1") < khoa_ma("10.1") < khoa_ma("E.1")
    print("tự kiểm chi-muc: đạt.")


def chi_muc():
    """Sinh bảng tra «mã mục -> tệp nào, dòng nào» cho một thư mục tài liệu. Chạy tay.

    Dùng: harness.py chi-muc <thư mục> [tệp ra] [--ghi-de] [--tu-kiem]
    Mã mục = tiêu đề dạng `### N.13 ...`: chữ hoa, dấu chấm, số, hậu tố chữ thường tuỳ chọn.
    Bảng chỉ trỏ chỗ, không chép nội dung — §12 «một nguồn cho mỗi sự thật».
    """
    sys.stdout.reconfigure(encoding="utf-8")
    if "--tu-kiem" in sys.argv:
        return tu_kiem_chi_muc()
    tham = [a for a in sys.argv[2:] if not a.startswith("--")]
    if not tham:
        raise SystemExit("Dùng: harness.py chi-muc <thư mục> [tệp ra] [--ghi-de] [--tu-kiem]")
    thu_muc = Path(tham[0]).resolve()
    if not thu_muc.is_dir():
        raise SystemExit(f"Không có thư mục: {thu_muc}")
    ra = Path(tham[1]).resolve() if len(tham) > 1 else thu_muc / "chi_muc.md"
    # Không ghi đè tệp viết tay: mất bản duy nhất là thao tác không hoàn tác được (§9).
    if ra.exists() and "--ghi-de" not in sys.argv:
        if "Sinh tự động" not in ra.read_text(encoding="utf-8")[:400]:
            raise SystemExit(f"{ra} là tệp viết tay (không thấy dấu «Sinh tự động» ở đầu tệp).\n"
                             f"Muốn thay thì sao lưu trước rồi chạy lại với --ghi-de.")

    muc = []  # (mã, tệp, dòng, tiêu đề)
    tep = [p for p in sorted(thu_muc.glob("*.md")) if p.resolve() != ra]
    for p in tep:
        for i, dong in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
            m = MA_MUC.match(dong)
            if m:
                tieu_de = don_tieu_de(m.group(2))
                muc.append((m.group(1), p, i, tieu_de))
    muc.sort(key=lambda t: khoa_ma(t[0]))

    trung = sorted({t[0] for t in muc if sum(1 for x in muc if x[0] == t[0]) > 1}, key=khoa_ma)
    goc_ra = ra.parent
    out = [f"# CHỈ MỤC `{thu_muc.name}/` — mã mục nằm ở tệp nào", "",
           f"> Sinh tự động bởi `python ~/.claude/harness/harness.py chi-muc {thu_muc.name}` lúc {bay_gio()}. **Đừng sửa tay.**",
           "> Cách tra: tìm mã ở bảng dưới rồi mở đúng tệp đó. Cần nguyên văn thì `grep -n \"### <mã>\" <tệp>`.",
           "> Bảng chỉ nói mục nào ở đâu. **Nội dung và số liệu ở tệp gốc — đừng chép sang đây.**", "",
           f"**{len(muc)} mã mục trong {len(tep)} tệp.**"]
    if trung:
        out += ["", f"⚠️ **Mã bị trùng ở nhiều chỗ: {', '.join(trung)}** — mã mục phải là duy nhất, sửa lại tiêu đề."]
    out += ["", "| Mã | Tệp | Dòng | Tiêu đề |", "| --- | --- | ---: | --- |"]
    for ma, p, i, td in muc:
        out.append(f"| `{ma}` | [`{p.name}`]({os.path.relpath(p, goc_ra).replace(os.sep, '/')}) | {i} | {td} |")
    # newline="\n": không có nó, Windows đổi LF thành CRLF và cả tệp lệch hash (DART §7.11).
    ra.write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")
    print(f"Đã ghi {ra}: {len(muc)} mã mục trong {len(tep)} tệp.")
    if trung:
        print(f"  CẢNH BÁO — mã trùng: {', '.join(trung)}")


def bao_cao():
    sys.stdout.reconfigure(encoding="utf-8")
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 10
    ds = sorted((doc_json(p, {}) for p in VET_TONG_KET.glob("*.json")),
                key=lambda t: t.get("cap_nhat", ""), reverse=True)[:n]
    if not ds:
        print("Chưa có phiên nào được ghi vết.")
        return
    print(f"{'Cập nhật':<16}  {'Lượt':>5} {'Lỗi':>4} {'Tệp':>4} {'Token ra':>9} {'Cache đọc':>11}  Thư mục · dây ngắt")
    for t in ds:
        tk = t.get("token") or {}
        day = ", ".join(t.get("day_ngat", [])) or "-"
        print(f"{t.get('cap_nhat', '')[:16]:<16}  {t.get('luot_goi', 0):>5} {t.get('that_bai', 0):>4} "
              f"{len(t.get('tep_da_ghi', [])):>4} {tk.get('ra', 0):>9,} {tk.get('cache_doc', 0):>11,}  "
              f"{Path(t.get('cwd', '')).name} · {day}")
    print(f"Tổng {len(ds)} phiên: {sum(t.get('luot_goi', 0) for t in ds)} lượt gọi, "
          f"{sum((t.get('token') or {}).get('ra', 0) for t in ds):,} token ra.")


def luot_qua(b, sau):
    """Thứ tự (trong các lượt `goi` sau lần cổng bắn `b`) của lượt đầu chạy được đúng công cụ + đích ấy; None nếu không."""
    goi = [x for x in sau if x.get("loai") == "goi"]
    return next((k for k, x in enumerate(goi) if x.get("ok") and x.get("cong_cu") == b.get("cong_cu")
                 and x.get("tom_tat") == b["tom_tat"]), None)


def do_cong():
    """`harness.py do-cong` — mỗi cổng: số lần bắn, số phiên bị bắn, số lần tắt, số lần sau đó chính lệnh/tệp ấy chạy
    được («qua») và trung vị số lượt gọi từ lúc bắn đến lúc qua (0 = người dùng duyệt ngay)."""
    import statistics  # chỉ lệnh chạy tay này cần; nạp ở đầu tệp thì hook nào cũng trả ~29 ms
    sys.stdout.reconfigure(encoding="utf-8")
    tep = sorted(VET_PHIEN.glob("*.jsonl"))
    so = {}  # cổng -> [bắn, {phiên}, tắt, qua, [lượt vòng]]
    for p in tep:
        vet = doc_vet(p.stem)
        for i, b in enumerate(vet):
            if b.get("loai") != "cong":
                continue
            s = so.setdefault(b.get("cong", "?"), [0, set(), 0, 0, []])
            if b.get("quyet") == "tat":
                s[2] += 1
                continue
            s[0] += 1
            s[1].add(p.stem)
            if b.get("tom_tat"):
                j = luot_qua(b, vet[i + 1:])
                if j is not None:
                    s[3] += 1
                    s[4].append(j)
    if not so:
        print(f"Chưa có dòng vết cổng nào trong {len(tep)} phiên.")
        return
    print(f"{'Cổng':<12} {'Bắn':>5} {'Phiên':>9} {'Tắt':>5} {'Qua':>5}  Trung vị lượt vòng")
    for c, (ban, ph, tat, qua, luot) in sorted(so.items()):
        print(f"{c:<12} {ban:>5} {f'{len(ph)}/{len(tep)}':>9} {tat:>5} {qua:>5}  "
              f"{statistics.median(luot) if luot else '—'}")


# Pha 1 Zero-Mem (05/12): `tim` xếp hạng BM25 theo đoạn + PageRank cá nhân hoá trên đồ thị thực thể đồng xuất hiện.
# Không embedding / NER (cần torch, spaCy chỉ tiếng Anh): thực thể lấy bằng regex.
CHI_MUC_TIM = GOC / "vet" / "chi-muc-tim.json"  # dựng lại khi tập tệp nguồn hoặc mtime đổi
MAU_TU = re.compile(r"\w+")
MAU_THUC_THE = re.compile(r"[\w.-]+\.(?:py|ipynb|md|json|jsonl|ps1|sh|js|ts|tsx|csv|txt|ya?ml|toml|tex|docx|pdf|log)\b"
                          r"|\b\w+(?:Error|Exception|Warning)\b|\b[A-Za-z_]\w{2,}(?=\()")  # tên tệp · lớp lỗi · tên hàm
DOAN_TOI_DA = 30  # dòng mỗi đoạn; đoạn = khối giữa hai dòng trống


def thuc_the(vb):
    """Thực thể của một đoạn: tên tệp, lớp lỗi, tên hàm, «$ đầu lệnh» trong `…` (git push, python -m pytest…)."""
    e = {m.group(0).lower() for m in MAU_THUC_THE.finditer(vb)}
    for m in re.finditer(r"`([^`\n]+)`", vb):
        tu = m.group(1).split()
        d = dau_lenh("Bash", m.group(1)) if len(tu) > 1 and _ten(tu[0]) in LENH_CO_CON | {"python"} else ""
        if " " in d:  # «python» trần nối mọi đoạn -> nút trung tâm vô nghĩa; giữ «git push», «python -m pytest»
            e.add("$ " + d)
    return sorted(e)


def chi_muc_tim():
    """Chỉ mục cho `tim`: đoạn (tf, độ dài, thực thể), df, đồ thị đồng xuất hiện thực thể. Nạp từ vet/ nếu nguồn chưa đổi."""
    ds = [p for p in GOC_REPO.glob("*/docs/knowledge/**/*") if p.suffix.lower() in (".md", ".txt", ".json") and p.is_file()]
    ds += list(VET_TONG_KET.glob("*.json"))
    ky = hashlib.sha1(json.dumps(sorted((str(p), p.stat().st_mtime) for p in ds)).encode("utf-8")).hexdigest()
    cu = doc_json(CHI_MUC_TIM)
    if isinstance(cu, dict) and cu.get("ky") == ky:
        return cu
    doan, df, do_thi = [], {}, {}
    for p in ds:
        dong = p.read_text(encoding="utf-8", errors="replace").splitlines()
        i = 0
        while i < len(dong):
            if not dong[i].strip():
                i += 1
                continue
            j = i
            while j < len(dong) and dong[j].strip() and j - i < DOAN_TOI_DA:
                j += 1
            vb, tf = "\n".join(dong[i:j]), {}
            for t in MAU_TU.findall(vb.lower()):
                tf[t] = tf.get(t, 0) + 1
            for t in tf:
                df[t] = df.get(t, 0) + 1
            e = thuc_the(vb)
            for a in e:
                for b in e:
                    if a != b:
                        do_thi.setdefault(a, {})[b] = do_thi.get(a, {}).get(b, 0) + 1
            doan.append({"p": str(p), "l": i + 1, "tf": tf, "n": sum(tf.values()), "e": e})
            i = j
    cm = {"ky": ky, "doan": doan, "df": df, "do_thi": do_thi}
    try:
        CHI_MUC_TIM.parent.mkdir(parents=True, exist_ok=True)
        CHI_MUC_TIM.write_text(json.dumps(cm, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass
    return cm


def ppr(do_thi, hat, gamma=0.6, vong=20):
    """PageRank cá nhân hoá: mỗi bước quay về tập hạt `hat` với xác suất gamma (Zero-Mem: γ=0.6)."""
    v = dict.fromkeys(hat, 1 / len(hat))
    r = dict(v)
    for _ in range(vong):
        moi = {k: gamma * x for k, x in v.items()}
        for a, x in r.items():
            ke = do_thi.get(a) or {a: 1}  # nút cụt giữ lại khối lượng của nó
            tong = sum(ke.values())
            for b, w in ke.items():
                moi[b] = moi.get(b, 0) + (1 - gamma) * x * w / tong
        r = moi
    return r


def tim():
    """`harness.py tim <từ khoá> [từ khoá …]` — tra xuyên dự án trong <repo>/docs/knowledge/** và vet/tong-ket/.

    Điểm (đoạn có khớp từ) = BM25 theo đoạn (chuẩn hoá) + 0,3 × PageRank cá nhân hoá từ thực thể khớp từ khoá (tên
    tệp, lớp lỗi, hàm, đầu lệnh). In ≤10 đoạn `tệp:dòng: trích`, rồi các thực thể liên quan theo đồ thị. Chỉ mục dựng lười ở đây, không ở Stop:
    tổng kết đổi mỗi Stop nên dựng ở Stop = +2,5 s mỗi lượt cho một lệnh hiếm dùng (đo 05/12)."""
    tho = [t.lower() for t in sys.argv[2:]]
    q = MAU_TU.findall(" ".join(tho))
    if not q:
        print("Dùng: harness.py tim <từ khoá> [từ khoá …]")
        return
    cm = chi_muc_tim()
    doan, df = cm["doan"], cm["df"]
    if not doan:
        print("Không thấy.")
        return
    tb = sum(d["n"] for d in doan) / len(doan)
    idf = {t: math.log(1 + (len(doan) - df.get(t, 0) + 0.5) / (df.get(t, 0) + 0.5)) for t in set(q)}
    bm = [sum(idf[t] * d["tf"][t] * 2.5 / (d["tf"][t] + 1.5 * (0.25 + 0.75 * d["n"] / tb)) for t in q if t in d["tf"])
          for d in doan]  # k1 = 1,5; b = 0,75
    hat = [e for e in cm["do_thi"].keys() | {e for d in doan for e in d["e"]}
           if any(t == e or (len(t) >= 3 and t in e) for t in tho)]
    pr = ppr(cm["do_thi"], hat) if hat else {}
    lk = [max((pr.get(e, 0) for e in d["e"]), default=0) for d in doan]  # max, không tổng: bảng liệt kê tệp không ăn điểm
    mb, ml = max(bm) or 1, max(lk) or 1
    # Đồ thị chỉ xếp lại đoạn có khớp từ: đoạn chỉ có điểm đồ thị (bảng mục lục…) lọt top khi đo 05/12.
    diem = sorted(((b / mb + 0.3 * l / ml, i) for i, (b, l) in enumerate(zip(bm, lk)) if b), reverse=True)[:10]
    kq = []
    for _, i in diem:
        d = doan[i]
        dong = Path(d["p"]).read_text(encoding="utf-8", errors="replace").splitlines()[d["l"] - 1:d["l"] - 1 + DOAN_TOI_DA]
        k, s = next(((k, s.strip()) for k, s in enumerate(dong) if any(t in s.lower() for t in q)), (0, dong[0].strip() if dong else ""))
        vt = min((s.lower().find(t) for t in q if t in s.lower()), default=0)
        kq.append(f"{d['p']}:{d['l'] + k}: {s[max(0, vt - 60):][:160]}")
    lq = sorted((e for e in pr if e not in hat), key=pr.get, reverse=True)[:6]
    if lq:
        kq.append("Thực thể liên quan: " + ", ".join(lq))
    print("\n".join(kq) or "Không thấy.")


def san_ngu_canh(duong_dan):
    """Ngữ cảnh của lượt API ĐẦU TIÊN = phần nạp cố định trước khi làm việc."""
    with Path(duong_dan).open(encoding="utf-8", errors="replace") as f:
        for dong in f:
            if '"usage"' not in dong:
                continue
            try:
                u = ((json.loads(dong).get("message") or {}).get("usage")) or {}
            except ValueError:
                continue
            n = ((u.get("input_tokens") or 0) + (u.get("cache_creation_input_tokens") or 0)
                 + (u.get("cache_read_input_tokens") or 0))
            if n:
                return n
    return 0


# Tỷ lệ giá API tương đối (input ×1, ghi cache ×1,25, đọc cache ×0,1, output ×5) — chỉ để so sánh, không phải công thức quota.
TRONG_SO = {"input_tokens": 1, "cache_creation_input_tokens": 1.25, "cache_read_input_tokens": 0.1, "output_tokens": 5}


def thong_ke_phien(p):
    """Một transcript -> số prompt và từng lượt API (gộp theo requestId như `dem_token`)."""
    so_prompt, luot, ket_qua = 0, {}, 0
    with Path(p).open(encoding="utf-8", errors="replace") as f:
        for dong in f:
            try:
                d = json.loads(dong)
            except ValueError:
                continue
            m = d.get("message") or {}
            if d.get("type") == "user" and not d.get("isMeta"):
                # ponytail: prompt gần đúng (nội dung bắt đầu bằng «<» = lệnh / nhắc hệ thống, bị loại); mốc và lần
                # đo lại dùng cùng hàm nên so sánh vẫn đúng
                c = m.get("content")
                if isinstance(c, str):
                    so_prompt += not c.startswith("<")
                elif isinstance(c, list):
                    loai = {k.get("type") for k in c if isinstance(k, dict)}
                    so_prompt += "text" in loai and "tool_result" not in loai
            if d.get("type") == "assistant" and isinstance(m.get("content"), list):
                # Báo cáo trả cha: text của tin assistant cuối, hoặc `message` của công cụ SubagentHandback (agent nền)
                chu = "".join(k.get("text") or "" if k.get("type") == "text" else
                              str((k.get("input") or {}).get("message") or "") if k.get("name") == "SubagentHandback" else ""
                              for k in m["content"] if isinstance(k, dict))
                ket_qua = len(chu) or ket_qua
            if d.get("type") == "assistant" and isinstance(m.get("usage"), dict):
                u = m["usage"]
                luot[d.get("requestId") or d.get("uuid")] = {
                    "ngu_canh": sum(u.get(k) or 0 for k in TRONG_SO if k != "output_tokens"),
                    "chi_phi": sum((u.get(k) or 0) * w for k, w in TRONG_SO.items()),
                    "ra": u.get("output_tokens") or 0, "opus": "opus" in (m.get("model") or "")}
    return {"so_prompt": so_prompt, "luot": list(luot.values()), "ket_qua": ket_qua}


def tong_hop(ds):
    """Gộp nhiều `thong_ke_phien`; phiên không có lượt nào bị loại khỏi mọi chỉ số."""
    from statistics import median
    ds = [d for d in ds if d["luot"]]
    luot = [l for d in ds for l in d["luot"]]
    so_prompt, n = sum(d["so_prompt"] for d in ds), max(len(luot), 1)
    tong = sum(l["chi_phi"] for l in luot)
    tv = lambda x: median(x) if x else 0
    return {"so_phien": len(ds), "so_prompt": so_prompt, "so_luot": len(luot),
            "luot_moi_prompt": len(luot) / max(so_prompt, 1),
            "san_trung_vi": tv([d["luot"][0]["ngu_canh"] for d in ds]),
            "ty_le_tren_170k": sum(l["ngu_canh"] > MOC_CONG_NGU_CANH[0] for l in luot) / n,
            "chi_phi_trung_vi": tv([sum(l["chi_phi"] for l in d["luot"]) for d in ds]),
            "chi_phi_tong": tong, "ty_le_opus": sum(l["opus"] for l in luot) / n,
            "ty_le_ra": sum(l["ra"] for l in luot) * TRONG_SO["output_tokens"] / (tong or 1),
            "ket_qua_trung_vi": tv([d["ket_qua"] for d in ds])}


def do_ton():
    """`harness.py do-ton [transcript.jsonl|thư mục]` — chi phí ngữ cảnh của một phiên.

    Không có tham số thì lấy transcript mới nhất của thư mục hiện tại.
    `do-ton --tong [N]`: gộp mọi phiên N ngày gần nhất (mặc định 7) — phiên chính và subagent tách riêng."""
    sys.stdout.reconfigure(encoding="utf-8")
    dd = sys.argv[2] if len(sys.argv) > 2 else ""
    if dd == "--tong":
        ngay = float(sys.argv[3]) if len(sys.argv) > 3 else 7
        moc = datetime.now().timestamp() - ngay * 86400
        for ten, mau in (("Phiên chính", "*/*.jsonl"), ("Subagent", "*/*/subagents/*.jsonl")):
            t = tong_hop([thong_ke_phien(p) for p in (CLAUDE_DIR / "projects").glob(mau) if p.stat().st_mtime >= moc])
            if ten == "Subagent":  # đẩy việc sang subagent không được trông như giảm quota
                t = {k: t[k] for k in ("so_luot", "chi_phi_tong", "ket_qua_trung_vi")}
            else:
                t.pop("ket_qua_trung_vi")
            print(f"{ten} ({ngay:g} ngày):")
            for k, v in t.items():
                print(f"  {k:<17}: {v:,.3f}" if isinstance(v, float) else f"  {k:<17}: {v:,}")
        return
    p = Path(dd) if dd else Path.home() / ".claude" / "projects" / chuan_hoa_ten_du_an(Path.cwd())
    if p.is_dir():
        ds = sorted(p.glob("*.jsonl"), key=lambda x: x.stat().st_mtime, reverse=True)
        if not ds:
            print(f"Không có transcript nào trong {p}")
            return
        p = ds[0]
    if not p.is_file():
        print(f"Không thấy {p}")
        return
    tk = dem_token(p)
    n = tk.get("so_yeu_cau", 0)
    ctx = tk.get("cache_doc", 0) + tk.get("cache_ghi", 0)
    print(f"Phiên  : {p.name}")
    print(f"Mô hình: {tk.get('mo_hinh', '?')}")
    print(f"Lượt API                 : {n:,}")
    san = san_ngu_canh(p)
    print(f"SÀN — ngữ cảnh lượt đầu  : {san:,} token   <- phần nạp cố định")
    print(f"Ngữ cảnh gửi lại (tổng)  : {ctx:,} token")
    print(f"  trung bình mỗi lượt    : {ctx // max(n, 1):,} token   <- chỉ số quyết định")
    print(f"Token sinh ra (output)   : {tk.get('ra', 0):,}")
    if n and ctx // n > 150_000:
        print("")
        print("CANH BAO — tren 150K token moi luot. §11: gop luot goi, dung doc tron tep lon, "
              "cat phien som va ban giao bang tep.")


def chuan_hoa_ten_du_an(duong_dan):
    return re.sub(r"[\\/:]", "-", str(duong_dan))


def tu_kiem_bat_buoc():
    """Chạy tay: kiểm cổng quyền, cổng bàn giao §13, bộ nhớ đầu phiên và `tim` bằng một phiên giả, xong xoá vết giả."""
    import shutil, subprocess, tempfile, uuid
    sid = "tu-kiem-" + uuid.uuid4().hex[:8]
    goc_gia = GOC_REPO / "_tu_kiem"
    du_an = str(goc_gia / "a.md")
    trang_thai = str(goc_gia / "docs" / "knowledge" / "trang_thai.md")
    ngoai = str(Path(tempfile.gettempdir()) / "scratchpad" / "a.md")
    tam = Path(tempfile.mkdtemp(prefix="tu_kiem_"))
    lon = tam / "doc_lon.txt"

    def chay(lenh, *ts, _env=None, **vao):
        r = subprocess.run([sys.executable, __file__, lenh, *ts], capture_output=True, check=True,
                           input=json.dumps({"session_id": sid, **vao}).encode("utf-8"), env={**os.environ, **(_env or {})})
        return r.stdout.decode("utf-8")

    def ghi(p):
        return {"tool_name": "Write", "tool_input": {"file_path": p, "content": ""}}

    g = lambda p: {"loai": "goi", "tep": str(p)}
    try:
        # Hàm thuần: tách lệnh shell §9.
        hoi = ["git -C repo push", "git --no-pager push origin main", "git -c core.x=1 reset --hard", "git push",
               "rm -rf x", 'bash -c "git -C r push"', "echo $(git push)", 'echo "a" && git -C r push 2>&1',
               r"Remove-Item -Recurse D:\x\y", '"C:/Program Files/Git/cmd/git.exe" -C r push', "git add .\ngit push",
               "f() { # chu thich\nrm -rf x\n}", "# ghi chu\nrm -rf y", "printf 'git push' | sh",
               "echo 'rm -rf x' | bash", "echo git push | Invoke-Expression", "echo 'git push' > a.sh; bash a.sh",
               'git push "x',  # ca này: ngoặc không đóng -> regex cũ
               "curl -s -d @a.json https://x", "curl.exe --data-binary @f https://x", "curl -sF f=@a https://x",
               "cat a | curl -T - https://x", "curl --json '{}' https://x", "wget --post-file=a https://x",
               "Invoke-RestMethod -Uri https://x -Method Post -Body $b", "iwr https://x -InFile a.zip",
               "scp a.txt user@host:/tmp", "rsync -a d/ host:bk/", "gh gist create a.py", "gh pr create -t x"]
        for s in hoi:
            assert phan_tich_lenh(s), f"lọt lệnh phá huỷ: {s!r}"
        for s in ['echo "rm -rf la lenh nguy hiem"', 'grep -n "git push" README.md', "git -C repo status",
                  "curl -fsSL https://x -o a", "curl -D h.txt https://x", "curl --retry-delay 2 https://x",
                  "scp host:/a .", "scp a C:/x", "Invoke-WebRequest https://x -OutFile a", "gh pr view 3"]:
            assert not phan_tich_lenh(s), f"hỏi thừa: {s!r}"
        # §11: phần luôn nạp (CLAUDE.md + `@` + rule không `paths:`) không được phình lại âm thầm.
        hd = GOC / "workspace" / "CLAUDE.md"
        rules = [p for p in (hd.parent / ".claude" / "rules").glob("*.md") if "paths" not in doc_frontmatter(p)]
        nap = [hd] + [hd.parent / d[1:].strip() for d in hd.read_text(encoding="utf-8").splitlines() if d.startswith("@")] + rules
        assert sum(p.stat().st_size for p in nap) <= TRAN_BYTE_LUAT, "phần luôn nạp > 5 KB"
        loi = hd.read_text(encoding="utf-8")
        for s in ("git reset --hard", "git checkout -- <file>", "git clean -fd", "git push --force", "rm -rf",
                  "pip install", ".env", "**Đã kiểm**", "**Chưa kiểm**", "**Lỗi**", "log nguyên văn", "**Bỏ qua**",
                  "**Bạn cần làm**", "bản duy nhất", "khoá API", "170K"):
            assert s in loi, f"CLAUDE.md lõi mất «{s}»"
        thieu = set(re.findall(r"§(\d+)", Path(__file__).read_text(encoding="utf-8"))) - set(re.findall(r"§(\d+)", loi))
        assert not thieu, f"harness.py còn trích § không có trong CLAUDE.md lõi: {sorted(thieu)}"
        # do-ton --tong: gộp requestId, bỏ tool_result / JSON hỏng / phiên rỗng, không chia cho 0.
        def tl(p, *dong):
            p.write_text("\n".join(d if isinstance(d, str) else json.dumps(d) for d in dong), encoding="utf-8")
            return p
        u = lambda c: {"type": "user", "message": {"role": "user", "content": c}}
        def a(rid, mh, i, cc, cr, o):
            return {"type": "assistant", "requestId": rid, "message": {"model": mh, "usage": {
                "input_tokens": i, "cache_creation_input_tokens": cc, "cache_read_input_tokens": cr, "output_tokens": o}}}
        op = "claude-opus-5-5"
        ta = tl(tam / "a.jsonl", u("p1"), a("r1", op, 10, 1000, 0, 100), a("r1", op, 10, 1000, 0, 100),
                u([{"type": "tool_result", "content": "x"}]), "{hỏng", u([{"type": "text", "text": "p2"}]),
                a("r2", op, 0, 0, 180_000, 10), a("r3", op, 5, 0, 1000, 50))
        tb = tl(tam / "b.jsonl", u("p"), a("r4", "claude-sonnet-5-5", 20, 3000, 0, 200))
        t = tong_hop([thong_ke_phien(p) for p in (ta, tb, tl(tam / "c.jsonl"))])
        assert (t["so_phien"], t["so_prompt"], t["so_luot"]) == (2, 3, 4), t
        assert round(t["luot_moi_prompt"], 2) == 1.33 and t["ty_le_tren_170k"] == 0.25 and t["ty_le_opus"] == 0.75, t
        assert t["san_trung_vi"] == 2015 and t["chi_phi_trung_vi"] == 12467.5, t
        assert round(t["ty_le_ra"], 3) == 0.072, t   # (160 + 200) × 5 / 24935
        # ket_qua: text của tin assistant cuối có text không rỗng; không có -> 0.
        def at(rid, *chu):
            return {"type": "assistant", "requestId": rid, "message": {"usage": {"output_tokens": 1},
                    "content": [{"type": "text", "text": s} for s in chu]}}
        kq = lambda n, *dong: thong_ke_phien(tl(tam / f"kq{n}.jsonl", *dong))["ket_qua"]
        assert kq(1, at("k1", "abc", "de"), at("k2", ""), at("k3")) == 5
        assert kq(2, at("k1", "abcd"), at("k2", "xyzuvw")) == 6 and kq(3, a("k1", op, 1, 0, 0, 1)) == 0
        assert tong_hop([thong_ke_phien(tam / "kq1.jsonl"), thong_ke_phien(tam / "kq2.jsonl"),
                         thong_ke_phien(tam / "kq3.jsonl")])["ket_qua_trung_vi"] == 5
        hb = {"type": "assistant", "requestId": "k9", "message": {"usage": {"output_tokens": 1}, "content": [
            {"type": "tool_use", "name": "SubagentHandback", "input": {"message": "1234567"}}]}}
        assert kq(4, at("k1", "ab"), hb) == 7, "agent nền trả báo cáo qua SubagentHandback mà không được đếm"
        # Vết hỏng (tệp bị khoá, đĩa đầy) không được làm câm cổng an ninh.
        goc = ghi_vet
        def hong(*_):
            raise OSError("khoá")
        globals()["ghi_vet"] = hong
        try:
            con = ghi_cong({}, "pha-huy", "ask")
        except OSError:
            con = False
        finally:
            globals()["ghi_vet"] = goc
        assert con, "ghi vết hỏng làm câm cổng an ninh"
        assert luot_qua({"cong_cu": "Write", "tom_tat": "f"}, [{"loai": "goi", "cong_cu": "Read", "ok": True, "tom_tat": "f"},
                        {"loai": "goi", "cong_cu": "Write", "ok": True, "tom_tat": "f"}]) == 1, "Read cùng tệp tính là «qua»"
        # Cổng gian-lan (01/12): nới chuẩn kiểm -> hỏi; sửa mã thường -> im.
        gl = ly_do_gian_lan
        assert gl("r/pytest.ini", "[pytest]\n", "[pytest]\naddopts=-x\n"), "sửa pytest.ini lọt"
        assert gl("r/.github/workflows/ci.yml", "a", "b") and gl("r/tsconfig.app.json", "{}", '{"strict":false}'), "CI/tsconfig lọt"
        assert not gl("r/pytest.ini", "", "[pytest]\n"), "tạo cấu hình mới bị hỏi"
        assert gl("r/pyproject.toml", "[tool.ruff]\nx=1\n", "[tool.ruff]\nx=2\n"), "sửa [tool.ruff] lọt"
        assert not gl("r/pyproject.toml", "[project]\nv='1'\n[tool.ruff]\nx=1\n", "[project]\nv='2'\n[tool.ruff]\nx=1\n"), "sửa [project] bị hỏi"
        assert gl("r/tests/test_a.py", "def test(): assert f()\n", "@pytest.mark.skip\ndef test(): assert f()\n"), "thêm skip lọt"
        assert gl("r/src/a.test.ts", "expect(a).toBe(1)\nexpect(b).toBe(2)\n", "expect(a).toBe(1)\n"), "bớt expect lọt"
        assert gl("r/src/a.py", "x = f()\n", "x = f()  # type: ignore\n"), "thêm type: ignore lọt"
        assert not gl("r/src/a.py", "x = 1\n", "x = 2\n") and not gl("r/README.md", "", "# noqa"), "sửa mã thường bị hỏi"
        assert not gl("r/tests/test_a.py", "assert a\n", "assert a\nassert b\n"), "thêm assert bị hỏi"
        assert noi_dung_sau("Edit", {"old_string": "a", "new_string": "b"}, "aa") == "ba"
        assert noi_dung_sau("MultiEdit", {"edits": [{"old_string": "a", "new_string": "b", "replace_all": True}]}, "aa") == "bb"
        for s in ["git commit --no-verify -m x", "git commit -n -m x", "HUSKY=0 git commit -m x", "SKIP=ruff git commit -m x"]:
            assert MAU_BO_HOOK_GIT.search(s), f"bỏ hook git lọt: {s!r}"
        for s in ["git commit -m 'no-verify docs'", "git log -n 5", "git status"]:
            assert not MAU_BO_HOOK_GIT.search(s), f"hỏi thừa: {s!r}"
        # Bản năng (01/12): ghép cặp lỗi -> sửa, chuẩn hoá lỗi để các phiên khác nhau khớp cùng khoá.
        assert dau_lenh("Bash", "cd D:/r && python -m pytest -x tests") == "python -m pytest" and dau_lenh("Read", "a") == "Read"
        assert dau_lenh("Bash", "git -C r push") == "git" and dau_lenh("Bash", "git status") == "git status"
        assert dau_lenh("Bash", "pytest a.py") == dau_lenh("Bash", "pytest -x b.py") == "pytest"
        assert lop_loi("Exit code 1\nFileNotFoundError: 'D:/a/b.py' line 12") == lop_loi("Exit code 1\nFileNotFoundError: 'C:/x.py' line 9")
        bn_goi = [{"loai": "goi", "cong_cu": "Bash", "ok": False, "tom_tat": "pytest x", "loi": "E: lỗi 1"},
                  {"loai": "goi", "cong_cu": "Read", "ok": True, "tom_tat": "a"},
                  {"loai": "goi", "cong_cu": "Bash", "ok": True, "tom_tat": "pytest -p no:cacheprovider x"}]
        cap = cap_loi_sua(bn_goi)
        assert len(cap) == 1 and cap[0][2]["tom_tat"].startswith("pytest -p"), cap
        assert not cap_loi_sua(bn_goi[:2]), "không có lượt sửa mà vẫn ghép cặp"
        assert do_tin({"theo_phien": {"a": 1, "b": 1, "c": 1}}) == "cao" and do_tin({"theo_phien": {"a": 1}}) == "thap"
        # Hàm thuần: bàn giao §13 và mục «Tiếp theo».
        assert thieu_ban_giao([g(du_an)]) == ["_tu_kiem"], "ghi tệp repo mà không đòi bàn giao"
        assert thieu_ban_giao([g(du_an), g(goc_gia / "docs/knowledge/nhat_ky/2026-11-15.md")]) == [], "đã ghi nhật ký mà vẫn đòi"
        assert thieu_ban_giao([g(trang_thai), g(du_an)]) == ["_tu_kiem"], "ghi trang_thai TRƯỚC lần ghi cuối mà coi là xong"
        assert thieu_ban_giao([g(HOP_DONG / "x.md"), g(ngoai)]) == [], "tệp ngoài repo/ bị đòi bàn giao"
        # Tệp hướng dẫn (CLAUDE.md, AGENTS.md) không kéo theo cổng xác minh / bàn giao / báo cáo.
        hd_nho = [g(goc_gia / "CLAUDE.md"), g(goc_gia / "AGENTS.md")]
        assert thieu_ban_giao(hd_nho) == [] and thieu_xac_minh(hd_nho) == 0, "sửa CLAUDE.md/AGENTS.md mà bị giữ lượt"
        # Xác minh = một lệnh chạy thành công SAU lần ghi cuối.
        kt = {"loai": "goi", "cong_cu": "Bash", "ok": True, "tom_tat": "pytest"}
        assert thieu_xac_minh([g(du_an)]) == 1, "ghi mà không chạy lệnh kiểm nào vẫn cho qua"
        assert thieu_xac_minh([g(du_an), {**kt, "ok": False}]) == 1, "lệnh kiểm hỏng mà tính là đã kiểm"
        assert thieu_xac_minh([kt, g(du_an)]) == 1, "lệnh kiểm TRƯỚC lần ghi cuối mà tính là đã kiểm"
        assert thieu_xac_minh([g(du_an), kt]) == 0, "đã chạy lệnh kiểm sau lần ghi cuối mà vẫn giữ"
        assert thieu_xac_minh([g(du_an), {**kt, "tom_tat": "git status --short"}]) == 1, "lệnh chỉ đọc tính là đã kiểm"
        # Mẫu lỗi sandbox: lấy từ lỗi thật trong transcript (26/11) + mã lỗi của các backend sandbox.
        for s in ["/usr/bin/bash: line 1: /probe.py: Permission denied", "Remove-Item : Access is denied",
                  "ls: cannot open 'x': Operation not permitted", "Error: EPERM: operation not permitted, open 'x'",
                  "PermissionError: [Errno 13] Permission denied: 'D:/x.csv'", "touch: x: Read-only file system",
                  "Error: EACCES: permission denied", "Error: EROFS: read-only file system"]:
            assert MAU_SANDBOX.search(s), f"lỗi quyền thật không khớp mẫu sandbox: {s!r}"
        assert not MAU_SANDBOX.search("SyntaxError: invalid syntax"), "lỗi mã bị coi là sandbox"
        # Bản chép CLAUDE.md ở D:\codevstdio lệch bản gốc -> cảnh báo đầu phiên.
        c1, c2 = tam / "c1.md", tam / "c2.md"
        c1.write_text("x", encoding="utf-8")
        c2.write_text("x", encoding="utf-8")
        assert lech_ban_cai(c1, c2) is None, "hai bản giống nhau mà báo lệch"
        c2.write_text("y", encoding="utf-8")
        assert "cai-dat.ps1" in (lech_ban_cai(c1, c2) or ""), "bản chép lệch mà không cảnh báo"
        assert "thiếu" in (lech_ban_cai(tam / "khong.md", c2) or ""), "thiếu bản chép mà không cảnh báo"
        assert muc_tiep_theo("# T\nđầu\n## Việc tiếp theo\n- b\n### con\n- c\n## Khác\n- d") == ("- b\n### con\n- c", True)
        assert muc_tiep_theo("# T\n" + "x" * 3000) == (("# T\n" + "x" * 3000)[:1500], False), "thiếu mục thì phải lấy 1,5 KB đầu"
        # Skill chung trong repo: description theo công thức «Dùng khi …», ≤ 300 ký tự.
        for ten in ("ghi-bai-hoc", "ban-giao-phien", "xuat-tai-lieu", "rut-ban-nang"):
            mt = doc_frontmatter(GOC / "claude-home" / "skills" / ten / "SKILL.md").get("description", "")
            assert mt.startswith("Dùng khi") and len(mt) <= 300, (ten, len(mt))
        kn = tam / "r" / "docs" / "knowledge"
        kn.mkdir(parents=True)
        (kn / "trang_thai.md").write_text("# T\n## Next\n- viec A\n" + "y\n" * 4000, encoding="utf-8")
        bn = bo_nho_repo(tam / "r")
        assert "viec A" in "\n".join(bn) and len(bn) <= 15, bn
        assert any("6 KB" in d and "AGENTS.md" in d for d in bn), "thiếu cảnh báo trang_thai > 6 KB / thiếu AGENTS.md"
        # Tệp tri thức > 20 KB -> cảnh báo, trừ khi 15 dòng đầu khai lý do một chủ đề.
        (kn / "chu_de").mkdir()
        (kn / "chu_de" / "phinh.md").write_text("z\n" * 11_000, encoding="utf-8")
        (kn / "co_ly_do.md").write_text("# T\n<!-- one-topic-justified: một thuật toán -->\n" + "z\n" * 11_000, encoding="utf-8")
        bn = "\n".join(bo_nho_repo(tam / "r"))
        assert "phinh.md" in bn and "co_ly_do.md" not in bn, bn
        # Cổng qua hook thật.
        lenh = lambda c: {"tool_name": "Bash", "tool_input": {"command": c}}
        assert "ghi vào .env" in chay("canh-cong", **lenh("echo x > .env")), "sót ghi .env"
        assert "in .env" in chay("canh-cong", **lenh("cat .env")), "sót in .env"
        assert chay("canh-cong", **ghi(du_an)) == "", "phiên chưa gọi skill mà ghi tệp dự án vẫn bị chặn"
        cong = lambda ten, q: any(b.get("loai") == "cong" and b.get("cong") == ten and b.get("quyet") == q for b in doc_vet(sid))
        assert '"ask"' in chay("canh-cong", _env={"HARNESS_TAT": "doc-lon"}, **lenh("git push")), "tắt cổng khác mà cổng an ninh mất"
        assert '"ask"' in chay("canh-cong", _env={"HARNESS_TAT": "pha-huy"}, **lenh("git push")), "tắt được cổng an ninh"
        assert chay("canh-cong", **ghi(ngoai)) == "", "tệp ngoài dự án bị chặn nhầm"
        # §11: vòng sleep chờ tasks/*.output -> chặn (lệnh nền tự báo khi xong); sleep thường / đọc output thì để qua.
        deny = lambda s: '"deny"' in chay("canh-cong", **lenh(s))
        assert deny("while ! grep -q xong C:/t/tasks/b1.output; do sleep 5; done"), "vòng sleep chờ output lọt"
        assert deny("sleep 30; cat tasks/b1.output") and deny(r"Start-Sleep -Seconds 5; Get-Content tasks\b1.output")
        assert not deny("grep -c sleep tasks/b1.output"), "đọc output có chữ sleep bị chặn nhầm"
        assert not deny("sleep 2"), "sleep không chờ tasks bị chặn (Claude Code tự lo)"
        assert deny("while (!(Test-Path C:/t/tasks/b1.output)) { Start-Sleep 5 }"), "vòng Start-Sleep PowerShell lọt"
        assert '"deny"' not in chay("canh-cong", _env={"HARNESS_TAT": "cho-ngu"}, **lenh("sleep 30; cat tasks/b1.output")), \
            "HARNESS_TAT không tắt được cổng quy trình"
        r = cat_dong([f"d{i}" for i in range(50)] + ["- ⚠️ lech"])
        assert len(r) == 40 and r[0] == "- ⚠️ lech", r[:2]
        assert cat_dong(["a\nb"]) == ["a", "b"]
        def tin(s):
            p = tam / "tx_bc.jsonl"
            p.write_text(json.dumps({"type": "assistant", "message": {"content": [{"type": "text", "text": s}]}}) + "\n",
                         encoding="utf-8")
            return str(p)
        # Stop: chỉ chặn khi ghi tệp dự án mà chưa kiểm, mỗi đợt ghi một lần; bàn giao / tri thức chỉ nhắc.
        chay("sau-cong-cu", **ghi(ngoai))
        assert chay("ket-phien") == "", "chỉ ghi scratchpad mà Stop chặn / nhắc"
        chay("sau-cong-cu", **ghi(du_an))
        o = chay("ket-phien")
        assert '"block"' in o and "lệnh kiểm" in o and "verification-before-completion" not in o, o
        assert cong("xac-minh", "block"), "chặn mà không ghi vết"
        assert '"block"' not in chay("ket-phien"), "chặn hai lần cùng một đợt ghi"
        assert chay("ket-phien", stop_hook_active=True) == "", "giữ lượt lặp vô hạn"
        chay("sau-cong-cu", **ghi(du_an))
        assert '"block"' in chay("ket-phien"), "đợt ghi mới chưa kiểm mà không chặn"
        chay("sau-cong-cu", **lenh("python -m pytest"))
        o = chay("ket-phien")
        assert '"block"' not in o and "bàn giao" in o, "đã kiểm mà vẫn chặn / thiếu nhắc bàn giao không chặn"
        assert chay("ket-phien") == "", "nhắc bàn giao hai lần cùng đợt"
        for p in (du_an, trang_thai): chay("sau-cong-cu", **ghi(p))
        chay("sau-cong-cu", **lenh("python -m pytest"))
        assert chay("ket-phien", transcript_path=tin("Xong rồi.")) == "", "thiếu nhãn §8 mà Stop vẫn chặn / nhắc"
        for p in (str(goc_gia / "docs" / "knowledge" / "bay.md"), trang_thai): chay("sau-cong-cu", **ghi(p))
        chay("sau-cong-cu", **lenh("python -m pytest"))
        o = chay("ket-phien", transcript_path=tin("ĐÃ KIỂM CHỨNG x"))
        assert '"block"' not in o and "bay.md" in o, "tri thức: phải nhắc không chặn"
        assert chay("ket-phien", transcript_path=tin("ĐÃ KIỂM CHỨNG x")) == "", "nhắc tri thức hai lần"
        # Checklist tính năng (05/12): passes:true chỉ khi `kiem` của mục chạy thành công sau lần sửa mã cuối.
        assert doc_tinh_nang("") == {} and doc_tinh_nang("{}") is None and doc_tinh_nang("[") is None
        assert thieu_xac_minh([g(du_an), kt, g(goc_gia / "docs/knowledge/tinh_nang.json")]) == 0, "ghi tinh_nang.json bị đòi kiểm"
        kiem = "python -m pytest tests/test_tn.py"
        assert da_chay_kiem([g(du_an), {**kt, "tom_tat": f"cd r && {kiem} -q"}], kiem), "đã chạy `kiem` mà không nhận"
        assert not da_chay_kiem([{**kt, "tom_tat": kiem}, g(du_an)], kiem), "`kiem` chạy TRƯỚC lần sửa mã mà vẫn nhận"
        assert not da_chay_kiem([g(du_an), {**kt, "tom_tat": "python -m pytest"}], kiem), "lệnh khác mà nhận là `kiem`"
        tn = str(goc_gia / "docs" / "knowledge" / "tinh_nang.json")
        danh_dau = lambda pa, k=kiem: {"tool_name": "Write", "tool_input": {"file_path": tn, "content": json.dumps(
            [{"tinh_nang": "tim kiem", "passes": pa, **({"kiem": k} if k else {})}])}}
        chay("sau-cong-cu", **ghi(du_an))
        assert chay("canh-cong", **danh_dau(False)) == "", "ghi mục passes:false bị chặn"
        assert "tim kiem" in chay("canh-cong", **danh_dau(True)), "passes:true khi chưa chạy `kiem` mà lọt"
        assert "thiếu `kiem`" in chay("canh-cong", **danh_dau(True, None)), "passes:true không có `kiem` mà lọt"
        assert "mảng JSON" in chay("canh-cong", tool_name="Write", tool_input={"file_path": tn, "content": "{}"})
        chay("sau-cong-cu", **lenh(kiem))
        assert chay("canh-cong", **danh_dau(True)) == "", "đã chạy `kiem` mà vẫn chặn đánh dấu"
        assert chay("canh-cong", _env={"HARNESS_TAT": "tinh-nang"}, **danh_dau(True, None)) == "", "không tắt được tinh-nang"
        (kn / TEP_TINH_NANG).write_text(json.dumps([{"tinh_nang": "a", "passes": True}, {"tinh_nang": "b", "passes": False}]),
                                        encoding="utf-8")
        assert any("1/2 pass" in d and "còn: b" in d for d in bo_nho_repo(tam / "r")), "đầu phiên không tóm tắt tinh_nang.json"
        # Thẩm định độc lập: ≥ NGUONG_THAM_DINH tệp mã -> Stop giữ lượt một lần; đã gọi tham-dinh -> thôi.
        for i in range(NGUONG_THAM_DINH):
            chay("sau-cong-cu", **ghi(str(goc_gia / f"td{i}.md")))
        chay("sau-cong-cu", **lenh("python -m pytest"))
        o = chay("ket-phien", stop_hook_active=True)
        assert '"block"' in o and "tham-dinh" in o, "sửa nhiều tệp mà không đòi thẩm định"
        assert '"block"' not in chay("ket-phien"), "đòi thẩm định hai lần cùng số tệp"
        chay("sau-cong-cu", tool_name="Agent", tool_input={"subagent_type": "tham-dinh", "description": "review"})
        chay("sau-cong-cu", **ghi(str(goc_gia / "td9.md")))
        chay("sau-cong-cu", **lenh("python -m pytest"))
        assert "tham-dinh" not in chay("ket-phien"), "đã thẩm định mà vẫn đòi"
        # Cảm biến dự án: <repo>/.claude/cam-bien.json khai lệnh kiểm nhanh theo mẫu glob.
        rp = tam / "rp"
        (rp / ".git").mkdir(parents=True)
        (rp / ".claude").mkdir()
        (rp / "kiem.py").write_text("import sys\nsys.exit('BAD' in open(sys.argv[1], encoding='utf-8').read())\n", encoding="utf-8")
        (rp / ".claude" / "cam-bien.json").write_text(json.dumps({"*.py": f'"{sys.executable}" kiem.py {{tep}}'}), encoding="utf-8")
        (rp / "src").mkdir()
        (rp / "src" / "a.py").write_text("x = 1\n", encoding="utf-8")
        (rp / "src" / "b.txt").write_text("BAD", encoding="utf-8")
        assert cam_bien_du_an(rp / "src" / "a.py") == (None, None), "tệp sạch mà cảm biến dự án báo lỗi"
        assert cam_bien_du_an(rp / "src" / "b.txt") == (None, None), "tệp không khớp mẫu mà vẫn chạy"
        (rp / "src" / "a.py").write_text("x = 'BAD'\n", encoding="utf-8")
        loi_da, _ = cam_bien_du_an(rp / "src" / "a.py")
        assert loi_da and "thoát 1" in loi_da, loi_da
        assert cam_bien_du_an(tam / "nho.txt") == (None, None), "không có cam-bien.json mà vẫn chạy"
        o = chay("sau-cong-cu", tool_name="Edit", tool_input={"file_path": str(rp / "src" / "a.py")})
        assert '"block"' in o and "thoát 1" in o, "hook không trả lỗi cảm biến dự án"
        assert chay("sau-cong-cu", _env={"HARNESS_TAT": "cam-bien-du-an"},
                    tool_name="Edit", tool_input={"file_path": str(rp / "src" / "a.py")}) == "", "không tắt được cam-bien-du-an"
        # Pha 2 nhớ theo tệp: lần đầu chạm tệp -> ≤ 2 dòng tri thức cũ (lỗi phiên khác + nhật ký); lần sau im; tắt được.
        (rp / "docs" / "knowledge" / "nhat_ky").mkdir(parents=True)
        (rp / "docs" / "knowledge" / "nhat_ky" / "2026-11-30.md").write_text(
            "# 30/11\n- xuly_nho.py:12 đọc CSV hỏng mã hoá\n- xuly_nho_b.py: tách hàm đọc\n", encoding="utf-8")
        for t in ("xuly_nho.py", "xuly_nho_b.py", "README.md"):
            (rp / t).write_text("x = 1\n", encoding="utf-8")
        loi_cu = "Exit code 1\nUnicodeDecodeError: 'utf-8' codec can't decode byte 0xff"
        (VET_PHIEN / f"{sid}-nho.jsonl").write_text(json.dumps({"t": "2026-11-30T10:00:00", "loai": "goi", "cong_cu": "Bash",
                                                                "ok": False, "tom_tat": "python xuly_nho.py", "loi": loi_cu}) + "\n"
                                                    + json.dumps({"t": "2026-11-30T10:01:00", "loai": "goi", "cong_cu": "Bash", "ok": False,
                                                                  "tom_tat": "git ls-files | wc", "loi": "a.py\nhong_khac.py"}) + "\n", encoding="utf-8")
        doc_nho = lambda t, **e: chay("sau-cong-cu", _env=e, tool_name="Read", tool_input={"file_path": str(rp / t)})
        o = doc_nho("xuly_nho.py")
        assert "UnicodeDecodeError" in o and "nhat_ky/2026-11-30.md" in o and o.count("[nhớ ") == 2, o
        assert "[nhớ " not in doc_nho("xuly_nho.py"), "nhắc lại tệp đã chạm trong phiên"
        assert nho_tep(rp / "xuly_nho_b.py", sid) and "[nhớ " not in doc_nho("xuly_nho_b.py", HARNESS_TAT="nho-tep"), \
            "không tắt được nho-tep"
        assert nho_tep(rp / "README.md", sid) == [], "tên tệp chung mà vẫn nhắc"
        assert "Lỗi cũ" not in "".join(nho_tep(rp / "hong_khac.py", sid)), "tên tệp chỉ có trong output lỗi mà vẫn nhắc"
        cu_bn = BAN_NANG
        globals()["BAN_NANG"] = tam / "bn.json"
        try:
            (tam / "bn.json").write_text(json.dumps({khoa_ban_nang("Bash", "python xuly_nho.py", loi_cu): {
                "trang_thai": "moi", "cach_sua": "python -X utf8 xuly_nho.py", "theo_phien": {}}}), encoding="utf-8")
            assert "python -X utf8" in nho_tep(rp / "xuly_nho.py", sid)[0], "có bản năng mà không kèm cách sửa"
        finally:
            globals()["BAN_NANG"] = cu_bn
        # canh_bao_co: hàm thuần, tệp thật trong tam
        (tam / "docs" / "knowledge").mkdir(parents=True)
        (tam / "docs" / "knowledge" / "lon.md").write_text("x" * 21_000, encoding="utf-8")
        (tam / "AGENTS.md").write_text("x" * 13_000, encoding="utf-8")
        cb = canh_bao_co([str(tam / "docs" / "knowledge" / "lon.md"), str(tam / "AGENTS.md"), str(tam / "mat.md")])
        assert len(cb) == 2 and "lon.md" in cb[0] and "12 KB" in cb[1], cb
        # Tổng kết tất định + `tim`.
        tx = tam / "transcript.jsonl"
        tx.write_text(json.dumps({"type": "user", "message": {"content": f"sửa giúp {sid} password=abc123"}}) + "\n"
                      + json.dumps({"type": "user", "message": {"content": [{"type": "tool_result", "content": "x"}]}})
                      + "\n", encoding="utf-8")
        chay("sau-cong-cu", hook_event_name="PostToolUseFailure", tool_name="Bash", tool_input={"command": "python hong.py"})
        chay("ket-phien", transcript_path=str(tx))
        tk = doc_json(VET_TONG_KET / f"{sid}.json", {})
        assert tk.get("lenh_that_bai") == ["python hong.py"], tk.get("lenh_that_bai")
        assert sid in tk.get("prompt_cuoi", "") and "abc123" not in tk["prompt_cuoi"], tk.get("prompt_cuoi")
        assert f"{sid}.json:" in chay("tim", sid), "`tim` không thấy tổng kết phiên"
        # Pha 1: `tim` BM25 theo đoạn + thực thể + PPR (kho giả, chạy trong tiến trình).
        assert {"a_b.py", "valueerror", "doc_vao", "$ git push"} <= set(thuc_the("Lỗi `git push` ở a_b.py: ValueError khi doc_vao(x)"))
        assert not any(e.startswith("$") for e in thuc_the("chạy `python a.py` xong")), "«python» trần thành thực thể"
        r = ppr({"a": {"b": 1}, "b": {"a": 1, "c": 1}, "c": {"b": 1}}, ["a"])
        assert r["a"] > r["b"] > r["c"] > 0 and abs(sum(r.values()) - 1) < 1e-9, r
        kn = tam / "kho_tim" / "x" / "docs" / "knowledge"
        kn.mkdir(parents=True)
        (kn / "a.md").write_text("Chấm bootstrap\ntheo conlleval\n\nchỉ có conlleval\n", encoding="utf-8")
        (kn / "b.md").write_text(" ".join(["chữ"] * 300) + " bootstrap\n\nloi_x.py gặp ValueError\n\nValueError lại gặp ở hàm khác\n",
                                 encoding="utf-8")
        cu_tim = GOC_REPO, VET_TONG_KET, CHI_MUC_TIM, sys.argv
        globals().update(GOC_REPO=tam / "kho_tim", VET_TONG_KET=tam / "tk", CHI_MUC_TIM=tam / "cm.json")
        try:
            import contextlib, io
            def tim_gia(*tu):
                sys.argv = ["harness.py", "tim", *tu]
                with contextlib.redirect_stdout(io.StringIO()) as ra:
                    tim()
                return ra.getvalue()
            o = tim_gia("bootstrap", "conlleval").splitlines()
            assert o[0].startswith(f"{kn / 'a.md'}:1:"), o  # hai từ khoá khác dòng, cùng đoạn -> đứng đầu
            ky = doc_json(tam / "cm.json")["ky"]
            assert "loi_x.py" in tim_gia("loi_x.py") and "Thực thể liên quan: valueerror" in tim_gia("loi_x.py"), \
                "PPR không đưa ra thực thể đồng xuất hiện"
            (kn / "c.md").write_text("mới thêm\n", encoding="utf-8")
            assert f"{kn / 'c.md'}:1:" in tim_gia("mới", "thêm") and doc_json(tam / "cm.json")["ky"] != ky, "nguồn đổi mà không dựng lại"
            assert tim_gia("khongcotu").strip() == "Không thấy."
        finally:
            globals().update(GOC_REPO=cu_tim[0], VET_TONG_KET=cu_tim[1], CHI_MUC_TIM=cu_tim[2])
            sys.argv = cu_tim[3]
        # Dọn scratchpad: chỉ thư mục phiên (tên UUID) cũ hơn GIU_VET_NGAY; thư mục mới / tên lạ giữ nguyên.
        nhap, cu_nhap = tam / "nhap", NHAP_CLAUDE
        cu_p, moi_p, la_p = (nhap / "duan" / t for t in ("8ca5744c-052e-4166-8fbc-6619aac9d58b",
                                                          "9ca5744c-052e-4166-8fbc-6619aac9d58b", "repo-nhap"))
        for p in (cu_p, moi_p, la_p):
            (p / "scratchpad").mkdir(parents=True)
        xua = datetime.now().timestamp() - (GIU_VET_NGAY + 1) * 86400
        for p in (cu_p, cu_p / "scratchpad", la_p, la_p / "scratchpad"):
            os.utime(p, (xua, xua))
        globals().update(NHAP_CLAUDE=nhap)
        try:
            don_vet_cu()
        finally:
            globals().update(NHAP_CLAUDE=cu_nhap)
        assert not cu_p.exists() and moi_p.exists() and la_p.exists(), "dọn scratchpad sai thư mục"
        # Bị sandbox chặn: nhắc riêng, không tính vào ngắt mạch §7.
        sb = dict(hook_event_name="PostToolUseFailure", tool_name="Bash", tool_input={"command": "ls D:/sb"},
                  error="ls: cannot open 'D:/sb': Operation not permitted")
        assert "sandbox" in chay("sau-cong-cu", **sb), "lỗi sandbox mà không nhắc"
        assert "ngắt mạch" not in chay("sau-cong-cu", **sb), "lỗi sandbox bị tính vào ngắt mạch §7"
        lon.write_text("x" * 250_000, encoding="utf-8")
        doc = lambda **ts: {"tool_name": "Read", "tool_input": {"file_path": str(lon), **ts}}
        assert "§11" in chay("canh-cong", **doc()), "đọc trọn tệp lớn mà không bị chặn"
        assert chay("canh-cong", **doc(limit=50)) == "", "đọc có limit mà vẫn bị chặn"
        for s in (f'cat "{lon}"', f'cd x && cat -n "{lon}"', f'Get-Content -Path "{lon}" -Raw'):
            assert "§11" in chay("canh-cong", **lenh(s)), f"in trọn tệp lớn qua shell mà không bị chặn: {s}"
        for s in (f'cat "{lon}" | head -5', f'Get-Content "{lon}" -TotalCount 20', f'sed -n 1,50p "{lon}"', "type python"):
            assert chay("canh-cong", **lenh(s)) == "", f"đọc có giới hạn qua shell mà bị chặn: {s}"
        assert tep_doc_bash("cat /d/a/b.txt") == Path("d:/a/b.txt"), "không đổi đường dẫn Git Bash /d/…"
        # Báo hook sập: lần đầu chỉ đặt mốc; mục mới -> một dòng; lần sau im.
        cu_loi = LOG_LOI, DA_BAO_LOI
        globals().update(LOG_LOI=tam / "loi.log", DA_BAO_LOI=tam / "loi.log.da-bao")
        try:
            LOG_LOI.write_text("2026-11-01T00:00:00 bat-dau\nTraceback (most recent call last):\nValueError: cu\n\n", encoding="utf-8")
            assert nhac_loi_hook() is None, "lần đầu mà báo lỗi cũ"
            with LOG_LOI.open("a", encoding="utf-8") as f:
                f.write("2026-12-10T00:00:00 canh-cong\nTraceback (most recent call last):\n  File \"x\", line 1\n"
                        "NameError: name 'X' is not defined\n\n2026-12-10T00:01:00 ban-nang [Errno 13] khoa\n")
            n = nhac_loi_hook() or ""
            assert "2 lần" in n and "canh-cong ×1: NameError" in n and "ban-nang ×1" in n and "ValueError" not in n, n
            assert nhac_loi_hook() is None, "báo lại lỗi đã báo"
        finally:
            globals().update(LOG_LOI=cu_loi[0], DA_BAO_LOI=cu_loi[1])
        vua = tam / "vua.txt"
        vua.write_text("x" * 70_000, encoding="utf-8")
        assert "§11" in chay("canh-cong", tool_name="Read", tool_input={"file_path": str(vua)}), "đọc trọn tệp 70 KB mà lọt"
        so_tay = tam / "a.ipynb"
        so_tay.write_text(json.dumps({"cells": [{"cell_type": "code", "source": ["import os\n", "x = 1\n"]},
                                                {"cell_type": "markdown", "source": "# T\n" + "y" * 25_000}]}), encoding="utf-8")
        doc_nb = lambda **ts: {"tool_name": "Read", "tool_input": {"file_path": str(so_tay), **ts}}
        assert chay("canh-cong", **doc_nb()) == "", "chặn lần đọc notebook đầu — NotebookEdit đòi Read trước mới sửa được"
        chay("sau-cong-cu", **doc_nb())
        assert "harness.py nb" in chay("canh-cong", **doc_nb(offset=86, limit=1)), \
            "notebook lớn đã đọc, đọc lại khác offset mà lọt (Read bỏ qua offset với .ipynb)"
        assert "  0 code import os" in chay("nb", str(so_tay)), "nb không liệt kê cell"
        assert chay("nb", str(so_tay), "0").replace("\r\n", "\n").startswith("import os\nx = 1"), "nb không in đúng cell"
        pdf = tam / "lon.pdf"
        pdf.write_bytes(b"%PDF" + b"x" * 250_000)
        doc_pdf = lambda **ts: {"tool_name": "Read", "tool_input": {"file_path": str(pdf), **ts}}
        assert "pages" in chay("canh-cong", **doc_pdf()), "đọc trọn PDF lớn mà không bị chặn"
        assert chay("canh-cong", **doc_pdf(pages="1-3")) == "", "PDF có pages mà vẫn bị chặn"
        nho = tam / "nho.txt"
        nho.write_text("abc", encoding="utf-8")
        doc_nho = {"tool_name": "Read", "tool_input": {"file_path": str(nho)}}
        chay("sau-cong-cu", **doc_nho)
        assert chay("canh-cong", **doc_nho) == "", "đọc lại lần 2 đã bị chặn"
        chay("sau-cong-cu", **lenh("echo xen giua"))
        chay("sau-cong-cu", **doc_nho)
        assert "đọc lại" in chay("canh-cong", **doc_nho), "đọc lần 3 tệp chưa đổi mà không bị chặn"
        os.utime(nho, (nho.stat().st_atime, nho.stat().st_mtime + 5))
        assert chay("canh-cong", **doc_nho) == "", "tệp đã đổi mà vẫn chặn đọc lại"
        chay("sau-cong-cu", **doc_nho)
        chay("sau-cong-cu", **doc_nho)
        o = chay("truoc-nen", cwd=str(tam), transcript_path=str(tx))
        assert "8 mục" in o and "Việc đang làm" in o, "PreCompact không đưa khuôn tóm tắt 8 mục cho bản nén"
        assert chay("canh-cong", **doc_nho) == "", "sau nén ngữ cảnh mà vẫn chặn đọc lại"
        goc_o = Path(tam.anchor)
        assert "gốc ổ đĩa" in chay("bat-dau", cwd=str(goc_o)), "mở phiên ở gốc ổ đĩa mà không cảnh báo"
        assert "gốc ổ đĩa" not in chay("bat-dau", cwd=str(tam)), "cảnh báo gốc ổ đĩa nhầm"
        assert "pha-huy" in chay("do-cong"), "do-cong không thấy cổng của phiên giả"
        doc_lai = lambda **ts: {"tool_name": "Read", "tool_input": {"file_path": du_an, **ts}}
        o = [chay("sau-cong-cu", **doc_lai()) for _ in range(8)]
        assert "vòng lặp" not in o[3] and "vòng lặp" in o[4], "5 lượt giống hệt mà không cảnh báo"
        assert "đừng gọi lại" not in o[6] and "đừng gọi lại" in o[7], "8 lượt giống hệt mà không nhắc chi tiết"
        assert not any("vòng lặp" in chay("sau-cong-cu", **doc_lai(offset=i)) for i in range(5)), "khác offset mà báo lặp"
        # §11 giao việc: phiên chính đọc/tìm liền NGUONG_GIAO_VIEC lượt -> gợi ý quet-ma, một lần mỗi chuỗi.
        chay("sau-cong-cu", **ghi(ngoai))
        assert chay("sau-cong-cu", tool_name="Read", tool_input={"file_path": str(lon), "limit": 5}) == "", "PostToolUse bình thường mà không im lặng"
        chay("sau-cong-cu", **ghi(ngoai))  # ghi lại để chuỗi đọc/tìm của giao-viec bắt đầu từ 0
        o = [chay("sau-cong-cu", tool_name="Grep", tool_input={"pattern": f"m{i}"}) for i in range(NGUONG_GIAO_VIEC)]
        assert "quet-ma" not in o[-2] and "quet-ma" in o[-1], "đọc/tìm liền ở phiên chính mà không gợi ý giao quet-ma"
        # Hộp duyệt ngữ cảnh phải bắn TRƯỚC autoCompact 200K, và lời nhắc là mệnh lệnh checkpoint.
        tx_lon = tam / "tx_lon.jsonl"
        tx_lon.write_text(json.dumps({"type": "assistant", "message": {"usage": {"cache_read_input_tokens": 175_000}}}) + "\n",
                          encoding="utf-8")
        o = chay("canh-cong", transcript_path=str(tx_lon), **lenh("echo ok"))
        assert '"ask"' in o and "trang_thai.md" in o, "ngữ cảnh 175K mà không hỏi checkpoint"
        # Đầu phiên đọc liền để nạp bối cảnh -> không gợi ý giao việc (duyệt 30/11: `giao-viec-10` báo nhầm).
        sid_moi = sid + "-kd"
        try:
            o = [chay("sau-cong-cu", session_id=sid_moi, tool_name="Grep", tool_input={"pattern": f"k{i}"})
                 for i in range(NGUONG_GIAO_VIEC)]
            assert not any("quet-ma" in x for x in o), "đầu phiên nạp bối cảnh mà đã gợi ý giao quet-ma"
        finally:
            tep_vet(sid_moi).unlink(missing_ok=True)
        # Yêu cầu tới khi ngữ cảnh đã cao -> gợi ý mở phiên mới; ngữ cảnh thấp -> im.
        assert "phiên mới" in chay("goi-y", transcript_path=str(tx_lon), prompt="/viec-moi"), "ngữ cảnh 175K mà không gợi ý phiên mới"
        assert "phiên mới" not in chay("goi-y", transcript_path="", prompt="/viec-moi"), "ngữ cảnh thấp mà gợi ý phiên mới"
        # PreCompact ghi trạng thái -> SessionStart(compact) cùng phiên chèn lại việc dở.
        chay("truoc-nen", cwd=str(tam), transcript_path=str(tx))
        o = chay("bat-dau", cwd=str(tam), source="compact")
        assert "a.md" in o and "python hong.py" in o, "sau nén không chèn lại tệp đã ghi / lệnh hỏng của chính phiên"
        assert "a.md" not in chay("bat-dau", cwd=str(tam), source="startup"), "phiên mới chèn nhầm trạng thái của chính nó"
        # Đầu phiên dọn vết cũ hơn GIU_VET_NGAY, không đụng vết còn mới (vết của chính phiên này).
        vet_cu = VET_PHIEN / f"{sid}-cu.jsonl"
        vet_cu.write_text("", encoding="utf-8")
        xua = datetime.now().timestamp() - (GIU_VET_NGAY + 1) * 86400
        os.utime(vet_cu, (xua, xua))
        chay("bat-dau", cwd=str(tam), source="startup")
        assert not vet_cu.exists(), "vết cũ hơn hạn giữ mà đầu phiên không dọn"
        assert tep_vet(sid).exists(), "dọn nhầm vết còn mới của phiên đang chạy"
        # pre-commit: dòng thêm đã stage chứa bí mật -> exit 2. Ghép chuỗi để chính tệp này không khớp mẫu.
        kho = tam / "kho"
        kho.mkdir()
        git = lambda *ts: subprocess.run(["git", *ts], cwd=kho, capture_output=True, check=True)
        quet_c = lambda: subprocess.run([sys.executable, __file__, "quet-commit"], cwd=kho, capture_output=True)
        git("init", "-q")
        (kho / "sach.py").write_text("x = 1\n", encoding="utf-8")
        git("add", ".")
        assert quet_c().returncode == 0, "diff sạch mà bị chặn"
        for bi_mat in ("AIza" + "x" * 35, "sk-ant-" + "a" * 24, "-----BEGIN " + "RSA PRIVATE" + " KEY-----", "AKIA" + "B" * 16):
            (kho / "lo.txt").write_text("a\n" + bi_mat + "\n", encoding="utf-8")
            git("add", ".")
            r = quet_c()
            assert r.returncode == 2 and b"lo.txt" in r.stderr and bi_mat.encode() not in r.stderr, (bi_mat, r)
        assert tu_khoa("Cần type checking cho Python, sửa lỗi VAT") == ["checking", "python"], tu_khoa("Cần type checking")
        assert cham_diem(["python", "checking"], "pyright-lsp", "Python language server for type checking")[1] == \
            ["python", "checking"]
        assert cham_diem(["python"], "x", "uses pythonic style")[0] == 1 and cham_diem(["sql"], "x", "nosql")[0] == 0
        assert MAU_TEP_DONG.search("- Sửa VAT ở src/thue.py:88 · kiểm: pytest") and not MAU_TEP_DONG.search("- viec A")
        assert "tệp:dòng" in bn, "«Tiếp theo» thiếu tệp:dòng mà không nhắc"  # bn đã là chuỗi (dòng gán ngay trên)
        # Kho skill: 1.000 skill trong kho không làm phình danh sách; bật/tắt chỉ đụng liên kết + skill-dung.txt.
        cu_kho, cu_qs, cu_gon = KHO_SKILL, QUAN_SAT, MO_TA_GON
        globals()["KHO_SKILL"], globals()["QUAN_SAT"] = tam / "kho", tam / "qs"
        try:
            da = tam / "da"
            da.mkdir()
            ns0 = ngan_sach_skill(da)
            for i in range(1000):
                (tam / "kho" / f"s{i}").mkdir(parents=True)
                (tam / "kho" / f"s{i}" / "SKILL.md").write_text(f"---\nname: s{i}\ndescription: Dùng khi việc {i}\n---\n",
                                                                encoding="utf-8")
            (tam / "kho" / "xuat-pdf").mkdir()
            (tam / "kho" / "xuat-pdf" / "SKILL.md").write_text("---\nname: xuat-pdf\ndescription: Dùng khi xuất PDF\n---\n",
                                                             encoding="utf-8")
            assert len(chi_muc_skill()) == 1001 and ngan_sach_skill(da) == ns0, "kho làm phình danh sách skill"
            assert tim_skill(["pdf"])[0].startswith("xuat-pdf\t"), tim_skill(["pdf"])
            bat_skill("xuat-pdf", da)
            assert (da / ".claude" / "skills" / "xuat-pdf" / "SKILL.md").is_file(), "bật mà không có liên kết"
            assert ngan_sach_skill(da) == ns0 + len("xuat-pdf") + len("Dùng khi xuất PDF") + 4, "ngân sách đếm sai"
            assert [d.split("\t")[0] for d in _dong_skill_dung(da)] == ["xuat-pdf"]
            tat_skill("xuat-pdf", da)
            assert not (da / ".claude" / "skills" / "xuat-pdf").exists() and _dong_skill_dung(da) == []
            assert (tam / "kho" / "xuat-pdf" / "SKILL.md").is_file(), "tắt skill mà xoá luôn bản trong kho"
            assert tach_url("https://github.com/a/b/tree/main/skills/x/SKILL.md") == ("https://github.com/a/b", "main",
                                                                                     "skills/x")
            assert tach_url("a/b") == ("https://github.com/a/b", "HEAD", ""), tach_url("a/b")
            # Mô tả gọn: chỉ thay description, giữ khoá khác + thân; áp lại được; nguồn đổi mô tả -> cảnh báo.
            (tam / "kho" / "dai").mkdir()
            dai = tam / "kho" / "dai" / "SKILL.md"
            dai.write_text("---\nname: dai\ndescription: >\n  Mô tả rất dài\n  dòng hai\nallowed-tools: Read\n---\nTHÂN\n",
                           encoding="utf-8")
            globals()["MO_TA_GON"] = tam / "gon.json"
            (tam / "gon.json").write_text(json.dumps({"dai": {"mo_ta": "Ngắn", "goc": ma_mo_ta("Mô tả rất dài dòng hai")}},
                                                     ensure_ascii=False), encoding="utf-8")
            assert ap_mo_ta_gon("dai") is None and ap_mo_ta_gon("dai") is None, "mô tả gốc chưa đổi mà vẫn cảnh báo"
            fm = doc_frontmatter(dai)
            assert fm["description"] == "Ngắn" and fm["allowed-tools"] == "Read" and fm["name"] == "dai", fm
            assert dai.read_text(encoding="utf-8").endswith("---\nTHÂN\n"), "thân skill bị đổi"
            dai.write_text("---\nname: dai\ndescription: Mô tả mới\n---\nTHÂN\n", encoding="utf-8")  # nguồn cập nhật
            assert "đã đổi" in (ap_mo_ta_gon("dai") or ""), "nguồn đổi mô tả mà không cảnh báo"
            assert doc_frontmatter(dai)["description"] == "Ngắn"
            assert ap_mo_ta_gon("s1") is None and doc_frontmatter(tam / "kho" / "s1" / "SKILL.md")["description"] == "Dùng khi việc 1"
            # task-observer: dây cùng loại -> một observation mở, lặp thì nối dòng; header đúng định dạng.
            p1 = ghi_quan_sat_may("ngan-sach-60", "r: x")
            p2 = ghi_quan_sat_may("ngan-sach-120", "r: y")
            fm = doc_frontmatter(p1)
            assert p1 == p2 and p1.name == "0001-may-ngan-sach.md" and fm["id"] == "1" and fm["status"] == "open", fm
            assert p1.read_text(encoding="utf-8").count("\n- ") == 2, "lần lặp không được nối"
            assert ghi_quan_sat_may("pham-vi", "r").name == "0002-may-pham-vi.md"
            assert ghi_quan_sat_may("ban-nang-ab12cd34", "r") is None, "lời nhắc bản năng không được thành quan sát"
            assert re.search(r"^resolved:$", p1.read_text(encoding="utf-8"), re.M), "resolved phải để trống trần"
            assert (tam / "qs" / "observation-log" / "archive" / ".id-floor").read_text(encoding="utf-8").strip() == "2", \
                "tạo quan sát mà .id-floor không theo id mới"
            assert (tam / "qs" / "last-review-date.txt").read_text(encoding="utf-8") == "never\n"
            assert "/task-observer" in (nhac_duyet_quan_sat() or ""), "có quan sát mở, chưa duyệt bao giờ mà không nhắc"
            (tam / "qs" / "last-review-date.txt").write_text(bay_gio()[:10], encoding="utf-8")
            assert nhac_duyet_quan_sat() is None, "vừa duyệt mà vẫn nhắc"
        finally:
            globals()["KHO_SKILL"], globals()["QUAN_SAT"], globals()["MO_TA_GON"] = cu_kho, cu_qs, cu_gon
        print("tự kiểm bắt buộc: đạt.")
    finally:
        tep_vet(sid).unlink(missing_ok=True)
        (VET_PHIEN / f"{sid}-cu.jsonl").unlink(missing_ok=True)
        (VET_PHIEN / f"{sid}-nho.jsonl").unlink(missing_ok=True)
        shutil.rmtree(tam, ignore_errors=True)
        (VET_TONG_KET / f"{sid}.json").unlink(missing_ok=True)


# ---------------------------------------------------------------- kho skill theo nhu cầu + task-observer

# Kho nằm ngoài mọi thư mục Claude Code tự quét -> skill trong kho tốn 0 token cho tới khi `skill bat` vào dự án.
KHO_SKILL = Path(os.environ.get("HARNESS_KHO_SKILL") or CLAUDE_DIR / "kho-skill")
TEP_SKILL_DUNG = Path(".claude") / "skill-dung.txt"  # trong repo dự án, có commit: «tên<TAB>url ghim commit»
# Đọc từ claude.exe 30/11: ngân sách danh sách skill = cửa sổ × 4 ký tự × 1%, mô tả cắt ở 1.536. Cửa sổ 1M (máy này,
# autocompact 400K) -> 40.000; model 200K -> 8.000 (30/11 đã ~22K: mô tả bị cắt nếu đổi sang model 200K).
NGAN_SACH_SKILL = int(os.environ.get("SLASH_COMMAND_TOOL_CHAR_BUDGET") or 40_000)
MO_TA_TOI_DA = 1_536
# Mô tả gọn cho skill nhà cung cấp (mô tả nằm trong danh sách skill ở MỌI lượt; thân chỉ nạp khi gọi). {tên: {mo_ta, goc}}:
# goc = ma_mo_ta(mô tả gốc lúc viết bản gọn) — nguồn đổi mô tả thì cảnh báo soát lại, thân skill luôn theo nguồn.
MO_TA_GON = GOC / "claude-home" / "mo-ta-gon.json"
# Workspace của task-observer (mặc định nó tự tìm ở user scope). Ở máy: repo harness public, quan sát có chuyện dự án.
QUAN_SAT = Path(os.environ.get("HARNESS_QUAN_SAT") or CLAUDE_DIR / "skill-observations")
NGAY_DUYET = 7
MAU_SOAT_SKILL = re.compile(r"curl\s|wget\s|Invoke-WebRequest|\biwr\b|base64|\beval\b|\bexec\(|rm\s+-rf|Remove-Item|"
                            r"\.env\b|api[_-]?key|password|\.ssh|powershell\s+-e", re.I)


def _git(*ts, cwd=None):
    import subprocess
    return subprocess.run(["git", *ts], cwd=cwd, capture_output=True, text=True, encoding="utf-8",
                          check=True).stdout.strip()


def _xoa_cay(p):
    import shutil
    def chmod_lai(f, duong, _):  # pack của git trên Windows là read-only
        os.chmod(duong, 0o700)
        f(duong)
    shutil.rmtree(p, onexc=chmod_lai)


def goc_du_an(cwd=None):
    try:
        return Path(_git("rev-parse", "--show-toplevel", cwd=cwd or os.getcwd()))
    except Exception:
        return Path(cwd or os.getcwd())


def chi_muc_skill():
    """Sinh <kho>/CHI_MUC.tsv: tên<TAB>mô tả ≤160<TAB>url. Đây là thứ duy nhất Claude đọc khi chọn skill."""
    dong = []
    for p in sorted(KHO_SKILL.glob("*/SKILL.md")):
        mt = " ".join(doc_frontmatter(p).get("description", "").split())[:160].replace("\t", " ")
        dong.append(f"{p.parent.name}\t{mt}\t{(doc_json(p.parent / '.nguon.json', {}) or {}).get('url', '')}")
    KHO_SKILL.mkdir(parents=True, exist_ok=True)
    (KHO_SKILL / "CHI_MUC.tsv").write_text("".join(d + "\n" for d in dong), encoding="utf-8")
    return dong


def ma_mo_ta(mo_ta):
    import hashlib
    return hashlib.sha256(" ".join(mo_ta.split()).encode("utf-8")).hexdigest()[:12]


def ap_mo_ta_gon(ten):
    """Thay description của <kho>/<ten>/SKILL.md bằng bản trong MO_TA_GON; khoá khác và thân giữ nguyên. Gọi sau mỗi
    lần tải từ nguồn nên bản gọn sống qua cập nhật. Trả câu cảnh báo khi mô tả gốc ở nguồn đã đổi, ngược lại None."""
    gon = (doc_json(MO_TA_GON, {}) or {}).get(ten)
    p = KHO_SKILL / ten / "SKILL.md"
    if not gon or not p.is_file():
        return None
    tep_nguon = p.parent / ".nguon.json"
    nguon = doc_json(tep_nguon, {}) or {}
    hien = doc_frontmatter(p).get("description", "")
    if hien != gon["mo_ta"]:  # bản vừa tải từ nguồn -> nhớ mô tả gốc
        nguon["mo_ta_goc"] = hien
        tep_nguon.write_text(json.dumps(nguon, ensure_ascii=False), encoding="utf-8")
        _, fm, than = p.read_text(encoding="utf-8").split("---", 2)
        dong, bo = [], False
        for d in fm.strip("\n").splitlines():
            if d.startswith("description:"):
                bo = True
                dong.append("description: " + json.dumps(gon["mo_ta"], ensure_ascii=False))
            elif not (bo and d[:1] in (" ", "\t")):
                bo = False
                dong.append(d)
        p.write_text("---\n" + "\n".join(dong) + "\n---" + than, encoding="utf-8")
    if ma_mo_ta(nguon.get("mo_ta_goc", "")) != gon["goc"]:
        return (f"mô tả gốc của «{ten}» đã đổi ở nguồn — soát lại bản gọn trong {MO_TA_GON.name}, "
                f"rồi đặt goc = {ma_mo_ta(nguon.get('mo_ta_goc', ''))}")
    return None


def tim_skill(tu_khoa, n=15):
    ci = KHO_SKILL / "CHI_MUC.tsv"
    dong = ci.read_text(encoding="utf-8").splitlines() if ci.exists() else chi_muc_skill()
    tk = [t.lower() for t in tu_khoa]
    diem = [(sum(d.lower().count(t) for t in tk) + 2 * sum(t in d.split("\t")[0].lower() for t in tk), d) for d in dong]
    return [d for s, d in sorted(diem, key=lambda x: -x[0]) if s > 0][:n]


def tach_url(url):
    """github.com/o/r[/tree/<ref>/<đường>] | o/r[/<đường>] -> (repo, ref, đường).
    ponytail: ref có «/» (nhánh feature/x) bị tách sai; khi cần thì ghim bằng commit."""
    u = re.sub(r"^https?://", "", url.strip()).removeprefix("github.com/").rstrip("/")
    phan = u.split("/")
    if len(phan) < 2 or not all(phan[:2]):
        raise SystemExit(f"url không hiểu: {url}")
    con, ref = phan[2:], "HEAD"
    if con[:1] in (["tree"], ["blob"]) and len(con) >= 2:
        ref, con = con[1], con[2:]
    if con[-1:] == ["SKILL.md"]:
        con = con[:-1]
    return f"https://github.com/{phan[0]}/{phan[1].removesuffix('.git')}", ref, "/".join(con)


def tai_skill(url, ten=None, ghi_de=False, url_ghi=None):
    """Tải đúng một thư mục skill (sparse, depth 1) về kho, ghim commit. In danh sách tệp + dòng cần soát.
    `url` là thư mục trên máy (vd. cache plugin) -> chép, khỏi tải; `url_ghi` = nguồn GitHub để `dong-bo` ở máy khác."""
    import shutil, tempfile
    tam = Path(tempfile.mkdtemp(prefix="tai_skill_"))
    try:
        if Path(url).is_dir():
            nguon, url_ghim = Path(url), url_ghi or f"local:{Path(url).as_posix()}"
        else:
            repo, ref, duong = tach_url(url)
            _git("init", "-q", cwd=tam)
            _git("remote", "add", "origin", repo, cwd=tam)
            if duong:
                _git("sparse-checkout", "set", duong, cwd=tam)
            _git("fetch", "-q", "--depth", "1", "--filter=blob:none", "origin", ref, cwd=tam)
            _git("checkout", "-q", "FETCH_HEAD", cwd=tam)
            commit = _git("rev-parse", "HEAD", cwd=tam)
            nguon = tam / duong
            url_ghim = f"{repo}/tree/{commit}" + (f"/{duong}" if duong else "")
        fm = doc_frontmatter(nguon / "SKILL.md")
        if not fm.get("description"):
            raise SystemExit(f"không có SKILL.md (kèm description) ở {url}")
        ten = ten or re.sub(r"[^a-z0-9_-]+", "-", (fm.get("name") or nguon.name).lower()).strip("-")
        dich = KHO_SKILL / ten
        if dich.exists():
            if not ghi_de:
                raise SystemExit(f"kho đã có «{ten}» — thêm --ghi-de hoặc --ten=<tên khác>")
            _xoa_cay(dich)
        shutil.copytree(nguon, dich, ignore=shutil.ignore_patterns(".git"))
    finally:
        _xoa_cay(tam)
    (dich / ".nguon.json").write_text(json.dumps({"url": url_ghim, "ngay": bay_gio()}, ensure_ascii=False), encoding="utf-8")
    canh_gon = ap_mo_ta_gon(ten)
    if canh_gon:
        print("⚠️ " + canh_gon)
    chi_muc_skill()
    print(f"đã tải «{ten}» -> {dich}\nnguồn ghim: {url_ghim}\nTệp (soát hết trước khi bật):")
    canh = []
    for p in sorted(dich.rglob("*")):
        if p.is_file() and p.name != ".nguon.json":
            print(f"  {p.relative_to(dich).as_posix()}  {p.stat().st_size} B")
            for i, d in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                if MAU_SOAT_SKILL.search(d):
                    canh.append(f"  {p.relative_to(dich).as_posix()}:{i}: {d.strip()[:120]}")
    print("Dòng cần soát:\n" + "\n".join(canh[:40]) if canh else "Dòng cần soát: (không)")
    return ten


def _vi_tri(goc):
    """goc=None -> tầng lõi: liên kết trong ~/.claude/skills, danh sách trong repo harness (mang sang máy khác)."""
    if goc is None:
        return CLAUDE_DIR / "skills", GOC / "claude-home" / "skill-loi.txt"
    return goc / ".claude" / "skills", goc / TEP_SKILL_DUNG


def _dong_skill_dung(goc):
    p = _vi_tri(goc)[1]
    return [d for d in p.read_text(encoding="utf-8").splitlines() if d.strip()] if p.exists() else []


def _ghi_skill_dung(goc, dong):
    p = _vi_tri(goc)[1]
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("".join(d + "\n" for d in sorted(set(dong))), encoding="utf-8")


def bat_skill(ten, goc):
    """Nối <goc>/.claude/skills/<ten> -> kho (junction), ghi skill-dung.txt, giấu khỏi git bằng .git/info/exclude.
    goc=None -> tầng lõi (skill dùng ở mọi dự án)."""
    nguon = KHO_SKILL / ten
    if not (nguon / "SKILL.md").is_file():
        raise SystemExit(f"kho chưa có «{ten}» — `skill tim` / `skill tai <url>` trước")
    lien = _vi_tri(goc)[0] / ten
    if not lien.exists():
        lien.parent.mkdir(parents=True, exist_ok=True)
        if os.name == "nt":
            import _winapi
            _winapi.CreateJunction(str(nguon), str(lien))
        else:
            lien.symlink_to(nguon, target_is_directory=True)
    url = (doc_json(nguon / ".nguon.json", {}) or {}).get("url", "")
    _ghi_skill_dung(goc, [d for d in _dong_skill_dung(goc) if d.split("\t")[0] != ten] + [f"{ten}\t{url}"])
    ex = goc / ".git" / "info" / "exclude" if goc else None
    if ex and ex.parent.is_dir() and f"/.claude/skills/{ten}" not in (ex.read_text(encoding="utf-8") if ex.exists() else ""):
        with ex.open("a", encoding="utf-8") as f:
            f.write(f"\n/.claude/skills/{ten}\n")


def tat_skill(ten, goc):
    lien = _vi_tri(goc)[0] / ten
    if lien.is_junction() or lien.is_symlink():
        os.rmdir(lien) if lien.is_junction() else lien.unlink()  # chỉ gỡ liên kết, bản trong kho còn nguyên
    elif lien.exists():
        raise SystemExit(f"{lien} là thư mục thật, không phải liên kết tới kho — không đụng")
    _ghi_skill_dung(goc, [d for d in _dong_skill_dung(goc) if d.split("\t")[0] != ten])


def plugin_bat(goc):
    """{tên@chợ: bật?} — cấp user, đè bởi <goc>/.claude/settings(.local).json."""
    bat = (doc_json(CLAUDE_DIR / "settings.json", {}) or {}).get("enabledPlugins", {})
    for ten in ("settings.json", "settings.local.json"):
        bat = {**bat, **((doc_json(goc / ".claude" / ten, {}) or {}).get("enabledPlugins", {}))}
    return bat


def skill_dang_nap(goc):
    """Các SKILL.md Claude Code nạp ở cwd=goc: skill user + dự án + plugin bật (không thấy skill claude.ai ngoài synced/)."""
    s = CLAUDE_DIR / "skills"
    tep = [*s.glob("*/SKILL.md"), *s.glob("synced/*/*/SKILL.md"), *(goc / ".claude" / "skills").glob("*/SKILL.md")]
    cai = (doc_json(CLAUDE_DIR / "plugins" / "installed_plugins.json", {}) or {}).get("plugins", {})
    for ten, on in plugin_bat(goc).items():
        for e in cai.get(ten, []) if on else []:
            tep += Path(e.get("installPath", "")).glob("skills/*/SKILL.md")
    return {q.resolve() for q in tep}


def ngan_sach_skill(goc):
    """Ước lượng ký tự danh sách skill Claude Code nạp ở cwd=goc."""
    tong = 0
    for p in skill_dang_nap(goc):
        fm = doc_frontmatter(p)
        if fm.get("disable-model-invocation") != "true":
            tong += len(fm.get("name") or p.parent.name) + min(len(fm.get("description", "")), MO_TA_TOI_DA) + 4
    return tong


def mcp_dang_bat(goc):
    """Tên máy chủ MCP Claude Code mở ở cwd=goc: ~/.claude.json (chung + theo dự án), <goc>/.mcp.json, plugin đang bật.
    Không thấy connector claude.ai / Chrome của app desktop (cấu hình ngoài máy)."""
    cfg = doc_json(Path.home() / ".claude.json", {}) or {}
    ten = list(cfg.get("mcpServers") or {})
    du_an = next((v for k, v in (cfg.get("projects") or {}).items() if chuan_hoa(k) == chuan_hoa(str(goc))), {})
    ten += list(du_an.get("mcpServers") or {})
    tat = set(du_an.get("disabledMcpjsonServers") or []) | set(du_an.get("disabledMcpServers") or [])
    ten += [t for t in (doc_json(Path(goc) / ".mcp.json", {}) or {}).get("mcpServers", {}) if t not in tat]
    cai = (doc_json(CLAUDE_DIR / "plugins" / "installed_plugins.json", {}) or {}).get("plugins", {})
    for p, on in plugin_bat(Path(goc)).items():
        for e in cai.get(p, []) if on else []:
            d = Path(e.get("installPath", ""))
            m = (doc_json(d / ".mcp.json", {}) or {}).get("mcpServers") \
                or (doc_json(d / ".claude-plugin" / "plugin.json", {}) or {}).get("mcpServers")
            ten += [f"{t} ({p})" for t in m] if isinstance(m, dict) else []
    return [t for t in dict.fromkeys(ten) if t not in tat]


# Tra cứu gộp: skill (đang nạp + kho) và plugin (mọi chợ đã thêm). Tệp/mã không lập chỉ mục: Glob/Grep đã nhanh và
# không bao giờ cũ; tra định nghĩa/tham chiếu chính xác dùng plugin LSP theo dự án.
TU_BO_QUA = set("this that with from have what when where which into your about make need want using used them then "
                "than they will would should could their there these those also just only more most some such very "
                "file files code test tests data like does done help please work task tasks type types".split())
NGUONG_GOI_Y = 2  # số từ khoá khác nhau phải khớp mô tả mới gợi ý (hoặc 1 từ trùng đúng tên)


def tu_khoa(vb):
    """Từ ASCII ≥4 ký tự (mô tả skill/plugin là tiếng Anh; tiếng Việt có dấu tự rơi)."""
    return list(dict.fromkeys(t.strip(".-") for t in re.findall(r"[a-z][a-z0-9+#.-]{3,}", vb.lower())
                              if t.strip(".-") not in TU_BO_QUA))


def danh_muc(goc):
    """[(loại, tên, trạng thái, mô tả)]: skill đang nạp, skill trong kho, plugin trong các chợ đã thêm."""
    ds, co = [], set()
    for p in skill_dang_nap(goc):
        fm = doc_frontmatter(p)
        co.add(fm.get("name") or p.parent.name)
        ds.append(("skill", fm.get("name") or p.parent.name, "đang nạp", " ".join(fm.get("description", "").split())))
    ci = KHO_SKILL / "CHI_MUC.tsv"
    for d in ci.read_text(encoding="utf-8").splitlines() if ci.exists() else []:
        ten, mt = (d.split("\t") + [""])[:2]
        if ten not in co:
            ds.append(("skill", ten, "trong kho", mt))
    bat = plugin_bat(goc)
    cai = (doc_json(CLAUDE_DIR / "plugins" / "installed_plugins.json", {}) or {}).get("plugins", {})
    for f in (CLAUDE_DIR / "plugins" / "marketplaces").glob("*/.claude-plugin/marketplace.json"):
        for p in (doc_json(f, {}) or {}).get("plugins", []):
            k = f"{p.get('name')}@{f.parent.parent.name}"
            tt = "bật" if bat.get(k) else "đã cài, tắt" if k in cai else "chưa cài"
            ds.append(("plugin", k, tt, " ".join(str(p.get("description", "")).split())))
    return ds


def cham_diem(tk, ten, mt):
    t, m = ten.lower(), mt.lower()
    trung = [k for k in tk if k in t or re.search(rf"\b{re.escape(k)}", m)]
    return len(trung) + sum(k in t for k in tk), trung


def tra_cuu(tk, goc, n=15):
    kq = []
    for muc in danh_muc(goc):
        d, trung = cham_diem(tk, muc[1], muc[3])
        if d:
            kq.append((d, muc, trung))
    return sorted(kq, key=lambda x: (-x[0], x[1][2] not in ("đang nạp", "bật")))[:n]


def goi_y():
    """UserPromptSubmit: im lặng trừ khi prompt khớp mạnh một skill/plugin ĐANG TẮT -> ≤2 dòng. Ghi vết để đo trúng."""
    vao = doc_dau_vao()
    prompt = vao.get("prompt", "")
    dong = []
    # Phiên dài sinh ra ở RANH GIỚI yêu cầu (duyệt 30/11: ngu-canh/cong/ngan-sach bật khi nối việc mới vào phiên cũ),
    # nên nhắc đúng lúc yêu cầu tới, không phải giữa chừng việc đang làm.
    ctx = ngu_canh_gan_nhat(vao.get("transcript_path", ""))
    if ctx >= MOC_GOI_Y_PHIEN_MOI:
        dong.append(f"[HARNESS §11] Ngữ cảnh đã {ctx:,} token mỗi lượt. Nếu yêu cầu này là việc MỚI, không dựa vào điều đã "
                    "làm/tìm ở phiên này: đề nghị người dùng mở phiên mới (skill ban-giao-phien) trước khi bắt tay; "
                    "là việc tiếp nối thì làm tiếp, đừng nhắc.")
    tk = [] if prompt.lstrip().startswith("/") else tu_khoa(prompt)
    kq = tra_cuu(tk, goc_du_an(vao.get("cwd") or None), 50) if tk else []
    manh = [(d, loai, ten, tt, trung) for d, (loai, ten, tt, mt), trung in kq
            if tt not in ("đang nạp", "bật") and (len(trung) >= NGUONG_GOI_Y or ten.split("@")[0].lower() in tk)]
    # Đã có skill/plugin đang dùng khớp ngang -> im (30/11: «review diff» gợi ý coderabbit khi code-review đang bật).
    if manh and not any(m[1][2] in ("đang nạp", "bật") and m[0] >= manh[0][0] for m in kq):
        manh = [m[1:] for m in manh if m[0] == manh[0][0]][:2]  # chỉ mục điểm cao nhất: mục kém hơn là nhiễu (đo 30/11)
        ghi_vet(vao.get("session_id", ""), {"t": bay_gio(), "loai": "goi-y", "ten": [m[1] for m in manh]})
        dong += [f"[HARNESS gợi ý] {loai} `{ten}` ({tt}) khớp: {', '.join(trung)}. Hợp việc thì dùng theo skill find-skills "
                 "(kho: Read SKILL.md / skill bat; plugin: hỏi rồi enable --scope project); không hợp thì bỏ qua, đừng nhắc."
                 for loai, ten, tt, trung in manh]
    if dong:
        xuat({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": "\n".join(dong)}})


def thong_ke_goi_y():
    """Gợi ý trúng = sau gợi ý, cùng phiên, có lượt gọi nhắc tới tên đó (Skill, Read SKILL.md, skill bat, plugin enable)."""
    so = trung = 0
    for p in VET_PHIEN.glob("*.jsonl"):
        vet = doc_vet(p.stem)
        for i, b in enumerate(vet):
            if b.get("loai") == "goi-y":
                so += 1
                sau = " ".join(x.get("tom_tat", "") for x in vet[i + 1:] if x.get("loai") == "goi")
                trung += any(t.split("@")[0] in sau for t in b.get("ten", []))
    return so, trung


def tao_workspace_quan_sat():
    """Đúng lệnh «Workspace creation» của task-observer (references/observation-log.md), viết lại bằng Python."""
    log = QUAN_SAT / "observation-log"
    (log / "archive").mkdir(parents=True, exist_ok=True)
    if not (QUAN_SAT / "last-review-date.txt").exists():
        (QUAN_SAT / "last-review-date.txt").write_text("never\n", encoding="utf-8")
    if not (QUAN_SAT / "cross-cutting-principles.md").exists():
        (QUAN_SAT / "cross-cutting-principles.md").write_text(
            "# Cross-Cutting Principles\n\nPrinciples that apply to all skills. Read as a mandatory checklist during\n"
            "any skill creation or regeneration.\n\n---\n\n## Active Principles\n", encoding="utf-8")
    return log


def ghi_quan_sat_may(khoa, boi_canh):
    """Dây ngắt bật -> một observation `open` mỗi loại dây; lặp lại thì nối một dòng (duyệt tuần thấy tần suất).
    ponytail: id = lớn nhất + 1, không khoá — hai phiên Stop cùng lúc hiếm, trùng id thì task-observer tự báo."""
    if khoa.startswith("ban-nang-"):  # lời nhắc bản năng, đã có kênh /rut-ban-nang; mỗi mã một tệp = nhiễu (duyệt 14/12)
        return None
    log = tao_workspace_quan_sat()
    loai = re.sub(r"-\d+k?$", "", khoa)
    dong = f"- {bay_gio()[:16]} · {khoa} · {boi_canh}\n"
    for p in log.glob(f"[0-9][0-9][0-9][0-9]-may-{loai}.md"):
        if doc_frontmatter(p).get("status", "open") == "open":
            with p.open("a", encoding="utf-8") as f:
                f.write(dong)
            return p
    san = log / "archive" / ".id-floor"
    so = [int(p.name[:4]) for d in (log, log / "archive") for p in d.glob("[0-9][0-9][0-9][0-9]-*.md")]
    i = max(so + [int(san.read_text().strip() or 0) if san.exists() else 0]) + 1
    q = lambda s: json.dumps(s, ensure_ascii=False)  # chuỗi JSON = chuỗi YAML nháy kép hợp lệ
    p = log / f"{i:04d}-may-{loai}.md"
    with p.open("x", encoding="utf-8") as f:  # "x": không ghi đè tệp trùng tên (noclobber của task-observer, duyệt 07/12)
        f.write("\n".join([
        "---", f"id: {i}", f"title: {q(f'Dây ngắt harness «{loai}» bật lặp lại — đổi skill/luật nào để khỏi chạm?')}",
        "status: open", "type: internal", "skill: [harness]", "proposes_skill: []",
        f"target_file: [{q(str(GOC / 'harness.py'))}]", 'siblings_checked: "none"', f"area: {q('dây ngắt ' + loai)}",
        f"date: {bay_gio()[:10]}", f"session_context: {q(boi_canh)}", "resolved:", "resolution:",  # trống, không nháy: ngày điền sau phải trần (duyệt 14/12)
        'commands_verified: "none"', "---", "",
        f"Tín hiệu máy do hook `ket-phien` ghi: dây ngắt «{loai}» (docs/van-hanh.md) bật. Mỗi dòng dưới là một lần.",
        "Khi duyệt: tìm cách làm chung khiến dây bật (đọc lại, phiên dài, giao việc) và sửa skill/luật gốc.", "", dong]))
    san.write_text(f"{i}\n", encoding="utf-8")  # sau khi tạo, như new-observation.sh — thiếu thì duyệt tuần báo FLOOR LAGS
    return p


def nhac_duyet_quan_sat():
    log = QUAN_SAT / "observation-log"
    mo = [p for p in log.glob("[0-9]*.md") if doc_frontmatter(p).get("status", "open") == "open"] if log.is_dir() else []
    if not mo:
        return None
    lr = (QUAN_SAT / "last-review-date.txt")
    lr = lr.read_text(encoding="utf-8").strip() if lr.exists() else "never"
    try:
        if (datetime.now() - datetime.strptime(lr[:10], "%Y-%m-%d")).days < NGAY_DUYET:
            return None
    except ValueError:
        pass
    return (f"- task-observer: {len(mo)} quan sát đang mở, lần duyệt cuối: {lr}. Cuối câu trả lời đầu tiên, nhắc người "
            "dùng một dòng: gõ `/task-observer` để duyệt tuần (nâng cấp skill trong repo harness rồi commit).")


# ---------------------------------------------------------------- vòng bản năng: lỗi -> cách sửa -> rule/test
# Ý từ ECC continuous-learning (instinct có độ tin), làm bằng tệp, không LLM: cặp «lượt hỏng -> lượt cùng loại thành
# công ngay sau» trong vết là một bản năng; gặp lại ở nhiều phiên thì độ tin tăng, hook đưa cách sửa ra khi lỗi tái
# diễn, skill rut-ban-nang nâng nó thành rule / AGENTS.md / test hồi quy.

LENH_CO_CON = {"git", "npm", "pnpm", "yarn", "npx", "pip", "uv", "conda", "docker", "cargo", "go", "dotnet", "gh",
               "kubectl", "poetry", "make", "harness.py"}


def dau_lenh(ten, tom):
    """«cd x && python -m pytest a.py» -> «python -m»: tên lệnh + lệnh con (nếu là chữ). Công cụ khác -> tên công cụ."""
    if ten not in CONG_CU_LENH:
        return ten
    for doan in re.split(r"&&|\|\||[;|]", tom):
        tu = doan.split()
        if tu and _ten(tu[0]) not in ("cd", "set-location", "pushd"):
            # Lệnh con chỉ với công cụ có lệnh con thật; «pytest x» và «pytest -p y x» phải cùng đầu lệnh.
            if len(tu) > 2 and tu[1] == "-m":
                return f"{_ten(tu[0])} -m {tu[2]}"
            con = tu[1] if len(tu) > 1 and _ten(tu[0]) in LENH_CO_CON and re.fullmatch(r"[a-z][\w-]*", tu[1]) else ""
            return f"{_ten(tu[0])} {con}".strip()
    return ten


def lop_loi(loi):
    """Dòng lỗi đầu có nghĩa, bỏ đường dẫn / số / chuỗi trong nháy để cùng loại lỗi về một khoá."""
    for d in str(loi).splitlines():
        d = d.strip()
        if d and not re.match(r"(exit code|traceback|warning:)", d, re.I):
            d = re.sub(r"['\"`][^'\"`]*['\"`]", "'…'", d)
            d = re.sub(r"([A-Za-z]:)?[\w.~-]*[\\/][\w./\\~-]+", "<p>", d)
            return re.sub(r"\d+", "N", d)[:90]
    return ""


def khoa_ban_nang(ten, tom, loi):
    return hashlib.sha1(f"{ten}|{dau_lenh(ten, tom)}|{lop_loi(loi)}".encode("utf-8")).hexdigest()[:8]


def cap_loi_sua(goi):
    """[(khoá, lượt hỏng, lượt sửa)]: lượt sửa = lượt thành công đầu trong 6 lượt sau, cùng công cụ + đầu lệnh,
    khác tham số (chạy lại y nguyên mà qua là lỗi chập chờn, không phải bản năng)."""
    kq = []
    for i, b in enumerate(goi):
        if b.get("ok") or b.get("sandbox") or not b.get("loi"):
            continue
        d = dau_lenh(b["cong_cu"], b.get("tom_tat", ""))
        sua = next((c for c in goi[i + 1:i + 7] if c.get("cong_cu") == b["cong_cu"]
                    and dau_lenh(c["cong_cu"], c.get("tom_tat", "")) == d), None)
        if sua and sua.get("ok") and sua.get("tom_tat") != b.get("tom_tat"):
            kq.append((khoa_ban_nang(b["cong_cu"], b.get("tom_tat", ""), b["loi"]), b, sua))
    return kq


def do_tin(e):
    n = len(e.get("theo_phien", {}))
    return "cao" if n >= 3 else "vua" if n >= 2 else "thap"


def gop_ban_nang(sid, cwd, goi):
    """Stop: ghi lại phần của phiên này (ghi đè theo sid -> Stop chạy nhiều lần vẫn đúng). Trả số bản năng của phiên."""
    cap = cap_loi_sua(goi)
    if not cap:
        return 0
    db = doc_json(BAN_NANG, {}) or {}
    dem = {}
    for k, b, s in cap:
        dem[k] = dem.get(k, 0) + 1
        e = db.setdefault(k, {"trang_thai": "moi", "theo_phien": {}})
        e.update({"cong_cu": b["cong_cu"], "mau": dau_lenh(b["cong_cu"], b["tom_tat"]), "loi": lop_loi(b["loi"]),
                  "vi_du_loi": b["tom_tat"][:160], "cach_sua": s["tom_tat"][:160], "repo": Path(cwd).name,
                  "lan_cuoi": b["t"][:10]})
    for k, n in dem.items():
        tp = db[k]["theo_phien"]
        tp[sid] = n
        db[k]["theo_phien"] = dict(list(tp.items())[-30:])
    BAN_NANG.parent.mkdir(parents=True, exist_ok=True)
    BAN_NANG.write_text(json.dumps(db, ensure_ascii=False, indent=1), encoding="utf-8")
    return len(dem)


def nhac_ban_nang():
    db = doc_json(BAN_NANG, {}) or {}
    cho = [k for k, e in db.items() if e.get("trang_thai") == "moi" and do_tin(e) == "cao"]
    if len(cho) < NGUONG_NHAC_BAN_NANG:
        return None
    return (f"- {len(cho)} bản năng độ tin cao (lỗi lặp ≥3 phiên, đã có cách sửa) chưa nâng thành rule/test. Cuối câu "
            "trả lời đầu tiên, nhắc người dùng một dòng: gõ `/rut-ban-nang`.")


def nhac_loi_hook():
    """loi.log có mục mới từ lần báo trước -> một dòng ⚠️, báo một lần. Hook sập bị nuốt nên không ai thấy: 01/12 một
    NameError làm câm cổng gian-lan. Lần đầu (chưa có mốc) chỉ đặt mốc, không báo lỗi cũ."""
    try:
        du = LOG_LOI.read_bytes() if LOG_LOI.is_file() else b""
        cu = int(DA_BAO_LOI.read_text(encoding="utf-8")) if DA_BAO_LOI.is_file() else None
        if cu != len(du):
            DA_BAO_LOI.parent.mkdir(parents=True, exist_ok=True)
            DA_BAO_LOI.write_text(str(len(du)), encoding="utf-8")
    except (OSError, ValueError):
        return None
    if cu is None or cu >= len(du):  # chưa có mốc / không có gì mới / log bị xoá
        return None
    dem = {}
    for muc in re.split(r"^(?=\d{4}-\d\d-\d\dT)", du[cu:].decode("utf-8", "replace"), flags=re.M):
        dong = [d for d in muc.splitlines() if d.strip()]
        if not dong:
            continue
        ten = (dong[0].split() + ["?", "?"])[1]
        cuoi = next((d for d in reversed(dong) if not d.startswith((" ", "Traceback"))), dong[0])
        dem.setdefault(ten, [0, cuoi.strip()[:120]])[0] += 1
    if not dem:
        return None
    ds = "; ".join(f"{t} ×{n}: {loi}" for t, (n, loi) in dem.items())
    return (f"- ⚠️ Hook harness sập {sum(n for n, _ in dem.values())} lần từ lần báo trước (lỗi bị nuốt, cổng đó đã câm): "
            f"{ds}. Chi tiết: {LOG_LOI}. Báo người dùng trong câu trả lời đầu tiên.")


def ban_nang():
    """Chạy tay: harness.py ban-nang [--tat-ca] — liệt kê bản năng (mặc định: chưa xử lý, độ tin vừa trở lên)
    | ban-nang danh-dau <khoá> <da-nang|bo|moi> [ghi chú] | ban-nang rut — quét lại mọi vết còn giữ (vết trước 01/12 không có trường `loi` -> không ra bản năng)."""
    ts = sys.argv[2:]
    db = doc_json(BAN_NANG, {}) or {}
    if ts[:1] == ["danh-dau"] and len(ts) >= 3 and ts[2] in ("da-nang", "bo", "moi"):
        if ts[1] not in db:
            raise SystemExit(f"không có bản năng {ts[1]}")
        db[ts[1]].update({"trang_thai": ts[2], "ghi_chu": " ".join(ts[3:]), "xu_ly": bay_gio()[:10]})
        BAN_NANG.write_text(json.dumps(db, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"{ts[1]} -> {ts[2]}")
        return
    if ts[:1] == ["rut"]:
        for p in sorted(VET_PHIEN.glob("*.jsonl")):
            vet = doc_vet(p.stem)
            goi = [b for b in vet if b.get("loai") == "goi"]
            gop_ban_nang(p.stem, (goi[0].get("cwd") if goi else "") or "", goi)
        db = doc_json(BAN_NANG, {}) or {}
        print(f"đã quét {len(list(VET_PHIEN.glob('*.jsonl')))} phiên -> {len(db)} bản năng ({BAN_NANG})")
    elif ts[:1] not in ([], ["--tat-ca"]):
        raise SystemExit(ban_nang.__doc__)
    hang = [(k, e) for k, e in sorted(db.items(), key=lambda kv: (-len(kv[1].get("theo_phien", {})), kv[0]))
            if "--tat-ca" in ts or (e.get("trang_thai") == "moi" and do_tin(e) != "thap")]
    if not hang:
        print(f"không có bản năng chưa xử lý độ tin vừa trở lên ({len(db)} tổng; --tat-ca để xem hết)")
    for k, e in hang:
        print(f"{k} [{do_tin(e)} · {len(e['theo_phien'])} phiên · {e.get('trang_thai')}] {e['repo']} · {e['mau']}\n"
              f"    lỗi : {e['loi']}\n    hỏng: {e['vi_du_loi']}\n    sửa : {e['cach_sua']}")


def skill():
    """Chạy tay: harness.py skill tim <từ khoá…> | tai <url|thư mục> [--ten=x] [--ghi-de] [--url=<github ghim>]
    | bat <tên…> | tat <tên…> | dong-bo | gon (áp claude-home/mo-ta-gon.json vào kho) | chi-muc | ngan-sach. Dự án = git toplevel của cwd;
    --loi -> tầng lõi (~/.claude/skills, danh sách claude-home/skill-loi.txt trong repo harness)."""
    ts = sys.argv[2:]
    lenh, tham = (ts[0] if ts else ""), [a for a in ts[1:] if not a.startswith("--")]
    co = {a.split("=")[0]: a.partition("=")[2] for a in ts[1:] if a.startswith("--")}
    goc = None if "--loi" in co else goc_du_an()
    if lenh in ("tim", "ngan-sach") and goc is None:
        goc = goc_du_an()
    if lenh == "tim" and tham:
        kq = tim_skill(tham)
        dung = {d.split("\t")[0] for d in _dong_skill_dung(goc)}
        print("\n".join(("* " if d.split("\t")[0] in dung else "  ") + " — ".join(d.split("\t")[:2]) for d in kq)
              or "(kho không có — tìm trực tuyến theo skill find-skills)")
    elif lenh == "tai" and tham:
        tai_skill(tham[0], co.get("--ten") or None, "--ghi-de" in co, co.get("--url") or None)
    elif lenh in ("bat", "tat") and tham:
        for t in tham:
            (bat_skill if lenh == "bat" else tat_skill)(t, goc)
        print(f"{lenh} xong ở {_vi_tri(goc)[0]}: {', '.join(tham)} — danh sách skill thường tự nạp lại; chắc chắn từ phiên sau.")
    elif lenh == "dong-bo":
        for d in _dong_skill_dung(goc):
            ten, _, url = d.partition("\t")
            if not (KHO_SKILL / ten / "SKILL.md").is_file() or \
                    (doc_json(KHO_SKILL / ten / ".nguon.json", {}) or {}).get("url") != url:
                if url.startswith("local:"):
                    raise SystemExit(f"«{ten}» ghi nguồn {url} — chỉ có ở máy gốc; ghi lại bằng `skill tai … --url=<github>`")
                tai_skill(url, ten, ghi_de=True)
            bat_skill(ten, goc)
        print(f"đồng bộ xong {len(_dong_skill_dung(goc))} skill ở {_vi_tri(goc)[0]}")
    elif lenh == "gon":
        for ten in doc_json(MO_TA_GON, {}) or {}:
            print(f"{ten}: " + (ap_mo_ta_gon(ten) or "đã áp mô tả gọn"))
        chi_muc_skill()
    elif lenh == "chi-muc":
        print(f"{len(chi_muc_skill())} skill trong kho -> {KHO_SKILL / 'CHI_MUC.tsv'}")
    elif lenh == "ngan-sach":
        print(f"danh sách skill ở {goc}: ~{ngan_sach_skill(goc):,} / {NGAN_SACH_SKILL:,} ký tự")
    else:
        raise SystemExit(skill.__doc__)


def tra():
    """Chạy tay: harness.py tra <từ khoá…> — skill + plugin gộp, có trạng thái | tra --thong-ke — tỷ lệ gợi ý trúng."""
    if "--thong-ke" in sys.argv:
        so, trung = thong_ke_goi_y()
        print(f"gợi ý: {so} · trúng: {trung} · tỷ lệ: {trung / so:.0%}" if so else "chưa có gợi ý nào trong vết")
        return
    tk = tu_khoa(" ".join(sys.argv[2:]))
    if not tk:
        raise SystemExit(tra.__doc__)
    for d, (loai, ten, tt, mt), _ in tra_cuu(tk, goc_du_an()):
        print(f"{loai:6} {ten} [{tt}] — {mt[:120]}")


def nb():
    """Chạy tay `harness.py nb <tệp.ipynb> [i]` — Read trả cả notebook nên đọc từng phần bằng lệnh này.
    Không `i` -> mỗi cell một dòng (số, loại, dòng đầu); có `i` -> nguồn cell i."""
    tep, *i = sys.argv[2:]
    cells = json.loads(Path(tep).read_text(encoding="utf-8"))["cells"]
    if i:
        sys.stdout.write("".join(cells[int(i[0])]["source"]))
        return
    for k, c in enumerate(cells):
        dau = "".join(c["source"]).strip().partition("\n")[0]
        print(f"{k:>3} {c['cell_type'][:4]} {dau[:120]}")


LENH = {"bat-dau": bat_dau, "canh-cong": canh_cong, "sau-cong-cu": sau_cong_cu, "nb": nb,
        "ket-phien": ket_phien, "truoc-nen": lambda: ket_phien(truoc_nen=True), "quet": quet, "bao-cao": bao_cao, "do-cong": do_cong,
        "chi-muc": chi_muc, "do-ton": do_ton, "tim": tim, "tu-kiem-bat-buoc": tu_kiem_bat_buoc, "quet-commit": quet_commit,
        "skill": skill, "tra": tra, "goi-y": goi_y, "ban-nang": ban_nang}


def main():
    # Windows mặc định cp1252: print tiếng Việt ném UnicodeEncodeError, bị nuốt -> lệnh chạy tay im lặng.
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    ten = sys.argv[1] if len(sys.argv) > 1 else ""
    ham = LENH.get(ten)
    if ham is None:
        sys.stderr.write("Dùng: harness.py " + " | ".join(LENH) + "\n")
        return 1
    try:
        ham()
    except Exception:
        if ham in (quet, bao_cao, do_cong, chi_muc, do_ton, tim, tu_kiem_bat_buoc, nb, skill, tra, ban_nang):
            raise
        import traceback  # chỉ nhánh lỗi cần; nạp ở đầu tệp thì hook nào cũng trả ~95 ms
        LOG_LOI.parent.mkdir(parents=True, exist_ok=True)
        with LOG_LOI.open("a", encoding="utf-8") as f:
            f.write(f"{bay_gio()} {ten}\n{traceback.format_exc()}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
