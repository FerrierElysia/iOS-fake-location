"""FakeLoc CLI. Read-only inspection, explicit device selection and bounded cleanup."""
import argparse
import runtime21 as rt
import asyncio
import math
import os
from pathlib import Path
import plistlib
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
PY = ROOT.parent / "python" / "python.exe"


def python_exe():
    return str(PY)


if __name__ == "__main__":
    if not PY.is_file():
        sys.exit("缺少便携运行环境，请重新完整解压 ZIP。")
    if Path(sys.executable).resolve() != PY:
        sys.exit(subprocess.call([python_exe(), "-u", __file__, *sys.argv[1:]]))
    rt.configure()
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")

import device_link as links
import fakeloc_engine as eng
from versions import VERSION


def parser():
    p = argparse.ArgumentParser(prog="fakeloc", description="FakeLoc 便携版，iOS 12 及以上的测试设备，部分版本需额外配对")
    p.add_argument("--version", action="version", version=f"FakeLoc {VERSION}")
    p.add_argument("--wifi",action="store_true",help="使用已配置的无线目标")
    p.add_argument("--udid", help="指定设备 UDID，连接多台设备时必填")
    p.add_argument("--preview", action="store_true", help="只在本地演练 set、route 或 clear，不访问 USB")
    cmds = p.add_subparsers(dest="cmd")

    def command(name, help_text, preview=False):
        q = cmds.add_parser(name, help=help_text, description=help_text)
        q.add_argument("--wifi",action="store_true",default=argparse.SUPPRESS,help="使用无线目标")
        q.add_argument("--udid", dest="device", help="设备 UDID，也可放在子命令之前")
        if preview:
            q.add_argument("--preview", action="store_true", default=argparse.SUPPRESS,
                           help="纯本地演练，不访问 USB")
        return q

    command("devices", "列出设备")
    command("info", "显示所选设备信息")
    command("doctor", "检查系统版本、USB、配对和开发者模式")
    command("devmode", "查询开发者模式状态，成功时打印 true 或 false")
    command("reveal", "明确请求在手机设置中显示开发者模式开关")
    command("ddi", "检查开发者镜像缓存，缺少或过期时尝试从上游下载")
    command("clear", "发送停止模拟指令", True)
    s = command("set", "保持固定坐标，按 Ctrl+C 结束并尝试恢复", True)
    s.add_argument("latitude", help="纬度 -90 至 90")
    s.add_argument("longitude", help="经度 -180 至 180")
    s.add_argument("--minutes", type=float, help="设点成功后保持的分钟数，必须大于零")
    route = command("route", "回放 JSON 或 GPX，结束时尝试恢复", True)
    route.add_argument("path", help="文件路径，例如 routes\\外滩到陆家嘴.json")
    route.add_argument("--speed", help="速度 km/h，默认按模式选取 10、20 或 50")
    route.add_argument("--mode", choices=tuple(eng.Motion.DEFAULTS), default="running", help="运动模式")
    loops = route.add_mutually_exclusive_group()
    loops.add_argument("--loop", action="store_true", dest="loop", help="闭合循环")
    loops.add_argument("--no-loop", "--once", action="store_false", dest="loop", help="走到终点后尝试恢复")
    route.set_defaults(loop=None)
    model = route.add_mutually_exclusive_group()
    model.add_argument("--fixed", "--deterministic", action="store_true", dest="fixed", help="固定步长、匀速、无抖动（默认）")
    model.add_argument("--variable", action="store_false", dest="fixed", help="使用运动速度模型")
    route.set_defaults(fixed=None)
    noise = route.add_mutually_exclusive_group()
    noise.add_argument("--jitter", action="store_true", dest="jitter", help="打开位置扰动，同时启用变速模式")
    noise.add_argument("--no-jitter", action="store_false", dest="jitter", help="关闭位置扰动（默认）")
    route.set_defaults(jitter=False)
    return p


def require_visible(result, udid=None):
    rows = result["devices"]
    if not rows:
        raise ValueError(result.get("message") or "未检测到设备。")
    if udid is not None:
        rows = [d for d in rows if udid in (d["serial"], d["id"])]
        if len(rows) != 1:
            raise ValueError("没有唯一匹配的设备，请先执行 devices 核对 UDID。")
    return rows


def require_ready(device):
    if not device["ready"]:
        raise ValueError(device["message"])


def show_device(d):
    print(f"{d['name']}  iOS {d['version'] or '?'}  udid={d['serial']}")
    print(f"  {d.get('model', '')}  {d['message']}")


async def inspect_device(args):
    result = await links.inventory(wireless=True) if args.wifi else await links.inventory()
    rows = require_visible(result, args.udid)
    if args.cmd == "devices":
        for row in rows:
            show_device(row)
        return None
    if len(rows) != 1:
        raise ValueError(f"检测到 {len(rows)} 台设备，请用 devices 查看 UDID，再用 --udid 指定一台。")
    device = rows[0]
    if args.cmd in ("info", "doctor"):
        show_device(device)
        if args.cmd == "doctor":
            print(f"  Python {sys.version.split()[0]}  FakeLoc {VERSION}")
            require_ready(device)
        return None
    if args.cmd in ("devmode", "reveal"):
        status = device["developer"]
        if type(status) is not bool:
            raise ValueError(device["message"])
        if args.cmd == "devmode":
            print("true" if status else "false")
        elif status:
            print("开发者模式已开启。")
        else:
            fresh = await links.inventory("reveal", device["id"])
            row = require_visible(fresh, device["serial"])[0]
            if row["developer"] is not True and not row.get("reveal_sent"):
                raise ValueError("显示开发者模式开关失败。" + row["message"])
            print(row["message"])
        return None
    require_ready(device)
    return device


