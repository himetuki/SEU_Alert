# SEU_Alert 便携版启动器（PowerShell 脚本支持 Authenticode 签名）
$ErrorActionPreference = "Stop"
$exe = Join-Path $PSScriptRoot "seu_alert.exe"
if (-not (Test-Path -LiteralPath $exe)) {
    throw "找不到 seu_alert.exe，请解压完整的便携包后再启动。"
}
Write-Host "正在启动 SEU_Alert 管理后台..."
Start-Process -FilePath $exe -WorkingDirectory $PSScriptRoot -Wait
Write-Host "后台窗口已关闭。"