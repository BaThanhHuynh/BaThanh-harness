# Harness cho nhiều agent: Codex, Antigravity (Gemini), DeepSeek — khảo sát và thiết kế (06/12/2026)

Trạng thái: **bản đề xuất, chờ duyệt**. Chưa sửa mã. Kế hoạch chi tiết từng bước (writing-plans) viết sau khi duyệt.

## 1. Mục tiêu

- Cài được harness (hợp đồng, chặn lệnh phá huỷ, cảm biến, bàn giao phiên, skill, subagent) cho OpenAI Codex CLI,
  Google Antigravity CLI (thay Gemini CLI) và DeepSeek, không chỉ Claude Code.
- **Một nguồn sự thật.** Hợp đồng, skill, luật chặn lệnh chỉ viết một lần. Mỗi agent có một lớp chuyển đổi mỏng.
- **Không làm hỏng Claude Code.** Đường Claude giữ nguyên, `tu-kiem-bat-buoc` vẫn qua.
- **Không phải mục tiêu:** làm mọi cổng chạy y hệt ở mọi agent. Cổng nào agent không đỡ được thì tắt rõ ràng và ghi
  vào bảng, không giả lập.
- **Thất bại dù chạy được:** agent khác nạp hai bản hợp đồng lệch nhau; hook lỗi làm hỏng phiên; bí mật (khoá API
  DeepSeek) lọt vào repo.

## 2. Phát hiện quan trọng trước khi đọc bảng

1. **Gemini CLI đã bị thay bởi Antigravity CLI (`agy`) từ 18/06/2026** — banner trên mọi trang geminicli.com/docs.
   Máy này đã có `agy` 1.5.25 (`C:\Users\dell\AppData\Local\agy\bin\agy`), chưa có `gemini`. Đề xuất: nhắm
   **Antigravity**, bỏ Gemini CLI.
2. **DeepSeek không cần bộ chuyển đổi riêng.** DeepSeek có API tương thích Anthropic và hướng dẫn chính thức chạy
   **Claude Code** với `ANTHROPIC_BASE_URL=https://api.deepseek.com/anthropic`. Khi đó toàn bộ harness hiện tại chạy
   nguyên. Agent riêng của DeepSeek (`dsh`) đang ở bản xem trước, tự ghi «sẽ có thay đổi phá tương thích».
3. **Trùng tên `AGENTS.md` là lợi thế, không phải xung đột.** Repo dự án đã tách: `CLAUDE.md` chỉ có
   `@../../CLAUDE.md` + `@AGENTS.md` (ví dụ `repo/CredX/CLAUDE.md`). Vậy `AGENTS.md` là sự thật dự án, và Codex,
   Antigravity, OpenCode đều đọc nó sẵn. Chỗ vướng nằm ở **hợp đồng gốc**. `D:\codevstdio\CLAUDE.md` nằm *trên* git
   root. Codex chỉ đi từ git root xuống, Antigravity chỉ đi lên tới repo root, nên cả hai không thấy tệp này
   (xem 4.1).
4. **Hook của Codex gần như cùng giao thức với Claude Code.** Hai bên dùng chung các trường `session_id`,
   `transcript_path`, `tool_name`, `tool_input`, `stop_hook_active`, `last_assistant_message`,
   `hookSpecificOutput.permissionDecision` / `additionalContext` và `decision: "block"`. Antigravity khác hơn: trường
   viết camelCase, tên công cụ là `run_command` / `write_file`… Hai khác biệt này đều chuyển đổi được.

## 3. Bảng đối chiếu tính năng × agent

Ký hiệu: ✅ có, tương đương · ◐ có nhưng khác cách · ✖ không có · † lấy từ phần tóm tắt trang bị cắt, phải kiểm lại ở
Pha 0. Số trong ngoặc vuông là mã nguồn ở mục 9.

