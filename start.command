#!/bin/bash
# fakeloc · macOS 启动器
# 双击即可运行；首次会自动安装依赖。

cd "$(dirname "$0")" || exit 1

echo "===================================================="
echo "  fakeloc · macOS 版"
echo "===================================================="
echo

# ---- 1. 找一个可用的 python3 -------------------------------------------
PY=""
for cand in python3.12 python3.11 python3.10 python3; do
    if command -v "$cand" >/dev/null 2>&1; then
        PY="$cand"
        break
    fi
done

if [ -z "$PY" ]; then
    echo "[!] 没有找到 python3。"
    echo "    请先安装 Python 3.10 或更高版本：https://www.python.org/downloads/"
    echo "    或执行：brew install python"
    echo
    read -r -p "按回车退出…" _
    exit 1
fi

echo "[1/3] Python: $($PY --version 2>&1)  ($(command -v $PY))"

# ---- 2. 依赖检查（缺了就装） -------------------------------------------
if ! "$PY" -c "import pymobiledevice3" >/dev/null 2>&1; then
    echo "[2/3] 首次运行，正在安装依赖（约 1–3 分钟）…"
    if ! "$PY" -m pip install --user -r requirements.txt; then
        echo
        echo "[!] 依赖安装失败。可尝试："
        echo "    $PY -m pip install --user pymobiledevice3==11.67.2"
        read -r -p "按回车退出…" _
        exit 1
    fi
else
    echo "[2/3] 依赖已就绪"
fi

# ---- 3. 设备预检（不阻塞启动） ------------------------------------------
if "$PY" fakeloc.py devices >/dev/null 2>&1; then
    echo "[3/3] 已检测到 iPhone"
else
    echo "[!] 暂未检测到 iPhone。请确认："
    echo "    · 用的是数据线（不是只能充电的线）"
    echo "    · 手机已解锁，并点了「信任此电脑」"
    echo "    · 设置 → 隐私与安全性 → 开发者模式 已开启"
    echo "    控制台仍会启动，插好后在页面上点一次「设为此位置」即可连接。"
fi

# ---- 4. 启动 -----------------------------------------------------------
echo
echo "[4/4] 启动控制台…"
echo
exec "$PY" fakelocd.py --port 8765
