---
name: ghi-bai-hoc
description: Dùng khi vừa vấp rồi sửa được một lỗi, hook nhắc §13, hoặc người dùng bảo «ghi lại». Ghi đúng chỗ, đúng khuôn ngay khi xong việc thay vì đợi cuối phiên.
---

Ghi ngay khi xong việc đáng ghi — ngữ cảnh có thể mất bất cứ lúc nào.

## Lệnh

- Dựng lại chỉ mục nhật ký sau khi thêm tệp, đọc dòng cảnh báo trùng mã:
  `python ~/.claude/harness/harness.py chi-muc <thư mục nhật ký> <tệp chỉ mục> --ghi-de`
- Kiểm mã mục trùng bằng chỉ mục trước khi đặt (phiên khác có thể đang ghi).

## Ghi khi nào, ghi vào đâu

- **Ghi khi:** vấp lỗi rồi sửa được (ghi chỗ mất thời gian, không phải chỗ làm được việc) · người dùng bảo ghi (ghi,
  không hỏi lại) · gặp lại lỗi đã có (mở mục cũ, thêm dấu hiệu nhận biết hoặc nâng mức cảnh báo, không tạo mục mới).
- **Không ghi:** việc chạy trơn · điều mã, `git log`, `AGENTS.md` đã tự nói · điều chỉ đúng trong phiên này.
- Thuộc một dự án → `<repo>/AGENTS.md`; quá dài → `docs/knowledge/` + một dòng trỏ ở `AGENTS.md`.
- Diễn biến phiên → `docs/knowledge/nhat_ky/<YYYY-MM-DD>.md` (chỉ thêm, trần 200 dòng/tệp; quá 20 tệp thì chuyển tệp
  cũ hơn 30 ngày sang `nhat_ky/luu/` sau khi rút phần còn dùng lên `AGENTS.md` / `docs/knowledge/`).
- Trạng thái «xong / còn» → **một** tệp `docs/knowledge/trang_thai.md` (ghi đè cuối phiên; con trỏ + tình trạng, không chép số liệu).
- Lỗi nằm ở **một skill** (skill chạy sai, thiếu bước, người dùng sửa cách skill làm) hoặc việc lặp lại đáng thành
  skill → một observation `open` trong `~/.claude/skill-observations/observation-log/` (khuôn: tệp `*-may-*.md` do
  hook ghi; trường đủ: `~/.claude/skills/task-observer/references/observation-log.md` «Frontmatter fields»). Người
  dùng duyệt tuần bằng `/task-observer` → skill trong repo harness được nâng cấp.
- Quyết định lâu dài → `docs/knowledge/quyet_dinh/<YYYY-MM-DD>-<chu-de>.md`, dòng đầu `Trạng thái: đề xuất | đã làm |
  bác bỏ — <lý do>`; mục Vấn đề · Quyết định · Phương án đã cân nhắc · Hệ quả.

## Đầu ra mong đợi

- Lỗi = triệu chứng → nguyên nhân → cách sửa → vì sao đúng → vì sao kiểm tra không bắt được → rào chắn đã thêm
  (test fail khi lỗi quay lại, hoặc cảm biến).
- Phiên = đã làm gì · đã chốt gì + phương án đã loại và vì sao · còn nợ gì.
- Cả hai kèm bằng chứng đo được (mã trả về, kích thước tệp, con số).
- Trong chat, mỗi lần ghi tri thức (`AGENTS.md`, `docs/knowledge/` trừ `nhat_ky/` và `trang_thai.md`): một dòng
  `Tri thức mới: <tệp> — <điều học được>`.

## Bẫy đã gặp

- Thiếu trường «phương án đã loại» → phiên sau đề xuất lại đúng cái đã bị loại.
- Phép thử bàn giao: người mở phiên mới, không có lịch sử chat, có hiểu mọi tham chiếu và kiểm được mọi khẳng định
  không? Bỏ «như đã bàn», «cách trên», «bản cũ», lời kể «đã thử X rồi Y» — viết lại thành sự thật hiện tại.

## Không làm

- Không tự sửa CLAUDE.md. Thang thăng cấp: lần đầu → nhật ký · gặp lại → một dòng bẫy trong `AGENTS.md` · ≥ 2 repo →
  **đề xuất** thêm vào CLAUDE.md · kiểm được bằng máy → **đề xuất** cảm biến / dây ngắt trong `harness.py` · lặp
  thành quy trình → đề xuất skill.
- Không giữ lỗi đã có bản vá vĩnh viễn trong mã: xoá khỏi tri thức, đó là lịch sử.
