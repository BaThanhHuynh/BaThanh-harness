# Tối ưu quota harness — kế hoạch triển khai

> **Cho agent thực thi:** BẮT BUỘC dùng `superpowers:executing-plans` (hoặc `superpowers:subagent-driven-development`)
> để làm từng task. Bước dùng ô `- [ ]` để đánh dấu.

**Mục tiêu:** giảm lượt API mỗi prompt (9,6 → ≤ 7) và phần chỉ dẫn luôn nạp (12,3 KB → ≤ 5 KB), bỏ nghi thức Stop bị
ép, đóng script lặp thành skill — giữ nguyên cổng 170K và danh sách cấm cứng.

**Kiến trúc:** sửa tại chỗ `harness.py` (hook Stop / PreToolUse / SessionStart, lệnh `do-ton --tong`), thay 15 rule bằng
một CLAUDE.md lõi + 2 rule `paths:`, thêm skill chung trong `dot-claude/skills/` (nối junction từng skill) và skill
dự án trong từng repo.

**Công nghệ:** Python 3.14 stdlib (không có pywin32, python-docx), PowerShell 5 (Word COM), Git Bash, Windows 10.

**Spec:** `docs/superpowers/specs/2026-11-29-toi-uu-quota-harness-design.md` — đọc cùng kế hoạch này.

**Nền:** gói `dieu-phoi-model` đã qua `python harness.py tu-kiem-bat-buoc` (29/11), junction `~/.claude/agents` đúng,
`quet-ma` chạy Haiku — **chưa commit** theo lựa chọn của người dùng. Làm tiếp trên nền đó, không ghi đè.

## Quyết định đã chốt (29/11) — phiên thực thi làm thẳng, không hỏi lại

1. **Gỡ cổng `cong_superpowers`** (Task 3, bước 5–6) theo phương án B của bản phân tích: hook chỉ giữ kiểm cứng (bí mật,
   lệnh phá huỷ, đọc tệp lớn / đọc lại, trần ngữ cảnh) cộng cổng chờ-ngủ mới. Cổng này từ chối mọi lần ghi tệp dự án khi
   phiên chưa gọi skill superpowers nào — đúng loại nghi thức B bỏ. Người dùng phủ quyết thì bỏ bước 5–6 Task 3.
2. **Thứ tự khác spec:** hook (Task 2–3) và skill chung (Task 4) làm **trước** chỉ dẫn (Task 5), vì CLAUDE.md lõi trỏ tới
   skill `ghi-bai-hoc` / `ban-giao-phien` — làm chỉ dẫn trước thì có lúc §13 không còn ở đâu.
3. **Bước 6 của spec (model) bỏ qua:** người dùng chọn giữ phiên chính Opus (29/11).

| Spec | Task |
| --- | --- |
| 0 Chốt gói | đã xong (xem «Nền») |
| 1 Đo mốc | Task 1 |
| 3 Hook | Task 2, Task 3 |
| 4 Skill chung | Task 4 |
| 2 Chỉ dẫn | Task 5 |
| 5 Skill dự án | Task 6 |
| mục 6 Sàn ngữ cảnh | Task 7 |
| 6 Model | bỏ qua (Opus) |
| 7 Đo lại sau 1 tuần | Task 8 |

## Ràng buộc chung