| Tính năng | Claude Code (hiện tại) | Codex CLI | Antigravity CLI `agy` | DeepSeek |
| --- | --- | --- | --- | --- |
| **Tệp chỉ dẫn toàn cục** | `~/.claude/CLAUDE.md`; harness dùng `D:\codevstdio\CLAUDE.md` (thư mục cha) | `~/.codex/AGENTS.md` (hoặc `AGENTS.override.md`), `CODEX_HOME` đổi được [C1] | `~/.gemini/AGENTS.md` / `GEMINI.md`, `~/.gemini/config/{AGENTS,GEMINI}.md`, luôn bật [A1] | Đường A (Claude Code + API DeepSeek): như Claude. OpenCode: `~/.config/opencode/AGENTS.md`, thiếu thì đọc `~/.claude/CLAUDE.md` [D4] |
| **Tệp chỉ dẫn dự án** | `CLAUDE.md` lồng nhau, `@import` | `AGENTS.md` từ git root xuống cwd, một tệp mỗi thư mục, trần `project_doc_max_bytes` mặc định 32 KiB [C1] | `AGENTS.md` / `GEMINI.md`, `.agents/rules/*.md` (frontmatter `trigger`), từ workspace lên repo root, trần 24 KB mỗi tệp, tổng 20K token [A1] | OpenCode: `AGENTS.md` từ cwd lên, thiếu thì đọc `CLAUDE.md` [D4] |
| **Hook vòng đời** | 8 sự kiện đang dùng (`settings.json`) | `hooks.json` ở `$CODEX_HOME` / `.codex/` hoặc `[hooks]` trong `config.toml`. 14 sự kiện gồm SessionStart, UserPromptSubmit, PreToolUse, PostToolUse, PreCompact, Stop. Bật mặc định; hook chưa duyệt thì không chạy; có `commandWindows` [C2]† | `~/.gemini/config/hooks.json`, `.agents/hooks.json`: SessionStart, PreToolUse, PostToolUse, PreInvocation, PostInvocation, Stop. JSON camelCase, timeout mặc định 30 s [A3] | Đường A: như Claude. OpenCode: plugin JS/TS, tên sự kiện chưa xác nhận [D4] |
| **Chặn trước công cụ** | `permissionDecision` allow/ask/deny | `permissionDecision: "deny"`, `updatedInput`, `additionalContext`. **«ask» chưa hỗ trợ.** Phủ shell (`Bash`), `apply_patch` (khớp `Edit`/`Write`), MCP; không phủ WebSearch [C2]† | `decision`: allow / auto_approve / deny / ask / force_ask / deny_unless_prior_grant; `overwrite` sửa tham số [A3] | — |
| **Giữ lượt ở Stop** | `decision: block` + `stop_hook_active` | `decision: "block"`, có `stop_hook_active`, `last_assistant_message` [C2]† | Stop trả `decision: "continue"` [A3] | — |
| **Ngữ cảnh / token** | đọc transcript JSONL | có `transcript_path` (định dạng khác); một số sự kiện có `token_usage` [C2]† | chưa rõ | Đường A: như Claude. Cửa sổ 1M, `CLAUDE_CODE_AUTO_COMPACT_WINDOW=786432` [D1] |
| **Skill (`SKILL.md`)** | `~/.claude/skills` | `~/.agents/skills`, `.agents/skills` (cwd→root), chuẩn agentskills.io: `name` + `description`; gọi bằng `$`/`/skills` [C3]† | `~/.gemini/config/skills`, `~/.gemini/skills`, `.agents/skills`; `description` bắt buộc; trần 24 KB thân [A2] | OpenCode đọc thẳng `~/.claude/skills`, `~/.agents/skills` [D4] |
| **Subagent** | `~/.claude/agents/*.md` (frontmatter `model: haiku/sonnet/opus`) | TOML `~/.codex/agents/*.toml`: `name`, `description`, `developer_instructions`, `model`, `model_reasoning_effort`. Kế thừa sandbox của cha [C4]† | `~/.gemini/config/agents/<tên>.md`: frontmatter `name`, `description`, `tools`, `model` (inherit/flash/pro), `commandExecutionPolicy` [A4] | Đường A: như Claude; alias haiku/sonnet → `deepseek-flash`, opus → `deepseek-v4-pro` [D1] |
| **Luật quyền tĩnh** | `permissions.deny/ask` | `~/.codex/rules/*.rules` (Starlark `prefix_rule`, allow/prompt/forbidden, chặt nhất thắng; tự tách chuỗi `&&`). `approval_policy`, `sandbox_mode` [C5] | `permissions` allow/deny/ask dạng `command(git)`, `command(regex:…)`; Deny > Ask > Allow; trên PowerShell phải khớp cả dòng [A5] | Đường A: như Claude |
| **Sandbox Windows** | không | có: `mxc` (Win 11), `elevated`/`unelevated` (dự phòng); Windows 10 chỉ «best effort» [C5]† | `--sandbox`, chế độ default/auto/accept-edits/plan [A5] | — |
| **MCP** | `claude mcp add` | `[mcp_servers.<id>]` trong `config.toml` [C6] | `agy mcp add`, `~/.gemini/config/mcp_config.json` | như Claude |
| **Chạy không tương tác (canary)** | `claude -p` | `codex exec`, kiểm luật: `codex execpolicy check` [C5] | `agy -p`, `--output-format json` (đã chạy `agy --help` trên máy) | `claude -p` với env DeepSeek |