def ddi():
    eng._route_github_through_mirror()
    from pymobiledevice3.services.mobile_image_mounter import fetch_personalized_ddi
    dest=rt.prepare_ddi()
    image, manifest, trust = fetch_personalized_ddi()
    if not rt.verified(dest): raise RuntimeError("镜像校验失败")
    if not all(f.is_file() and f.stat().st_size for f in (image, manifest, trust)):
        raise ValueError("镜像缓存不完整，请重新解压完整便携包。")
    build = plistlib.loads(manifest.read_bytes()).get("ProductBuildVersion")
    print(f"已检查开发者镜像，构建号 {build or '未知'}。实际挂载需在设备上验证。")
    print(image.parent)


def prepare_route(args):
    if args.jitter and args.fixed:
        raise ValueError("--fixed 不可与 --jitter 同时使用。")
    fixed = not args.jitter if args.fixed is None else args.fixed
    speed = eng.validate_speed(rt.prefs().get('speeds',{}).get(args.mode,eng.Motion.DEFAULTS[args.mode]) if args.speed is None else args.speed)
    path = Path(args.path)
    if not path.is_absolute() and not path.is_file():
        path = ROOT / path
    if not path.is_file():
        raise ValueError(f"找不到路线文件 {args.path}")
    route = eng.load_route(path)
    if args.loop is not None:
        route.loop = args.loop
    return route, dict(speed_kmh=speed, mode=args.mode, deterministic=fixed, jitter=args.jitter)


async def play(player, route, opts):
    print(f"{route.name}  {route.total:.1f} m  {'循环' if route.loop else '单次'}  {opts['speed_kmh']:g} km/h")
    print("固定速度，无抖动" if opts["deterministic"] else "变速，" + ("有抖动" if opts["jitter"] else "无抖动"))
    player.start(route, **opts)
    last = 0.0
    while player.playing or player.paused:
        await asyncio.sleep(.25)
        st = player.state()
        if st["distance_m"] - last >= 20:
            last = st["distance_m"]
            print(f"累计 {last:.1f} m，已完成 {st['laps']} 圈")
    if player.error:
        raise RuntimeError(player.error)
    print(f"播放结束，累计 {player.traveled:.1f} m。")


async def session(args, loc, plan):
    """Drain any player before the final clear, including Ctrl+C and timer expiry."""
    player = None
    try:
        if args.cmd == "clear":
            await loc.clear()
            print("演练已清除。" if loc.preview else "已发送恢复指令，请在手机地图核对位置。")
            return
        print("本地演练，不访问 USB。" if loc.preview else "正在连接指定的设备。")
        print("按 Ctrl+C 结束，退出前将尝试清除模拟。")
        if args.cmd == "set":
            await loc.set(*plan)
            if args.minutes is None:
                print("已设点，等待 Ctrl+C。")
                await asyncio.Event().wait()
            else:
                print(f"已设点，将保持 {args.minutes:g} 分钟。")
                await asyncio.sleep(args.minutes*60)
        else:
            player = eng.Player(loc)
            await play(player, *plan)
    finally:
        try:
            if player is not None:
                await player.stop_and_wait()
        finally:
            try:
                if args.cmd != "clear" and (loc.preview or loc.pending):
                    try:
                        # Phone.clear() sends two stop commands through the device worker.
                        await asyncio.wait_for(loc.clear(), timeout=20)
                    except Exception as exc:
                        raise RuntimeError("恢复未确认，请重新连接后运行 clear 并核对手机位置。"
                                           + links.describe_error(exc)) from exc
                    print("演练已结束。" if loc.preview else "已发送恢复指令，请在手机地图核对位置。")
            finally:
                await loc.close()


async def dispatch(args):
    if args.device is not None:
        if args.udid is not None and args.udid != args.device:
            raise ValueError("前后两个 --udid 不一致。")
        args.udid = args.device
    if args.wifi and (args.preview or args.cmd in ("ddi","reveal")):raise ValueError("此操作不使用无线设备")
    if args.preview and (args.cmd not in ("set", "route", "clear") or args.udid is not None):
        raise ValueError("只可对 set、route 或 clear 使用 --preview，且不能同时指定设备。")
    if args.cmd == "ddi":
        ddi()
        return
    plan = None
    if args.cmd == "set":
        plan = eng.validate_point(args.latitude, args.longitude)
        if args.minutes is not None and (args.minutes <= 0 or not math.isfinite(args.minutes * 60)):
            raise ValueError("--minutes 必须是有限的正数。")
    elif args.cmd == "route":
        plan = prepare_route(args)
    if args.preview:
        loc = links.Preview()
    else:
        d = await inspect_device(args)
        if d is None:
            return
        loc = links.Phone(d["serial"])
        loc.transport=d.get("transport","USB")
        loc.version=d["version"]
    await session(args, loc, plan)


def main(argv=None):
    p = parser()
    values=sys.argv[1:] if argv is None else argv
    for i,x in enumerate(values[:-1]):
        if x=="--jitter" and values[i+1].replace(".","",1).isdigit():
            print("--jitter 是独立开关，请去掉旧示例中的数值。",file=sys.stderr)
            return 2
    a = p.parse_args(values)
    if not a.cmd:
        p.print_help()
        return 0
    try:
        asyncio.run(dispatch(a))
    except KeyboardInterrupt:
        print("已中断。")
        return 130
    except (ValueError, RuntimeError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except Exception as exc:
        print(links.describe_error(exc), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
