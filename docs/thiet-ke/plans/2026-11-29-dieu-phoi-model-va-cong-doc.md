# Điều phối subagent theo model + vá hai cổng tốn quota

**Mục tiêu:** việc rẻ chạy model rẻ một cách mặc định (không dựa vào trí nhớ của agent), và harness thôi tự đẻ lượt thừa.

**Bằng chứng (log MedicalGraph 24–29/11):** phiên chính Opus tự làm 166 lượt `Bash` dò tìm, cả repo chỉ 1 subagent;
`verification-before-completion` gọi 13 lần / 9 lần Stop chặn trong một phiên; `Read` notebook kèm `offset/limit`
vẫn trả cả tệp (42K ký tự), `main.log` 194 KB lọt cổng 200 KB.

## Sẽ sửa · Có thể ảnh hưởng · Không đụng tới

- Sẽ sửa: `harness.py` (2 cổng, lệnh `nb`, dây ngắt giao việc, tự kiểm), `dot-claude/agents/{quet-ma,tho-code,tham-dinh}.md`
  (mới), `DINH-TUYEN.md` (bảng model), `codevstdio/.claude/rules/11-...md` (dòng Model), `cai-dat.ps1` + `README.md` (cài agents).
- Cài lên máy: junction `~/.claude/agents` → `dot-claude/agents`.
- Có thể ảnh hưởng: mọi phiên (hook `canh-cong`, `sau-cong-cu`, `ket-phien`).
- Không đụng tới: `~/.claude/settings.json` (model phiên chính giữ Opus), mod `cheapest-model`, repo dự án.

## Bước

1. Test tự kiểm trước (phải hỏng): skill xác minh gọi một lần/phiên; `.ipynb` > 20 KB kèm offset vẫn bị chặn;
   `.txt` 70 KB bị chặn; 10 lượt đọc liền gợi ý `quet-ma`; `nb` liệt kê / in cell → kiểm: `python harness.py tu-kiem-bat-buoc` hỏng đúng chỗ.
2. `thieu_xac_minh`: cờ skill không đặt lại sau mỗi lần ghi; chỉ lệnh kiểm phải đi sau lần ghi cuối → kiểm: tự kiểm.
3. `cong_doc_lon`: `.ipynb` > `NGUONG_NOTEBOOK` (20 KB) cho lần đọc đầu (NotebookEdit đòi Read trước), chặn đọc lại
   tệp chưa đổi dù khác offset, chỉ sang `harness.py nb`; `NGUONG_DOC_LON` 200 KB → 60 KB → kiểm: tự kiểm.
4. Lệnh `nb <tệp> [i]`: không `i` → mỗi cell một dòng; có `i` → nguồn cell → kiểm: tự kiểm + chạy trên notebook thật.
5. Dây ngắt `giao-viec`: phiên chính (không `agent_id`) có `NGUONG_GIAO_VIEC` = 10 lượt Read/Grep/Glob/Bash liền không
   ghi tệp, không gọi Agent → nhắc một lần mỗi chuỗi → kiểm: tự kiểm.
6. Ba agent ghim model + junction + bảng định tuyến → kiểm: tệp có frontmatter hợp lệ, `~/.claude/agents` trỏ đúng;
   thử gọi `quet-ma` một lần xem chạy Haiku.
7. Rà diff, báo cáo §8.
