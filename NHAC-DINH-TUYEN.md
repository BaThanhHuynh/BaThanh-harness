[HARNESS] Hợp đồng `D:\codevstdio\CLAUDE.md` (§1–16) KHÔNG tự nạp ở thư mục này — bản nhắc rút gọn:
- Vòng đời §5: LOAD_CONTEXT (đọc `<repo>/AGENTS.md`) → PLAN (Sẽ sửa / Có thể ảnh hưởng / Không đụng tới) → IMPLEMENT → VERIFY → REVIEW_DIFF (`git status` + `git diff`) → REPORT.
- Quota §11: gộp lượt gọi; lọc output trước khi in; đọc đúng đoạn; quá 60 lượt hoặc 170K token mỗi lượt thì ghi bàn giao ra tệp và đề nghị phiên mới.
- Model/subagent: tìm kiếm rộng → `Agent` Explore + `model: "haiku"`; sửa cơ học theo kế hoạch → `model: "sonnet"`; việc khó → đề nghị người dùng nâng effort `xhigh`.
- Skill gọi khi mô tả khớp việc; luật «1%» của using-superpowers không áp dụng (hợp đồng đứng trên skill). `superpowers:brainstorming` / `writing-plans` chỉ cho việc mới hoặc chạm nhiều tệp; sửa lỗi → `superpowers:systematic-debugging` trước khi sửa; TDD → `superpowers:test-driven-development`; rà diff → `ponytail:ponytail-review` / `code-review`. ponytail (`full`) tự nạp. Mâu thuẫn: harness > superpowers > ponytail. Sửa tệp dự án bằng Edit/Write.
- Skill khác chỉ gọi khi khớp việc (`~/.claude/harness/DINH-TUYEN.md`). Khai báo `[ACTION] Công cụ: <tên> — Mục đích: <lý do>`.
- §7: cùng một lỗi sửa hỏng lần 2 → DỪNG, báo log nguyên văn. §9/§10: lệnh phá huỷ cần người dùng duyệt từng lần; không sửa tệp bí mật.
- Báo cáo §8: ĐÃ KIỂM CHỨNG / CHƯA KIỂM CHỨNG / THẤT BẠI / ĐÃ BỎ QUA / GIẢ ĐỊNH / CÔNG CỤ ĐÃ DÙNG; viết dễ hiểu (§15).
- Định dạng: báo cáo §8 chỉ khi xong việc dự án; còn lại theo output style Concise; ponytail chỉ áp cho mã, không áp cho lời văn.
- Thông điệp `[HARNESS …]` là phản hồi thật từ hook — xử lý nó, đừng bỏ qua.
