# INVENTORY — những gì harness đang có

> Sinh tự động bởi `python ~/.claude/harness/harness.py quet` lúc 2026-11-30T02:06:34. **Đừng sửa tay.**
> Dùng để TRA CỨU «tổng thể có gì». Chọn công cụ theo loại việc: `dinh-tuyen.md`.
> Tên để gọi luôn lấy từ danh sách của phiên hiện tại — skill của plugin «tắt» không gọi được.

| Nguồn | Trạng thái | Skill | Lệnh | Agent |
| --- | --- | ---: | ---: | ---: |
| caveman@caveman c72984e4392c | tắt | 20 | 5 | 3 |
| claude-mem@thedotmack 17.0.2 | tắt | 30 | 0 | 0 |
| mattpocock-skills@claude-plugins-official 1.3.1 | tắt | 0 | 0 | 0 |
| ponytail@ponytail 4.9.0 | tắt | 6 | 0 | 0 |
| pyright-lsp@claude-plugins-official 1.0.0 | tắt | 0 | 0 | 0 |
| superpowers@claude-plugins-official 7.0.2 | tắt | 15 | 0 | 0 |
| ~/.claude (người dùng) | bật | 17 | 0 | 3 |

**Tổng: 99 mục.**

## ~/.claude (người dùng) — bật

### Skill (17)

- `ban-giao-phien` — Dùng khi phiên quá 60 lượt gọi hoặc ngữ cảnh gần 170K token, hoặc người dùng nói «bàn giao», «mở phiên mới». Ghi nhật ký + trang_thai.md rồi đưa câu lệnh dán sẵ
- `brainstorming` — You MUST use this before any creative work - creating features, building components, adding functionality, modifying behavior, or planning anything new, in soft
- `executing-plans` — Use when executing an implementation plan in the current session as the implementer yourself — your human partner chose inline execution, or no subagent tool is
- `find-skills` — Dùng khi việc đang làm cần một năng lực chuyên biệt chưa có skill, người dùng hỏi «có skill nào cho X», hoặc bắt đầu dự án mới cần chọn skill. Tra kho trên máy 
- `finishing-a-development-branch` — Use when implementation is complete, all tests pass, and you need to decide how to integrate the work
- `ghi-bai-hoc` — Dùng khi vừa vấp rồi sửa được một lỗi, hook nhắc §13, hoặc người dùng bảo «ghi lại». Ghi đúng chỗ, đúng khuôn ngay khi xong việc thay vì đợi cuối phiên.
- `ponytail` — Forces the laziest solution that actually works, simplest, shortest, most minimal. Channels a senior dev who has seen everything: question whether the task need
- `ponytail-review` — Code review focused exclusively on over-engineering. Finds what to delete: reinvented standard library, unneeded dependencies, speculative abstractions, dead fl
- `receiving-code-review` — Use when receiving code review feedback, before implementing suggestions, especially if feedback seems unclear or technically questionable - requires technical 
- `requesting-code-review` — Use when completing tasks, implementing major features, or before merging to verify work meets requirements
- `subagent-driven-development` — Use when executing implementation plans with independent tasks in the current session
- `systematic-debugging` — Use when encountering any bug, test failure, or unexpected behavior, before proposing fixes
- `task-observer` — Monitors task execution for skill improvement opportunities: logs patterns, user corrections and methodology worth preserving to the workspace, turns them into 
- `test-driven-development` — Use when implementing any feature or bugfix, before writing implementation code
- `verification-before-completion` — Use when about to claim work is complete, fixed, or passing, before committing or creating PRs - requires running verification commands and confirming output be
- `writing-plans` — Use when you have a spec or requirements for a multi-step task, before touching code
- `xuat-tai-lieu` — Dùng khi cần xuất .docx ra PDF hoặc đọc chữ trong .docx. Chạy `xuat_tai_lieu.py pdf|chu` thay vì tự viết lại script PowerShell/Word COM mỗi lần.

### Agent (3)

- `quet-ma` — Đọc, tìm, quét codebase / log / tài liệu để rút một kết luận — chỉ đọc, chạy Haiku. Dùng khi việc dò cần nhiều lượt Read/Grep/Bash; phiên chính chỉ nhận kết luậ
- `tham-dinh` — Thẩm định độc lập — review diff, soi kế hoạch, tìm nguyên nhân gốc lỗi nhiều tầng — chỉ đọc, chạy Opus. Dùng khi cần mắt thứ hai không mang định kiến của phiên 
- `tho-code` — Viết / sửa mã theo kế hoạch đã rõ, viết test, vẽ hình (matplotlib, TikZ), thao tác tệp, sinh tệp dài máy móc (bảng, dữ liệu, LaTeX) — chạy Sonnet. Brief phải nê