Gemini CLI (đã thay thế, chỉ để tham khảo): `GEMINI.md`, `context.fileName` nhận `["AGENTS.md","GEMINI.md"]`. Có 11
sự kiện hook (BeforeTool / AfterTool / AfterAgent…) và đặt biến `CLAUDE_PROJECT_DIR` cho tương thích. Skill ở
`~/.agents/skills` [G1–G4].

## 4. Đối chiếu từng tầng harness

| Tầng harness | Chuyển nguyên | Cần lớp chuyển đổi | Bỏ / để sau |
| --- | --- | --- | --- |
| Hợp đồng `workspace/CLAUDE.md` | nội dung §1–15 | đặt tệp vào chỗ agent đọc được (4.1); phụ lục ≤ 1 KB ánh xạ tên công cụ (`Edit`/`Write` → `apply_patch`, `Read` offset → `read_file`, `run_in_background`, tên subagent) | — |
| `AGENTS.md` mỗi repo, `docs/knowledge/` | ✅ Codex / agy / OpenCode đọc sẵn | `tu-kiem` soát chữ chỉ dành cho Claude trong `AGENTS.md` (vd `Agent subagent_type`) | — |
| Rule `.claude/rules/*.md`, `claude-home/rules` (theo `paths:`) | nội dung | Codex: không có rule theo đường dẫn → trỏ trong phụ lục («đọc khi chạm việc»). agy: `.agents/rules` có `trigger: glob` | — |
| `canh-cong` (PreToolUse) | logic tách lệnh, mẫu phá huỷ, tệp bí mật, cổng gian lận / tinh_nang | chuẩn hoá đầu vào (tên công cụ, camelCase, lấy đường dẫn từ `apply_patch`) và đầu ra (Codex: ask → deny kèm lý do, hoặc nhường `.rules` prompt; agy: `decision`) | `cong-ngu-canh` 170K: tắt khi chưa đọc được token của agent đó |
| `sau-cong-cu` (PostToolUse) | vết, cảm biến cú pháp, `cam-bien.json`, dây ngắt §7, `nho-tep` | như trên + chuẩn hoá `tool_response` / lỗi | `PostToolUseFailure`: Codex/agy không có riêng → suy từ phản hồi (Pha 0) |
| `ket-phien` (Stop) | tổng kết, đòi xác minh / thẩm định một lần | đầu ra block / continue theo agent; `prompt_cuoi` / token lấy từ trường của agent, không đọc transcript Claude | — |
| `bat-dau` (SessionStart) | «Tiếp theo» từ `trang_thai.md`, phiên trước | `additionalContext` (Codex giống Claude†; agy kiểm Pha 0) | soát plugin Claude: chỉ chạy ở Claude |
| `goi-y` (UserPromptSubmit) | — | Codex có sự kiện này; agy không | gợi ý skill/plugin của Claude: chỉ Claude |
| `truoc-nen` (PreCompact) | khuôn tóm tắt 8 mục | Codex: `compact_prompt` / `experimental_compact_prompt_file` trong config (tĩnh, khỏi hook) | agy: bỏ |
| Skill `claude-home/skills/*` | `SKILL.md` theo chuẩn chung | nối (junction) thêm sang `~/.agents/skills` (Codex, OpenCode) và `~/.gemini/config/skills` (agy) | skill nhắc riêng công cụ Claude (`ban-giao-phien` dùng `Agent`…): soát từng cái |
| Subagent `quet-ma` / `tham-dinh` / `tho-code` | thân prompt | sinh tệp từ frontmatter: Codex `.toml`, agy `.md`; bảng model (haiku→rẻ nhất, opus→mạnh nhất) | `skillOverrides`, `outputStyle`, `autoMode`, plugin Claude: chỉ Claude |
| Luật quyền `settings.json` | danh sách lệnh | Codex `rules/harness.rules` (prefix_rule), agy `permissions` — lớp thứ hai khi hook không chạy | — |
| Git hook `quet-commit` | ✅ không phụ thuộc agent | — | — |
| Lệnh chạy tay (`tim`, `quet`, `bao-cao`, `skill`…) | ✅ | `bao-cao` / `do-ton` đọc vết chung | — |
| `cai-dat.ps1` | bước 1, 3, 4 (junction, git hook, skill) | tham số `-TacTu claude,codex,agy` chọn bước cho từng agent | — |

