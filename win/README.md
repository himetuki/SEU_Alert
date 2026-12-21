# win/ · Windows 便携版构建源码

Windows 平台专用的构建源码集中在此目录，**产物仍输出到项目根 `dist/`**（`dist/` 已 gitignore）。

| 文件 | 作用 |
|---|---|
| `build_portable.ps1` | PyInstaller one-dir 打包脚本：产出 `dist/seu_alert-portable-win/` 与 `dist/seu_alert-portable-win.zip` |
| `portable_entry.py` | 便携版入口：启动后台管理（`seu_alert.admin.main(open_browser=True)`） |
| `portable_start.ps1` | 随包启动器：调用已签名的主程序，自身也可签署（`.bat` 不支持 Authenticode，故使用 PowerShell） |
| `sign_portable.ps1` | 创建/查找自签名代码签名证书，签署并校验 EXE 与启动脚本，生成证书信任脚本 |

## 本地构建

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File win\build_portable.ps1
# 或（推荐）用 PowerShell 7：
pwsh -NoProfile -ExecutionPolicy Bypass -File win\build_portable.ps1
```

脚本优先用项目内 `.venv\Scripts\python.exe`，找不到则回退到 `python`（CI 走这条）。
产物 `dist\seu_alert-portable-win\` 整个文件夹（或 zip）发给使用者，双击 `seu_alert.exe` 或
`启动.ps1` 即可。默认会对 EXE、启动器与证书安装脚本签名并逐个验证；找不到证书时构建失败，
不会静默产出未签名包。需要临时产出未签名包时显式加 `-SkipSigning`。

### 签名配置

证书存放在当前 Windows 用户的证书存储中，**不导出私钥、不把密码写入项目**。首次构建可先创建：

```powershell
powershell -ExecutionPolicy Bypass -File win\sign_portable.ps1 -CreateCertificate
# 查看证书
Get-ChildItem Cert:\CurrentUser\My -CodeSigningCert
```

之后直接构建即可自动签署。也可指定已有证书（例如将来换商业证书）：

```powershell
powershell -ExecutionPolicy Bypass -File win\build_portable.ps1 `
  -CertificateSubject "CN=SEU_Alert Local Developer" `
  -CertificateThumbprint "..." `
  -TimestampUrl "http://timestamp.digicert.com"
```

构建产物附带 `SEU_Alert-Root.cer` 和 `安装证书.ps1`。使用者首次运行若被拦截，按
`使用说明.md` 安装随包证书；证书脚本会校验指纹，防止装到来历不明的证书。

> **限制**：自签名证书能让 Windows 显示发布者、验证文件完整性，但不能保证 SmartScreen
> 直接放行。商业 Authenticode 证书 + 时间戳 + 下载信誉才能显著降低拦截概率。

> ⚠️ **`build_portable.ps1` 必须保留 UTF-8 BOM**（文件头 `EF BB BF`）。脚本内含中文字符串，
> Windows PowerShell 5.1 会把**无 BOM 的 UTF-8** 按 ANSI 解析，导致语法错误、构建失败。
> 用编辑器改动该文件后请确认 BOM 未被去掉；CI 已固定用 `pwsh`（PowerShell 7）执行。

## CI 构建

GitHub Actions 工作流 `.github/workflows/build.yml` 的 `win` job：
`windows-latest` → `setup-python` → 装依赖 → 跑本脚本 → 上传 artifact / Release。

## 关联

- 使用者说明：[docs/portable-readme.md](../docs/portable-readme.md)
- 操作手册：[docs/runbook.md](../docs/runbook.md)（第 11 节便携版打包）
- Linux 服务器版：[linux/](../linux/)
