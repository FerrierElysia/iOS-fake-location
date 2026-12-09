#!/bin/bash
# fakeloc · macOS 命令行入口
# 用法：./fakeloc.command doctor | devices | set 31.2304 121.4737 | clear …

cd "$(dirname "$0")" || exit 1

PY=""
for cand in python3.12 python3.11 python3.10 python3; do
    if command -v "$cand" >/dev/null 2>&1; then
        PY="$cand"
        break
    fi
done

if [ -z "$PY" ]; then
    echo "[!] 没有找到 python3，请先安装 Python 3.10+"
    exit 1
fi

exec "$PY" fakeloc.py "$@"
