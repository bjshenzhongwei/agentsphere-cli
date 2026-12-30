#!/usr/bin/env bash
set -euo pipefail

# agentsphere-cli 一行安装脚本
#
# 用法:
#   curl -fsSL https://raw.githubusercontent.com/bjshenzhongwei/agentsphere-cli/main/install.sh | bash
#
# 可选环境变量:
#   SKIP_PATCH=1  跳过华为 E2B SDK patch（sandbox login 功能需要 patch，默认安装）
#   SKIP_LOGIN=1  只安装核心功能（不含 e2b 依赖和 patch）
#   NO_CONFIG=1   跳过安装后的凭证配置询问

SKIP_PATCH="${SKIP_PATCH:-0}"
SKIP_LOGIN="${SKIP_LOGIN:-0}"
NO_CONFIG="${NO_CONFIG:-0}"

info() { printf '\033[1;32m[install]\033[0m %s\n' "$*"; }

INTERACTIVE=0
if [ -r /dev/tty ] && exec 3</dev/tty 2>/dev/null; then
  INTERACTIVE=1
fi

if ! command -v uv >/dev/null 2>&1; then
  info "未检测到 uv，正在安装 uv ..."
  curl -LsSf https://astral.sh/uv/install.sh | sh
  export PATH="${HOME}/.local/bin:${PATH}"
fi

if [ "$SKIP_LOGIN" = "1" ]; then
  info "安装 agentsphere-cli（核心功能）..."
  uv tool install --upgrade agentsphere-cli
else
  SPEC="agentsphere-cli[login]"
  if [ "$SKIP_PATCH" = "1" ]; then
    info "安装 $SPEC ..."
    uv tool install --upgrade "$SPEC"
  else
    info "下载华为 E2B SDK patch（login 需要）..."
    TMP_DIR="$(mktemp -d)"
    PATCH_WHL="${TMP_DIR}/agentsphere_e2b_patch-0.2.0-py3-none-any.whl"
    curl -fL -o "$PATCH_WHL" \
      "https://cci-cn-south-4.obs.cn-south-4.myhuaweicloud.com/agentsphere-e2b-patch/agentsphere_e2b_patch-0.2.0-py3-none-any.whl"
    info "安装 $SPEC（含 patch）..."
    uv tool install --upgrade "$SPEC" --with "$PATCH_WHL"
  fi
fi

export PATH="${HOME}/.local/bin:${PATH}"

configure_credentials() {
  if [ "$NO_CONFIG" = "1" ]; then
    return
  fi
  if [ "$INTERACTIVE" != "1" ]; then
    info "非交互环境，跳过凭证配置（稍后可运行 agentsphere init）"
    return
  fi

  local config_file="${HOME}/.agentsphere/config.toml"
  local force_arg=""
  if [ -f "$config_file" ]; then
    printf '检测到已有配置，是否重新配置? [y/N] ' >&3
    local redo=""
    IFS= read -r redo <&3 || return 0
    case "$redo" in
      y|Y|yes|YES) ;;
      *) return 0 ;;
    esac
    force_arg="--force"
  else
    printf '是否现在配置 AgentSphere 凭证? [Y/n] ' >&3
    local now=""
    IFS= read -r now <&3 || return 0
    case "$now" in
      n|N|no|NO) return 0 ;;
      *) ;;
    esac
  fi

  local api_key=""
  while [ -z "$api_key" ]; do
    printf 'API Key（控制台“API Key管理”页面创建，必填）: ' >&3
    IFS= read -r api_key <&3 || return 0
  done

  printf '区域 [cn-east-3/cn-north-4/cn-south-1/cn-southwest-2]（回车默认 cn-north-4）: ' >&3
  local region=""
  IFS= read -r region <&3 || region=""
  region="${region:-cn-north-4}"

  printf '数据面网关域名（控制台 沙箱模板详情 → 网络配置 → 入站网关“公网域名”；回车跳过）: ' >&3
  local sandbox_url=""
  IFS= read -r sandbox_url <&3 || sandbox_url=""

  local init_args=(init --api-key "$api_key" --region "$region")
  if [ -n "$sandbox_url" ]; then
    init_args+=(--sandbox-url "$sandbox_url")
  fi
  if [ -n "$force_arg" ]; then
    init_args+=("$force_arg")
  fi
  agentsphere "${init_args[@]}"
}

configure_credentials

info "已安装: $(agentsphere --version)"
if [ ! -f "${HOME}/.agentsphere/config.toml" ]; then
  info "下一步: agentsphere init --api-key <你的API Key> --region <区域>"
fi
info "文档: https://github.com/bjshenzhongwei/agentsphere-cli"
