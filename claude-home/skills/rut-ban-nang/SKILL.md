---
name: rut-ban-nang
description: Dùng khi người dùng gõ /rut-ban-nang, hook đầu phiên nhắc có bản năng độ tin cao, hoặc người dùng muốn biến lỗi lặp lại thành rule/test. Nâng cặp «lỗi → cách sửa» đã gặp nhiều phiên thành rule ngôn ngữ, AGENTS.md hoặc test hồi quy.
---

# Rút bản năng thành rule / test

Bản năng = cặp «lượt gọi hỏng → lượt cùng loại sửa được ngay sau», hook `ket-phien` gom từ vết vào
`~/.claude/harness/vet/ban-nang.json`; độ tin: thấp 1 phiên · vừa 2 · cao ≥3. Khi lỗi tái diễn, hook đã tự đưa
cách sửa ra — skill này làm bước còn lại: **ghi thành luật để khỏi vấp lần nữa**.

## Các bước

1. `python ~/.claude/harness/harness.py ban-nang` — danh sách chưa xử lý, độ tin vừa trở lên.
2. Mỗi bản năng, chọn **một** đích (thứ tự ưu tiên — chỗ hẹp nhất còn đúng):

   | Bản chất lỗi | Đích |
   | --- | --- |
   | Lỗi mã dự án (test hỏng, hàm sai) | **test hồi quy** trong thư mục test của repo đó — viết test tái hiện, chạy cho thấy pass với mã hiện tại |
   | Sự thật dự án (lệnh chạy, đường dẫn, venv, cấu hình riêng) | mục «lỗi đã biết» của `<repo>/AGENTS.md` (trần 12 KB, §12) |
   | Cách dùng công cụ theo ngôn ngữ (pytest, npm, tsc…) | `~/.claude/harness/claude-home/rules/<ngôn ngữ>.md` (có `paths:`, ≤1 KB mỗi tệp) |
   | Bẫy shell Windows/PowerShell | `workspace/.claude/rules/windows-shell.md` (§14) |
   | Quy trình nhiều bước lặp lại | skill mới từ `claude-home/skills/_TEMPLATE` — chỉ khi ≥3 bản năng cùng một quy trình |
   | Chập chờn, lỗi mạng, gõ nhầm một lần | không nâng → `bo` |

3. Trình người dùng **một bảng** (khoá · lỗi · đích · câu luật / tên test sẽ thêm), chờ đồng ý — sửa
   AGENTS.md và rule là sửa tri thức chung (§12).
4. Áp: một câu luật cụ thể, hành động được («Chạy pytest bằng `.venv\Scripts\python -m pytest`, không `pytest` trần»),
   không chép nguyên văn log. Test: chạy và dán kết quả.
5. Đánh dấu: `harness.py ban-nang danh-dau <khoá> da-nang "<đích>"` hoặc `... <khoá> bo "<lý do>"`.
6. Báo cáo theo §8; mỗi tệp tri thức đã ghi thêm dòng `Tri thức mới: <tệp> — <điều học được>`.

## Không làm

- Không nâng bản năng độ tin thấp trừ khi người dùng chỉ định.
- Không thêm luật trùng: grep đích trước; đã có thì chỉ `danh-dau da-nang`.
- Không nới cấu hình lint/test để «sửa» một bản năng — đó là gian lận (hook `gian-lan` sẽ hỏi).
