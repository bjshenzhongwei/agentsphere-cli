# agentsphere-cli 一行卸载脚本（Windows PowerShell）
#
# 用法:
#   irm https://raw.githubusercontent.com/bjshenzhongwei/agentsphere-cli/main/uninstall.ps1 | iex
#
# 可选环境变量:
#   NO_CONFIRM=1  不询问，直接删除配置目录 ~/.agentsphere
#   KEEP_CONFIG=1 不询问，保留配置目录

$ErrorActionPreference = "Stop"

function Write-Info($Message) {
    Write-Host "[uninstall] $Message" -ForegroundColor Green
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

if (Get-Command uv -ErrorAction SilentlyContinue) {
    $installed = uv tool list 2>$null | Select-String "^agentsphere-cli"
    if ($installed) {
        Write-Info "卸载 agentsphere-cli ..."
        uv tool uninstall agentsphere-cli
    } else {
        Write-Info "未发现已安装的 agentsphere-cli"
    }
} else {
    Write-Info "未检测到 uv"
}

$configDir = Join-Path $env:USERPROFILE ".agentsphere"
if (Test-Path $configDir) {
    $keep = if ($env:KEEP_CONFIG) { $env:KEEP_CONFIG -eq "1" } else { $false }
    $noConfirm = if ($env:NO_CONFIRM) { $env:NO_CONFIRM -eq "1" } else { $false }
    $rmConfig = $false
    if ($keep) {
        Write-Info "按要求保留配置目录 $configDir"
    } elseif ($noConfirm) {
        $rmConfig = $true
    } else {
        $answer = Read-Answer "是否删除配置目录 $configDir（含 API Key）? [y/N]" "n"
        if ($null -ne $answer -and $answer.ToLower().StartsWith("y")) {
            $rmConfig = $true
        }
    }
    if ($rmConfig) {
        Remove-Item -Recurse -Force $configDir
        Write-Info "已删除 $configDir"
    } else {
        Write-Info "保留配置目录 $configDir"
    }
}

Write-Info "卸载完成"
