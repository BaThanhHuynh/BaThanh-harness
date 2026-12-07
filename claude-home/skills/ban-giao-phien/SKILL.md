---
name: ban-giao-phien
description: Dùng khi phiên quá 60 lượt gọi hoặc ngữ cảnh gần 170K token, hoặc người dùng nói «bàn giao», «mở phiên mới». Ghi đè trang_thai.md (hook tự chèn «Tiếp theo» vào phiên mới) thay vì kéo dài phiên.
---

## Lệnh

1. Ghi đè `docs/knowledge/trang_thai.md` — đây là bản bàn giao duy nhất bắt buộc: mục nào xong, mục nào còn, con trỏ tới
   tệp liên quan; mục «Tiếp theo» rõ ràng.
   Mỗi việc trong «Tiếp theo» (≤ 8 dòng — hook chỉ chèn 8 dòng đầu): việc · `tệp:dòng` cần mở trước · lệnh kiểm khi xong.
   Ví dụ: `- Sửa làm tròn VAT ở src/thue.py:88 · kiểm: pytest tests/test_thue.py -k vat`. Phiên mới đọc đúng chỗ thay vì
   dò lại cả repo — phần tốn nhất khi mở phiên mới.
   Thêm mục «Đã chốt» (≤ 5 dòng): quyết định + phương án đã loại, để phiên sau và brief subagent trỏ tới thay vì kể lại.
2. Chỉ khi có quyết định / phương án đã loại / nợ kỹ thuật đáng giữ lâu hơn một lần bàn giao: nối vào
   `docs/knowledge/nhat_ky/<YYYY-MM-DD>.md` (đã làm gì · đã chốt gì + phương án đã loại · còn nợ gì), rồi dựng lại chỉ mục,
   đọc dòng cảnh báo trùng mã:
   `python ~/.claude/harness/harness.py chi-muc <thư mục nhật ký> <tệp chỉ mục> --ghi-de`
   (Sinh bảng «mã mục → tệp, dòng» từ tiêu đề `### N.13 ...`; tệp chỉ mục viết tay thì không có `--ghi-de` sẽ bị từ chối
   ghi đè.) Việc lặt vặt đã có trong `git log` thì bỏ qua bước này.
3. Báo người dùng: mở phiên mới ở repo đó, gõ «tiếp» là đủ — hook SessionStart tự chèn «Tiếp theo», không cần câu lệnh
   dán sẵn.

## Đầu ra mong đợi

- Người mở phiên mới, không có lịch sử chat, hiểu mọi tham chiếu và kiểm được mọi khẳng định.
- Người dùng từ chối phiên mới → vẫn bàn giao xong rồi dừng. Việc mới thì phiên mới.

## Bẫy đã gặp

- Chi phí ≈ số lượt gọi × ngữ cảnh mỗi lượt: phiên dài tốn dần, đừng chờ hết ngữ cảnh mới ghi.
- Viết «như đã bàn», «cách trên», «bản cũ» trong bàn giao → phiên sau không hiểu.

## Không làm

- Không chép số liệu vào `trang_thai.md` (chỉ con trỏ và tình trạng); quá 6 KB thì hook cảnh báo.
- Không bắt đầu việc mới trong phiên đã vượt trần.