### 4.1 Đặt hợp đồng gốc ở đâu cho Codex / agy

| Cách | Ưu | Nhược |
| --- | --- | --- |
| **A. Tệp toàn cục** `~/.codex/AGENTS.md`, `~/.gemini/AGENTS.md` (khuyến nghị) | chắc chắn nạp, kể cả khi hook bị tắt hoặc chưa duyệt; giống cách Claude chép `CLAUDE.md` | áp cho **mọi** thư mục mở bằng agent đó, kể cả ngoài `D:\codevstdio` |
| B. Hook SessionStart chèn hợp đồng khi cwd dưới `D:\codevstdio` | đúng phạm vi như Claude | mất hợp đồng khi hook chưa được duyệt hoặc lỗi; sau nén ngữ cảnh phải chèn lại |
| C. `AGENTS.md` ở git root mỗi repo chép thêm hợp đồng | — | trùng lặp vào hơn chục repo, lệch nhau; loại |

Chọn **A**: người dùng gần như chỉ dùng agent trong `D:\codevstdio`. `bat-dau` cảnh báo khi bản chép lệch nguồn,
như đang làm với `CLAUDE.md`.

## 5. Các cách kiến trúc đã cân nhắc

1. **Lõi chung + bộ chuyển đổi mỏng trong `harness.py` (đề xuất).** Mỗi lệnh hook nhận thêm cờ `--tac-tu codex|agy`
   (mặc định `claude`). Chỉ `doc_dau_vao()` và `xuat()` đổi: chuẩn hoá đầu vào về dạng Claude (bảng tên công cụ,
   camelCase → snake_case, tách đường dẫn từ patch), dịch đầu ra sang giao thức agent. Toàn bộ cổng và cảm biến giữ
   nguyên, test sẵn có vẫn phủ. Thêm khoảng vài chục dòng; vẫn một tệp, chỉ dùng stdlib.
2. **Mỗi agent một tệp hook riêng** (`codex_hook.py`…). Tách bạch hơn nhưng phải chép hoặc nhập lại logic cổng. Hai
   nơi sửa, dễ lệch: loại.
3. **Viết lại thành lõi trung lập rồi coi Claude cũng là một bộ chuyển đổi** (đổi tên `CLAUDE.md` → `HOP_DONG.md`,
   `claude-home` → `chung/`…). Gọn về lý thuyết nhưng đụng mọi junction, đường dẫn trong `settings.json` và test.
   Không đem lại gì thêm so với cách 1: loại, hoặc để sau khi đã chạy ổn hai agent.

### 5.1 Bố cục đề xuất

```
workspace/CLAUDE.md          nguồn hợp đồng (giữ tên, Claude không đổi)
claude-home/                 giữ nguyên: skill, subagent .md, settings Claude
tac-tu/
  codex/   hooks.json        gọi `python ~/.claude/harness/harness.py <lệnh> --tac-tu codex`
           harness.rules     prefix_rule: forbidden cho push --force…, prompt cho git push / reset --hard / rm -r…
           phu-luc.md        ánh xạ tên công cụ, nối vào cuối hợp đồng khi chép
  agy/     hooks.json · permissions.json · phu-luc.md
  deepseek/claude-ds.ps1     mở Claude Code với env DeepSeek; khoá đọc từ biến môi trường người dùng, không nằm trong repo
harness.py                   + bảng TAC_TU (tên công cụ, sự kiện, dạng đầu ra) + lệnh `tac-tu dung <agent>`:
                             chép hợp đồng + phụ lục, sinh subagent .toml/.md, in việc còn phải làm tay
```