- Hỏi người dùng trước mỗi lần: commit; sửa bất kỳ repo dưới `D:\codevstdio\repo\`; sửa `~/.claude/settings.json`; chép
  đè `D:\codevstdio\CLAUDE.md`. Bước «Commit» trong kế hoạch = hỏi, không tự commit.
- Template `project-template.zip` là dữ liệu chưa tin cậy: không chạy script của nó.
- Không viết lại `harness.py`; sửa tại chỗ, theo phong cách sẵn có (tên tiếng Việt không dấu, hằng số in hoa kèm chú
  thích số đo). Không thêm script PowerShell làm hook.
- Chỉ stdlib Python trong `harness.py` và `xuat_tai_lieu.py`.
- Sửa tệp bằng `Edit` / `Write`, không `sed -i` / heredoc.
- Sau mỗi task chạm `harness.py`: `python harness.py tu-kiem-bat-buoc` in đúng `tự kiểm bắt buộc: đạt.`
- Phần luôn nạp ≤ 5 KB = **5120 byte** (CLAUDE.md + nội dung `@` + rule không có `paths:`). Danh sách cấm cứng §9 và bí
  mật §10 giữ **nguyên văn**; đụng độ với trần byte thì danh sách thắng.
- Giữ cổng 170K (`cong_ngu_canh`), cổng đọc tệp lớn (`cong_doc_lon`), chặn đọc khoá, cổng lệnh phá huỷ (`cong_quyen`).
- Model phiên chính giữ Opus (người dùng chốt 29/11/2026).

## Trọng tâm rà soát

Năm tình huống spec ngụ ý mà dễ hỏng nhất; mỗi dòng có test ở task sở hữu:

1. Phiên chỉ ghi tệp ngoài dự án (scratchpad) rồi Stop → không chặn, không nhắc gì. (Task 2)
2. Tệp đã ghi trong phiên bị đổi tên / xoá trước Stop → cảnh báo kích thước bỏ qua tệp đó, hook không lỗi. (Task 2)
3. `do-ton --tong` gặp transcript rỗng, dòng JSON hỏng, phiên 0 prompt, usage lặp cùng `requestId` → bỏ qua / gộp,
   không chia cho 0, không đếm đôi. (Task 1)
4. Lệnh chỉ *nhắc* chữ sleep khi đọc output (`grep -c sleep tasks/b1.output`) → không bị chặn. (Task 3)
5. CLAUDE.md lõi bị rút gọn làm mất một mục cấm cứng, một nhãn báo cáo, hoặc một `§N` mà hook còn trích → tự kiểm hỏng.
   (Task 5)

## Đối chiếu bản phân tích 156 phiên (11.941 lượt)

| Phát hiện | Xử lý |
| --- | --- |
| Phần nạp cố định ~70% mỗi lượt: danh sách skill 34K ký tự, hook plugin 16K, AGENTS.md 10K, rule 18K, ~50K token chưa rõ (đoán là MCP) | rule → Task 5; plugin / skill theo dự án → Task 7 bước 2; hook plugin + MCP đo bằng `/context` → Task 7 bước 3; trần AGENTS.md 12 KB → Task 2 + `tri-thuc.md` |
| 15 rule → 4 rule (§1–4, §5–8, §9–10, §11+14+15) | 4 nhóm thành 4 mục trong **một** CLAUDE.md lõi (cùng lượng nạp, ít tệp); §12 → rule `paths:`, §13 → skill, §16 → docs → Task 5 |
| 98% lượt Opus; suy nghĩ 21–23% chi phí | model giữ Opus (người dùng chốt); việc rẻ đã sang `quet-ma` / `tho-code`; effort mặc định → Task 7 bước 4; đo bằng `ty_le_ra` (Task 1) |
| 9,6 lượt / prompt; 80% Bash; 1.763 `python -c` / heredoc | vòng sleep → Task 3; §14 giữ một dòng trong lõi → Task 5; truy vấn lặp → skill Task 6. **Không** thêm cổng chặn `python -c`: mỗi lần chặn đẻ thêm một lượt viết tệp |
| Đọc lại script (`cap_nhat_bai_bao.py` 136 lần, tra JSON 120, dựng chuỗi 24, `--check` 93, `chi-muc` 300+); 40% Read là đọc lại | skill + bản đồ hàm → Task 6; `chi-muc` do §13 + Stop ép → Task 2, skill `ghi-bai-hoc` / `ban-giao-phien` → Task 4. **Giữ** `NGUONG_DOC_LAI = 2`: kết quả công cụ cũ có thể bị dọn khỏi ngữ cảnh mà không có sự kiện nén |
| Stop chặn 64 lần, verification nạp 77 lần | Task 2 (29/11 tái hiện: Stop ép gọi skill chỉ vì ghi một tệp `.md` kế hoạch) |
| Phiên > 170K | đã hết nhờ cổng 170K; giữ nguyên |
| Skill `doc-xuat-docx`; `ban-giao-phien` «một lệnh» | tên theo spec: `xuat-tai-lieu` (Task 4); nhật ký do agent viết nên bàn giao vẫn là Write + Edit + một lệnh `chi-muc`, skill gom thành một quy trình (Task 4) |

---

### Task 1: Đo mốc — `do-ton --tong`

**Tệp:**
- Sửa: `harness.py` — hàm `do_ton` (dòng ~1118), thêm hai hàm cạnh `san_ngu_canh`; test trong `tu_kiem_bat_buoc`.
- Sửa: `VAN-HANH.md` — thêm mục «Mốc 29/11/2026 (trước tối ưu quota)».

**Giao diện:**
- Tạo: `TRONG_SO = {"input_tokens": 1, "cache_creation_input_tokens": 1.25, "cache_read_input_tokens": 0.1, "output_tokens": 5}`
- Tạo: `thong_ke_phien(p: Path) -> dict` → `{"so_prompt": int, "luot": [{"ngu_canh": int, "chi_phi": float, "ra": int, "opus": bool}, ...]}`.
  Lượt gộp theo `requestId` (như `dem_token`). `ngu_canh` = input + cache_creation + cache_read. Prompt = dòng
  `type == "user"`, không `isMeta`, nội dung là chuỗi không bắt đầu bằng `<` hoặc danh sách có khối `text` và không có
  khối `tool_result`. Dòng JSON hỏng: bỏ qua.
- Tạo: `tong_hop(ds: list[dict]) -> dict` → khoá `so_phien, so_prompt, so_luot, luot_moi_prompt, san_trung_vi,
  ty_le_tren_170k, chi_phi_trung_vi, chi_phi_tong, ty_le_opus, ty_le_ra` (`ty_le_ra` = phần chi phí do output kể cả suy nghĩ, để đo tác động của effort).
  Phiên không có lượt nào bị loại khỏi mọi chỉ số.
  `san` của phiên = `ngu_canh` lượt đầu; ngưỡng 170K lấy từ `MOC_CONG_NGU_CANH[0]`; trung vị bằng `statistics.median`.
- CLI: `python harness.py do-ton --tong [N]` (N mặc định 7) — phiên chính = `~/.claude/projects/*/*.jsonl`, subagent =
  `~/.claude/projects/*/*/subagents/*.jsonl`, lọc theo mtime trong N ngày. In đủ các khoá của phiên chính, cộng
  `so_luot` và `chi_phi_tong` của subagent (đẩy việc sang subagent không được trông như giảm quota).

- [ ] **Bước 1: Viết test hỏng** — trong `tu_kiem_bat_buoc`, tạo trong `tam` hai transcript:
  - A: 2 prompt + 1 dòng `tool_result` (không tính) + 1 dòng JSON hỏng; 3 yêu cầu opus (`model: "claude-opus-5-5"`):
    r1 `{input 10, cache_creation 1000, cache_read 0, output 100}` (ghi **hai** dòng cùng `requestId`), r2
    `{0, 0, 180_000, 10}`, r3 `{5, 0, 1000, 50}`.
  - B: 1 prompt; 1 yêu cầu sonnet `{20, 3000, 0, 200}`.
  - C: tệp rỗng.

  ```python
  t = tong_hop([thong_ke_phien(p) for p in (a, b, c)])
  assert (t["so_phien"], t["so_prompt"], t["so_luot"]) == (2, 3, 4), t
  assert round(t["luot_moi_prompt"], 2) == 1.33 and t["ty_le_tren_170k"] == 0.25 and t["ty_le_opus"] == 0.75, t
  assert t["san_trung_vi"] == 2015 and t["chi_phi_trung_vi"] == 12467.5, t
  assert round(t["ty_le_ra"], 3) == 0.072, t   # (160 + 200) × 5 / 24935
  ```
- [ ] **Bước 2: Chạy** `python harness.py tu-kiem-bat-buoc` → hỏng ở `NameError: thong_ke_phien`.
- [ ] **Bước 3: Viết** `TRONG_SO`, `thong_ke_phien`, `tong_hop`, nhánh `--tong` trong `do_ton`. Đánh dấu `ponytail:` cho
  định nghĩa prompt gần đúng (mốc và lần đo lại dùng cùng hàm nên so sánh vẫn đúng).
- [ ] **Bước 4: Chạy** tự kiểm → `tự kiểm bắt buộc: đạt.`
- [ ] **Bước 5: Đo mốc** `python harness.py do-ton --tong 7`; dán nguyên kết quả vào `VAN-HANH.md` mục «Mốc 29/11/2026».
- [ ] **Bước 6: Hỏi commit** — đề xuất `do-ton --tong: đo mốc quota nhiều phiên`.

### Task 2: Hook Stop — chỉ chặn khi ghi mà chưa kiểm, mỗi đợt một lần

**Tệp:** sửa `harness.py` — `thieu_xac_minh` (~214), `ket_phien` (~651–735), hằng số (~61–105); thay test ~1268–1305.

**Giao diện:**
- Đổi: `thieu_xac_minh(goi: list[dict]) -> int` — bỏ điều kiện skill; chỉ đếm tệp dự án không có lệnh Bash/PowerShell
  thành công **sau** lần ghi cuối.
- Tạo: `NGUONG_AGENTS = 12 * 1024`; `canh_bao_co(tep: list[str]) -> list[str]` — với tệp **còn tồn tại**: đường dẫn
  chứa `docs/knowledge/` và > `NGUONG_TEP_TRI_THUC` → một câu có tên tệp; tên `AGENTS.md` và > `NGUONG_AGENTS` → một câu
  có `AGENTS.md` và `12 KB`. Tệp không còn → bỏ qua.
- Tổng kết `tk` thêm `xac_minh_luc` (số lượt ghi tệp dự án lúc chặn gần nhất) và `da_canh_bao_co` (danh sách tệp đã cảnh
  báo kích thước); bỏ `bao_cao_luc`.
- Xoá: `SKILL_XAC_MINH`, `NHAN_BAO_CAO`, nhánh `bao-cao`, `"bao-cao"` khỏi `CONG_TAT_DUOC`.

**Hành vi `ket_phien` mới:**
- Chặn (`decision: block`) chỉ khi `thieu_xac_minh(goi) > 0` **và** số lượt ghi tệp dự án > `xac_minh_luc`; khi chặn,
  đặt `xac_minh_luc` = số lượt đó. Lý do chặn chỉ đòi một lệnh kiểm, không nhắc skill. `stop_hook_active` → không chặn.
- Không chặn thì gộp các lời nhắc vào **một** `systemMessage` (cho người dùng): `ban-giao` (giữ bộ đếm `ban_giao_luc`,
  ghi vết `ghi_cong(vao, "ban-giao", "nhac")`), `tri-thuc` (giữ `tri_thuc_luc` và kiểm «Tri thức mới:» như cũ, ghi vết
  `"nhac"`), `canh_bao_co` cho tệp chưa có trong `da_canh_bao_co`, nhắc §13 nhiều tệp sẵn có. Đang chặn thì không tính
  lời nhắc (để bộ đếm không ăn mất lời nhắc).

- [ ] **Bước 1: Viết test hỏng** — thay khối test Stop hiện có bằng (giữ helper `ghi`, `lenh`, `tin`, `cong`):

  ```python
  chay("sau-cong-cu", **ghi(ngoai))
  assert chay("ket-phien") == "", "chỉ ghi scratchpad mà Stop chặn / nhắc"
  chay("sau-cong-cu", **ghi(du_an))
  o = chay("ket-phien")
  assert '"block"' in o and "lệnh kiểm" in o and "verification-before-completion" not in o, o
  assert cong("xac-minh", "block"), "chặn mà không ghi vết"
  assert '"block"' not in chay("ket-phien"), "chặn hai lần cùng một đợt ghi"
  assert chay("ket-phien", stop_hook_active=True) == "", "giữ lượt lặp vô hạn"
  chay("sau-cong-cu", **ghi(du_an))
  assert '"block"' in chay("ket-phien"), "đợt ghi mới chưa kiểm mà không chặn"
  chay("sau-cong-cu", **lenh("python -m pytest"))
  o = chay("ket-phien")
  assert '"block"' not in o and "bàn giao" in o, "đã kiểm mà vẫn chặn / thiếu nhắc bàn giao không chặn"
  assert chay("ket-phien") == "", "nhắc bàn giao hai lần cùng đợt"
  for p in (du_an, trang_thai): chay("sau-cong-cu", **ghi(p))
  chay("sau-cong-cu", **lenh("python -m pytest"))
  assert chay("ket-phien", transcript_path=tin("Xong rồi.")) == "", "thiếu nhãn §8 mà Stop vẫn chặn / nhắc"
  for p in (str(goc_gia / "docs" / "knowledge" / "bay.md"), trang_thai): chay("sau-cong-cu", **ghi(p))
  chay("sau-cong-cu", **lenh("python -m pytest"))
  o = chay("ket-phien", transcript_path=tin("ĐÃ KIỂM CHỨNG x"))
  assert '"block"' not in o and "bay.md" in o, "tri thức: phải nhắc không chặn"
  assert chay("ket-phien", transcript_path=tin("ĐÃ KIỂM CHỨNG x")) == "", "nhắc tri thức hai lần"
  # canh_bao_co: hàm thuần, tệp thật trong tam
  (tam / "docs" / "knowledge").mkdir(parents=True)
  (tam / "docs" / "knowledge" / "lon.md").write_text("x" * 21_000, encoding="utf-8")
  (tam / "AGENTS.md").write_text("x" * 13_000, encoding="utf-8")
  cb = canh_bao_co([str(tam / "docs" / "knowledge" / "lon.md"), str(tam / "AGENTS.md"), str(tam / "mat.md")])
  assert len(cb) == 2 and "lon.md" in cb[0] and "12 KB" in cb[1], cb
  ```
  Ca thuần `thieu_xac_minh` (~1218–1221): bỏ biến `sk`; ca «lệnh kiểm sau lần ghi cuối» phải ra 0 không cần skill.
- [ ] **Bước 2: Chạy** tự kiểm → hỏng ở `verification-before-completion` có trong lý do chặn.
- [ ] **Bước 3: Sửa** `thieu_xac_minh`, `ket_phien`, thêm `NGUONG_AGENTS`, `canh_bao_co`; xoá hằng số / nhánh đã thừa.
- [ ] **Bước 4: Chạy** tự kiểm → đạt.
- [ ] **Bước 5: Hỏi commit** — `Stop: chỉ chặn ghi-chưa-kiểm, mỗi đợt một lần; bàn giao/tri thức thành nhắc`.

### Task 3: Hook PreToolUse / SessionStart / PostToolUse

**Tệp:** sửa `harness.py` — `canh_cong` (~280), hàm cổng mới cạnh `cong_quyen` (~328), `bat_dau` (~834–864),
`cong_superpowers` (~366); test trong `tu_kiem_bat_buoc`.

**Giao diện:**
- Tạo: `MAU_CHO_NGU = re.compile(r"(?:^|[;&|(\n]|\bdo|\bthen)\s*(?:sleep|start-sleep)\s+(?:-\w+\s+)?\d", _I)`,
  `MAU_TASK_OUTPUT = re.compile(r"tasks[\\/][^\s'\"]*\.output", _I)`.
- Tạo: `cong_cho_ngu(vao: dict) -> bool` — Bash/PowerShell, lệnh khớp **cả hai** mẫu → `quyet_dinh(vao, "cho-ngu",
  "deny", ...)`; lý do: lệnh nền tự báo khi xong, cần chờ điều kiện thì dùng Monitor. Thêm `"cho-ngu"` vào
  `CONG_TAT_DUOC`. Xếp trong `canh_cong` ngay sau `cong_quyen`.
- Tạo: `TRAN_DONG_DAU_PHIEN = 40`; `cat_dong(dong: list[str], tran: int = TRAN_DONG_DAU_PHIEN) -> list[str]` — tách
  phần tử nhiều dòng thành từng dòng, đưa dòng có `⚠️` lên đầu (giữ thứ tự tương đối), cắt còn `tran`. `bat_dau` gọi
  nó ngay trước `xuat`.

- [ ] **Bước 1: Viết test hỏng:**

  ```python
  deny = lambda s: '"deny"' in chay("canh-cong", **lenh(s))
  assert deny("while ! grep -q xong C:/t/tasks/b1.output; do sleep 5; done"), "vòng sleep chờ output lọt"
  assert deny("sleep 30; cat tasks/b1.output") and deny(r"Start-Sleep -Seconds 5; Get-Content tasks\b1.output")
  assert not deny("grep -c sleep tasks/b1.output"), "đọc output có chữ sleep bị chặn nhầm"
  assert not deny("sleep 2"), "sleep không chờ tasks bị chặn (Claude Code tự lo)"
  r = cat_dong([f"d{i}" for i in range(50)] + ["- ⚠️ lech"])
  assert len(r) == 40 and r[0] == "- ⚠️ lech", r[:2]
  assert cat_dong(["a\nb"]) == ["a", "b"]
  ```
  Ghim đường im lặng của PostToolUse (đặt ngay sau một lượt ghi để không chạm dây `giao-viec`):
  `assert chay("sau-cong-cu", tool_name="Read", tool_input={"file_path": str(lon), "limit": 5}) == ""`.
  Lệnh PowerShell thì truyền `tool_name="PowerShell"` nếu helper `lenh` chỉ tạo Bash.
- [ ] **Bước 2: Chạy** tự kiểm → hỏng ở `NameError` / ca «vòng sleep chờ output lọt».
- [ ] **Bước 3: Viết** hằng số, `cong_cho_ngu`, `cat_dong`, nối vào `canh_cong` và `bat_dau`.
- [ ] **Bước 4: Chạy** tự kiểm → đạt.
- [ ] **Bước 5: Test hỏng cho gỡ cổng superpowers** — thay ~1258–1266 bằng
  `assert chay("canh-cong", **ghi(du_an)) == "", "phiên chưa gọi skill mà ghi tệp dự án vẫn bị chặn"`; ca `HARNESS_TAT`
  đổi thành `"doc-lon"`. Chạy → hỏng.
- [ ] **Bước 6: Xoá** `cong_superpowers`, lời gọi trong `canh_cong`, `"superpowers"` khỏi `CONG_TAT_DUOC`.
  Giữ `PLUGIN_BAT_BUOC` / `soat_plugin`. Chạy tự kiểm → đạt.
- [ ] **Bước 7: Hỏi commit** — `canh-cong: chặn vòng sleep chờ tasks/*.output; đầu phiên ≤ 40 dòng; gỡ cổng superpowers`.

### Task 4: Skill chung, mẫu skill, cài bằng junction

**Tệp:**
- Tạo: `dot-claude/skills/_TEMPLATE/SKILL.md` — frontmatter `name`, `description` theo công thức (≤ 300 ký tự):
  «Dùng khi <tình huống / câu người dùng hay nói>. Chạy `<lệnh>` thay vì <cách tốn kém>.»; thân bốn mục: **Lệnh**
  (venv, biến môi trường) · **Đầu ra mong đợi** · **Bẫy đã gặp** · **Không làm**. Ghi chú: chuỗi lệnh dài thì viết
  script bọc trong repo, skill chỉ gọi script.
- Tạo: `dot-claude/skills/ghi-bai-hoc/SKILL.md` — nội dung `codevstdio/.claude/rules/13-vong-lap-tu-hoc.md`, viết theo mẫu.
- Tạo: `dot-claude/skills/ban-giao-phien/SKILL.md` — phần «Trần phiên» của rule 11 (ghi `docs/knowledge/nhat_ky/` +
  `trang_thai.md`, đề nghị phiên mới kèm câu lệnh dán sẵn) + cách dùng `python ~/.claude/harness/harness.py chi-muc`.
- Tạo: `dot-claude/skills/xuat-tai-lieu/SKILL.md` + `dot-claude/skills/xuat-tai-lieu/xuat_tai_lieu.py`.
- Sửa: `cai-dat.ps1:40-43`; `harness.py` (một ca tự kiểm); `README.md` (dòng `dot-claude/skills/`).

**Giao diện `xuat_tai_lieu.py`** (stdlib):
- `chu(docx: Path) -> str` — đọc `word/document.xml` bằng `zipfile`; `<w:t>` → chữ, `<w:tab/>` → `\t`, hết `</w:p>` →
  `\n`; bỏ `\n` cuối.
- `pdf(docx: Path, ra: Path | None = None) -> Path` — mặc định `ra` = cùng tên `.pdf`. Gọi
  `powershell -NoProfile -Command` bằng `subprocess.run(..., capture_output=True)` với Word COM (cách các bản
  `xuat_pdf.ps1` cũ đã dùng, 202 lần `ExportAsFixedFormat` trong transcript): `Word.Application` → `Documents.Open(vào,
  $false, $true)` → `ExportAsFixedFormat(ra, 17)` → `Close($false)` → `Quit()` trong `finally`. Đường dẫn truyền qua
  biến môi trường `XTL_VAO`, `XTL_RA` (tránh vỡ ngoặc với dấu cách / tiếng Việt). Mã thoát ≠ 0 → in stderr, thoát 1.
- CLI: `python xuat_tai_lieu.py chu <tệp.docx>` · `pdf <tệp.docx> [ra.pdf]` · `tu-kiem`.

- [ ] **Bước 1: Viết test hỏng** — `tu-kiem` trong `xuat_tai_lieu.py` dựng docx tối thiểu bằng `zipfile` trong thư mục tạm:
  ```python
  xml = '<w:document xmlns:w="..."><w:body><w:p><w:r><w:t>Xin chào</w:t></w:r></w:p>' \
        '<w:p><w:r><w:t>dòng</w:t><w:tab/><w:t>2</w:t></w:r></w:p></w:body></w:document>'
  assert chu(p) == "Xin chào\ndòng\t2", repr(chu(p))
  ```
  Trong `harness.py tu_kiem_bat_buoc`, với `ten in ("ghi-bai-hoc", "ban-giao-phien", "xuat-tai-lieu")` dùng
  `doc_frontmatter` sẵn có:
  ```python
  mt = doc_frontmatter(GOC / "dot-claude" / "skills" / ten / "SKILL.md").get("description", "")
  assert mt.startswith("Dùng khi") and len(mt) <= 300, (ten, len(mt))
  ```
- [ ] **Bước 2: Chạy** `python dot-claude/skills/xuat-tai-lieu/xuat_tai_lieu.py tu-kiem` và `python harness.py tu-kiem-bat-buoc`
  → cả hai hỏng (tệp / skill chưa có).
- [ ] **Bước 3: Viết** bốn SKILL.md và `xuat_tai_lieu.py`.
- [ ] **Bước 4: Chạy lại** hai lệnh ở bước 2 → `tu-kiem` không lỗi; `tự kiểm bắt buộc: đạt.`
- [ ] **Bước 5: Chạy thật** `python dot-claude/skills/xuat-tai-lieu/xuat_tai_lieu.py pdf <một .docx thật>` → có tệp PDF > 0
  byte. Không có Word / không có docx → ghi CHƯA KIỂM CHỨNG.
- [ ] **Bước 6: Sửa `cai-dat.ps1:40-43`** — mỗi thư mục trong `dot-claude\skills` không bắt đầu bằng `_`:
  `Noi "$ClaudeDir\skills\$($s.Name)" $s.FullName`. Đích đã có mà không phải junction → in «bản chép cũ: xoá tay rồi
  chạy lại để nối» (không tự xoá — `find-skills`, `task-observer` hiện là bản chép).
- [ ] **Bước 7: Cài** `powershell -ExecutionPolicy Bypass -File cai-dat.ps1` (chạy lại vô hại). Kiểm:
  `cmd //c "dir /AL %USERPROFILE%\.claude\skills"` có 3 junction mới trỏ vào repo, không có `_TEMPLATE`.
- [ ] **Bước 8: Kiểm trong phiên mới** — danh sách skill có `ghi-bai-hoc`, `ban-giao-phien`, `xuat-tai-lieu`. Chưa mở phiên
  mới được thì ghi CHƯA KIỂM CHỨNG.
- [ ] **Bước 9: Hỏi commit** — `Skill chung + mẫu skill; cài skill bằng junction từng skill`.

### Task 5: Chỉ dẫn — CLAUDE.md lõi ≤ 5 KB, hai rule `paths:`

**Tệp:**
- Viết lại: `codevstdio/CLAUDE.md` — không còn `@import`. Gồm: thứ tự ưu tiên; §1–4 (làm đúng việc); §5–8 rút gọn (kiểm
  rồi mới nói xong, sáu nhãn báo cáo nguyên văn, **không** bảng skill bắt buộc); §9–10 **nguyên văn** danh sách cấm cứng
  và bí mật; §11 phần cốt (gộp lượt, đọc đúng đoạn, giao `quet-ma` / `tho-code` / `tham-dinh`); §14 một dòng (lệnh Bash không chạm tệp `.ps1` nên rule `paths:` không nạp đúng lúc): `python -c` / heredoc dài → viết
  tệp vào scratchpad rồi chạy; §15 một dòng. Thêm một
  câu: gọi skill khi mô tả khớp việc; brainstorming / writing-plans chỉ cho việc mới hoặc chạm nhiều tệp; luật «1%»
  của using-superpowers không áp dụng (CLAUDE.md đứng trên skill). Giữ nhãn `§N` cho các mục còn lại để lời nhắc của
  hook vẫn trỏ đúng; câu chữ còn lại thợ tự quyết.
- Tạo: `codevstdio/.claude/rules/windows-shell.md` — nội dung §14; frontmatter cùng dạng rule 12:
  `paths: ["**/*.ps1", "**/*.bat", "**/*.cmd", "**/*.sh"]`.
- Tạo: `codevstdio/.claude/rules/tri-thuc.md` — nội dung §12 + giới hạn cỡ: tệp tri thức ≤ 20 KB (một chủ đề, hoặc
  `<!-- one-topic-justified: lý do -->` trong 15 dòng đầu), `AGENTS.md` ≤ 12 KB, `trang_thai.md` ≤ 6 KB;
  `paths: ["**/AGENTS.md", "**/CLAUDE.md", "**/docs/knowledge/**", "**/.claude/**"]`.
- Chuyển (`git mv`, không xoá): `codevstdio/.claude/rules/0*.md`, `1*.md` → `docs/luu-tru/rules-2026-11-29/`.
- Sửa: `harness.py` (trần byte + tham chiếu §12–16 trong lời nhắc), `NHAC-DINH-TUYEN.md`, `DINH-TUYEN.md` (bảng skill
  thành «khi khớp», không bắt buộc), `README.md` (dòng «hợp đồng 16 mục», «15 luật chi tiết»), `VAN-HANH.md` (ghi đảo
  quyết định 15/11 và lý do).
- Đổi tham chiếu: §12 → `rules/tri-thuc.md`, §13 → skill `ghi-bai-hoc`, §14 → `rules/windows-shell.md`, §16 →
  `docs/16-hoc-tu-ma-nguon-mo.md`.

**Giao diện:** thay `TRAN_TU_LUAT` bằng `TRAN_BYTE_LUAT = 5 * 1024`; xoá `TRAN_TU_LUAT`.

- [ ] **Bước 1: Viết test hỏng** — thay ca «luật nạp sẵn» (~1190–1194):
  ```python
  hd = GOC / "codevstdio" / "CLAUDE.md"
  rules = [p for p in (hd.parent / ".claude" / "rules").glob("*.md") if "paths" not in doc_frontmatter(p)]
  nap = [hd] + [hd.parent / d[1:].strip() for d in hd.read_text(encoding="utf-8").splitlines() if d.startswith("@")] + rules
  assert sum(p.stat().st_size for p in nap) <= TRAN_BYTE_LUAT, "phần luôn nạp > 5 KB"
  loi = hd.read_text(encoding="utf-8")
  for s in ("git reset --hard", "git checkout -- <file>", "git clean -fd", "git push --force", "rm -rf",
            "pip install", ".env", "ĐÃ KIỂM CHỨNG", "CHƯA KIỂM CHỨNG", "THẤT BẠI", "ĐÃ BỎ QUA", "GIẢ ĐỊNH",
            "CÔNG CỤ ĐÃ DÙNG"):
      assert s in loi, f"CLAUDE.md lõi mất «{s}»"
  thieu = set(re.findall(r"§(\d+)", Path(__file__).read_text(encoding="utf-8"))) - set(re.findall(r"§(\d+)", loi))
  assert not thieu, f"harness.py còn trích § không có trong CLAUDE.md lõi: {sorted(thieu)}"
  ```
- [ ] **Bước 2: Chạy** tự kiểm → hỏng ở «phần luôn nạp > 5 KB» (hiện 12.347 byte).
- [ ] **Bước 3: Viết** CLAUDE.md lõi, hai rule mới, `git mv` rule cũ, đổi tham chiếu trong `harness.py` và các tệp `.md`
  ở trên.
- [ ] **Bước 4: Chạy** tự kiểm → đạt; in số byte phần luôn nạp vào báo cáo.
- [ ] **Bước 5: Hỏi người dùng** chép `codevstdio/CLAUDE.md` đè `D:\codevstdio\CLAUDE.md` (bản đang nạp;
  `lech_ban_cai` cảnh báo đầu phiên nếu lệch). Đồng ý → chép, kiểm hai tệp giống byte.
- [ ] **Bước 6: Kiểm trong phiên mới** ở một repo: `/memory` (hoặc `/context`) chỉ thấy CLAUDE.md lõi; `Read` một tệp
  `.ps1` rồi xem lại thì có `windows-shell.md`. Chưa làm được → CHƯA KIỂM CHỨNG.
- [ ] **Bước 7: Hỏi commit** — `Chỉ dẫn: CLAUDE.md lõi ≤ 5 KB, rule paths:, lưu trữ 15 rule cũ`.

### Task 6: Skill dự án (mỗi repo hỏi riêng một lần)

**Tệp:** `D:\codevstdio\repo\<repo>\.claude\skills\<tên>\SKILL.md` (chép từ `_TEMPLATE`), script bọc đặt theo
`AGENTS.md` của repo.

| Repo | Skill | Nội dung chốt | Kiểm |
| --- | --- | --- | --- |
| CredX | `credx-chay-chuoi-bai-bao` | Script bọc Python chạy lần lượt `dong_bang_phien_ban --nang` → `so_lieu_cho_bai` → `ve_hinh` → `cap_nhat_bai_bao` → `cong_kiem_bai_bao` → `dung_goi_nop_thay`, dừng ở bước hỏng đầu tiên, in bước hỏng | chạy script bọc một lần |
| CredX | `credx-tra-so-lieu` | Script `tra_so_lieu.py <khoá.chấm.chấm>` in giá trị trong `results/so_lieu_cho_bai.json`; không khoá → liệt kê khoá cấp 1 | tra một khoá đã biết |
| CredX | `credx-sua-bai-bao` | Bản đồ hàm / mục của `cap_nhat_bai_bao.py` (dòng bắt đầu) + lệnh `grep -n` để làm mới khi lệch; dặn `Read` theo offset | so bản đồ với `grep -n "^def "` |
| CredX | `credx-track-changes` | Cách dùng `tach_ban_chi_chu.py` và `dung_track_changes.ps1` | chạy một lần trên bản thật |
| DART-ICD-10 | `dart-manifest` | `generate_manifest.py --check`; khi nào sinh lại; bẫy CRLF | `--check` một lần |
| DART-ICD-10 | `dart-pilot` | Lệnh test chuẩn `PYTHONHASHSEED=0 <python venv> -m unittest tests.test_analyze_pilot`; bản đồ hàm `analyze_pilot.py` | chạy lệnh test |
| MedicalGraph | `medgraph-goi-tai-lap` | Dùng `kiem_goi_tai_lap.py` có sẵn thay cho unzip / sha256sum tay | chạy một lần |

Mỗi repo:
- [ ] **Bước 1: Hỏi người dùng** cho phép sửa repo này. Từ chối → ĐÃ BỎ QUA, sang repo sau.
- [ ] **Bước 2: Đọc** `AGENTS.md` của repo; xác nhận từng script / lệnh trong bảng có thật (glob). Thiếu → báo, không bịa.
- [ ] **Bước 3: Viết** SKILL.md (mô tả theo công thức, ≤ 300 ký tự) và script bọc nếu có.
- [ ] **Bước 4: Kiểm** — chạy thật lệnh trong cột «Kiểm», đầu ra khớp «Đầu ra mong đợi» của skill.
- [ ] **Bước 5: Kiểm kích hoạt** (phản mục tiêu «agent không gọi skill»): trong repo,
  `claude -p "<câu người dùng hay nói trong mô tả>" --max-turns 3 --output-format stream-json` có lượt gọi `Skill` đúng
  tên. Không chạy được CLI → CHƯA KIỂM CHỨNG.
- [ ] **Bước 6: Hỏi commit** trong repo đó.

### Task 7: Sàn ngữ cảnh còn lại

**Tệp:** `D:\codevstdio\repo\CredX\docs\knowledge\trang_thai.md` (+ `nhat_ky/`), `VAN-HANH.md`.

- [ ] **Bước 1: Hỏi người dùng**, rồi cắt `trang_thai.md` của CredX từ 23 KB xuống ≤ 6 KB (mốc `NGUONG_TRANG_THAI`, chặt hơn
  ≤ 8 KB của spec để cảnh báo đầu phiên tắt hẳn); phần cũ chuyển vào `nhat_ky/2026-11-29-trang-thai-cu.md`.
  Kiểm: `python harness.py bat-dau` giả với `cwd` CredX không còn dòng «trang_thai.md … KB».
- [ ] **Bước 2: Danh sách skill ~34K ký tự (~10K token mỗi lượt)** — hỏi `claude-code-guide`: (a) khoá tắt plugin theo dự
  án (dự kiến `enabledPlugins: {"<plugin>@<marketplace>": false}` trong `<repo>/.claude/settings.json`); (b) có tắt được
  skill của claude.ai / ứng dụng desktop (docx, pptx, xlsx, claude-api mô tả cả đoạn) không. Có khoá → mỗi repo hỏi một
  lần rồi tắt plugin không dùng ở đó (remove-ai-marks, humanizer, uiux-design-skill, cowork-plugin-management, …); kiểm
  bằng danh sách skill của phiên mới trong repo. Không có → ghi `VAN-HANH.md`.
- [ ] **Bước 3: Định nghĩa công cụ + SessionStart của plugin** — trong CLI chạy `/context` ở một phiên mới, ghi số token của
  công cụ, MCP, và phần SessionStart do superpowers / ponytail chèn (ngoài tầm `cat_dong`) vào `VAN-HANH.md`; ghi connector
  nào tắt được theo phiên. Phần SessionStart của plugin (~16K ký tự): chỉ đo rồi trình hai lựa chọn kèm số — giữ, hoặc
  tắt plugin và giữ đúng skill đang dùng (mất cập nhật plugin); không tự làm. Luật «1%» đã bị CLAUDE.md lõi vô hiệu
  (Task 5), phần còn lại chỉ là chi phí token.
- [ ] **Bước 4: Effort mặc định** — suy nghĩ chiếm 21–23% chi phí. Hỏi `claude-code-guide` khoá đặt effort mặc định
  (settings hoặc biến môi trường); đề xuất `medium` cho phiên chính, bật `high` / `xhigh` tay khi lập kế hoạch hoặc gỡ lỗi
  khó. Hỏi người dùng trước khi sửa `~/.claude/settings.json`; đo bằng `ty_le_ra` ở Task 8.

### Task 8: Đo lại sau 1 tuần (từ 06/12/2026)

- [ ] **Bước 1:** `python harness.py do-ton --tong 7`; dán cạnh mốc trong `VAN-HANH.md`.
- [ ] **Bước 2:** So mục tiêu: lượt / prompt ≤ 7; lượt > 170K = 0%; chi phí subagent không bù hết phần giảm của phiên chính.
  Báo thêm `san_trung_vi`, `ty_le_ra`, `ty_le_opus` so với mốc (tham chiếu bản phân tích: sàn ~92K token, 9,6 lượt / prompt,
  98% Opus).
  Không đạt → báo số liệu và đề xuất, không tự đổi gì.
