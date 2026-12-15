"""fakeloc — set a simulated GPS location on a USB-connected iPhone.

Wraps pymobiledevice3 (installed under ./libs by fetch_deps.py).  On iOS 17/18
the location is injected through the DVT channel over a userspace tunnel, so no
admin rights and no jailbreak are needed — but the phone must have Developer
Mode enabled and be trusted by this computer.

Usage:
    fakeloc devices
    fakeloc info
    fakeloc doctor
    fakeloc set 31.2304 121.4737 [--minutes 10] [--udid UDID]
    fakeloc route track.gpx [--jitter 200]
    fakeloc clear
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import threading
import time

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

ROOT = os.path.dirname(os.path.abspath(__file__))
LIBS = os.path.join(ROOT, "libs")
# Windows-only fallback to the development machine's runtime; elsewhere the
# interpreter that launched this script is used.
BUNDLED_PY = r"C:\Users\0\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe"

# In-process imports (route replay, daemon) need the extracted wheels on
# sys.path; on Windows pywin32 also needs its DLL directory registered.
for _p in (LIBS, os.path.join(LIBS, "win32"), os.path.join(LIBS, "win32", "lib"),
           os.path.join(LIBS, "win32comext")):
    if os.path.isdir(_p) and _p not in sys.path:
        sys.path.append(_p)
if sys.platform == "win32":
    _dll = os.path.join(LIBS, "pywin32_system32")
    if os.path.isdir(_dll):
        try:
            os.add_dll_directory(_dll)
        except Exception:
            pass
        os.environ["PATH"] = _dll + os.pathsep + os.environ.get("PATH", "")
_home = os.path.join(ROOT, "home")
os.makedirs(_home, exist_ok=True)
if sys.platform == "win32":
    os.environ["USERPROFILE"] = _home
os.environ["HOME"] = _home

GREEN, RED, YELLOW, DIM, RESET = "\033[32m", "\033[31m", "\033[33m", "\033[2m", "\033[0m"
if not sys.stdout.isatty() or os.environ.get("NO_COLOR"):
    GREEN = RED = YELLOW = DIM = RESET = ""


def python_exe() -> str:
    if os.path.isfile(BUNDLED_PY):
        return BUNDLED_PY
    return sys.executable


def env() -> dict:
    e = dict(os.environ)
    e["PYTHONPATH"] = LIBS + (os.pathsep + e["PYTHONPATH"] if e.get("PYTHONPATH") else "")
    e.setdefault("PYTHONIOENCODING", "utf-8")
    # pymobiledevice3 keeps its state in ~/.pymobiledevice3; the sandbox forbids
    # writing outside the workspace, so point its home at a directory we own.
    home = os.path.join(ROOT, "home")
    os.makedirs(home, exist_ok=True)
    e["USERPROFILE"] = home
    e["HOME"] = home
    return e


def pmd3(args: list[str], capture: bool = True, timeout: int | None = None,
         device: str | None = None) -> subprocess.CompletedProcess:
    # --udid must follow the leaf subcommand: it belongs to the per-command
    # Device Options group, not to the top-level CLI.
    cmd = [python_exe(), "-m", "pymobiledevice3", "--no-color"] + list(args)
    if device:
        cmd += ["--udid", device]
    return subprocess.run(
        cmd, cwd=ROOT, env=env(), timeout=timeout,
        capture_output=capture, text=True,
        encoding="utf-8", errors="replace",
    )


def fail(msg: str, hint: str | None = None) -> int:
    print(f"{RED}✗ {msg}{RESET}")
    if hint:
        print(f"{DIM}  {hint}{RESET}")
    return 1


def parse_devices() -> list[dict]:
    r = pmd3(["usbmux", "list"])
    if r.returncode != 0:
        # A crashed helper must never look like "no cable": surface the reason.
        detail = (r.stderr or r.stdout or "").strip()
        low = detail.lower()
        if "usbmuxd" in low or "apple mobile device" in low:
            print(f"{RED}✗ 找不到 Apple 的 USB 服务（Apple Mobile Device Service）{RESET}")
            print(f"{DIM}  这台电脑没有装苹果驱动，或者驱动服务没有运行——")
            print("  没有它，任何工具都看不到 iPhone。")
            print("  解决办法（装完务必重启电脑）：")
            print("    · 首选：官网下载 iTunes for Windows（.exe 安装包，驱动最完整）")
            print("    · 备选：Microsoft Store 的「Apple Devices」")
            print("            （若装完仍没有服务，请改用 iTunes）")
            print("  自查（管理员 PowerShell，按显示名查更准）：")
            print("        Get-Service | ? { $_.DisplayName -match 'Apple' }")
            print("        应出现 Apple Mobile Device Service，状态 Running")
            print("  若服务存在但手机仍看不到：先打开 Apple Devices / iTunes，")
            print(f"        确认它自己能否识别手机——它也不行就是驱动问题。{RESET}")
        else:
            print(f"{RED}设备枚举失败（辅助进程返回码 {r.returncode}）{RESET}")
            if detail:
                print(f"{DIM}{detail[-600:]}{RESET}")
        return []
    out = (r.stdout or "").strip()
    if not out:
        return []
    try:
        data = json.loads(out)
    except json.JSONDecodeError:
        return []
    return data if isinstance(data, list) else [data]


def apple_device_visible_to_windows():
    """True if Windows itself enumerates an Apple device (driver layer is up).

    pnputil is present on every supported Windows 10/11; on failure we return
    None so callers can fall back to the generic guidance.
    """
    try:
        r = subprocess.run(["pnputil", "/enum-devices", "/connected"],
                           capture_output=True, timeout=15)
        text = (r.stdout or b"").decode("utf-8", "replace") + \
               (r.stderr or b"").decode("utf-8", "replace")
        return "VID_05AC" in text or "Apple" in text
    except Exception:
        return None


def require_device() -> list[dict]:
    devs = parse_devices()
    if not devs:
        print(f"{YELLOW}没有检测到 iPhone。{RESET}")
        visible = apple_device_visible_to_windows()
        if visible:
            print(f"{DIM}  但 Windows 已经能看到 Apple 设备——驱动是好的，")
            print("  只是 usbmuxd 没有把它交出来。常见原因与处理：")
            print("  1) 手机处于锁屏 / USB 受限模式：解锁，拔插一次数据线")
            print("     手机弹出「信任此电脑」就点信任")
            print("  2) 设置 → 面容 ID 与密码 → 「USB 配件」改成「始终允许」")
            print("  3) 重启苹果服务（管理员 PowerShell）：")
            print('       Restart-Service "Apple Mobile Device Service" -Force')
            print(f"  然后重新运行: {os.path.basename(sys.argv[0])} devices{RESET}")
        else:
            print(f"{DIM}  1) 先换一根数据线（最常见原因！）")
            print("     很多超长线/赠品线只有电源线芯，只能充电、不能传数据。")
            print("     判断方法：插上后手机有没有弹「信任此电脑」？没弹、且")
            print("     设备管理器里也看不到 Apple 设备 → 基本可以确定是线。")
            print("  2) 用另一根线插上后，在手机上点「信任此电脑」并输入锁屏密码")
            print("  3) 设置 → 隐私与安全性 → 开发者模式 → 打开（需重启手机）")
            print("  4) 线确认没问题后，再检查是否安装了 iTunes / Apple Devices")
            print("     并重启电脑（缺驱动时 Windows 也看不到设备）")
            print(f"  然后重新运行: {os.path.basename(sys.argv[0])} devices{RESET}")
    return devs


# ---------------------------------------------------------------- commands
def cmd_devices(_: argparse.Namespace) -> int:
    devs = require_device()
    if not devs:
        return 1
    for d in devs:
        print(f"{GREEN}● {d.get('DeviceName', 'iPhone')}{RESET}  "
              f"iOS {d.get('ProductVersion', '?')}  "
              f"udid={d.get('UniqueDeviceID', d.get('Identifier', '?'))}")
    return 0


def cmd_info(a: argparse.Namespace) -> int:
    devs = require_device()
    if not devs:
        return 1
    dev = a.udid or devs[0].get("UniqueDeviceID") or devs[0].get("Identifier")
    for name, args in (("lockdown info", ["lockdown", "info"]),):
        r = pmd3(args, device=dev, timeout=60)
        if r.returncode == 0 and r.stdout.strip():
            try:
                info = json.loads(r.stdout)
            except json.JSONDecodeError:
                print(r.stdout)
                return 0
            keys = ["DeviceName", "ProductVersion", "BuildVersion", "HardwareModel",
                    "DeveloperModeStatus", "ProductType"]
            for k in keys:
                if k in info:
                    print(f"  {k:<20} {info[k]}")
            return 0
        print(f"{DIM}{r.stdout}{r.stderr}{RESET}")
    return 1


def _dvt(args: list[str], a: argparse.Namespace, hold: bool = True) -> int:
    devs = require_device()
    if not devs:
        return 1
    dev = a.udid or (devs[0].get("UniqueDeviceID") or devs[0].get("Identifier") if len(devs) == 1 else None)
    if dev is None:
        print(f"{YELLOW}检测到 {len(devs)} 台设备，请用 --udid 指定一台。{RESET}")
        return 1
    base = ["developer", "dvt", "simulate-location"]
    if args and args[0] == "set":
        # "set" uses "--" to guard negative coordinates, so --udid must sit
        # between the subcommand and that separator.
        cmd = base + ["set"] + (["--udid", dev] if dev else []) + args[1:]
    else:
        cmd = base + args + (["--udid", dev] if dev else [])
    if hold:
        # inherit stdio so Ctrl+C reaches pymobiledevice3 cleanly
        full = [python_exe(), "-m", "pymobiledevice3", "--no-color"] + cmd
        try:
            return subprocess.call(full, cwd=ROOT, env=env())
        except KeyboardInterrupt:
            return 130
    r = pmd3(cmd, timeout=120)
    if r.returncode != 0:
        print(f"{RED}{r.stderr.strip() or r.stdout.strip()}{RESET}")
        return r.returncode
    return 0


def cmd_set(a: argparse.Namespace) -> int:
    args = ["set", "--", str(a.latitude), str(a.longitude)]
    if a.minutes:
        t = threading.Timer(a.minutes * 60, lambda: os._exit(130))
        t.daemon = True
        t.start()
        print(f"{DIM}将在 {a.minutes} 分钟后自动结束模拟。{RESET}")
    print(f"{GREEN}▶ 正在把位置设为 {a.latitude}, {a.longitude}{RESET}")
    print(f"{DIM}  保持窗口开着；Ctrl+C 结束（结束后手机恢复真实定位）。{RESET}")
    return _dvt(args, a)


def cmd_route(a: argparse.Namespace) -> int:
    """Replay a route with an optional seamless loop and speed control."""
    path = a.gpx
    if not os.path.isabs(path) and not os.path.isfile(path):
        cand = os.path.join(ROOT, path)
        if os.path.isfile(cand):
            path = cand
    if not os.path.isfile(path):
        return fail(f"找不到路线文件: {a.gpx}")
    devs = require_device()
    if not devs:
        return 1

    import asyncio
    import fakeloc_engine as eng

    try:
        route = eng.load_route(path)
    except Exception as e:
        return fail(f"路线解析失败: {e}")
    route.loop = not a.no_loop

    async def run():
        loc = eng.Locator(a.udid)
        print(f"{GREEN}▶ {route.name}{RESET}  {route.total:.0f} m · "
              f"{'循环' if route.loop else '单次'} · {a.speed} km/h")
        print(f"{DIM}  连接设备中…{RESET}", flush=True)
        await loc.connect()
        player = eng.Player(loc)
        player.start(route, speed_kmh=a.speed, loop=route.loop)
        last = 0.0
        while player.playing or player.paused:
            await asyncio.sleep(0.5)
            st = player.state()
            if st["playing"] and st["distance_m"] - last >= 20:
                last = st["distance_m"]
                print(f"  {st['lat']:.6f}, {st['lng']:.6f}  "
                      f"{st['distance_m']:.0f}/{st['total_m']:.0f} m")
            if st["error"]:
                print(f"{YELLOW}  {st['error']}{RESET}")
        print(f"{GREEN}✓ 路线结束{RESET}")

    try:
        asyncio.run(run())
    except KeyboardInterrupt:
        print("\n已中断，手机保持最后位置；用 clear 恢复真实定位。")
        return 130
    except Exception as e:
        return fail(f"{type(e).__name__}: {e}",
                    "开发者模式是否已开启？可先运行: fakeloc.cmd doctor")
    return 0


def cmd_clear(a: argparse.Namespace) -> int:
    print(f"{GREEN}▶ 清除模拟定位{RESET}")
    return _dvt(["clear"], a, hold=False)


def _lockdown(args: list[str], a: argparse.Namespace) -> int:
    """Run a lockdown-level (non-DVT) pymobiledevice3 subcommand."""
    devs = require_device()
    if not devs:
        return 1
    dev = a.udid or (devs[0].get("UniqueDeviceID") or devs[0].get("Identifier") if len(devs) == 1 else None)
    if dev is None:
        print(f"{YELLOW}检测到 {len(devs)} 台设备，请用 --udid 指定一台。{RESET}")
        return 1
    r = pmd3(args, device=dev, timeout=180)
    out = (r.stdout or "").strip()
    if r.returncode != 0:
        print(f"{RED}{r.stderr.strip() or out}{RESET}")
        return r.returncode
    if out:
        print(out)
    return 0


def cmd_reveal(a: argparse.Namespace) -> int:
    print(f"{GREEN}▶ 让「开发者模式」开关出现在设置里{RESET}")
    rc = _lockdown(["amfi", "reveal-developer-mode"], a)
    if rc == 0:
        print(f"\n{GREEN}已完成。{RESET}现在到手机上：")
        print("  设置 → 隐私与安全性 → 拉到底 → 开发者模式 → 打开")
        print(f"{DIM}  打开后手机会重启，开机后要再输一次密码确认。{RESET}")
    return rc


def cmd_devmode(a: argparse.Namespace) -> int:
    return _lockdown(["amfi", "developer-mode-status"], a)


def cmd_ddi(a: argparse.Namespace) -> int:
    """Pre-download and cache the Developer Disk Image for offline use."""
    import plistlib

    import fakeloc_engine as eng

    eng._route_github_through_mirror()
    from pymobiledevice3.services.mobile_image_mounter import fetch_personalized_ddi

    print(f"{GREEN}▶ 检查 Developer Disk Image 缓存{RESET}")
    try:
        img, bm, tc = fetch_personalized_ddi()
    except Exception as e:
        return fail(f"下载失败: {type(e).__name__}: {e}",
                    "请先在能访问 GitHub（或代理可用）的网络下执行一次")
    ver = plistlib.loads(bm.read_bytes()).get("ProductBuildVersion")
    for p in (img, bm, tc):
        print(f"  {p.name:<20} {p.stat().st_size:>10} bytes")
    print(f"{GREEN}✓ 已缓存，构建号 {ver}{RESET}")
    print(f"{DIM}  目录: {img.parent}{RESET}")
    print(f"{DIM}  之后离线也能自动挂载；仅当 iOS 升级导致构建号变化时才需重新下载。{RESET}")
    return 0


def cmd_doctor(_: argparse.Namespace) -> int:
    ok = True
    print("检查运行环境…")
    if not os.path.isdir(LIBS):
        return fail("依赖目录 libs/ 不存在", "先运行 fetch_deps.py")

    devs = parse_devices()
    if not devs:
        print(f"{RED}✗ usbmux 未发现设备{RESET}")
        print(f"{DIM}  数据线连接 + 「信任此电脑」+ 开发者模式，缺一不可{RESET}")
        return 1
    print(f"{GREEN}✓ 找到 {len(devs)} 台设备{RESET}")

    dev = devs[0].get("UniqueDeviceID") or devs[0].get("Identifier")
    ver = str(devs[0].get("ProductVersion", ""))
    print(f"  {devs[0].get('DeviceName', 'iPhone')} · iOS {ver or '?'} · {dev}")
    m = re.match(r"(\d+)(?:\.(\d+))?", ver)
    if m:
        major, minor = int(m.group(1)), int(m.group(2) or 0)
        if (major, minor) < (17, 4):
            print(f"{RED}✗ iOS {ver} 低于本工具要求的最低版本 17.4{RESET}")
            print(f"{DIM}  iOS 17.0–17.3 没有 CoreDeviceProxy，无法建立免提权隧道；")
            print(f"  iOS 16 及以下走 lockdown 通道，本工具未实现。{RESET}")
            ok = False

    r = pmd3(["amfi", "developer-mode-status"], device=dev, timeout=90)
    status = (r.stdout or "").strip().lower()
    if status in ("true", "false"):
        print(f"  开发者模式: {status}")
        if status != "true":
            print(f"{RED}✗ 开发者模式未开启{RESET}")
            print(f"{DIM}  若设置里根本看不到这个开关，先运行: fakeloc.cmd reveal{RESET}")
            ok = False
    else:
        print(f"{YELLOW}! 无法读取开发者模式状态{RESET} {DIM}{(r.stderr or r.stdout).strip()[:200]}{RESET}")
        ok = False

    print(f"{DIM}提示: 首次注入会自动挂载 Developer Disk Image，可能需要几十秒。{RESET}")
    return 0 if ok else 1


def main() -> int:
    p = argparse.ArgumentParser(prog="fakeloc", description="iPhone 模拟定位工具（iOS 17.4+ / 无需越狱）")
    p.add_argument("--udid", help="多设备时指定 UDID")
    sub = p.add_subparsers(dest="cmd")

    sub.add_parser("devices", help="列出已连接的设备")
    sub.add_parser("info", help="显示设备信息")
    s = sub.add_parser("set", help="设置固定坐标（保持会话，Ctrl+C 结束）")
    s.add_argument("latitude", type=float)
    s.add_argument("longitude", type=float)
    s.add_argument("--minutes", type=float, help="N 分钟后自动结束")
    r = sub.add_parser("route", help="按路线（JSON/GPX）移动，支持循环与速度")
    r.add_argument("gpx", help="routes\\*.json 或 *.gpx")
    r.add_argument("--speed", type=float, default=5.0, help="速度 km/h（默认 5）")
    r.add_argument("--no-loop", action="store_true", help="只走一次，不循环")
    sub.add_parser("clear", help="清除模拟定位")
    sub.add_parser("reveal", help="让「开发者模式」开关出现在设置里（首次必做）")
    sub.add_parser("devmode", help="查询开发者模式是否已开启")
    sub.add_parser("ddi", help="预下载并缓存 DDI（野外离线挂载用）")
    sub.add_parser("doctor", help="检查环境与配对状态")

    a = p.parse_args()
    if not a.cmd:
        p.print_help()
        return 0
    fn = {"devices": cmd_devices, "info": cmd_info, "set": cmd_set,
          "route": cmd_route, "clear": cmd_clear, "reveal": cmd_reveal,
          "devmode": cmd_devmode, "ddi": cmd_ddi, "doctor": cmd_doctor}[a.cmd]
    try:
        return fn(a)
    except KeyboardInterrupt:
        print("\n已中断，手机恢复真实定位。")
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