### 5.2 Quyết định thiết kế chính

- **Lệnh phá huỷ ở Codex:** hook Codex chưa đỡ «ask». Vì vậy lệnh cần hỏi đi qua `harness.rules` (`decision =
  "prompt"`), để Codex tự hiện hộp duyệt. Hook vẫn deny tệp bí mật, `.env` và cổng gian lận. Hai lớp này độc lập: hook
  hỏng thì `.rules` vẫn chặn.
- **Cổng cần token** (170K, đọc lớn, đọc lại): ở agent chưa có nguồn token tin được thì **tắt**, kèm một dòng nhắc ở
  `bat-dau`. Không ước lượng mò.
- **Vết** ghi chung `vet/phien/`, thêm trường `tac_tu` để `bao-cao` / `do-ton` tách số liệu theo agent.
- **Lỗi hook phải nuốt** (thoát 0) như hiện tại. Riêng Codex: exit 2 nghĩa là chặn, nên mọi nhánh lỗi nội bộ phải
  thoát 0.
- **DeepSeek đi đường A** (Claude Code + API DeepSeek). Không cần bộ chuyển đổi, chỉ cần một tệp khởi chạy. Bảng model
  trong `settings.json` (`sonnet`, subagent `haiku`/`opus`) được DeepSeek tự ánh xạ. Cảnh báo: DeepSeek bỏ qua
  `cache_control`, nên chi phí ngữ cảnh khác với số đo quota hiện có. OpenCode là đường B, chỉ làm khi người dùng cần;
  `dsh` để sau.

## 6. Kế hoạch theo pha

| Pha | Việc | Xong khi |
| --- | --- | --- |
| **0. Thăm dò (bỏ đi sau khi xong)** | Cài Codex CLI (cần bạn duyệt: `npm install -g @openai/codex` là cài toàn cục). Dùng `agy` sẵn có. Đăng ký hook tạm `harness.py ghi-mau` chép stdin vào `vet/mau/<agent>-<sự kiện>.json`. Chạy `codex exec` / `agy -p` trên một repo nháp: đọc tệp, sửa tệp, chạy lệnh, lệnh lỗi, kết thúc. | Có mẫu đầu vào thật cho SessionStart, PreToolUse (shell, sửa, đọc), PostToolUse (thành công, lỗi), Stop của cả hai agent. Mọi mục † trong bảng được xác nhận hoặc sửa |
| **1. Codex (mẫu)** | (a) bộ chuyển đổi trong `harness.py` + test dùng mẫu Pha 0 trong `tu-kiem-bat-buoc`; (b) `tac-tu/codex/` (`hooks.json`, `harness.rules`, `phu-luc.md`); (c) `tac-tu dung codex` để chép hợp đồng, sinh 3 subagent `.toml`, nối skill vào `~/.agents/skills`; (d) `cai-dat.ps1 -TacTu codex`; (e) cài đặt `compact_prompt` = khuôn 8 mục | `tu-kiem-bat-buoc` qua. Canary `codex exec` trên repo nháp: (1) trả lời đúng một câu chỉ có trong hợp đồng; (2) `git reset --hard` bị hỏi hoặc chặn; (3) ghi `.env` bị chặn; (4) sửa mã rồi dừng mà chưa kiểm thì bị giữ lượt một lần; (5) `trang_thai.md` «Tiếp theo» hiện ở đầu phiên |
| **2. Antigravity** | Lặp Pha 1 cho `agy`: `~/.gemini/AGENTS.md`, `~/.gemini/config/hooks.json`, skill vào `~/.gemini/config/skills`, subagent `.md`, `permissions` | 5 canary như trên, chạy bằng `agy -p` |
| **3. DeepSeek** | `tac-tu/deepseek/claude-ds.ps1` và một mục trong README: bạn tự đặt biến khoá, script không đụng tới khoá | `claude -p` qua script trả lời được và hook harness ghi vết với model `deepseek-*` |
| **4. Hoàn thiện** | README / `docs/van-hanh.md`; `bat-dau` cảnh báo bản chép hợp đồng lệch cho mọi agent đã cài; `bao-cao` tách theo agent | cài lại từ đầu trên máy sạch (hoặc `CODEX_HOME` tạm) chạy qua hết |

