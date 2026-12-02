---
paths:
  - "**/*.py"
  - "**/*.ipynb"
  - "**/pyproject.toml"
  - "**/requirements*.txt"
---

## Python (nạp khi chạm tệp Python)

- Chạy bằng interpreter của venv repo (`.venv\Scripts\python`, `venv\Scripts\python`, conda env ghi trong `AGENTS.md`),
  không `python` toàn cục; thiếu thư viện → hỏi, không `pip install` ngoài venv.
- Kiểm: lệnh test trong `AGENTS.md`; không có thì `python -m pytest -x -q <đúng tệp test>` trước, cả bộ sau.
- Sửa lỗi → thêm test tái hiện vào thư mục test sẵn có của repo rồi mới sửa mã.
- Không che lỗi bằng `skip` / `xfail` / `# noqa` / `# type: ignore` / nới cấu hình pytest-ruff-mypy (hook `gian-lan` hỏi).
- `.ipynb`: đọc bằng `python ~/.claude/harness/harness.py nb <tệp> [i]`, không `Read` cả notebook; sửa bằng `NotebookEdit`.
- Không để `print` gỡ lỗi, đường dẫn tuyệt đối máy mình, hay seed ngẫu nhiên đổi lặng lẽ trong mã nộp.
