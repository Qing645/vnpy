#!/bin/bash
# VeighNa Trader 启动脚本
# 解决 macOS PySide6 以 Homebrew Python 重新启动时丢失 venv site-packages 的问题

# 项目根目录（脚本所在目录）
DIR="$(cd "$(dirname "$0")" && pwd)"

# 切换到项目根目录，确保 CWD 正确
cd "$DIR"

# 虚拟环境 site-packages 路径
VENV_SITE="$DIR/vnpy_env/lib/python3.13/site-packages"

# 注入到 PYTHONPATH，让重新启动的进程也能找到所有包
export PYTHONPATH="$DIR:$VENV_SITE:$PYTHONPATH"

# 使用虚拟环境的 Python 启动
exec "$DIR/vnpy_env/bin/python" "$DIR/examples/veighna_trader/run.py" "$@"
