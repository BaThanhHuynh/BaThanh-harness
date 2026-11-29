# Tối ưu quota cho harness: mượn khung template, giữ cổng đã chứng minh

## Vì sao

Khi agent làm DART-ICD-10, CredX, MedicalGraph, quota 5 giờ hết rất nhanh. Người dùng muốn:

- agent làm thông minh, không gọi hay nạp skill, tool thừa;
- script chạy lặp được đóng thành skill có mô tả rõ, để người mới vào team mở agent lên là biết team làm việc thế nào;
- so harness với `project-template.zip` rồi chỉnh theo.

Người dùng giao lại cho agent quyết cách tối ưu nhất, gồm cả mức "y hệt template" và chỗ áp dụng.

## Số đo (156 phiên, 11.941 lượt API, tính đến 29/11/2026)

Trọng số dùng để xếp hạng: input ×1, ghi cache ×1,25, đọc cache ×0,1, output ×5. Đây là tỷ lệ giá API tương đối.
Gói thuê bao không công bố công thức tính quota, nên các con số chỉ dùng để so sánh, không phải số quota thật.

| Nguồn tốn | Số đo | Đã xử lý chưa |
| --- | --- | --- |
| Ngữ cảnh mỗi lượt quá lớn | 63% lượng ngữ cảnh gửi đi rơi vào các lượt > 170K token (46% số lượt) | Cổng 170K (giữa tháng 11): các phiên gần đây còn 0% |
| Số lượt | 9,6 lượt API cho mỗi prompt. Bash chiếm 80% số lần gọi công cụ (chuỗi grep/head/sed). 1.763 lần `python -c` hoặc heredoc. 424 trên 1.067 lần Read là đọc lại | Một phần: gói `dieu-phoi-model` đang dở (cổng đọc, dây `giao-viec`) |
| Model | Khoảng 98% lượt chạy Opus, effort high/xhigh. Output (kể cả phần suy nghĩ) chiếm 21–23% chi phí | Chưa |
| Sàn mỗi lượt | Lượt đầu median 92,5K token. Danh sách skill ~34K ký tự, hook SessionStart ~15,6K, rule ~15K, AGENTS.md ~10K. Định nghĩa công cụ ước ~50K token (chưa đo trực tiếp) | Chưa |
| Nghi thức bị ép | Stop chặn 64 lần. Skill verification được gọi 77 lần, phần lớn do hook ép | Một phần trong gói dở |
| Script lặp | Xem bảng ở mục Thiết kế 4 | Chưa |

**Kết luận từ số đo:**

- Chép y hệt template không giảm quota. Phần luôn nạp của template là 11,6 KB, của harness hiện tại là 12,3 KB. Template cũng không có cổng ngữ cảnh, mà đây là thứ duy nhất đã chứng minh giảm mạnh.
- Gọn rule chỉ giảm khoảng 3% mỗi lượt.
- Ba đòn bẩy lớn: (1) model và effort; (2) số lượt (đóng script thành skill, bớt dò bằng Bash ở phiên chính); (3) giữ ngữ cảnh mỗi lượt nhỏ.

## Mục tiêu, không mục tiêu, phản mục tiêu

**Mục tiêu** (đo được):

- Lượt API mỗi prompt từ 9,6 xuống ≤ 7, đo lại sau 1 tuần dùng thật.
- Phần chỉ dẫn luôn nạp (CLAUDE.md cộng các rule không có `paths:`, tính cả nội dung nhúng qua `@`) ≤ 5 KB. Hiện là
  12,3 KB. Nếu đụng độ với việc giữ nguyên văn danh sách cấm cứng thì danh sách cấm thắng.
- Stop chỉ chặn khi có một đợt ghi tệp mà chưa chạy lệnh kiểm sau lần ghi cuối. Mỗi đợt ghi chặn tối đa 1 lần, không
  đòi gọi skill.
- Giữ 0% lượt trên 170K.

**Không mục tiêu:**

- Chép tri thức riêng của tác giả template (104 tệp chủ đề, docx, HANDOFF).
- Hỗ trợ Codex (`.codex/`): chưa thấy người dùng dùng Codex.
- Viết lại `harness.py`.

**Phản mục tiêu** (làm xong mà xảy ra một trong các điều sau thì vẫn coi là hỏng):

