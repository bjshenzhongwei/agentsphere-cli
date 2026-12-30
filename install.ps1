# agentsphere-cli 一行安装脚本（Windows PowerShell）
#
# 用法:
#   irm https://raw.githubusercontent.com/bjshenzhongwei/agentsphere-cli/main/install.ps1 | iex
#
# 可选环境变量:
#   SKIP_PATCH=1  跳过华为 E2B SDK patch（sandbox login 功能需要 patch，默认安装）
#   SKIP_LOGIN=1  只安装核心功能（不含 e2b 依赖和 patch）

$ErrorActionPreference = "Stop"

function Write-Info($Message) {
    Write-Host "[install] $Message" -ForegroundColor Green
}

$SkipPatch = if ($env:SKIP_PATCH) { $env:SKIP_PATCH -eq "1" } else { $false }
$SkipLogin = if ($env:SKIP_LOGIN) { $env:SKIP_LOGIN -eq "1" } else { $false }

if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    Write-Info "未检测到 uv，正在安装 uv ..."
    powershell -ExecutionPolicy ByPass -Command "irm https://astral.sh/uv/install.ps1 | iex"
    $env:PATH = "$env:USERPROFILE\.local\bin;$env:PATH"
}

if ($SkipLogin) {
    Write-Info "安装 agentsphere-cli（核心功能）..."
    uv tool install --upgrade agentsphere-cli
} elseif ($SkipPatch) {
    Write-Info "安装 agentsphere-cli[login] ..."
    uv tool install --upgrade "agentsphere-cli[login]"
} else {
    Write-Info "下载华为 E2B SDK patch（login 需要）..."
    $PatchWhl = Join-Path $env:TEMP "agentsphere_e2b_patch-0.2.0-py3-none-any.whl"
    Invoke-WebRequest -Uri "https://cci-cn-south-4.obs.cn-south-4.myhuaweicloud.com/agentsphere-e2b-patch/agentsphere_e2b_patch-0.2.0-py3-none-any.whl" -OutFile $PatchWhl
    Write-Info "安装 agentsphere-cli[login]（含 patch）..."
    uv tool install --upgrade "agentsphere-cli[login]" --with $PatchWhl
}

$env:PATH = "$env:USERPROFILE\.local\bin;$env:PATH"

Write-Info "已安装: $(agentsphere --version)"
Write-Info "下一步: agentsphere init --api-key <你的API Key> --region <区域>"
Write-Info "文档: https://github.com/bjshenzhongwei/agentsphere-cli"
