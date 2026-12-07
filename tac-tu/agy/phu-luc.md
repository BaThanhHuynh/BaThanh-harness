## Phụ lục cho Antigravity (agy)

Hợp đồng trên viết theo tên công cụ của Claude Code; ở agy đọc theo bảng sau:

- `Edit` / `Write` → `edit_file` / `write_file`; `Read` (offset/limit) → `read_file`; Bash / PowerShell → `run_command`.
- `run_in_background` → `run_command` với `WaitMsBeforeAsync` nhỏ, rồi đọc lại output; không vòng `sleep`.
- Subagent `quet-ma` · `tho-code` · `tham-dinh` → gọi bằng `invoke_subagent` cùng tên.
- Skill (`ban-giao-phien`, `ghi-bai-hoc`…) → gọi bằng `/<tên>` hoặc theo mô tả của skill.
- Rule `.claude/rules/*.md` không tự nạp ở agy: chạm việc thuộc §12 / §14 thì tự `read_file` tệp đó trước.
- Hook harness chạy ở agy: lệnh phá huỷ bị hỏi / chặn, sửa mã rồi dừng mà chưa kiểm thì bị giữ lượt một lần.
