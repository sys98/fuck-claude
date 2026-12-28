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
  for rel in SKILL.md agents/openai.yaml references/mac.md scripts/route.py; do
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
"$exec_path" skills/claude-mac-route/scripts/route.py "$@"
