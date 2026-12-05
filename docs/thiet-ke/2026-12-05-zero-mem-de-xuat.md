# Học từ Zero-Mem: bộ nhớ không tốn token LLM cho harness (đề xuất thử, 05/12/2026)

Nguồn: bài arXiv 2607.29377 «Zero-Mem: Zero-Token Memory Operations for LLM Agents» (v2 30/11/2026) và
repo https://github.com/Zero-Mem/Zero-mem.

## Tóm tắt bài

- «Zero token» = ghi / chỉ mục / truy hồi bộ nhớ không gọi LLM; chỉ bước trả lời cuối tốn token. Bộ mã hoá (encoder)
  vẫn tốn tính toán, bài tính riêng.
- Lưu vết gốc, không sinh tóm tắt. Hai chỉ mục: đồ thị thực thể–ngữ cảnh (NER + PageRank cá nhân hoá, γ=0.6) và phân
  cấp thời gian (lượt → cửa sổ → giai đoạn, tìm thô → tinh). Chấm điểm BM25 + BGE-M3, rồi định tuyến, gộp, lọc,
  hiệu chỉnh tất định.
- LoCoMo F1 59.15 (GAM 53.75, Mem0 45.10). Ablation: chỉ đồ thị 62.50, chỉ phân cấp 54.88 → đồ thị thực thể đóng
  góp chính.

## Đã chốt

- Không tích hợp repo trực tiếp: cần torch + BGE-M3 (~2 GB) + spaCy `en_core_web_trf` (NER chỉ tiếng Anh; ghi chú
  harness bằng tiếng Việt); chỉ là script benchmark `run.py`, không API/MCP; không LICENSE, 3 commit, không test.
  Trái nguyên tắc harness: một tệp `harness.py`, chỉ stdlib, hook ≤ 5–15 s.
- Bỏ embedding (cần torch). Thực thể lấy bằng regex thay NER.
- Bài học `claude-mem`: chèn chủ động, có trần (≤ 2–3 dòng), mỗi tệp một lần mỗi phiên; không đổ khối lớn đầu phiên.

## Việc tiếp theo

- **Pha 0 – đo:** `tim` (harness.py:1337) có được dùng không? Chạy `python harness.py do-cong` (harness.py:1305) và
  `python harness.py tra --thong-ke` (harness.py:2482); đếm lượt gọi `tim` trong `vet/phien/*.jsonl`. Ít dùng → ưu
  tiên Pha 2.
- **Pha 1 – `tim` dùng BM25:** hiện `tim` so khớp chuỗi con, mọi từ khoá phải cùng một dòng, chỉ xếp theo mtime, tối
  đa 30 dòng. Đổi sang BM25 theo đoạn (stdlib). Thêm chỉ mục thực thể (đường dẫn tệp, tên hàm, lớp lỗi, đầu lệnh) +
  đồ thị đồng xuất hiện + PPR viết tay; dựng trong `ket_phien` (harness.py:861), lưu ở `vet/`.
- **Pha 2 – nhớ theo tệp:** trong `canh_cong` (harness.py:333), lần đầu Read/Edit một tệp trong phiên, chèn ≤ 2 dòng
  tri thức cũ về tệp đó (lỗi đã gặp, `vet/ban-nang.json`, nhật ký). Tắt bằng `HARNESS_TAT=nho-tep` (thêm vào
  `CONG_TAT_DUOC`).
- Kiểm mỗi pha: thêm test vào `tu_kiem_bat_buoc` (harness.py:1482), chạy `python harness.py tu-kiem-bat-buoc` → «đạt».
- Tiêu chí đánh giá: token chèn thêm mỗi phiên, tỷ lệ lỗi đã biết tái diễn, so trước/sau bằng `danh-gia/`.

## Kết quả (05/12)

- **Pha 0:** 157 phiên / 5.384 lượt Bash trong `vet/phien/` → `tim` được gọi thật 1 lần (16/11, lúc viết lệnh); chỉ
  được nhắc ở README.md và docs/van-hanh.md. `tra --thong-ke`: gợi ý 41, trúng 2 (5%). 78 tệp được mở ở ≥3 phiên.
- **Pha 2 (làm trước):** `nho_tep` + khối «Nhớ theo tệp» trong `sau_cong_cu` (PostToolUse, không phải `canh_cong`:
  dùng lại đường additionalContext, khỏi đụng quyết định quyền của PreToolUse). Lần đầu Read/ghi tệp dự án trong
  phiên → ≤2 dòng: lỗi gần nhất ở phiên khác có tên tệp trong lệnh (kèm cách sửa từ `ban-nang.json`) + dòng đầu
  nhắc tệp trong `trang_thai.md` / `nhat_ky/` mới nhất. Bỏ tên chung (`TEN_CHUNG`). Ghi vết `loai: nho-tep` (số ký
  tự chèn) để đo. ~80–170 ms mỗi tệp. Tắt: `HARNESS_TAT=nho-tep`.
- **Pha 1:** `tim` = BM25 theo đoạn (khối giữa dòng trống, ≤30 dòng) + 0,3 × PPR (γ=0.6) trên đồ thị thực thể đồng
  xuất hiện (tên tệp, lớp lỗi, tên hàm, «$ đầu lệnh» có lệnh con). Đồ thị chỉ xếp lại đoạn có khớp từ (đoạn chỉ có
  điểm đồ thị — bảng mục lục — lọt top khi thử); hàng xóm đồ thị in ở dòng «Thực thể liên quan». Chỉ mục
  `vet/chi-muc-tim.json` dựng lười trong `tim` khi nguồn đổi (3 s; có cache 0,6 s), **không** ở `ket_phien`: tổng
  kết đổi mỗi Stop nên dựng ở Stop = +2,5 s mỗi lượt cho một lệnh hiếm dùng.
- Còn: đo tiêu chí (token chèn thêm, lỗi đã biết tái diễn) sau vài ngày bằng `danh-gia/`; `tim` vẫn chưa được nhắc
  trong CLAUDE.md / skill nên khả năng vẫn ít dùng.

## Còn nợ

- Thay đổi ngày 05/12 (checklist `tinh_nang.json`, cảm biến dự án `.claude/cam-bien.json`, cổng `tham-dinh` trong
  harness.py, README.md, workspace/.claude/rules/tri-thuc.md, docs/huong-dan/agents-md-mau.md) đã tự kiểm đạt nhưng
  **chưa commit** — chờ người dùng cho phép.