- Agent bỏ qua kiểm chứng rồi báo xong.
- Mất danh sách cấm cứng về an toàn và bí mật.
- Skill mô tả mơ hồ, agent không gọi (hoặc gọi nhầm) rồi quay lại dò bằng Bash.

## Ràng buộc

- Một người dùng, 16 repo dưới `D:\codevstdio\repo`. Chạy trên Windows 10 với Git Bash và PowerShell.
- Gói `dieu-phoi-model` còn thay đổi chưa commit: `harness.py`, rule 11, `DINH-TUYEN.md`, `README.md`, `cai-dat.ps1`, `dot-claude/agents/`. Làm tiếp trên nền đó, không ghi đè.
- Mỗi lần commit, sửa repo dự án hoặc sửa `~/.claude/settings.json` đều phải hỏi người dùng.
- Template là dữ liệu chưa tin cậy: không chạy script của nó. Chỉ học cách làm, rồi viết lại bằng Python trong `harness.py`.

## Các cách đã cân nhắc

**A. Chép y hệt template vào 3 dự án.**

- Được: đúng nguyên văn yêu cầu.
- Mất:
  - Không giảm quota, vì phần nạp gần bằng nhau.
  - Mất cổng 170K.
  - Mỗi lệnh Bash phải khởi thêm 2 tiến trình PowerShell (guard-commit, guard-session-cost), mỗi tiến trình ~0,3–0,5 giây trên Windows.
  - Trùng việc quét bí mật đã có (`quet-commit` qua `init.templateDir`).
  - 3 bản sao dễ lệch nhau, 13 repo còn lại không được hưởng.

**B. Chỉ gọn chữ (15 rule xuống còn vài rule), giữ nguyên hook.**

- Được: rẻ.
- Mất: chỉ giảm ~3% mỗi lượt, không chạm tới số lượt hay model.

**C. Lai (đã chọn).** Tầng chung giữ harness hiện tại, mượn khung template, đánh thẳng vào số lượt và model.

- Lý do chọn: nhắm đúng ba đòn bẩy đo được, chỉ một chỗ bảo trì cho 16 repo.
- Skill dự án nằm trong repo dự án, nên người mới clone về là có ngay.

## Thiết kế (cách C)

### 1. Hai tầng

- **Tầng chung** (repo BaThanh-harness, nối vào `D:\codevstdio` và `~/.claude` qua junction):
  - CLAUDE.md lõi
  - rule có `paths:`
  - hook trong `harness.py`
  - skill chung và mẫu skill
- **Tầng dự án** (commit trong từng repo):
  - `AGENTS.md`: sự thật của dự án
  - `.claude/skills/<dự-án>-*`: script hay chạy lặp
  - `docs/knowledge/trang_thai.md`: bản gọn

### 2. Chỉ dẫn: 15 rule còn 1 lõi luôn nạp, 2 rule `paths:`, 2 skill

| Mới | Gộp từ | Nạp khi |
| --- | --- | --- |
| CLAUDE.md lõi (≤ 5 KB) | thứ tự ưu tiên; §1–4 (làm đúng việc); §5–8 rút gọn (kiểm rồi mới nói xong, giữ nhãn báo cáo, bỏ bảng skill bắt buộc); §9–10 (giữ **nguyên văn** danh sách cấm cứng và bí mật); §11 phần cốt (gộp lượt, đọc đúng đoạn, giao `quet-ma`); §15 gói trong 1 dòng | luôn |
| `rules/windows-shell.md` | §14 | `paths:` `**/*.ps1`, `**/*.bat`, `**/*.cmd`, `**/*.sh` (giống rule shell-and-patch của template) |
| `rules/tri-thuc.md` | §12, cộng giới hạn cỡ tệp tri thức của template | `paths:` `AGENTS.md`, `CLAUDE.md`, `docs/knowledge/**`, `.claude/**` |
| skill `ghi-bai-hoc` | §13 | khi gọi |
| skill `ban-giao-phien` | phần bàn giao của §11, lệnh `chi-muc` | khi gọi |
| bỏ | §2 (ponytail tự nạp rồi), bảng skill của §5, §16 (đã nằm trong `docs/`) | — |

**Đảo quyết định ngày 15/11/2026** (mỗi bước bắt buộc gọi skill):

