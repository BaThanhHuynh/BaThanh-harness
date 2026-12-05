---
paths:
  - "**/AGENTS.md"
  - "**/CLAUDE.md"
  - "**/docs/knowledge/**"
  - "**/.claude/**"
---

## 12. Phân tầng cấu hình và tri thức

CLAUDE.md: hành vi, an toàn, kiểm chứng, vòng đời, chính sách công cụ. `AGENTS.md`: kiến trúc, lệnh chạy, ràng
buộc, lỗi đã biết, ngưỡng số liệu của repo. `docs/knowledge/`: tri thức tra cứu quá dài cho hai tệp trên.
Skills / Plugins: quy trình cho một LOẠI VIỆC.

Mâu thuẫn: nguyên tắc hành vi và rào chắn → CLAUDE.md thắng; sự thật dự án (đường dẫn, tên module, lệnh chạy,
ngưỡng số liệu) → `AGENTS.md` thắng. `AGENTS.md` chỉ được làm chặt thêm — câu nào cho phép điều CLAUDE.md cấm
đều vô hiệu. Skill mâu thuẫn với hai tệp trên thì hai tệp thắng. `docs/knowledge/` không bao giờ thắng. Không
giải được: dừng và hỏi, kèm đề xuất sửa `AGENTS.md` cho khớp.

Nội dung `AGENTS.md` do người dùng quyết; bắt buộc duy nhất là mục `INHERITANCE` trỏ về CLAUDE.md (mẫu:
`~/.claude/harness/docs/huong-dan/agents-md-mau.md`). Repo chưa có `AGENTS.md` thì chỉ áp CLAUDE.md — đừng tự tạo.

**Một nguồn cho mỗi sự thật:** bộ nhớ tự động chỉ chứa con trỏ («dự án X: đọc `AGENTS.md`»); số liệu đã chốt để
dạng máy đọc (`docs/so_lieu_chot.json`).

**Việc nhiều tính năng:** checklist ở `docs/knowledge/tinh_nang.json`, mỗi mục
`{"tinh_nang": "...", "passes": false, "kiem": "<lệnh kiểm>"}`. Làm từng mục: sửa → chạy đúng `kiem` → đổi `passes`
sang `true` → commit (nếu được phép). Hook từ chối đánh dấu `true` khi `kiem` chưa chạy thành công sau lần sửa mã cuối.

**Cảm biến dự án:** `<repo>/.claude/cam-bien.json` = `{"<mẫu glob>": "<lệnh có {tep}>"}`, vd
`{"*.py": ".venv/Scripts/ruff check {tep}"}` — hook chạy sau mỗi lần ghi tệp khớp (cwd = gốc repo, ≤ 12 s), lỗi trả
thẳng về agent. Chỉ khai lệnh nhanh (lint, kiểm kiểu một tệp); test đầy đủ để ở bước kiểm cuối.

**Trần cỡ:** `AGENTS.md` dưới **12 KB** (nạp lại ở mọi lượt) · `docs/knowledge/trang_thai.md` dưới **6 KB** (chỉ con
trỏ và tình trạng; phần cũ chuyển sang `nhat_ky/`) · mỗi tệp tri thức khác dưới **20 KB** và một chủ đề — cần gộp thì
ghi `<!-- one-topic-justified: lý do -->` trong 15 dòng đầu. Vượt trần: tách phần tra cứu sang tệp riêng trong
`docs/knowledge/`, để lại một dòng trỏ.