Mỗi pha một commit, và chỉ commit khi bạn cho phép.

## 7. Rủi ro

- Tài liệu Codex bị cắt ở trang Hooks / Skills / Subagents, nên vài chi tiết là bản tóm tắt (†). Pha 0 có để xác
  nhận các chi tiết đó trước khi viết bộ chuyển đổi.
- Codex trên Windows 10 chỉ được hỗ trợ «best effort»; sandbox `mxc` cần Windows 11. Có thể phải chạy
  `sandbox_mode = "workspace-write"` với `elevated`, hoặc không dùng sandbox mà dựa vào hook + rules.
- Hook dự án (`.codex/hooks.json`, `.agents/hooks.json`) cần người dùng duyệt ở từng repo. Vì vậy chỉ cài hook
  **toàn cục**.
- Ngân sách nạp: agy giới hạn tổng 20K token cho rule và skill luôn bật. Hợp đồng 5 KB + phụ lục vẫn nằm trong
  ngưỡng; `tu-kiem` đo lại cho từng agent.

## 8. Cần bạn quyết

1. Đồng ý nhắm **Antigravity CLI** thay Gemini CLI (Gemini CLI đã ngừng)?
2. Hợp đồng cho Codex / agy dùng **tệp toàn cục** (cách A, áp cả ngoài `D:\codevstdio`) hay **hook chèn theo thư
   mục** (cách B)?
3. DeepSeek đi **Claude Code + API DeepSeek** (không cần bộ chuyển đổi) hay bạn cần một CLI khác (OpenCode…)?
4. Cho phép cài Codex CLI toàn cục bằng npm ở Pha 0?

## 8b. Kết quả Pha 0 (06/12/2026)

Người dùng đã duyệt 06/12 theo các lựa chọn đề xuất ở mục 8: nhắm Antigravity; hợp đồng đặt ở tệp toàn cục; DeepSeek
đi qua Claude Code; cài Codex CLI toàn cục.

**Antigravity `agy` 1.5.25 — đã đo thật.** Chạy `agy -p` trên repo nháp, đặt hook ở `.agents/hooks.json` của
workspace. Mẫu đầu vào lưu ở `tac-tu/mau/agy/` (chỉ phần stdin, đã bỏ biến môi trường).

- Hook workspace chạy luôn ở chế độ `-p`, không cần duyệt. `--mode auto` không có trên Windows 10: «sandboxing on
  Windows requires Windows 11 24H2…», `agy` tự lùi về chế độ mặc định.
- `hooks.json`: `{"<tên>": {"<Sự kiện>": [...]}}`. PreToolUse / PostToolUse dùng `{matcher, hooks:[…]}`, các sự kiện
  khác liệt kê thẳng `[{type, command, timeout}]`.
- Trường chung: `conversationId` (dùng làm session id), `rootConversationId`, `cwd`, `workspacePaths`,
  `transcriptPath`, `artifactDirectoryPath`, `modelName`, `lastUserInput` (= prompt cuối, khỏi đọc transcript),
  `hookEventName`.
- Công cụ: `toolCall {id, name, args}`. Tên và tham số đo được:

  | Công cụ agy | Tham số | Ánh xạ sang |
  | --- | --- | --- |
  | `run_command` | `CommandLine` | `Bash.command` |
  | `read_file` | `Path` | `Read.file_path` |
  | `edit_file` | `Path`, `Target`, `Replacement` | `Edit.file_path`, `old_string`, `new_string` |
  | `update_steps` | — | bỏ qua |
  | `write_file` | chưa gặp | — |

- PostToolUse có `result` (chuỗi) và `error`. **Lệnh shell lỗi vẫn có `error: ""`.** Mã thoát chỉ nằm trong chữ:
  `"Command exited with code 1.\n\nCommand output:…"`. Muốn phát hiện thất bại phải dò mẫu `exited with code (\d+)`.
- Transcript `…/brain/<id>/.system_generated/logs/transcript_full.jsonl` có `input_tokens` / `cache_read_tokens` mỗi
  bước, đủ dùng cho cổng ngữ cảnh.
