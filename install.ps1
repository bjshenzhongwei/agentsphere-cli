# agentsphere-cli 一行安装脚本（Windows PowerShell）
#
# 用法:
#   irm https://raw.githubusercontent.com/bjshenzhongwei/agentsphere-cli/main/install.ps1 | iex
#
# 可选环境变量:
#   WITH_PATCH=1  同时安装华为 E2B SDK patch（sandbox login 功能需要）
#   SKIP_LOGIN=1 只安装核心功能（不含 e2b 依赖）

$ErrorActionPreference = "Stop"

function Write-Info($Message) {
    Write-Host "[install] $Message" -ForegroundColor Green
}

$WithPatch = if ($env:WITH_PATCH) { $env:WITH_PATCH -eq "1" } else { $false }
$SkipLogin = if ($env:SKIP_LOGIN) { $env:SKIP_LOGIN -eq "1" } else { $false }

if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    Write-Info "未检测到 uv，正在安装 uv ..."
    powershell -ExecutionPolicy ByPass -Command "irm https://astral.sh/uv/install.ps1 | iex"
    $env:PATH = "$env:USERPROFILE\.local\bin;$env:PATH"
}

if ($SkipLogin) {
    $Spec = "agentsphere-cli"
} else {
    $Spec = "agentsphere-cli[login]"
}

if ($WithPatch) {
    Write-Info "下载华为 E2B SDK patch ..."
    $PatchWhl = Join-Path $env:TEMP "agentsphere_e2b_patch-0.2.0-py3-none-any.whl"
    Invoke-WebRequest -Uri "https://cci-cn-south-4.obs.cn-south-4.myhuaweicloud.com/agentsphere-e2b-patch/agentsphere_e2b_patch-0.2.0-py3-none-any.whl" -OutFile $PatchWhl
    Write-Info "安装 $Spec（含 patch）..."
    uv tool install --upgrade $Spec --with $PatchWhl
} else {
    Write-Info "安装 $Spec ..."
    uv tool install --upgrade $Spec
}

$env:PATH = "$env:USERPROFILE\.local\bin;$env:PATH"

Write-Info "已安装: $(agentsphere --version)"
Write-Info "下一步: agentsphere init --api-key <你的API Key> --region <区域>"
Write-Info "文档: https://github.com/bjshenzhongwei/agentsphere-cli"
