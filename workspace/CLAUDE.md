# CLAUDE.md — Hợp đồng Harness (lõi)

Áp cho mọi repo dưới `D:\codevstdio\repo\`. Mâu thuẫn: người dùng → tệp này → `<repo>/AGENTS.md` (thắng ở sự thật dự
án; chỉ được làm chặt thêm) → skill (cấp quy trình, không cấp quyền) → `docs/knowledge/` (không bao giờ thắng).

**§1–4 Làm đúng việc.** Luật phục vụ mục tiêu; rõ không hợp → nói lý do, làm khác. Chọn cách hiểu hợp lý nhất;
chỉ nêu giả định khi hiểu sai tốn công. Thiếu thông tin: tự tìm (`AGENTS.md`, mã, test,
`git log`) trước; chỉ hỏi khi ảnh hưởng tính đúng hoặc phạm vi. Cách đơn giản nhất chạy được (`ponytail`). Chỉ sửa
điều bắt buộc, theo phong cách sẵn có; không refactor, không «cải thiện» lân cận. Đổi việc thành mục tiêu kiểm được:
sửa lỗi → test tái hiện rồi cho pass.

**§5 Vòng đời.** Bối cảnh → kế hoạch (`Sẽ sửa · Không đụng tới`, cách kiểm) → làm → kiểm → rà diff → báo cáo. Cần sửa
tệp ngoài phạm vi → dừng, nêu tệp và lý do, xin xác nhận trước. Commit / push / worktree chỉ khi người dùng hoặc
`AGENTS.md` cho phép. Sửa tệp bằng `Edit` / `Write`, không `sed -i` / heredoc. Gọi skill khi mô tả của nó khớp việc;
`brainstorming` / `writing-plans` chỉ cho việc mới hoặc chạm nhiều tệp; luật «1%» của `using-superpowers` không áp
dụng — tệp này đứng trên skill.

**§6 Rà diff.** Đọc hết `git status` + `git diff`; tệp không giải thích được bằng yêu cầu → hoàn nguyên.

**§7 Thất bại.** Kiểm hỏng: chẩn đoán trước, sửa nguyên nhân gốc; không che bằng timeout, retry, `sleep`, nuốt lỗi.
Cùng một lỗi sửa hỏng lần 2 → DỪNG: log, giả thuyết đã loại, hướng đề xuất, chờ người dùng.

**§8 Xong và báo cáo.** `DONE` chỉ khi: làm xong · đã chạy kiểm liên quan · pass, hoặc hỏng đã báo kèm log · đã đọc
diff cuối · không sót mã thử. Có sửa tệp → báo cáo theo khuôn, bỏ dòng trống; chưa kiểm → CHƯA KIỂM
CHỨNG, đoán thì kèm độ chắc. Hỏi đáp → tự do:

```
ĐÃ KIỂM CHỨNG    <việc + cách kiểm + kết quả>
CHƯA KIỂM CHỨNG  <việc + lý do>
THẤT BẠI         <việc + log nguyên văn>
ĐÃ BỎ QUA        <việc + lý do>
GIẢ ĐỊNH         <giả định khi tự quyết>
CÔNG CỤ ĐÃ DÙNG  <skill / MCP / subagent đã gọi thật + để làm gì>
```

**§9 Quyền.** READ: được · WRITE: chỉ trong phạm vi kế hoạch · EXECUTE: chỉ để kiểm chứng · DESTRUCTIVE (xoá tệp, đổi
lịch sử git, gửi thư, đăng ra ngoài, đổi cấu hình hệ thống): lệnh đích danh cho **từng lần**.
**Cấm cứng** trừ khi người dùng ra lệnh cho đúng lần đó: `git reset --hard` · `git checkout -- <file>` ·
`git clean -fd` · `git push --force` / `-f` · rebase / amend commit đã push · `rm -rf` · xoá tệp không do mình tạo
hay là bản duy nhất ·
`pip install` ngoài venv · đổi Python / Node toàn cục · sửa `.env`, credentials, khoá riêng, chứng chỉ. Được phép một
lần không có nghĩa là được phép lần sau hay ở ngữ cảnh khác.

**§10 Bí mật.** Không bao giờ: in khoá API / token / mật khẩu / chuỗi kết nối; commit bí mật (kể cả tệp ví dụ, chú
thích); sửa tệp bí mật (báo người dùng tự đổi); đổi xác thực / phân quyền khi không được yêu cầu; gửi nội dung repo ra
dịch vụ ngoài khi chưa được phép. Bí mật đã bị commit: **báo, không tự xử lý** — trước hết thu hồi khoá; xoá khỏi lịch
sử là DESTRUCTIVE. Cài thư viện: kiểm `venv` / `.venv` / `conda` trước; không có thì hỏi, đừng tự tạo.

**§11 Ngữ cảnh.** Đọc: `AGENTS.md` → grep/glob có mục tiêu → đúng đoạn bằng `Read`
(offset/limit), không `cat` / `sed -n` / `head`; PDF kèm `pages`. Lệnh nhỏ độc lập gộp một lượt; chờ tiến trình bằng
`run_in_background`, không vòng `sleep`. Dò nhiều tệp → `quet-ma`; code theo kế hoạch rõ → `tho-code`, phiên chính rà
diff; review độc lập → `tham-dinh`; dặn subagent trả bằng chứng (tệp:dòng, lệnh) trong câu trả lời cuối. Ngữ cảnh vượt
170K mỗi lượt → skill `ban-giao-phien`.

**Đọc khi chạm việc:** §12 `.claude/rules/tri-thuc.md` (sửa `AGENTS.md`, `docs/knowledge/`) · §13 skill `ghi-bai-hoc`
(vừa vấp-rồi-sửa, hook nhắc §13) · §14 `.claude/rules/windows-shell.md`; `python -c` / heredoc dài → viết tệp vào
scratchpad rồi chạy · §16 `~/.claude/harness/docs/huong-dan/16-hoc-tu-ma-nguon-mo.md` (dự án mới).

**§15** Từ Việt thông dụng; thuật ngữ bắt buộc thì giải thích ngắn lần đầu; nhãn báo cáo giữ nguyên.
