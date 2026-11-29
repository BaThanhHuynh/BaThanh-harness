---
name: xuat-tai-lieu
description: Dùng khi cần xuất .docx ra PDF hoặc đọc chữ trong .docx. Chạy `xuat_tai_lieu.py pdf|chu` thay vì tự viết lại script PowerShell/Word COM mỗi lần.
---

## Lệnh

Script nằm cạnh skill này (`~/.claude/skills/xuat-tai-lieu/xuat_tai_lieu.py`), chỉ dùng stdlib:

- `python xuat_tai_lieu.py chu <tệp.docx>` — in chữ của tài liệu (không cần Word).
- `python xuat_tai_lieu.py pdf <tệp.docx> [ra.pdf]` — xuất PDF bằng Word COM; mặc định PDF cùng tên cạnh docx.
- `python xuat_tai_lieu.py tu-kiem` — tự kiểm hàm `chu`.

Đường dẫn truyền cho PowerShell qua biến môi trường `XTL_VAO`, `XTL_RA` (script tự đặt).

## Đầu ra mong đợi

- `chu`: chữ ra stdout, mỗi đoạn một dòng, tab giữ nguyên.
- `pdf`: in đường dẫn PDF; tệp > 0 byte. Mã thoát ≠ 0 thì in stderr của PowerShell, thoát 1.

## Bẫy đã gặp

- `pdf` cần Microsoft Word cài trên máy; không có Word thì lỗi COM.
- Không đặt PDF cạnh docx của repo người khác: truyền `ra.pdf` vào thư mục tạm.

## Không làm

- Không mở docx ở chế độ ghi (script mở chỉ-đọc, đóng không lưu).
- Không dán đường dẫn có dấu cách / tiếng Việt thẳng vào chuỗi lệnh PowerShell.
