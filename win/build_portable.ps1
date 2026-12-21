# QQ消息集散 · Windows 便携版构建脚本
# 用法：
#   本地：powershell -NoProfile -ExecutionPolicy Bypass -File win\build_portable.ps1
#   CI：  powershell -NoProfile -ExecutionPolicy Bypass -File win\build_portable.ps1 -Python python
# 产物：dist\seu_alert-portable-win\（整个文件夹拷给使用者即可，无需 Python）
#      dist\seu_alert-portable-win.zip（用于 GitHub Release 分发）
# 说明：入口 win\portable_entry.py；schema.sql 用绝对路径（PyInstaller 把相对路径解析到 spec 目录）。
# 默认使用自签名代码签名证书签名并校验；无证书可用 -SkipSigning 跳过。

param(
    [string]$Python = "",
    [string]$OutDir = "",
    [string]$CertificateSubject = "CN=SEU_Alert Local Developer",
    [string]$CertificateThumbprint = "",
    [string]$TimestampUrl = "",
    [switch]$SkipSigning
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

if (-not $Python) {
    $Venv = Join-Path $Root ".venv\Scripts\python.exe"
    if (Test-Path $Venv) { $Python = $Venv } else { $Python = "python" }
}
if (-not $OutDir) { $OutDir = Join-Path $Root "dist\seu_alert-portable-win" }

# 让 PyInstaller 能找到 src 下的 seu_alert（本地 venv 已装时亦无害）
$env:PYTHONPATH = "$Root\src" + $(if ($env:PYTHONPATH) { ";$env:PYTHONPATH" } else { "" })

Write-Host "[1/6] 使用 Python: $Python"
& $Python -c "import seu_alert" 2>$null
if ($LASTEXITCODE -ne 0) { Write-Error "seu_alert 不可导入（先 pip install -e . 或设 PYTHONPATH=src）" }

Write-Host "[2/6] 安装构建依赖 pyinstaller ..."
& $Python -m pip install -q pyinstaller
if ($LASTEXITCODE -ne 0) { Write-Error "pyinstaller 安装失败" }

Write-Host "[3/6] PyInstaller one-dir 打包 ..."
$Schema = Join-Path $Root "src\seu_alert\store\schema.sql"
if (Test-Path "build\seu_alert") { Remove-Item -Recurse -Force "build\seu_alert" }
if (Test-Path "dist\seu_alert") { Remove-Item -Recurse -Force "dist\seu_alert" }
& $Python -m PyInstaller --noconfirm --clean --onedir --windowed --name seu_alert `
  --distpath dist --workpath build --specpath build `
  --add-data "$Schema;seu_alert/store" `
  --paths "$Root\src" `
  --hidden-import flask --hidden-import jinja2 --hidden-import yaml `
  --hidden-import httpx --hidden-import aiosqlite --hidden-import cryptography `
  --hidden-import dateparser --hidden-import apscheduler --hidden-import websockets `
  --collect-submodules seu_alert `
  win\portable_entry.py
if ($LASTEXITCODE -ne 0) { Write-Error "PyInstaller 打包失败" }

Write-Host "[4/6] 组装便携目录 dist\seu_alert-portable-win ..."
if (Test-Path $OutDir) { Remove-Item -Recurse -Force $OutDir }
New-Item -ItemType Directory -Path $OutDir | Out-Null
Copy-Item -Recurse "dist\seu_alert\*" $OutDir
New-Item -ItemType Directory -Path (Join-Path $OutDir "config") -Force | Out-Null
Copy-Item "config\*.yml" $OutDir\config\
Copy-Item "config\subscriptions.yml.example" $OutDir\config\   # 订阅模板（真实 subscriptions.yml 首次运行自动生成）
Copy-Item ".env.example" $OutDir\.env.example
Copy-Item "docs\portable-readme.md" $OutDir\使用说明.md
Copy-Item "win\README.md" $OutDir\WIN-README.md
# 给使用者一份可直接编辑的 .env（预设 file,pushplus 双出口）
Copy-Item "$OutDir\.env.example" "$OutDir\.env"
(Get-Content "$OutDir\.env") -replace '^DELIVER_MODE=file$', 'DELIVER_MODE=file,pushplus' |
  Set-Content "$OutDir\.env" -Encoding UTF8
Copy-Item "win\portable_start.ps1" "$OutDir\启动.ps1"

Write-Host "[5/6] 签名并校验便携版 ..."
if (-not $SkipSigning) {
    $signArgs = @{
        PackageDir = $OutDir
        Subject = $CertificateSubject
        Thumbprint = $CertificateThumbprint
        IncludeTrustInstaller = $true
    }
    if ($TimestampUrl) { $signArgs.TimestampUrl = $TimestampUrl }
    & (Join-Path $PSScriptRoot "sign_portable.ps1") @signArgs
    if ($LASTEXITCODE -ne 0) { Write-Error "便携版签名失败" }
} else {
    Write-Host "已跳过签名（-SkipSigning）；产物可能被 SmartScreen 拦截。"
}

Write-Host "[6/6] 打包 zip ..."
$Zip = Join-Path $Root "dist\seu_alert-portable-win.zip"
if (Test-Path $Zip) { Remove-Item -Force $Zip }
Compress-Archive -Path (Join-Path $OutDir "*") -DestinationPath $Zip

Write-Host "完成：$OutDir（含 $Zip）"
Get-ChildItem $OutDir | Select-Object Mode, Length, Name | Format-Table -AutoSize
Write-Host "把整个 seu_alert-portable-win 文件夹（或 zip）发给使用者；使用者双击 seu_alert.exe 或运行 启动.ps1 即可。"
if (-not $SkipSigning) {
    Write-Host "首次运行如遇未知发布者/SmartScreen 提示，请按 使用说明.md 中的签名说明安装随包证书后再运行。"
}
