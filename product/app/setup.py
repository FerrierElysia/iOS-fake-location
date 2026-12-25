"""Compatibility entry point for the former command-line launch wizard."""
from pathlib import Path
import subprocess
import sys


def main(argv=None):
    root = Path(__file__).resolve().parents[1]
    desktop = root / "FakeLoc.exe"
    if not desktop.is_file() or not (root / "python" / "python.exe").is_file():
        print("缺少桌面客户端或运行环境。请先完整解压 ZIP，再启动 FakeLoc.exe。", file=sys.stderr)
        return 1
    try:
        return subprocess.call([str(desktop), *(sys.argv[1:] if argv is None else argv)], cwd=root)
    except OSError as exc:
        print("无法启动桌面客户端。", exc, file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
