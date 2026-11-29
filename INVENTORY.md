# INVENTORY — những gì harness đang có

> Sinh tự động bởi `python ~/.claude/harness/harness.py quet` lúc 2026-11-30T00:44:10. **Đừng sửa tay.**
> Dùng để TRA CỨU «tổng thể có gì». Chọn công cụ theo loại việc: `DINH-TUYEN.md`.
> Tên để gọi luôn lấy từ danh sách của phiên hiện tại — skill của plugin «tắt» không gọi được.

| Nguồn | Trạng thái | Skill | Lệnh | Agent |
| --- | --- | ---: | ---: | ---: |
| caveman@caveman c72984e4392c | tắt | 20 | 5 | 3 |
| claude-mem@thedotmack 17.0.2 | tắt | 30 | 0 | 0 |
| mattpocock-skills@claude-plugins-official 1.3.1 | tắt | 0 | 0 | 0 |
| ponytail@ponytail 4.9.0 | bật | 6 | 0 | 0 |
| superpowers@claude-plugins-official 7.0.2 | bật | 15 | 0 | 0 |
| ~/.claude (người dùng) | bật | 5 | 0 | 3 |

**Tổng: 87 mục.**

## ponytail@ponytail 4.9.0 — bật

### Skill (6)

- `ponytail:ponytail` — Forces the laziest solution that actually works, simplest, shortest, most minimal. Channels a senior dev who has seen everything: question whether the task need
- `ponytail:ponytail-audit` — Whole-repo audit for over-engineering. Like ponytail-review, but scans the entire codebase instead of a diff: a ranked list of what to delete, simplify, or repl
- `ponytail:ponytail-debt` — Harvest every `ponytail:` comment in the codebase into a debt ledger, so the deliberate shortcuts and deferrals ponytail leaves behind get tracked instead of ro
- `ponytail:ponytail-gain` — Show ponytail's measured impact as a compact scoreboard: less code, less cost, more speed, from the benchmark medians. One-shot display, not a persistent mode, 
- `ponytail:ponytail-help` — Quick-reference card for all ponytail modes, skills, and commands. One-shot display, not a persistent mode. Trigger: /ponytail-help, "ponytail help", "what pony
- `ponytail:ponytail-review` — Code review focused exclusively on over-engineering. Finds what to delete: reinvented standard library, unneeded dependencies, speculative abstractions, dead fl

## superpowers@claude-plugins-official 7.0.2 — bật

### Skill (15)

- `superpowers:brainstorming` — You MUST use this before any creative work - creating features, building components, adding functionality, modifying behavior, or planning anything new, in soft
- `superpowers:diagnosing-superpowers` — Use when a superpowers session went wrong and your human partner wants to know why — repeated work, ignored plans, stumbles, poor results, a skill that didn't f
- `superpowers:dispatching-parallel-agents` — Use when facing 2+ independent tasks that can be worked on without shared state or sequential dependencies
- `superpowers:executing-plans` — Use when executing an implementation plan in the current session as the implementer yourself — your human partner chose inline execution, or no subagent tool is
- `superpowers:finishing-a-development-branch` — Use when implementation is complete, all tests pass, and you need to decide how to integrate the work
- `superpowers:receiving-code-review` — Use when receiving code review feedback, before implementing suggestions, especially if feedback seems unclear or technically questionable - requires technical 
- `superpowers:requesting-code-review` — Use when completing tasks, implementing major features, or before merging to verify work meets requirements
- `superpowers:subagent-driven-development` — Use when executing implementation plans with independent tasks in the current session
- `superpowers:systematic-debugging` — Use when encountering any bug, test failure, or unexpected behavior, before proposing fixes
- `superpowers:test-driven-development` — Use when implementing any feature or bugfix, before writing implementation code
- `superpowers:using-git-worktrees` — Use when starting feature work that needs isolation from current workspace or before executing implementation plans - ensures an isolated workspace exists via n
- `superpowers:using-superpowers` — Use when starting any conversation - establishes how to find and use skills, requiring skill invocation before ANY response including clarifying questions
- `superpowers:verification-before-completion` — Use when about to claim work is complete, fixed, or passing, before committing or creating PRs - requires running verification commands and confirming output be
- `superpowers:writing-plans` — Use when you have a spec or requirements for a multi-step task, before touching code
- `superpowers:writing-skills` — Use when creating new skills, editing existing skills, or verifying skills work before deployment

## ~/.claude (người dùng) — bật

### Skill (5)

- `ban-giao-phien` — Dùng khi phiên quá 60 lượt gọi hoặc ngữ cảnh gần 170K token, hoặc người dùng nói «bàn giao», «mở phiên mới». Ghi nhật ký + trang_thai.md rồi đưa câu lệnh dán sẵ
- `find-skills` — Dùng khi việc đang làm cần một năng lực chuyên biệt chưa có skill, người dùng hỏi «có skill nào cho X», hoặc bắt đầu dự án mới cần chọn skill. Tra kho trên máy 
- `ghi-bai-hoc` — Dùng khi vừa vấp rồi sửa được một lỗi, hook nhắc §13, hoặc người dùng bảo «ghi lại». Ghi đúng chỗ, đúng khuôn ngay khi xong việc thay vì đợi cuối phiên.
- `task-observer` — Monitors task execution for skill improvement opportunities: logs patterns, user corrections and methodology worth preserving to the workspace, turns them into 
- `xuat-tai-lieu` — Dùng khi cần xuất .docx ra PDF hoặc đọc chữ trong .docx. Chạy `xuat_tai_lieu.py pdf|chu` thay vì tự viết lại script PowerShell/Word COM mỗi lần.

### Agent (3)

- `quet-ma` — Đọc, tìm, quét codebase / log / tài liệu để rút một kết luận — chỉ đọc, chạy Haiku. Dùng khi việc dò cần nhiều lượt Read/Grep/Bash; phiên chính chỉ nhận kết luậ
- `tham-dinh` — Thẩm định độc lập — review diff, soi kế hoạch, tìm nguyên nhân gốc lỗi nhiều tầng — chỉ đọc, chạy Opus. Dùng khi cần mắt thứ hai không mang định kiến của phiên 
- `tho-code` — Viết / sửa mã theo kế hoạch đã rõ, viết test, vẽ hình (matplotlib, TikZ), thao tác tệp, sinh tệp dài máy móc (bảng, dữ liệu, LaTeX) — chạy Sonnet. Brief phải nê
