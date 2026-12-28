#!/bin/zsh -f
set -eu
cd "${0:A:h}"
if [[ "$#" == 0 ]]; then
  trap 'echo; read -r "?按回车关闭。"' EXIT
fi
if [[ "${1:-}" == skill ]]; then
  dest="${CODEX_HOME:-$HOME/.codex}/skills/claude-mac-route"
  mkdir -p "${dest:h}"
  mkdir "$dest" || { echo '技能目录已存在，未覆盖。'; exit 1; }
  mkdir "$dest"/{agents,references,scripts}
  for rel in SKILL.md agents/openai.yaml references/mac.md references/migration.md scripts/route.py scripts/reinstall.py scripts/workstation.py scripts/browser_check.py scripts/location.swift scripts/diagnostics.py scripts/vps.py; do
    cp "skills/claude-mac-route/$rel" "$dest/$rel"
  done
  echo "技能已安装到 $dest，开启新会话后可用。"
  exit 0
fi
exec_path="$(command -v python3 || true)"
if [[ -z "$exec_path" || ( "$exec_path" == /usr/bin/python3 && ! -d /Library/Developer/CommandLineTools && ! -d /Applications/Xcode.app ) ]]; then
  echo '需要 Python 3.9+，可先在终端执行 xcode-select --install 或安装 Python 3。'
  exit 1
fi
"$exec_path" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 9) else "需要 Python 3.9 或更新版本")'
export PYTHONDONTWRITEBYTECODE=1
scripts=skills/claude-mac-route/scripts
if (( $# == 0 )); then set -- wizard; fi
case "$1" in
  reinstall) shift; "$exec_path" "$scripts/reinstall.py" "$@" ;;
  location-off) /usr/bin/swift "$scripts/location.swift" --off ;;
  location-status) /usr/bin/swift "$scripts/location.swift" --status ;;
  accept|wizard|inventory|apps|preferences|clash|matrix|shortcuts|terminal|browser|browser-check|network|rtc|simulate|test)
    "$exec_path" "$scripts/workstation.py" "$@" ;;
  --help|-h)
    echo '重装：reinstall（盘点） reinstall --apply（卸载再装） --reset-data（另清本地资料）'
    echo '整机：location-off location-status wizard inventory apps preferences shortcuts terminal browser'
    echo '仅重置第三方网关并保留 CLI：reinstall --apply --reset-gateway'
    echo '分流：install doctor verify desktop desktop-check clash matrix uninstall'
    echo '诊断：browser-check（当前身份） accept（隔离验收） simulate test network rtc'
    echo '其他：skill（安装技能） vps（仅显示新机计划）'
    echo '查看独立出口参数请运行 ./setup.command install --help' ;;
  vps) shift; "$exec_path" "$scripts/vps.py" "$@" ;;
  *) "$exec_path" "$scripts/route.py" "$@" ;;
esac
