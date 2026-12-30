# agentsphere-cli 一行卸载脚本
#
# 用法:
#   curl -fsSL https://raw.githubusercontent.com/bjshenzhongwei/agentsphere-cli/main/uninstall.sh | bash
#
# 可选环境变量:
#   NO_CONFIRM=1  不询问，直接删除配置目录 ~/.agentsphere
#   KEEP_CONFIG=1 不询问，保留配置目录

info() { printf '\033[1;32m[uninstall]\033[0m %s\n' "$*"; }

INTERACTIVE=0
if [ -r /dev/tty ] && exec 3</dev/tty 2>/dev/null; then
  INTERACTIVE=1
fi

if command -v uv >/dev/null 2>&1; then
  if uv tool list 2>/dev/null | grep -q '^agentsphere-cli'; then
    info "卸载 agentsphere-cli ..."
    uv tool uninstall agentsphere-cli
  else
    info "未发现已安装的 agentsphere-cli"
  fi
else
  info "未检测到 uv"
fi

CONFIG_DIR="${HOME}/.agentsphere"
if [ -d "$CONFIG_DIR" ]; then
  rm_config=0
  if [ "${KEEP_CONFIG:-0}" = "1" ]; then
    info "按要求保留配置目录 $CONFIG_DIR"
  elif [ "${NO_CONFIRM:-0}" = "1" ]; then
    rm_config=1
  elif [ "$INTERACTIVE" = "1" ]; then
    printf '是否删除配置目录 %s（含 API Key）? [y/N] ' "$CONFIG_DIR" >&3
    answer=""
    IFS= read -r answer <&3 || answer=""
    case "$answer" in
      y|Y|yes|YES) rm_config=1 ;;
    esac
  else
    info "非交互环境，保留配置目录 $CONFIG_DIR（如需删除: NO_CONFIRM=1 重跑）"
  fi
  if [ "$rm_config" = "1" ]; then
    rm -rf "$CONFIG_DIR"
    info "已删除 $CONFIG_DIR"
  else
    info "保留配置目录 $CONFIG_DIR"
  fi
fi

info "卸载完成"