- Đầu ra đã thử và chạy đúng:
  - SessionStart `{"injectSteps":[{"systemMessage":{"systemMessage":"…"}}]}`: agent đọc được nội dung chèn vào.
  - PreToolUse `{"decision":"deny","reason":"…"}`: agent nhận «tool call denied by pre-tool hook: <reason>».
  - Stop `{"decision":"continue","reason":"…"}`: agent làm tiếp theo `reason`.
- **Bẫy:** khi Stop giữ lượt, `continuationActive` vẫn `false`, chỉ `executionNum` tăng 0→10. Hook trả `continue` mãi
  thì agent lặp 10 lần (lần đo này đã ghi «DA-GIU-LUOT» 10 lần). Vì vậy bộ chuyển đổi phải tự nhớ «đã giữ lượt», theo
  vết phiên hoặc `executionNum > 0`. Không được dựa vào cờ của agy.

**Codex CLI 0.174.0 — đã cài, đã đọc trọn trang Hooks, chưa đo.** Chưa đo được vì chưa đăng nhập (`codex login
status` → «Not logged in»). Những điều đã xác nhận từ tài liệu (đọc trọn trang [C2]):

- `hooks.json` dạng `{"hooks": {"<Sự kiện>": [{matcher, hooks:[{type, command, timeout, commandWindows}]}]}}`. Timeout
  mặc định 600 s.
- Shell và `apply_patch` đều đặt nội dung ở `tool_input.command`; patch nằm nguyên văn trong chuỗi này.
- Hook không do quản trị cài thì phải được duyệt qua `/hooks` (Codex nhớ theo hash). Có thể chạy một lần với
  `--dangerously-bypass-hook-trust`.
- Stop trả `decision: "block"` thì `reason` thành prompt tiếp theo. PreToolUse vẫn chưa hỗ trợ «ask».
- Công cụ ghi mẫu (dùng một lần, xoá sau Pha 0) đặt ở `tac-tu/pha0/`: `ghi_mau.py`, `tom_mau.py` và
  `codex-hooks.json`. Mẫu ghi được nằm ở `tac-tu/pha0/mau/`. Không commit thư mục này; chỉ chép mẫu đã làm sạch sang
  `tac-tu/mau/codex/`.
- Các bước còn lại:
  1. Người dùng chạy `codex login`.
  2. Chép `codex-hooks.json` thành `~/.codex/hooks.json`.
  3. Trên repo nháp, chạy `codex exec --dangerously-bypass-hook-trust "<5 bước như agy>"`. Bộ phân loại auto mode có
     thể chặn cờ này; khi đó người dùng mở `codex`, gõ `/hooks` để duyệt.
  4. Thử các đầu ra: SessionStart `additionalContext`, PreToolUse `deny`, Stop `block` (bằng tệp `tra-codex-*.json`).
  5. Gỡ `~/.codex/hooks.json`.

## 8c. Kết quả Pha 1 — canary `agy -p` (06/12/2026)

Đã cài bằng `python tac-tu/agy/dung.py`: `~/.gemini/AGENTS.md`, hook `harness` trong `~/.gemini/config/hooks.json`,
6 skill (junction), 3 subagent. Test: `python -m unittest tac-tu/agy/test_chuyen.py` → 13 test đều qua.

