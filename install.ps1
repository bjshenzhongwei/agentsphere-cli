# agentsphere-cli 一行安装脚本（Windows PowerShell）
#
# 用法:
#   irm https://raw.githubusercontent.com/bjshenzhongwei/agentsphere-cli/main/install.ps1 | iex
#
# 可选环境变量:
#   SKIP_PATCH=1  跳过华为 E2B SDK patch（sandbox login 功能需要 patch，默认安装）
#   SKIP_LOGIN=1  只安装核心功能（不含 e2b 依赖和 patch）
#   NO_CONFIG=1   跳过安装后的凭证配置询问

$ErrorActionPreference = "Stop"

function Write-Info($Message) {
    Write-Host "[install] $Message" -ForegroundColor Green
}

function Read-Answer($Prompt, $Default) {
    try {
        $answer = Read-Host $Prompt
        if ([string]::IsNullOrWhiteSpace($answer)) { return $Default }
        return $answer
    } catch {
        return $null
    }
}

$SkipPatch = if ($env:SKIP_PATCH) { $env:SKIP_PATCH -eq "1" } else { $false }
$SkipLogin = if ($env:SKIP_LOGIN) { $env:SKIP_LOGIN -eq "1" } else { $false }
$NoConfig = if ($env:NO_CONFIG) { $env:NO_CONFIG -eq "1" } else { $false }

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

if (-not $NoConfig) {
    $configFile = Join-Path $env:USERPROFILE ".agentsphere\config.toml"
    $forceArg = @()
    $shouldConfig = $false
    if (Test-Path $configFile) {
        $redo = Read-Answer "检测到已有配置，是否重新配置? [y/N]" "n"
        if ($redo -and $redo.ToLower().StartsWith("y")) {
            $shouldConfig = $true
            $forceArg = @("--force")
        }
    } else {
        $now = Read-Answer "是否现在配置 AgentSphere 凭证? [Y/n]" "y"
        if ($null -ne $now -and -not $now.ToLower().StartsWith("n")) {
            $shouldConfig = $true
        }
    }

    if ($shouldConfig) {
        $apiKey = ""
        while ([string]::IsNullOrWhiteSpace($apiKey)) {
            $apiKey = Read-Answer "API Key（控制台“API Key管理”页面创建，必填）" ""
        }
        $region = Read-Answer "区域 [cn-east-3/cn-north-4/cn-south-1/cn-southwest-2]（回车默认 cn-north-4）" "cn-north-4"
        $sandboxUrl = Read-Answer "数据面网关域名（控制台 沙箱模板详情 → 网络配置 → 入站网关“公网域名”；回车跳过）" ""

        $initArgs = @("init", "--api-key", $apiKey, "--region", $region) + $forceArg
        if (-not [string]::IsNullOrWhiteSpace($sandboxUrl)) {
            $initArgs += @("--sandbox-url", $sandboxUrl)
        }
        agentsphere @initArgs
    }
}

Write-Info "已安装: $(agentsphere --version)"
if (-not (Test-Path (Join-Path $env:USERPROFILE ".agentsphere\config.toml"))) {
    Write-Info "下一步: agentsphere init --api-key <你的API Key> --region <区域>"
}
Write-Info "文档: https://github.com/bjshenzhongwei/agentsphere-cli"
