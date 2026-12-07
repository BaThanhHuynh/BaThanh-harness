# Cài harness lên máy mới (chạy lại nhiều lần vô hại: cái gì có rồi thì bỏ qua).
#   git clone https://github.com/BaThanhHuynh/BaThanh-harness.git D:\codevstdio\BaThanh-harness
#   powershell -ExecutionPolicy Bypass -File D:\codevstdio\BaThanh-harness\cai-dat.ps1
param(
    [string]$HopDong = "D:\codevstdio",        # thư mục gốc chứa các dự án; khác mặc định thì sửa HOP_DONG trong harness.py
    [string]$ClaudeDir = "$HOME\.claude"
)
$ErrorActionPreference = "Stop"
$Repo = $PSScriptRoot

function Noi($duong, $dich) {
    $it = Get-Item $duong -Force -ErrorAction SilentlyContinue
    # Junction trỏ chỗ cũ (đổi cấu trúc thư mục 30/11) -> gỡ junction (không đụng dữ liệu đích) rồi nối lại.
    if ($it -and ($it.Attributes -band [IO.FileAttributes]::ReparsePoint) -and ($it.Target -replace '^\\\\\?\\', '') -ne $dich) {
        [IO.Directory]::Delete($duong); Write-Host "  gỡ junction cũ: $duong -> $($it.Target)"; $it = $null
    }
    if ($it) { Write-Host "  bỏ qua (đã có): $duong"; return }
    New-Item -ItemType Directory -Force (Split-Path $duong) | Out-Null
    New-Item -ItemType Junction -Path $duong -Target $dich | Out-Null
    Write-Host "  nối: $duong -> $dich"
}

Write-Host "1. Junction"
Noi "$ClaudeDir\harness" $Repo
Noi "$HopDong\.claude\rules" "$Repo\workspace\.claude\rules"
Noi "$ClaudeDir\agents" "$Repo\claude-home\agents"
# Rule theo ngôn ngữ (paths:) phải ở cấp user: rule ở thư mục cha của repo không nạp (đo 01/12 bằng canary `claude -p`).
Noi "$ClaudeDir\rules" "$Repo\claude-home\rules"

Write-Host "2. Hợp đồng CLAUDE.md"
# Bản chép, không dùng `@~/...`: import ngoài dự án chỉ nạp khi từng dự án đã duyệt (30/11: 10/13 chưa, -p không nạp).
# Nguồn là bản trong repo; bản chép lệch thì harness.py bat-dau cảnh báo đầu phiên.
if (Test-Path "$HopDong\CLAUDE.md") { Write-Host "  bỏ qua (đã có)" }
else { Copy-Item "$Repo\workspace\CLAUDE.md" "$HopDong\CLAUDE.md"; Write-Host "  chép xong" }

Write-Host "3. Git hook đồng bộ"
git -C $Repo config core.hooksPath git-hooks/harness
# Repo dự án: hook quét bí mật khi commit. Repo clone/init sau này tự nhận qua init.templateDir;
# repo đã có thì `git init` lại chỉ thêm hook còn thiếu, không ghi đè hook sẵn có.
$mau = git config --global --get init.templateDir
if (-not $mau -or $mau -like "*/harness/git-template") {   # chưa có, hoặc còn trỏ chỗ cũ trước 30/11
    git config --global init.templateDir (("$ClaudeDir\harness\git-hooks\template") -replace '\\', '/')
}
Write-Host "  init.templateDir = $(git config --global --get init.templateDir)"
foreach ($d in Get-ChildItem "$HopDong\repo" -Directory -ErrorAction SilentlyContinue) {
    if (Test-Path "$($d.FullName)\.git") { git -C $d.FullName init -q; Write-Host "  hook: $($d.Name)" }
}

Write-Host "4. Skill tự cài"
New-Item -ItemType Directory -Force "$ClaudeDir\skills" | Out-Null
foreach ($s in Get-ChildItem "$Repo\claude-home\skills" -Directory | Where-Object { $_.Name -notlike "_*" }) {
    $dich = "$ClaudeDir\skills\$($s.Name)"
    if ((Test-Path $dich) -and -not ((Get-Item $dich).Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        Write-Host "  bản chép cũ: xoá tay rồi chạy lại để nối: $dich"
    } else { Noi $dich $s.FullName }
}

Write-Host "4b. Skill lõi lấy từ kho (danh sách claude-home\skill-loi.txt, tải từ GitHub theo commit đã ghim)"
python "$Repo\harness.py" skill dong-bo --loi

Write-Host "5. settings.json"
$caiDat = "$ClaudeDir\settings.json"
if (Test-Path $caiDat) {
    Write-Host "  đã có -> gộp tay khối hooks/permissions từ $Repo\claude-home\settings.json"
} else {
    # đường dẫn trong bản chép là của máy gốc -> đổi sang HOME của máy này; ghi UTF-8 không BOM
    $nd = (Get-Content "$Repo\claude-home\settings.json" -Raw -Encoding UTF8) -replace 'C:/Users/dell', ($HOME -replace '\\', '/')
    [IO.File]::WriteAllText($caiDat, $nd, (New-Object Text.UTF8Encoding $false))
    Write-Host "  chép xong (đã đổi đường dẫn sang $HOME)"
}

Write-Host "6. Plugin - chạy trong Claude Code:"
$cho = Get-Content "$Repo\claude-home\plugins\known_marketplaces.json" -Raw -Encoding UTF8 | ConvertFrom-Json
foreach ($m in $cho.PSObject.Properties) { Write-Host "  /plugin marketplace add $($m.Value.source.repo)" }
$pl = Get-Content "$Repo\claude-home\plugins\installed_plugins.json" -Raw -Encoding UTF8 | ConvertFrom-Json
foreach ($p in $pl.plugins.PSObject.Properties) { Write-Host "  /plugin install $($p.Name)" }

Write-Host "7. MCP: thêm bằng 'claude mcp add' theo $Repo\claude-home\mcp-servers.json (điền lại giá trị <dien-tay>)"

Write-Host "7b. Antigravity (agy): hợp đồng, hook, skill, subagent vào ~/.gemini"
if (Get-Command agy -ErrorAction SilentlyContinue) { python "$Repo\tac-tu\agy\dung.py" }
else { Write-Host "  bỏ qua (máy không có agy)" }

Write-Host "8. Tự kiểm"
python "$Repo\harness.py" tu-kiem-bat-buoc
