"""First-run wizard for the portable package.

Checks the USB connection and Developer Mode, walks the user through whatever
is missing, then starts the control panel.  All Chinese text lives here (a .py
file) rather than in the .bat, so the console codepage cannot mangle it.
"""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
LIB = os.path.join(ROOT, "libs")
HOME = os.path.join(ROOT, "home")
os.makedirs(HOME, exist_ok=True)
os.environ["USERPROFILE"] = HOME
os.environ["HOME"] = HOME
for p in (ROOT, LIB, os.path.join(LIB, "win32"), os.path.join(LIB, "win32", "lib")):
    if os.path.isdir(p) and p not in sys.path:
        sys.path.insert(0, p)
dll = os.path.join(LIB, "pywin32_system32")
if os.path.isdir(dll):
    try:
        os.add_dll_directory(dll)
    except Exception:
        pass
    os.environ["PATH"] = dll + os.pathsep + os.environ.get("PATH", "")

for s in (sys.stdout, sys.stderr):
    try:
        s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

PY = sys.executable
APP = ROOT


def run(args):
    p = subprocess.run([PY, os.path.join(APP, "fakeloc.py")] + args, cwd=APP,
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def line():
    print("-" * 56)


def main():
    print()
    line()
    print("  fakeloc 便携版 · 首次准备")
    line()

    try:
        import ctypes
        if ctypes.windll.shell32.IsUserAnAdmin():
            print("\n[提示] 检测到以管理员身份运行。定位功能不受影响；")
            print("       浏览器会用独立实例打开以避开权限冲突，")
            print("       若没弹出页面，手动访问 http://127.0.0.1:8765/ 即可。")
    except Exception:
        pass

    print("\n[1/3] 检查数据线连接 …")
    skip_checks = os.environ.get("FAKELOC_SKIP_CHECKS") == "1"
    if skip_checks:
        print("  （已设置 FAKELOC_SKIP_CHECKS=1，跳过设备检查）")
    else:
        rc, out = run(["devices"])
        if rc != 0:
            print(out.strip())
            print("\n请按上面的提示插好数据线、在手机上点「信任此电脑」，然后重新运行本程序。")
            return 1
        print("  " + out.strip().splitlines()[0])

        print("\n[2/3] 检查开发者模式 …")
        rc, out = run(["devmode"])
        status = out.strip().splitlines()[-1] if out.strip() else ""
        if status.lower() != "true":
            print("  未开启。正在让开关出现在设置里 …")
            run(["reveal"])
            print("\n请到手机上操作：")
            print("  设置 → 隐私与安全性 → 拉到最底部 → 开发者模式 → 打开")
            print("  手机会要求重启；重启后输入密码确认，再次运行本程序。")
            return 1
        print("  已开启")

    print("\n[3/3] 启动控制台 …")
    line()
    print("  启动后地址会自动复制到剪贴板：切到浏览器，按 Ctrl+V 回车即可。")
    print("  也可以双击同目录的「打开面板.cmd」，或手动输入 http://127.0.0.1:8765/")
    print("  关闭这个窗口即退出，退出时会自动恢复手机真实定位。")
    line()
    print()
    # subprocess (not os.execv): on Windows execv does not quote argv, so any
    # install path containing a space ("fakeloc-portable-v1.5 (1)") breaks.
    # No --open: auto-launching a browser fails when the default browser has an
    # elevated instance running, so we hand the address over instead.
    cmd = [PY, "-u", os.path.join(APP, "fakelocd.py"), "--port", "8765"]
    try:
        return subprocess.call(cmd)
    except KeyboardInterrupt:
        return 130
    except Exception as e:
        print("\n[!] 启动控制台失败：%s: %s" % (type(e).__name__, e))
        print("    解释器：%s" % PY)
        print("    脚本：  %s" % os.path.join(APP, "fakelocd.py"))
        print("    请确认程序目录没有被移动或删除。")
        return 1


if __name__ == "__main__":
    sys.exit(main())
