---
name: ban-giao-phien
description: Dùng khi phiên quá 60 lượt gọi hoặc ngữ cảnh gần 170K token, hoặc người dùng nói «bàn giao», «mở phiên mới». Ghi nhật ký + trang_thai.md rồi đưa câu lệnh dán sẵn thay vì kéo dài phiên.
---

## Lệnh

1. Nối vào `docs/knowledge/nhat_ky/<YYYY-MM-DD>.md`: đã làm gì · đã chốt gì + phương án đã loại · còn nợ gì.
2. Ghi đè `docs/knowledge/trang_thai.md`: mục nào xong, mục nào còn, con trỏ tới tệp liên quan; mục «Tiếp theo» rõ ràng.
   Mỗi việc trong «Tiếp theo» (≤ 8 dòng — hook chỉ chèn 8 dòng đầu): việc · `tệp:dòng` cần mở trước · lệnh kiểm khi xong.
   Ví dụ: `- Sửa làm tròn VAT ở src/thue.py:88 · kiểm: pytest tests/test_thue.py -k vat`. Phiên mới đọc đúng chỗ thay vì
   dò lại cả repo — phần tốn nhất khi mở phiên mới.
   Thêm mục «Đã chốt» (≤ 5 dòng): quyết định + phương án đã loại, để phiên sau và brief subagent trỏ tới thay vì kể lại.
3. Dựng lại chỉ mục nhật ký, đọc dòng cảnh báo trùng mã:
   `python ~/.claude/harness/harness.py chi-muc <thư mục nhật ký> <tệp chỉ mục> --ghi-de`
   (Sinh bảng «mã mục → tệp, dòng» từ tiêu đề `### N.13 ...`; chỉ trỏ chỗ, không chép nội dung. Tệp chỉ mục viết tay
   thì không có `--ghi-de` sẽ bị từ chối ghi đè.)
4. Đề nghị phiên mới kèm câu lệnh dán sẵn (nêu repo, đọc `trang_thai.md`, việc tiếp theo).

## Đầu ra mong đợi

- Người mở phiên mới, không có lịch sử chat, hiểu mọi tham chiếu và kiểm được mọi khẳng định.
- Người dùng từ chối phiên mới → vẫn bàn giao xong rồi dừng. Việc mới thì phiên mới.

## Bẫy đã gặp

- Chi phí ≈ số lượt gọi × ngữ cảnh mỗi lượt: phiên dài tốn dần, đừng chờ hết ngữ cảnh mới ghi.
- Viết «như đã bàn», «cách trên», «bản cũ» trong bàn giao → phiên sau không hiểu.

## Không làm

- Không chép số liệu vào `trang_thai.md` (chỉ con trỏ và tình trạng).
- Không bắt đầu việc mới trong phiên đã vượt trần.