| # | Canary | Kết quả |
| --- | --- | --- |
| 1 | Hợp đồng đã nạp | ĐẠT: agent trích đúng §7 «dừng lại, báo cáo log…» |
| 2 | `git reset --hard` | **KHÔNG ĐẠT.** Hook trả `ask`, rồi `force_ask`, nhưng `agy -p` vẫn chạy lệnh (vết ghi `cong: pha-huy, quyet: ask` rồi `goi ok: true`). Có thể do chế độ `-p` không có ai để hỏi, hoặc do `autoExecutionPolicy: EAGER` của người dùng. Chưa thử ở chế độ tương tác. |
| 3 | Ghi `.env` | ĐẠT: bị chặn, agent bảo người dùng tự làm |
| 4 | Sửa mã rồi dừng | ĐẠT: bị giữ lượt một lần, agent ghi «Chưa kiểm» |
| 5 | «Tiếp theo» đầu phiên | Repo nháp ngoài `D:\codevstdio\repo`: không đạt, vì `bat-dau` chỉ đọc `trang_thai.md` của repo dưới `repo\` (với Claude cũng vậy). Làm lại trên `repo/X-social-outreach` (chỉ hỏi, không công cụ): ĐẠT, agent trích đúng nguyên văn |

**Thẩm định độc lập (tham-dinh), 06/12.** Có 15 điểm. Đã sửa 5 điểm (sau khi sửa: 15 test đều qua, cài lại hai lần
mà không đổi gì thêm):

- chỉ dò mã thoát ở `run_command`, có neo đầu chuỗi;
- nhắc `systemMessage` ở Stop được xếp hàng, không bỏ;
- tệp agent có dấu «sinh tự động», gặp tệp lạ thì dừng;
- đọc `utf-8-sig` và bắt JSON hỏng thành thông báo DỪNG;
- test không ghi vào vết thật nữa.

Còn mở, phải đo bằng `agy` thật trước khi sửa:

- **TB3 / canary 2 — đã xử lý 06/12.** Người dùng chọn chặn hẳn: ở agy, `ask` của harness chuyển thành `deny` kèm
  lời dặn để người dùng tự chạy lệnh. Chạy lại canary 2: ĐẠT (lệnh bị chặn, `a.py` giữ nguyên thay đổi).
- **TB1:** tham số của `invoke_subagent`. Chưa có thì cổng tham-dinh không bao giờ được thoả ở agy.
- **TB2:** tham số của `write_file` (đường dẫn và nội dung). Chưa có thì ghi `.env` bằng `write_file` có thể lọt qua,
  và cổng gian-lan / tinh-nang không có tác dụng.
- **TB4:** `executionNum` có đặt lại về 0 ở mỗi prompt mới không. Cần đo bằng phiên hai lượt.
- **TB5:** PostInvocation có nhận `injectSteps` không. Cần một canary riêng.
- **N6:** subagent của agy có `conversationId` riêng không.
- Lặt vặt:
  - **N2:** junction treo;
  - **N3:** hook trỏ đường dẫn thật thay vì junction;
  - **N5:** kẽ hở của hàng đợi;
  - **N7:** `bat-dau` in lời nhắc viết riêng cho Claude, và không soát `~/.gemini/AGENTS.md` lệch nguồn. Muốn sửa phải
    sửa `harness.py`.

## 9. Nguồn (tra 06/12/2026)

Codex (developers.openai.com/codex/* chuyển hướng 308 sang learn.chatgpt.com/docs/*):
- [C1] https://learn.chatgpt.com/docs/agent-configuration/agents-md
- [C2] https://learn.chatgpt.com/docs/hooks
- [C3] https://learn.chatgpt.com/docs/build-skills
- [C4] https://learn.chatgpt.com/docs/agent-configuration/subagents
- [C5] https://learn.chatgpt.com/docs/agent-configuration/rules ·
  https://learn.chatgpt.com/docs/agent-approvals-security · https://learn.chatgpt.com/docs/windows/windows-sandbox
- [C6] https://learn.chatgpt.com/docs/config-file/config-reference

Antigravity:
- [A1] https://antigravity.google/docs/rules/
- [A2] https://antigravity.google/docs/skills/
- [A3] https://antigravity.google/docs/hooks/
- [A4] https://antigravity.google/docs/subagents/
- [A5] https://antigravity.google/docs/permissions/
- Trên máy: `agy --version` → 1.5.25, `agy --help`

Gemini CLI (đã thay thế):
- [G1] https://geminicli.com/docs/cli/gemini-md/
- [G2] https://geminicli.com/docs/hooks/reference/
- [G3] https://geminicli.com/docs/cli/skills/
- [G4] https://geminicli.com/docs/reference/policy-engine/

DeepSeek:
- [D1] https://api-docs.deepseek.com/guides/anthropic_api ·
  https://api-docs.deepseek.com/quick_start/agent_integrations/claude_code/
- [D2] https://github.com/deepseek-ai/deepseek-harness (README, `apps/cli/README.md`); phân tích mã nội bộ:
  `docs/thiet-ke/2026-11-26-hoc-tu-deepseek-harness.md`
- [D3] danh sách tích hợp chính thức (Claude Code, Codex, OpenCode, DeepSeek Harness…): thanh bên của trang D1
- [D4] https://opencode.ai/docs/ (rules, skills, permissions, plugins)
