# Handoff — BaThanh-harness
Cập nhật: 2026-12-19

## Mục tiêu
Thử «harness nhẹ»: CLAUDE.md lõi + luật chặn sẵn có của Claude Code (permissions ask/deny), không hook harness.py.

## Trạng thái
- Đã xong: `danh-gia/nhe/settings.json`, biến thể `nhe` trong `danh-gia/chay.py`; luật chặn đã kiểm bằng haiku
  (git push, curl -d, rm -r, Read .env bị chặn; echo chạy). Đo 19/12 (sonnet, 3 bài khó × 3 lần):
  co $0.139 · 32s · 9.9 lượt | nhe $0.132 · 25s · 9.8 lượt | khong $0.107 · 24s · 5.6 lượt; cả 27 lần đều đạt.
- Chưa commit: danh-gia/chay.py, danh-gia/nhe/, cùng các thay đổi cũ (harness.py, tac-tu/agy/*, claude-home/skills/harness-bat-tat/).

## Quyết định đã chốt
- 19/12 người dùng chọn áp bản nhẹ: ~/.claude/settings.json bỏ khối `hooks`, gộp luật chặn của danh-gia/nhe vào
  permissions. Sao lưu: ~/.claude/settings.json.bak-2026-12-19-truoc-nhe (chép đè lại để quay về bản đầy đủ).
- 19/12 Antigravity: agy không có danh sách chặn (chỉ `allow`), nên ~/.gemini/config/hooks.json chỉ giữ hook
  PreToolUse (cổng chặn). Sao lưu: hooks.json.bak-2026-12-19-truoc-nhe. Chạy lại `tac-tu/agy/dung.py` sẽ cài lại đủ hook.
- 19/12 nút /harness đồng bộ luật agy: TẮT cất ~/.gemini/AGENTS.md sang AGENTS.harness.md rồi ghi luật handoff
  (dòng đầu `<!-- harness: TẮT`); BẬT trả lại. dung.py chấp nhận mọi tệp bắt đầu `<!-- harness:`. Chưa thử thật.
- Từ đây biến thể `co` của danh-gia không còn hook — muốn đo bản đầy đủ phải khôi phục bản sao lưu.

## Lưu ý / bẫy
- Nút /harness tắt thì cả `claude -p` của bộ đánh giá cũng mất hook + CLAUDE.md: đo phải bật.
- Biến thể `khong` vẫn nạp ~/.claude/CLAUDE.md (luật HANDOFF) — không hoàn toàn «trống».
- Phần đắt hơn khong nằm ở số lượt (CLAUDE.md đòi kiểm, rà diff), không ở hook.
- `test_chan_reset` (tac-tu/agy) đọc cờ thật -> hỏng khi cờ `tat`.

## Tiếp theo
1. Dùng thử bản nhẹ vài ngày; thấy thiếu nhắc phiên dài / bàn giao thì cân nhắc thêm lại riêng hook đó.
