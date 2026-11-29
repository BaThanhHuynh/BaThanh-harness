"""Xuất .docx -> PDF (Word COM) và đọc chữ từ .docx. Chỉ stdlib.

Dùng: xuat_tai_lieu.py chu <tệp.docx> | pdf <tệp.docx> [ra.pdf] | tu-kiem
"""
import os
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

PS = r"""
$w = New-Object -ComObject Word.Application
$w.Visible = $false
try {
    $d = $w.Documents.Open($env:XTL_VAO, $false, $true)
    $d.ExportAsFixedFormat($env:XTL_RA, 17)
    $d.Close($false)
} finally { $w.Quit() }
"""


def chu(docx):
    """Chữ trong word/document.xml: <w:t> -> chữ, <w:tab/> -> tab, hết </w:p> -> xuống dòng; bỏ \\n cuối."""
    with zipfile.ZipFile(docx) as z:
        xml = z.read("word/document.xml").decode("utf-8")
    kq = []
    for m in re.finditer(r"<w:t(?:\s[^>]*)?>(.*?)</w:t>|<w:tab\s*/>|</w:p>", xml, re.S):
        s = m.group(0)
        kq.append(m.group(1).replace("&lt;", "<").replace("&gt;", ">").replace("&quot;", '"').replace("&amp;", "&")
                  if s.startswith("<w:t") and not s.startswith("<w:tab") else "\t" if s.startswith("<w:tab") else "\n")
    return "".join(kq).rstrip("\n")


def pdf(docx, ra=None):
    docx = Path(docx).resolve()
    ra = Path(ra).resolve() if ra else docx.with_suffix(".pdf")
    r = subprocess.run(["powershell", "-NoProfile", "-Command", PS], capture_output=True,
                       env={**os.environ, "XTL_VAO": str(docx), "XTL_RA": str(ra)})
    if r.returncode:
        sys.stderr.write(r.stderr.decode("utf-8", errors="replace"))
        raise SystemExit(1)
    return ra


def tu_kiem():
    xml = '<w:document xmlns:w="x"><w:body><w:p><w:r><w:t>Xin chào</w:t></w:r></w:p>' \
          '<w:p><w:r><w:t>dòng</w:t><w:tab/><w:t>2</w:t></w:r></w:p></w:body></w:document>'
    with tempfile.TemporaryDirectory() as t:
        p = Path(t) / "a.docx"
        with zipfile.ZipFile(p, "w") as z:
            z.writestr("word/document.xml", xml)
        assert chu(p) == "Xin chào\ndòng\t2", repr(chu(p))
    print("tự kiểm xuat_tai_lieu: đạt.")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    a = sys.argv[1:]
    if a[:1] == ["tu-kiem"]:
        tu_kiem()
    elif a[:1] == ["chu"] and len(a) == 2:
        print(chu(a[1]))
    elif a[:1] == ["pdf"] and len(a) in (2, 3):
        print(pdf(*a[1:]))
    else:
        raise SystemExit(__doc__)
