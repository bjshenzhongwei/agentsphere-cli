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

SKIP_PATCH="${SKIP_PATCH:-0}"
SKIP_LOGIN="${SKIP_LOGIN:-0}"

info() { printf '\033[1;32m[install]\033[0m %s\n' "$*"; }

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

info "已安装: $(agentsphere --version)"
info "下一步: agentsphere init --api-key <你的API Key> --region <区域>"
info "文档: https://github.com/bjshenzhongwei/agentsphere-cli"