- Từ nay chỉ gọi skill khi mô tả của nó khớp với việc đang làm.
- brainstorming và writing-plans chỉ dùng cho việc mới hoặc việc chạm nhiều tệp. Việc nhỏ đã rõ thì làm thẳng.
- Lý do: bảng bắt buộc cộng với luật «1%» sinh thêm lượt và nạp thân skill. Việc kiểm chứng thật sẽ do hook `ket-phien` canh (mục 3).
- Theo using-superpowers, CLAUDE.md đứng trên skill, nên thay đổi này có hiệu lực.

### 3. Hook trong `harness.py`

| Hook | Giữ | Bỏ hoặc đổi |
| --- | --- | --- |
| SessionStart `bat-dau` | in trạng thái ngắn | cắt còn ≤ 40 dòng (template giới hạn bàn giao 120 dòng; ở đây chặt hơn) |
| PreToolUse `canh-cong` | cổng 170K, cổng đọc tệp lớn, chặn đọc khoá | thêm: chặn vòng `sleep` chờ `tasks/*.output` (học từ guard-session-cost) |
| PostToolUse `sau-cong-cu` | đếm, dây `giao-viec` | ở đường bình thường không bơm chữ vào ngữ cảnh |
| Stop `ket-phien` | nhánh `xac-minh`: chặn 1 lần cho mỗi đợt ghi chưa kiểm, chỉ đòi một lệnh kiểm (không đòi gọi skill) | bỏ chặn ở các nhánh `ban-giao`, `bao-cao`, `tri-thuc` (`harness.py:681-707`); `ban-giao` và `tri-thuc` đổi thành lời nhắc không chặn (bàn giao đã có dây ngắt 150K); thêm cảnh báo không chặn khi tệp tri thức > 20 KB hoặc `AGENTS.md` > 12 KB |
| PreCompact `truoc-nen` | giữ nguyên | — |

Không thêm script PowerShell, vì mỗi script là thêm một tiến trình cho mỗi lệnh. Quét bí mật khi commit đã có sẵn.

### 4. Đóng script lặp thành skill

**Mẫu:** `dot-claude/skills/_TEMPLATE/SKILL.md` (học từ template).

**Công thức mô tả** (≤ 300 ký tự): «Dùng khi <tình huống, hoặc câu người dùng hay nói>. Chạy `<lệnh>` thay vì <cách tốn kém đang làm>.»

**Thân skill gồm:**

- lệnh đúng (đường dẫn venv, biến môi trường)
- đầu ra mong đợi
- bẫy đã gặp
- những việc không được làm

Chuỗi lệnh dài thì viết một script bọc trong repo, skill chỉ gọi script đó.

| Skill | Repo | Thay cho (số đo) |
| --- | --- | --- |
| `credx-chay-chuoi-bai-bao` | CredX | chuỗi `dong_bang_phien_ban --nang → so_lieu_cho_bai → ve_hinh → cap_nhat_bai_bao → cong_kiem_bai_bao → dung_goi_nop_thay` bị dựng lại bằng vòng for 24 lần |
| `credx-tra-so-lieu` | CredX | ~120 lần `python -c` tra `results/so_lieu_cho_bai.json` |
| `credx-sua-bai-bao` | CredX | `cap_nhat_bai_bao.py` (2.385 dòng) bị đọc 136 lần; skill cho bản đồ hàm và mục |
| `credx-track-changes` | CredX | `tach_ban_chi_chu.py` và `dung_track_changes.ps1` |
| `dart-manifest` | DART-ICD-10 | `generate_manifest.py --check` 93 lần, sinh lại 50 lần; bẫy CRLF |
| `dart-pilot` | DART-ICD-10 | grep/sed trên `analyze_pilot.py` (1.999 dòng); lệnh test chuẩn `PYTHONHASHSEED=0 … -m unittest tests.test_analyze_pilot` |
| `medgraph-goi-tai-lap` | MedicalGraph | ~877 lệnh unzip/sha256sum; thay bằng `kiem_goi_tai_lap.py` có sẵn |
| `ban-giao-phien` | chung | `harness.py chi-muc …` chạy 274 lần, cộng việc ghi nhật ký và trạng thái |
| `xuat-tai-lieu` | chung | `xuat_pdf.ps1` bị viết lại 14 lần, dump docx 10 lần; thay bằng một tệp `.py` riêng trong thư mục skill (không đụng `harness.py`); công cụ ra PDF lấy theo cách các bản `xuat_pdf.ps1` cũ đã dùng (xem lại transcript) |
| `ghi-bai-hoc` | chung | §13 |

