# SEU_Alert Windows 便携版签名与校验。
# 证书默认查找当前用户的「个人」存储；不导出私钥，不把密码写入文件。
# 用法示例：
#   powershell -ExecutionPolicy Bypass -File win\sign_portable.ps1 -CreateCertificate
#   powershell -ExecutionPolicy Bypass -File win\sign_portable.ps1 -Thumbprint ABC...
param(
    [string]$PackageDir = "",
    [string]$Subject = "CN=SEU_Alert Local Developer",
    [string]$Thumbprint = "",
    [string]$TimestampUrl = "",
    [switch]$CreateCertificate,
    [switch]$VerifyOnly,
    [switch]$IncludeTrustInstaller
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
if (-not $PackageDir) { $PackageDir = Join-Path $Root "dist\seu_alert-portable-win" }
$PackageDir = (Resolve-Path -LiteralPath $PackageDir).Path

function Get-CodeCertificate {
    param([string]$Thumbprint, [string]$Subject)
    $certs = @(Get-ChildItem Cert:\CurrentUser\My -CodeSigningCert -ErrorAction Stop |
        Where-Object { $_.HasPrivateKey -and $_.NotAfter -gt (Get-Date).AddDays(30) })
    if ($Thumbprint) {
        $match = $certs | Where-Object { $_.Thumbprint -eq $Thumbprint }
    } else {
        $match = $certs | Where-Object { $_.Subject -eq $Subject } | Sort-Object NotAfter -Descending
    }
    if (-not $match) {
        throw "找不到可用的代码签名证书（Subject=$Subject，Thumbprint=$Thumbprint）。请用 -CreateCertificate 创建，或指定 -Thumbprint。"
    }
    return $match | Select-Object -First 1
}

if ($CreateCertificate) {
    if ($Thumbprint) { throw "-CreateCertificate 与 -Thumbprint 不能同时使用。" }
    $existing = Get-ChildItem Cert:\CurrentUser\My -CodeSigningCert |
        Where-Object { $_.Subject -eq $Subject -and $_.HasPrivateKey -and $_.NotAfter -gt (Get-Date) } |
        Select-Object -First 1
    if (-not $existing) {
        $existing = New-SelfSignedCertificate -Type CodeSigningCert -Subject $Subject `
            -CertStoreLocation Cert:\CurrentUser\My -KeyAlgorithm RSA -KeyLength 3072 `
            -HashAlgorithm SHA256 -NotAfter (Get-Date).AddYears(5)
        Write-Host "已创建自签名代码签名证书：$($existing.Thumbprint)（仅当前用户可用）"
    }
    $Thumbprint = $existing.Thumbprint
}

$Cert = Get-CodeCertificate -Thumbprint $Thumbprint -Subject $Subject
if ($IncludeTrustInstaller) {
    $TrustScript = Join-Path $PackageDir "安装证书.ps1"
    $CertPath = Join-Path $PackageDir "SEU_Alert-Root.cer"
    $Cert | Export-Certificate -FilePath $CertPath | Out-Null
    $thumb = $Cert.Thumbprint
    $content = @'
# 将 SEU_Alert 自签名根证书安装到当前用户的「受信任的根证书颁发机构」。
# 需要时请右键「以管理员身份运行」。只信任随软件附带的证书，不要安装来源不明的证书。
$ErrorActionPreference = "Stop"
$expected = "__THUMBPRINT__"
$certPath = Join-Path $PSScriptRoot "SEU_Alert-Root.cer"
$cert = New-Object System.Security.Cryptography.X509Certificates.X509Certificate2($certPath)
if ($cert.Thumbprint -ne $expected) { throw "证书指纹不匹配，已停止。请重新获取完整安装包。" }
if ($cert.Subject -ne $cert.Issuer -or $cert.NotAfter -le (Get-Date)) {
    throw "证书不是有效的自签名根证书。"
}
$store = New-Object System.Security.Cryptography.X509Certificates.X509Store("Root", "CurrentUser")
try {
    $store.Open([System.Security.Cryptography.X509Certificates.OpenFlags]::ReadWrite)
    $store.Add($cert)
    Write-Host "证书已安装到当前用户的受信任根证书。"
} finally { $store.Close() }
'@
    Set-Content -LiteralPath $TrustScript -Value ($content.Replace("__THUMBPRINT__", $thumb)) -Encoding UTF8
}
$Targets = @()
$Exe = Join-Path $PackageDir "seu_alert.exe"
if (Test-Path -LiteralPath $Exe) { $Targets += $Exe }
foreach ($name in @("启动.ps1", "start.ps1", "安装证书.ps1")) {
    $path = Join-Path $PackageDir $name
    if (Test-Path -LiteralPath $path) { $Targets += $path }
}
if (-not $Targets) { throw "便携目录中没有可签名的文件：$PackageDir" }

if (-not $VerifyOnly) {
    $SignArgs = @{
        Certificate = $Cert
        HashAlgorithm = "SHA256"
    }
    if ($TimestampUrl) { $SignArgs.TimeStampServer = $TimestampUrl }
    foreach ($path in $Targets) {
        Set-AuthenticodeSignature -FilePath $path @SignArgs | Out-Null
        Write-Host "已签名：$(Split-Path -Leaf $path)"
    }
}

$Failed = 0
foreach ($path in $Targets) {
    $status = Get-AuthenticodeSignature -FilePath $path
    $valid = $status.Status -eq [System.Management.Automation.SignatureStatus]::Valid
    # 自签名证书尚未被接收者信任时，Windows 返回 UnknownError + 不受信任提示；
    # 这不代表签名损坏。构建机安装根证书后应达到 Valid。
    $untrusted = $status.Status -eq [System.Management.Automation.SignatureStatus]::UnknownError -and
        $status.StatusMessage -match "not trusted|untrusted" -and
        $status.SignerCertificate -and $status.SignerCertificate.Thumbprint -eq $Cert.Thumbprint
    if (-not $valid -and -not $untrusted) { $Failed++ }
    $label = if ($valid) { "通过" } elseif ($untrusted) { "签名有效（根证书待信任）" } else { "失败" }
    Write-Host ("[{0}] {1} — {2}" -f $label, (Split-Path -Leaf $path), $status.Status)
}
if ($Failed -gt 0) { throw "有 $Failed 个文件签名验证失败。" }
Write-Host "签名校验完成：$($Targets.Count) 个文件。"
