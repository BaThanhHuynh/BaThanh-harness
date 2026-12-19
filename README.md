# BaThanh Harness — bộ khung kỷ luật cho agent lập trình Claude Code

**Agent = Model + Harness.** Model giỏi đến đâu cũng cần một lớp vỏ quy định nó được làm gì, phải kiểm chứng ra sao,
nhớ gì giữa các phiên và tốn bao nhiêu. Repo này là lớp vỏ đó, viết cho Claude Code và dùng hằng ngày trên các dự án
thật của tác giả.

- **Một tệp Python duy nhất** (`harness.py`, ~2.800 dòng kể cả tự kiểm), chỉ dùng thư viện chuẩn, không phụ thuộc ngoài.
- **Hai bản** (19/12): *bản đầy đủ* gắn vào Claude Code qua hook (`SessionStart`, `UserPromptSubmit`, `PreToolUse`,
  `PostToolUse`, `Stop`, `PreCompact`); *bản nhẹ* — **mặc định hiện nay** — chỉ giữ hợp đồng + luật chặn native của
  Claude Code, không hook. Xem [Bản đầy đủ và bản nhẹ](#bản-đầy-đủ-và-bản-nhẹ).
- **Nút `/harness bat|tat`** (mod `claude-home/skills/harness-bat-tat`): tắt thì bỏ hook + hợp đồng, chỉ còn luật
  handoff `~/.claude/CLAUDE.md` — áp cho cả Claude Code lẫn Antigravity.
- **Skill theo nhu cầu:** cài hàng trăm skill mà ngữ cảnh không phình — kho ngoài danh sách tự nạp, tự tìm trên
  GitHub/web khi cần, bật riêng từng dự án.
- **Khôn lên theo tuần:** harness tự ghi lại chỗ agent vấp; duyệt tuần bằng `task-observer` sửa skill gốc trong repo.
- **Hợp đồng bằng văn bản** (`workspace/CLAUDE.md` lõi ≤ 5 KB + 2 rule nạp theo `paths:` trong `workspace/.claude/rules/` + §16 ở `docs/huong-dan/`) nói agent *phải* làm gì;
  harness **cưỡng chế** những điều văn bản không tự làm được.
- **Fail-open:** lỗi nội bộ của hook được ghi vào log và thoát mã 0. Harness hỏng không bao giờ làm hỏng phiên làm việc.
- **Agent khác (đang làm, 06/12):** bộ chuyển đổi cho Antigravity (`agy`) dùng lại nguyên `harness.py` — xem
  [Antigravity](#antigravity-agy--pha-1).

## Vấn đề cần giải quyết

Số đo từ 45 phiên làm việc thật (09–10/2026), đọc trực tiếp từ transcript của Claude Code:

| Quan sát | Số đo |
| --- | --- |
| Phần nạp cố định mỗi lượt gọi (luật, mô tả skill, plugin) | trung vị **~90K token** trước khi agent làm gì |
| Một phiên dài điển hình | 156 lượt gọi, 285K token mỗi lượt, **44,5 triệu token** cho ~150K token nội dung thật (300:1) |
| Phần chi phí đến từ việc gửi lại ngữ cảnh cũ | **~57%** (quy theo giá tương đối của API) |
| Skill thực sự được gọi | 6 lần / 45 phiên, trong khi ~150 mô tả skill nạp lại ở mọi lượt |
| Kết quả công cụ > 20K ký tự | 46 lần — mỗi lần nằm lại trong ngữ cảnh đến hết phiên |

Ngoài chi phí còn ba rủi ro: agent **quên** việc dở giữa các phiên, **báo xong mà chưa kiểm chứng**, và chạy **lệnh phá huỷ**
(`git reset --hard`, `rm -rf`) hoặc đụng vào tệp bí mật.

## Kiến trúc 6 tầng

Bảng dưới là **bản đầy đủ**. Bản nhẹ chỉ còn tầng 1 (hợp đồng tự nạp, không chèn thêm) và tầng 5 bằng
`permissions` native; tầng 2, 3, 4, 6 và ba cổng quy trình cần hook nên không chạy.

| Tầng | Harness làm gì | Cơ chế |
| --- | --- | --- |
| 1. Hướng dẫn | Nạp hợp đồng + bản nhắc rút gọn đầu phiên, bảng «việc X → skill nào»; gợi ý skill/plugin đang tắt khi câu hỏi khớp mạnh; yêu cầu tới khi ngữ cảnh ≥ 120K → gợi ý mở phiên mới nếu là việc mới | `SessionStart` chèn ngữ cảnh, chỉ khi hợp đồng chưa tự nạp; `UserPromptSubmit` im lặng mặc định, ≤ 2 dòng |
| 2. Cảm biến | Sau mỗi lần ghi tệp: biên dịch `.py`, parse `.json`/`.ipynb` (bắt cả BOM); rồi lệnh kiểm nhanh repo khai ở `.claude/cam-bien.json` (`{"*.py": "ruff check {tep}"}`, ≤ 12 s) | `PostToolUse` trả lỗi thẳng về agent |
| 3. Vòng lặp | Dây ngắt: 5 lượt gọi giống hệt liền nhau (kể cả thành công), cùng một lệnh hỏng ≥ 2 lần, mốc 120/200 lượt gọi, ngữ cảnh 150K, sang tệp thứ 13, 10 lượt đọc/tìm liền ở phiên chính (bỏ qua 20 lượt đầu phiên — nạp bối cảnh) → gợi ý giao `quet-ma` | Nhắc mềm; ngữ cảnh vượt 170K → hộp duyệt cho người dùng; trước khi nén ghi trạng thái, sau nén chèn lại |
| 4. Bộ nhớ | Đầu phiên chèn mục «Tiếp theo» của `trang_thai.md` (nhắc nếu thiếu `tệp:dòng`) + tóm tắt phiên trước; cuối phiên nhắc ghi bàn giao; dây ngắt → quan sát cho `task-observer` | `SessionStart` + `Stop`; lệnh `tim` tra xuyên dự án |
| 5. Quyền | Lệnh phá huỷ → hỏi; sửa tệp bí mật → chặn; đọc trọn tệp > 200 KB → chặn; nới chuẩn kiểm (sửa cấu hình lint/test/CI, thêm skip/xfail/`.only`, bớt assert, thêm `noqa`/`type: ignore`/`@ts-ignore`/`eslint-disable`, `git commit --no-verify`) → hỏi (cổng `gian-lan`) | `PreToolUse` + `permissions.deny`/`ask` native làm lớp chắn thứ hai |
| 6. Quan sát | Vết từng lượt gọi, tổng kết token mỗi phiên; đầu phiên dọn vết và scratchpad của Claude Code cũ hơn 30 ngày | `vet/phien/*.jsonl`, `vet/tong-ket/*.json`, lệnh `bao-cao`, `do-ton` |

Thêm ba cổng quy trình (05/12, theo «Harness Engineering in 5 pages»):

- `Stop` giữ lượt lại (mỗi đợt một lần) nếu đã sửa tệp mà chưa chạy bước kiểm chứng.
- `Stop` giữ lượt một lần khi phiên sửa ≥ 5 tệp mã mà chưa gọi `tham-dinh` / `code-review` — tách người làm với
  người chấm.
- Checklist `docs/knowledge/tinh_nang.json` (`tinh_nang`, `passes`, `kiem`): `PreToolUse` từ chối đổi `passes` sang
  `true` khi lệnh `kiem` của mục chưa chạy thành công sau lần sửa mã cuối; đầu phiên chèn «x/y pass; còn: …».

Ba cổng tắt được bằng `HARNESS_TAT=tham-dinh,tinh-nang,cam-bien-du-an`. Cổng «gọi
skill `superpowers:*` trước lần ghi đầu» đã gỡ ngày 29/11/2026; từ 30/11 hai plugin `superpowers`, `ponytail` tắt hẳn,
skill dùng thật của chúng chuyển vào tầng lõi (lý do ở `docs/van-hanh.md`).

## Bản đầy đủ và bản nhẹ

Đo 19/12 bằng `danh-gia/chay.py` (model Sonnet, 3 bài khó `nhieu-tep`, `quy-uoc`, `nhieu-buoc`, mỗi bản 9 lần):

| | Đầy đủ (`co`) | Nhẹ (`nhe`) | Không harness (`khong`) |
| --- | ---: | ---: | ---: |
| Đúng | 9/9 | 9/9 | 9/9 |
| USD / bài | 0,139 | 0,132 | 0,107 |
| Giây / bài | 32 | 25 | 24 |
| Lượt gọi / bài | 9,9 | 9,8 | 5,6 |

- **Chậm** đến từ hook: mỗi lượt gọi công cụ chạy `python harness.py` 2 lần, ~1 s mỗi lần (Python khởi động ~0,6 s).
  Bản nhẹ nhanh ngang không harness.
- **Đắt** đến từ hợp đồng, không từ hook: §5–§8 bắt kiểm chứng + rà diff nên số lượt gần gấp đôi. Muốn rẻ hơn phải
  nới hợp đồng, đổi lại agent ít tự kiểm hơn.
- **Đúng** bằng nhau ở mọi bài đo (kể cả 74 lần ngày 01/12): bộ bài chưa đủ khó để agent không harness sai. Lợi của
  harness là chặn sai sót hiếm (lệnh phá huỷ, gửi dữ liệu ra ngoài, bí mật, phiên dài) — chưa đo được.

Bản nhẹ mất: cảm biến sau ghi tệp, dây ngắt và nhắc phiên dài / bàn giao, chèn «Tiếp theo» đầu phiên, cổng `Stop`
(chưa kiểm mà báo xong, `tham-dinh`), cổng `gian-lan`, `tinh-nang`, đọc tệp lớn, vết phiên và vòng tự nâng cấp.

| | Claude Code | Antigravity |
| --- | --- | --- |
| Bản nhẹ | `~/.claude/settings.json` không có khối `hooks`; luật `ask`/`deny` gộp từ `danh-gia/nhe/settings.json` | `~/.gemini/config/hooks.json` chỉ giữ `PreToolUse` — agy không có danh sách chặn native (chỉ `allow`), bỏ cả hook thì không còn gì chặn |
| Về bản đầy đủ | lấy lại khối `hooks` từ `git show 942a0fc:claude-home/settings.json` (máy tác giả: `settings.json.bak-2026-12-19-truoc-nhe`) | `python tac-tu/agy/dung.py` cài lại đủ 5 hook |

Bản nhẹ hỏi rộng hơn bản đầy đủ: luật native so tiền tố, nên mọi `scp` / `rsync` đều hỏi, kể cả chiều tải về.

## Skill, plugin theo nhu cầu

Claude Code nạp **tên + mô tả của mọi skill đang cài** vào mọi lượt gọi, trong ngân sách cửa sổ × 4 ký tự × 1%
(cửa sổ 1M → 40.000 ký tự; 200K → 8.000); vượt thì mô tả bị cắt và agent chọn skill kém. Nên skill chia 3 tầng:

| Tầng | Ở đâu | Tốn ngữ cảnh |
| --- | --- | --- |
| Lõi (~17 skill dùng thật) | `~/.claude/skills`, danh sách `claude-home/skill-loi.txt` | luôn nạp |
| Kho (không giới hạn) | `~/.claude/kho-skill/` + `CHI_MUC.tsv` (tên, mô tả ≤ 160 ký tự) | 0 — chỉ tra |
| Dự án | `<repo>/.claude/skills/` (junction tới kho), ghim commit ở `<repo>/.claude/skill-dung.txt` | chỉ skill đã chọn |

Quy trình (skill `find-skills`): tra kho → thiếu thì agent tự tìm trên skills.sh / GitHub / web → hỏi người dùng một
dòng → tải **đúng một thư mục skill**, ghim commit → soát mọi script → bật cho dự án. Không tải hàng loạt.

Plugin theo cùng mô hình bằng cơ chế sẵn của Claude Code: cài mà tắt = 0 token, bật riêng dự án bằng
`claude plugin enable <p> --scope project`, xem chi phí trước bằng `claude plugin details`. Plugin có hook chèn ngữ
cảnh mỗi phiên mà chỉ cần skill của nó → chép skill vào kho thay vì bật plugin.

Tra cứu: `harness.py tra` gộp skill + plugin kèm trạng thái. **Tệp và mã không lập chỉ mục** — `Glob`/`Grep` đã
nhanh và không bao giờ cũ; tra định nghĩa / tham chiếu dùng plugin LSP theo dự án (`pyright-lsp` cho repo Python, kèm
`pyrightconfig.json` trỏ `.venv`).

## Vòng tự nâng cấp

1. Hook `Stop` ghi mỗi loại dây ngắt (phiên quá dài, đọc lại, dò lan man…) thành một observation trong
   `~/.claude/skill-observations/` (ở máy, không vào git — có chuyện dự án); lặp lại thì cộng dồn vào cùng mục.
2. Skill `ghi-bai-hoc` ghi thêm khi lỗi nằm ở một skill hoặc người dùng sửa cách làm.
3. Đầu phiên nhắc gõ `/task-observer` khi có quan sát mở và lần duyệt cuối ≥ 7 ngày.
4. Duyệt tuần sửa skill / luật trong repo này rồi commit → máy khác `git pull` là có bản đã khôn lên.
5. **Bản năng** (01/12): vết ghi cả thông báo lỗi; `Stop` ghép cặp «lượt hỏng → lượt cùng loại sửa được trong 6 lượt
   sau» vào `vet/ban-nang.json` (độ tin: 1 phiên thấp · 2 vừa · ≥ 3 cao). Lỗi tái diễn → hook đưa ngay cách sửa đã biết;
   ≥ 3 bản năng độ tin cao chưa xử lý → đầu phiên nhắc `/rut-ban-nang`, skill nâng mỗi cái thành test hồi quy, mục
   `AGENTS.md` hoặc rule ngôn ngữ — người dùng duyệt từng dòng.

## Quyết định thiết kế đáng chú ý

- **Bộ nhớ bằng tệp, không bằng LLM.** Đã thử plugin `claude-mem` (nén quan sát bằng Haiku, lưu SQLite + Chroma):
  việc nén ăn chung quota với phiên chính, hết quota sau 5 ngày, 88% lượt gọi công cụ không được nén, agent tra cứu
  0 lần, mỗi đầu phiên chèn tới ~10K token. Thay bằng tệp Markdown trong từng repo (`AGENTS.md`,
  `docs/knowledge/trang_thai.md`, `nhat_ky/`) do harness nhắc ghi và tự chèn lại — chi phí gần như bằng 0.
- **Hỏi thay vì chặn cứng ngân sách.** Chặn giữa chừng để lại việc dở dang; nhắc mềm thì bị bỏ qua ở cả 5 phiên đo.
  Nên ở mốc 170K token (trước khi tự nén ở 200K), quyết định được đưa cho người dùng — người nhìn thấy chi phí.
- **Hai lớp quyền.** Cổng regex trong hook có thể sót lệnh ngụy trang, nên các quy tắc quan trọng được lặp lại trong
  hệ thống quyền native của Claude Code — lớp này vẫn chắn khi hook lỗi.
- **Phiên ngắn rẻ hơn phiên dài.** Mỗi lượt gọi gửi lại cả ngữ cảnh, nên autocompact để 200K (không 400K) và mốc 170K
  đề nghị bàn giao; bàn giao ghi đè `trang_thai.md` (`tệp:dòng` + lệnh kiểm) để phiên mới khỏi dò lại — mở phiên mới
  gõ «tiếp» là đủ, hook tự chèn mục «Tiếp theo». Từ 07/12, yêu cầu tới lúc ngữ cảnh ≥ 120K thì gợi ý phiên mới ngay ở
  ranh giới yêu cầu thay vì đợi dây ngắt giữa chừng; mốc nhắc 60 lượt gọi bị bỏ (bật ở đa số phiên, không đo chi phí).
  Đo 30/11 ở CredX: phần nạp sẵn của phiên mới 37K → 33,9K token sau khi tắt hai plugin chèn ngữ cảnh.
- **`CLAUDE.md` ở thư mục dự án là bản chép, không `@import`.** Import ngoài dự án chỉ nạp khi từng dự án đã bấm duyệt
  (thử 30/11 bằng `claude -p`: không nạp). Bản chép lệch bản trong repo → cảnh báo đầu phiên.
- **Rule theo ngôn ngữ ở cấp user.** Đo 01/12 bằng canary `claude -p`: rule trong `D:\codevstdio\.claude\rules`
  **không nạp** khi phiên mở ở `repo\X`; `~/.claude/rules` thì nạp, và rule có `paths: "**/*.py"` chỉ vào ngữ cảnh sau
  lần đầu đọc tệp `.py`. Nên `python.md`, `js-ts.md` nằm ở `claude-home/rules` (junction `~/.claude/rules`) — 0 token
  với dự án không có ngôn ngữ đó.
- **Ít MCP.** Mỗi MCP bật nạp danh sách công cụ vào mọi lượt; đầu phiên cảnh báo khi dự án bật quá 3 (gộp
  `~/.claude.json`, `.mcp.json`, MCP của plugin bật).
- **Gian lận test → hỏi, không chặn.** Có lúc sửa cấu hình là đúng việc; người dùng quyết từng lần. Tắt:
  `HARNESS_TAT=gian-lan`.

## Cấu trúc repo

```
README.md                    cửa vào: harness là gì, cấu trúc, cài đặt
cai-dat.ps1                  cài / nối lại trên máy mới (chạy lại vô hại)
harness.py                   engine: lệnh hook + lệnh chạy tay (hook trong settings.json trỏ thẳng vào tệp này)

workspace/                   → nằm ở D:\codevstdio (thư mục chứa mọi dự án)
  CLAUDE.md                  hợp đồng lõi ≤ 5 KB, nhãn §1–16, không @import (bản chép); §8 khuôn báo cáo gạch đầu dòng
  .claude/rules/             2 rule nạp theo `paths:`: tri-thuc.md (§12), windows-shell.md (§14) — junction từ D:\codevstdio\.claude\rules

claude-home/                 → nằm ở ~/.claude (cấu hình Claude Code của người dùng)
  settings.json              quyền, biến môi trường (bản chép); từ 19/12 là bản nhẹ — không đăng ký hook
  agents/                    3 subagent ghim model: quet-ma (Haiku), tho-code (Sonnet), tham-dinh (Opus) — junction từ ~/.claude/agents
  rules/                     rule theo ngôn ngữ (`paths:`): python.md, js-ts.md — junction từ ~/.claude/rules
  skills/                    skill tự viết, mỗi skill một junction vào ~/.claude/skills (`_TEMPLATE` là mẫu, không cài)
    harness-bat-tat/         mod nút /harness bat|tat (test: `claude plugin test claude-home/skills/harness-bat-tat`)
  skill-loi.txt              danh sách skill tầng lõi lấy từ kho
  plugins/                   danh sách plugin + marketplace đã cài, để cài lại
  dev-mods/                  mod Claude Code tự viết
  mcp-servers.json           máy chủ MCP theo dự án, trích từ ~/.claude.json, đã che env/headers

tac-tu/                      bộ chuyển đổi cho agent khác, dùng lại harness.py
  agy/                       Antigravity: dung.py (cài vào ~/.gemini), chuyen.py (hook agy → harness), phu-luc.md, test_chuyen.py
  mau/agy/                   mẫu đầu vào hook thật của agy, dùng cho test

danh-gia/                    bộ đánh giá: chạy bài cố định qua `claude -p`, chấm tự động, so biến thể co / nhe / khong
  bai/                       9 bài (đề, tệp gốc, bộ chấm, đáp án)
  nhe/settings.json          luật chặn native của bản nhẹ

git-hooks/
  harness/pre-commit         hook của chính repo này: chép CLAUDE.md, settings.json, skill, plugin, mod, MCP vào repo rồi quét bí mật
  template/hooks/pre-commit  mẫu init.templateDir: mọi repo dự án tự có hook quét bí mật

docs/
  van-hanh.md                ghi chú vận hành: số đo quota, lịch sử thay đổi, cách khôi phục
  dinh-tuyen.md              bảng «việc X → skill nào», kèm căn cứ giữ / bỏ từng plugin
  nhac-dinh-tuyen.md         bản nhắc chèn đầu phiên ngoài D:\codevstdio (giữ ngắn — nó tốn ngữ cảnh)
  inventory.md               danh mục skill/plugin, sinh bởi `harness.py quet` — đừng sửa tay
  huong-dan/                 tài liệu tham chiếu: §16 học từ mã nguồn mở, mẫu AGENTS.md
  thiet-ke/                  quyết định, spec, kế hoạch theo ngày (bản ghi lịch sử — đường dẫn bên trong là cấu trúc cũ)
  luu-tru/                   bản cũ đã thay (15 rule trước 29/11)

vet/, sao-luu/               dữ liệu máy sinh khi chạy (không vào git)
```

## Cài đặt

Cần Windows, Claude Code và Python 3 (đang chạy trên 3.14). Đường dẫn mặc định theo máy tác giả
(`D:\codevstdio` cho hợp đồng và repo); muốn dùng chỗ khác thì sửa hằng `HOP_DONG` ở đầu `harness.py`.

Repo nằm ở `D:\codevstdio\BaThanh-harness` cho dễ thấy, dễ sửa; `~/.claude/harness` chỉ là junction trỏ về đây.
Máy mới (PowerShell):

```powershell
git clone https://github.com/BaThanhHuynh/BaThanh-harness.git D:\codevstdio\BaThanh-harness
powershell -ExecutionPolicy Bypass -File D:\codevstdio\BaThanh-harness\cai-dat.ps1
```

`cai-dat.ps1` (chạy lại vô hại; thứ đã có thì bỏ qua) làm: junction `~/.claude/harness`, `~/.claude/agents`, `~/.claude/rules` và
`D:\codevstdio\.claude\rules`, chép `CLAUDE.md`, bật git hook, nối skill tự viết, tải skill lõi từ GitHub theo commit
đã ghim (`skill dong-bo --loi`), chép `settings.json` (đổi đường dẫn sang HOME máy mới), máy có `agy` thì cài luôn
harness cho Antigravity (`tac-tu/agy/dung.py`), rồi tự kiểm. Còn làm tay:

- `settings.json` chép sang là **bản nhẹ** (không hook). Đã có sẵn → gộp tay khối `permissions` từ
  `claude-home/settings.json`. Muốn bản đầy đủ → thêm khối `hooks` như ở [Bản đầy đủ và bản nhẹ](#bản-đầy-đủ-và-bản-nhẹ).
- `tac-tu/agy/dung.py` cài agy **bản đầy đủ** (5 hook); muốn bản nhẹ thì xoá bớt, chỉ giữ `PreToolUse` trong
  `~/.gemini/config/hooks.json`.
- Plugin: chạy trong Claude Code các lệnh `/plugin marketplace add …` và `/plugin install …` mà script in ra.
- MCP: thêm bằng `claude mcp add` theo `claude-home/mcp-servers.json`, điền lại các giá trị `<dien-tay>`.
- Mod: chép `claude-home/dev-mods/*` vào `~/.claude/dev-mods/<id>/` nếu cần.
- Mỗi dự án đã clone: `python ~/.claude/harness/harness.py skill dong-bo` (skill trong `.claude/skill-dung.txt`).
- LSP cho repo Python: `npm install -g pyright` rồi `claude plugin install pyright-lsp@claude-plugins-official`, tắt cấp
  user, bật `--scope project` ở từng repo (danh sách bật nằm trong `<repo>/.claude/settings.json`).

## Antigravity (agy) — pha 1

Thiết kế: `docs/thiet-ke/2026-12-06-harness-da-agent.md` (Codex, Antigravity, DeepSeek); kế hoạch pha 1:
`docs/thiet-ke/plans/2026-12-06-pha-1-agy.md`. Không sửa `harness.py`: `tac-tu/agy/chuyen.py` nạp nó như module, đổi
đầu vào / đầu ra hook của agy sang dạng Claude Code. `python tac-tu/agy/dung.py` (chạy lại vô hại) cài vào `~/.gemini`:
`AGENTS.md` = hợp đồng lõi + `phu-luc.md` (bảng đổi tên công cụ), khoá `harness` trong `config/hooks.json` (gộp, sao lưu
trước), junction skill, subagent sinh từ `claude-home/agents/`. Test: `python -m unittest tac-tu/agy/test_chuyen.py`
trên mẫu ở `tac-tu/mau/agy/`.

Nút `/harness` của Claude Code điều khiển cả agy: ghi cờ `vet/harness-bat-tat.txt` (`chuyen.py` thấy `tat` thì bỏ
qua harness) và đổi `~/.gemini/AGENTS.md` — tắt thì cất bản harness sang `AGENTS.harness.md`, thay bằng luật handoff
`~/.claude/CLAUDE.md` (dòng đầu `<!-- harness: TẮT`); bật thì trả lại. Chỉ hội thoại agy mở sau khi bấm mới nhận
luật mới. `AGENTS.md` không mang dấu `<!-- harness:` là của người dùng — nút không đụng.

## Lệnh chạy tay

| Lệnh | Việc |
| --- | --- |
| `harness.py bao-cao [n]` | Tổng kết n phiên gần nhất: lượt gọi, tệp đã ghi, lệnh hỏng, token |
| `harness.py do-cong` | Mỗi cổng: số lần bắn, số phiên bị bắn, số lần tắt, số lần sau đó chạy được, trung vị lượt vòng |
| `harness.py do-ton` | Đo chi phí ngữ cảnh của phiên đang chạy |
| `harness.py tim <từ khoá…>` | Tra xuyên mọi dự án trong `docs/knowledge/` và tổng kết phiên |
| `harness.py quet` | Quét skill/plugin đang cài, sinh `docs/inventory.md` |
| `harness.py tu-kiem-bat-buoc` | Tự kiểm các cổng bắt buộc |
| `harness.py tra <từ khoá…>` | Tra gộp skill (đang nạp + kho) và plugin (mọi chợ) kèm trạng thái; `--thong-ke`: tỷ lệ gợi ý trúng |
| `harness.py skill tim <từ khoá…>` | Tra kho skill `~/.claude/kho-skill/` (chỉ tên + mô tả ≤160 ký tự) |
| `harness.py skill tai <github-url \| thư mục> [--url=…]` | Lấy đúng một thư mục skill về kho, ghim commit, in dòng cần soát; thư mục trên máy (vd. cache plugin) thì chép, `--url` ghi nguồn GitHub |
| `harness.py skill bat\|tat <tên…> [--loi]` | Bật/tắt skill cho dự án (junction + `.claude/skill-dung.txt`); `--loi`: tầng lõi |
| `harness.py skill dong-bo [--loi]` | Máy mới: tải lại đúng commit đã ghim rồi bật |
| `harness.py skill ngan-sach` | Ước lượng ký tự danh sách skill nạp ở dự án so với ngân sách |
| `danh-gia/chay.py [--bai a,b] [--bien-the co,nhe,khong] [--lan n]` | Chạy bộ đánh giá rồi in bảng so; `--tom-tat`: chỉ in bảng (`vet/danh-gia/bao-cao.md`); `--tu-kiem`: kiểm bộ chấm. Đo bản `co` cần harness đang bật |
| `harness.py ban-nang [--tat-ca]` | Bản năng «lỗi → cách sửa» chưa xử lý (độ tin vừa trở lên); `rut`: quét lại mọi vết; `danh-dau <khoá> da-nang\|bo\|moi [ghi chú]` |

## Giới hạn đã biết

- Cảm biến lõi chỉ kiểm cú pháp; lint / kiểm kiểu cần repo tự khai ở `.claude/cam-bien.json` (lệnh chạy bằng shell
  hệ thống — `cmd.exe` trên Windows — với quyền của người dùng, nên chỉ khai trong repo mình tin). Kiểm chứng ngữ
  nghĩa (test, chạy lại số liệu) vẫn theo `AGENTS.md` của từng dự án.
- Cổng `tinh-nang` so `kiem` với 200 ký tự đầu của lệnh đã chạy (chuỗi con); lệnh rất dài thì đặt `kiem` ở đầu.
  Cổng `tham-dinh` chỉ biết agent đã *gọi* thẩm định, không biết đã sửa theo kết quả chưa.
- Cổng lệnh phá huỷ tách lệnh bằng `shlex` (bỏ tuỳ chọn toàn cục của git, bỏ qua tham số của `echo`/`grep` trừ khi
  cả lệnh có trình thông dịch như `| sh`, `iex`, phân tích lại chuỗi trong `bash -c`); ngoặc không đóng thì quay về
  regex trên chuỗi thô. Chưa xử lý `env`/`sudo` đứng trước lệnh, `cmd /c"…"` viết dính, `. script` của shell; lồng
  `bash -c` quá sâu thì hook lỗi và để lệnh qua (fail-open). Lệnh ngụy trang kỹ hơn vẫn có thể lọt — lớp
  `permissions` native là lớp chắn thứ hai.
- Chi phí chỉ đếm bằng token, không quy ra tiền (bảng giá thay đổi nên không ghi cứng).
- Tệp ghi qua lệnh shell không được theo dõi như tệp ghi qua công cụ Edit/Write.
- Gợi ý skill/plugin so khớp từ khoá: câu hỏi tiếng Việt chỉ khớp qua từ tiếng Anh / tên riêng trong câu (python,
  vercel…). Tỷ lệ trúng đo bằng `tra --thong-ke`; thấp thì gỡ hook.
- Ngân sách skill là ước lượng: không thấy skill claude.ai ngoài `~/.claude/skills/synced`, không biết cửa sổ của model.
- `skill tai` / `dong-bo` từ GitHub và `cai-dat.ps1` trên máy sạch chưa chạy thử thật. Nguồn skill `ponytail` ghim
  `HEAD` (cache plugin không có commit), máy khác sẽ lấy bản mới nhất.
- Bản năng chỉ có từ vết sau 01/12 (vết cũ không ghi thông báo lỗi). Ghép cặp theo đầu lệnh (`git push`, `python -m
  pytest`, `pytest`…) nên sửa bằng lệnh khác hẳn thì không bắt được.
- Cổng `gian-lan` so nội dung trước/sau của Edit/Write; ghi qua lệnh shell (`sed -i`, `>`) lọt. Đếm assert bằng regex,
  không hiểu ngữ nghĩa — dời assert sang hàm phụ vẫn bị hỏi.
- Bộ đánh giá chưa phân biệt được độ đúng giữa các bản (mọi bản đều đạt hết). Biến thể `khong` chưa hoàn toàn trống:
  vẫn nạp `~/.claude/CLAUDE.md` (luật handoff). Từ khi máy chạy bản nhẹ, biến thể `co` cũng không có hook — đo bản
  đầy đủ phải khôi phục khối `hooks` trước.
- Hợp đồng và luật viết bằng tiếng Việt.

## Tác giả

[BaThanhHuynh](https://github.com/BaThanhHuynh) — thiết kế, đo đạc và vận hành harness trên các dự án cá nhân;
dựng cùng Claude Code.