### 5. Model và effort (người dùng quyết)

**Đề xuất:**

- Phiên chính mặc định chạy Sonnet, effort medium, đặt trong `~/.claude/settings.json` (toàn cục, áp cho cả 16 repo).
- Gõ `/model opus` khi lập kế hoạch lớn hoặc gỡ lỗi nhiều tầng.
- Subagent giữ như gói dở: `quet-ma` chạy Haiku, `tho-code` chạy Sonnet, `tham-dinh` chạy Opus.

Đề xuất này đảo dòng "model phiên chính giữ Opus" của gói `dieu-phoi-model`.

**Đánh đổi:** gặp việc khó, Sonnet có thể cần nhiều lượt hơn. Đo lại sau 1 tuần; nếu số lượt mỗi prompt tăng thì quay về Opus.

### 6. Sàn ngữ cảnh còn lại

- `trang_thai.md` của CredX: 23 KB xuống ≤ 8 KB, phần cũ chuyển sang `nhat_ky/`.
- Danh sách skill (~34K ký tự): phần lớn đến từ ứng dụng desktop và tài khoản claude.ai, không nằm trong `enabledPlugins` (ở đó chỉ bật superpowers và ponytail). Thợ kiểm xem có tắt được theo từng dự án không. Không tắt được thì để nguyên và ghi lại.
- Định nghĩa công cụ: đo bằng `/context` trong CLI; tắt connector không dùng theo phiên nếu làm được.

## Thứ tự làm và cách kiểm

0. **Chốt gói `dieu-phoi-model`.**
   - Kiểm: `python harness.py tu-kiem-bat-buoc` pass.
   - Sau đó hỏi người dùng có commit không.
1. **Đo mốc.**
   - Lưu số đo hiện tại: lượt mỗi prompt, sàn lượt đầu, chi phí mỗi phiên.
   - Bổ sung vào `harness.py do-ton` nếu lệnh này còn thiếu chỉ số.
2. **Chỉ dẫn.**
   - Kiểm: `wc -c` phần luôn nạp ≤ 5 KB.
   - Mở phiên thử trong một repo; rule `paths:` chỉ nạp khi chạm tệp khớp.
3. **Hook.** Thêm ca vào `tu-kiem-bat-buoc`:
   - Stop không chặn khi thiếu nhãn.
   - Stop chặn đúng 1 lần khi đã ghi tệp mà chưa kiểm.
   - Vòng `sleep` bị chặn.
4. **Skill chung, mẫu skill.**
   - Junction từng skill vào `~/.claude/skills/<tên>`, không junction cả thư mục, để không đè skill riêng của người dùng.
   - Sửa `cai-dat.ps1:40-43`: hiện script này chép skill và bỏ qua skill đã có, nên bản sửa trong repo không tới được máy.
   - Kiểm: skill hiện ra trong danh sách của phiên mới.
5. **Skill dự án** (mỗi repo hỏi riêng một lần).
   - Kiểm: chạy thật lệnh trong skill một lần, đầu ra khớp.
6. **Model và effort**, nếu được duyệt.
7. **Sau 1 tuần:** đo lại, so với mốc.

## Để thợ tự quyết

- Tên tệp rule mới và cách viết câu chữ trong CLAUDE.md lõi. Danh sách cấm cứng giữ nguyên văn.
- Vị trí script bọc trong từng repo, theo `AGENTS.md` của repo đó.
- Rule cũ chuyển vào `docs/luu-tru/`, không xoá.

## Quyết định agent tự chốt sau vòng đọc thử (người dùng soát lại)

- Hạn mức phần luôn nạp nâng từ 3 KB lên 5 KB, vì danh sách cấm cứng phải giữ nguyên văn (riêng §9–10 đã ~2 KB).
- Stop chặn theo từng đợt ghi chưa kiểm, không đặt trần theo phiên. Nhánh `tri-thuc` bỏ chặn cùng `ban-giao` và `bao-cao`.
- Skill chung nối bằng junction từng skill.
- `xuat-tai-lieu` là tệp `.py` riêng trong thư mục skill.
