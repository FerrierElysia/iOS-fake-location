"""fakelocd — local map control panel + persistent location session.

Runs a long-lived DVT session (one tunnel, seamless route updates) and serves
the UI in static/index.html on 127.0.0.1.  Everything is local: no firewall
rule, no LAN, no phone-side app (iOS forbids those).
"""
from __future__ import annotations

import argparse
import asyncio
import json
import mimetypes
import os
import re
import socket
import subprocess
import sys
import threading
import time
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

ROOT = os.path.dirname(os.path.abspath(__file__))
_LIBS = os.path.join(ROOT, "libs")
for _p in (_LIBS, os.path.join(_LIBS, "win32"), os.path.join(_LIBS, "win32", "lib"),
           os.path.join(_LIBS, "win32comext")):
    if os.path.isdir(_p) and _p not in sys.path:
        sys.path.insert(0, _p)
if sys.platform == "win32":
    _dll = os.path.join(_LIBS, "pywin32_system32")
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
sys.path.insert(0, ROOT)

import fakeloc_engine as eng  # noqa: E402
import plat  # noqa: E402

STATIC = os.path.join(ROOT, "static")

PRESETS = [
    ("上海 · 人民广场", 31.230416, 121.473701),
    ("上海 · 外滩", 31.239703, 121.490300),
    ("上海 · 陆家嘴", 31.239700, 121.499800),
    ("北京 · 天安门", 39.908722, 116.397499),
    ("深圳 · 市民中心", 22.543099, 114.057869),
    ("杭州 · 西湖", 30.246136, 120.155130),
]


def lan_ips():
    out = []
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        out.append(s.getsockname()[0])
        s.close()
    except Exception:
        pass
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            if not ip.startswith("127.") and ip not in out:
                out.append(ip)
    except Exception:
        pass
    return [ip for ip in out if ip and not ip.startswith("127.")]


def user_routes_dir():
    """Where the user's own saved routes live (survives package upgrades).

    A directory can exist yet still be unwritable (roaming profiles, enterprise
    policy, redirected AppData), so probe with a real file before trusting it.
    """
    for base in (plat.user_data_dir(), os.path.join(ROOT, "home")):
        if not base:
            continue
        d = os.path.join(base, "routes")
        try:
            os.makedirs(d, exist_ok=True)
            probe = os.path.join(d, ".write_probe")
            with open(probe, "w", encoding="utf-8") as f:
                f.write("")
            os.remove(probe)
            return d
        except Exception:
            continue
    return os.path.join(ROOT, "routes")


class App:
    def __init__(self, udid=None):
        self.loop = None
        self.locator = None
        self.player = None
        self.udid = udid
        # Bundled samples ship with the package; user routes live outside it so
        # re-extracting a new version never destroys someone's drawn tracks.
        self.routes_dir = os.path.join(ROOT, "routes")
        self.user_routes_dir = user_routes_dir()
        self.connected = False
        self.last_error = None

    async def setup(self):
        self.locator = eng.Locator(self.udid)
        self.player = eng.Player(self.locator)
        # Deliberately lazy: no DVT session is opened until you actually use the
        # panel, so nothing keeps the device in simulation mode while idle.
        self.connected = False
        self.last_error = None

    def routes(self):
        seen = []
        for d in (self.user_routes_dir, self.routes_dir):
            if not os.path.isdir(d):
                continue
            for name in sorted(os.listdir(d)):
                if name.lower().endswith((".json", ".gpx")) and name not in seen:
                    seen.append(name)
        return seen

    def resolve_route(self, name):
        """User routes win over bundled samples with the same file name."""
        for d in (self.user_routes_dir, self.routes_dir):
            if not d or not name:
                continue
            full = os.path.normpath(os.path.join(d, name))
            if full.startswith(d) and os.path.isfile(full):
                return full
        return None

    def is_user_route(self, name):
        full = self.resolve_route(name)
        return bool(full) and os.path.normcase(full).startswith(
            os.path.normcase(self.user_routes_dir))

    def state(self):
        st = self.player.state() if self.player else {}
        live = bool(self.connected or (self.locator and self.locator.connected))
        st.update({
            "connected": live,
            "error": st.get("error") or self.last_error,
            "presets": [{"name": n, "lat": a, "lng": b} for n, a, b in PRESETS],
            "routes": self.routes(),
        })
        return st

    def call(self, coro, timeout=60):
        return asyncio.run_coroutine_threadsafe(coro, self.loop).result(timeout)


APP = None


def search_places(q, limit=8):
    """Forward geocoding via Photon (OSM); returns WGS-84 coordinates."""
    url = "https://photon.komoot.io/api/?limit=%d&q=%s" % (limit, urllib.parse.quote(q))
    req = urllib.request.Request(url, headers={"User-Agent": "fakeloc/1.0"})
    with urllib.request.urlopen(req, timeout=10) as r:
        data = json.loads(r.read().decode("utf-8"))
    out = []
    for f in data.get("features", []):
        p = f.get("properties") or {}
        c = (f.get("geometry") or {}).get("coordinates") or [None, None]
        if c[0] is None:
            continue
        bits = [p.get("name") or p.get("street") or "",
                p.get("city") or p.get("district") or "",
                p.get("state") or "",
                p.get("country") or ""]
        label = " · ".join([b for b in bits if b])
        out.append({"name": label or "未知地点", "lat": c[1], "lng": c[0]})
    return out


async def _hard_clear():
    """Reproduce, from the button, exactly what fixed a stuck position.

    Sequence: drop whatever session exists -> open a brand-new one -> send
    stopLocationSimulation twice -> close the session again.  Clearing on a
    half-dead channel silently does nothing, which is why the old button felt
    weak.  If the tunnel cannot be reopened, mark it dead so the watchdog
    restarts the daemon (a fresh process rebuilds the userspace tunnel).
    """
    loc = APP.locator
    try:
        await loc.close()
    except Exception:
        pass
    loc.dead = False
    try:
        await asyncio.wait_for(loc.connect(), timeout=60)
    except Exception as e:
        loc.dead = True
        raise RuntimeError(
            "无法建立新会话（%s: %s）。控制台会自动重启，请稍后重试。" % (type(e).__name__, e))

    errors = []
    for _ in range(2):
        try:
            await loc.clear()
        except Exception as e:
            errors.append("%s: %s" % (type(e).__name__, e))
        await asyncio.sleep(0.3)

    try:
        await loc.close()
    except Exception:
        pass
    loc.connected = False
    APP.connected = False
    if APP.player is not None:
        APP.player.lat = None
        APP.player.lng = None
    if len(errors) == 2:
        raise RuntimeError("清除失败：" + errors[-1])


async def _apply_start(route, speed, mode):
    """Runs on the daemon loop: Player.start() creates its task there."""
    APP.player.start(route, speed_kmh=speed, mode=mode)


def action(payload):
    act = payload.get("action")
    if act == "set":
        lat, lng = float(payload["lat"]), float(payload["lng"])
        APP.player.stop()
        APP.call(APP.locator.set(lat, lng))
        APP.player.lat, APP.player.lng = lat, lng
    elif act == "start":
        pts = payload.get("points")
        if pts:
            route = eng.Route(payload.get("label") or "手绘路线",
                              [(float(p[0]), float(p[1])) for p in pts])
        else:
            name = payload.get("name")
            path = APP.resolve_route(name)
            if not path:
                raise ValueError("找不到路线 %r" % name)
            route = eng.load_route(path)
        loop = payload.get("loop")
        route.loop = True if loop is None else bool(loop)
        APP.call(_apply_start(route, payload.get("speed_kmh"), payload.get("mode")))
    elif act == "mode":
        APP.player.set_mode(payload.get("mode") or "running")
    elif act == "delete":
        name = payload.get("name") or ""
        if not APP.is_user_route(name):
            raise ValueError("内置示例路线不可删除（%s）" % name)
        os.remove(APP.resolve_route(name))
        st = APP.state()
        st["deleted"] = name
        return st
    elif act == "rename":
        name = payload.get("name") or ""
        new = (payload.get("new_name") or "").strip()
        if not new:
            raise ValueError("新名称不能为空")
        if not APP.is_user_route(name):
            raise ValueError("内置示例路线不可重命名（%s）" % name)
        full = APP.resolve_route(name)
        safe = re.sub(r'[\\/:*?"<>|\s]+', "_", new)[:60] or "route"
        target = os.path.join(APP.user_routes_dir, safe + ".json")
        if os.path.exists(target) and os.path.normcase(target) != os.path.normcase(full):
            raise ValueError("已存在同名路线")
        try:
            data = json.loads(open(full, "r", encoding="utf-8").read())
        except Exception:
            data = {}
        data["name"] = new
        with open(target, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        if os.path.normcase(target) != os.path.normcase(full):
            os.remove(full)
        st = APP.state()
        st["renamed"] = os.path.basename(target)
        return st
    elif act == "save":
        name = (payload.get("name") or "").strip()
        pts = payload.get("points") or []
        if not name:
            raise ValueError("路线名不能为空")
        if len(pts) < 2:
            raise ValueError("至少需要 2 个点")
        safe = re.sub(r'[\\/:*?"<>|\s]+', "_", name)[:60] or "route"
        data = {
            "name": name,
            "loop": bool(payload.get("loop", True)),
            "points": [{"lat": float(p[0]), "lng": float(p[1])} for p in pts],
        }
        os.makedirs(APP.user_routes_dir, exist_ok=True)
        fname = safe + ".json"
        with open(os.path.join(APP.user_routes_dir, fname), "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        st = APP.state()
        st["saved"] = fname
        return st
    elif act == "pause":
        APP.player.pause()
    elif act == "resume":
        APP.player.resume()
    elif act == "stop":
        APP.player.stop()
    elif act == "speed":
        APP.player.set_speed(payload.get("speed_kmh", 5))
    elif act == "loop":
        if APP.player.route:
            APP.player.route.loop = bool(payload.get("loop"))
            APP.player.route._rebuild()
    elif act == "clear":
        APP.player.stop()
        APP.call(_hard_clear(), timeout=90)
        st = APP.state()
        st["cleared"] = True
        return st
    elif act == "reset":
        p = APP.player
        if not p.route:
            raise ValueError("当前没有路线")
        p.traveled = 0.0
        lat, lng, _ = p.route.at(0.0)
        APP.call(APP.locator.set(lat, lng))
        p.lat, p.lng = lat, lng
        st = APP.state()
        st["reset"] = True
        return st
    else:
        raise ValueError("unknown action %r" % act)
    return APP.state()


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        try:
            print("[%s] %s" % (self.client_address[0], fmt % args), flush=True)
        except Exception:
            pass

    def _send(self, code, body, ctype="application/json; charset=utf-8"):
        if isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _file(self, path, ctype=None):
        try:
            with open(path, "rb") as f:
                data = f.read()
        except OSError:
            return self._send(404, "not found", "text/plain")
        ct = ctype or mimetypes.guess_type(path)[0] or "application/octet-stream"
        if ct.startswith(("text/", "application/json")) and "charset" not in ct:
            ct += "; charset=utf-8"
        self._send(200, data, ct)

    def do_GET(self):
        u = urlparse(self.path)
        path = u.path
        if path in ("/", "/index.html"):
            return self._file(os.path.join(STATIC, "index.html"),
                              "text/html; charset=utf-8")
        if path.startswith("/static/"):
            full = os.path.normpath(os.path.join(STATIC, path[len("/static/"):]))
            if not full.startswith(STATIC):
                return self._send(403, "forbidden", "text/plain")
            return self._file(full)
        if path == "/api/state":
            return self._send(200, json.dumps(APP.state()))
        if path == "/api/search":
            q = (parse_qs(u.query).get("q") or [""])[0].strip()
            if not q:
                return self._send(400, json.dumps({"error": "缺少关键词"}))
            try:
                return self._send(200, json.dumps(search_places(q), ensure_ascii=False))
            except Exception as e:
                return self._send(502, json.dumps(
                    {"error": "搜索失败：%s: %s" % (type(e).__name__, e)}))
        if path == "/api/route":
            name = (parse_qs(u.query).get("name") or [""])[0]
            full = APP.resolve_route(name)
            if not full:
                return self._send(404, json.dumps({"error": "no such route"}))
            return self._file(full)
        self._send(404, json.dumps({"error": "not found"}))

    def do_POST(self):
        if urlparse(self.path).path != "/api/action":
            return self._send(404, json.dumps({"error": "not found"}))
        n = int(self.headers.get("Content-Length") or 0)
        try:
            payload = json.loads(self.rfile.read(n) or b"{}")
            self._send(200, json.dumps(action(payload)))
        except Exception as e:
            self._send(400, json.dumps({"error": "%s: %s" % (type(e).__name__, e)}))


class Server(ThreadingHTTPServer):
    # Windows would otherwise let a second process bind the same port and
    # silently steal nothing; fail loudly instead.
    allow_reuse_address = False
    daemon_threads = True


RESTART_LOG = os.path.join(ROOT, "home", "restarts.txt")


def restart_self(max_restarts=3, window=300):
    """Re-exec when the userspace tunnel dies; it cannot be rebuilt in-process."""
    now = time.time()
    history = []
    try:
        with open(RESTART_LOG, "r", encoding="utf-8") as f:
            history = [float(x) for x in f.read().split() if x]
    except Exception:
        pass
    history = [t for t in history if now - t < window]
    if len(history) >= max_restarts:
        print("[!] 隧道在 %d 秒内反复断开 %d 次，停止自动重启。"
              "请重新插拔数据线后手动启动。" % (window, len(history)), flush=True)
        return False
    history.append(now)
    try:
        os.makedirs(os.path.dirname(RESTART_LOG), exist_ok=True)
        with open(RESTART_LOG, "w", encoding="utf-8") as f:
            f.write("\n".join(str(t) for t in history))
    except Exception:
        pass
    print("[!] 隧道已断开，正在自动重启控制台…", flush=True)
    try:
        subprocess.Popen([sys.executable, os.path.abspath(__file__)] + sys.argv[1:],
                         cwd=ROOT)
    except Exception as e:
        print("[!] 重启失败：%s" % e, flush=True)
        return False
    os._exit(0)


async def watchdog(app):
    while True:
        await asyncio.sleep(2)
        dead = (app.locator and app.locator.dead) or (app.player and app.player.dead)
        if dead:
            await asyncio.sleep(0.5)
            restart_self()
            return


async def idle_close(app, idle_seconds=90):
    """Never keep a LocationSimulation session open while nothing is happening."""
    while True:
        await asyncio.sleep(15)
        loc = app.locator
        if not loc or not loc.connected:
            continue
        if app.player and app.player.playing:
            continue
        if time.time() - (loc.last_activity or 0) > idle_seconds:
            try:
                await loc.clear()
            except Exception:
                pass
            await loc.close()
            print("[i] 空闲超时，已关闭模拟会话（设备恢复自身定位）", flush=True)


def copy_to_clipboard(text):
    return plat.copy_to_clipboard(text)


def open_browser(url):
    """Open the URL with the default browser.

    Only used when the caller explicitly asks for it.  We deliberately do not
    auto-launch: on Windows, if the machine has an Edge/Chrome instance running
    as administrator, a normal process cannot hand it a URL and the browser shows
    a “现有实例正在以提升的权限运行” dialog instead of the page.
    """
    if plat.is_elevated():
        print("[!] 当前以管理员权限运行，无法把地址交给普通权限的浏览器。")
        print("    请手动打开上面的地址。")
        return False

    if plat.open_url(url):
        return True
    try:
        import webbrowser
        webbrowser.open(url)
        return True
    except Exception:
        return False


async def amain(args):
    global APP
    APP = App(udid=args.udid)
    APP.loop = asyncio.get_running_loop()
    if args.offline:
        print("[i] --offline: 跳过设备连接，仅测试界面", flush=True)
    else:
        await APP.setup()

    # The previous instance may still be releasing the port during a self-restart.
    httpd = None
    for attempt in range(40):
        try:
            httpd = Server(("127.0.0.1", args.port), Handler)
            break
        except OSError as e:
            if attempt == 39:
                print("\n[!] 端口 %d 无法绑定：%s" % (args.port, e), flush=True)
                print("    可能已有另一个 fakelocd 在运行，先关掉它，或换 --port 8766", flush=True)
                return
            await asyncio.sleep(0.5)

    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    url = "http://127.0.0.1:%d/" % args.port
    print("\n" + "=" * 52, flush=True)
    print("  fakeloc 控制台已启动", flush=True)
    print("  请在浏览器打开： %s" % url, flush=True)
    print("=" * 52, flush=True)
    print("  地图 · 手绘轨迹 · 循环播放（全部在本机，不经过网络）\n", flush=True)

    if copy_to_clipboard(url):
        print("  ✓ 地址已复制到剪贴板：切到浏览器按 Ctrl+V 即可（Enter 打开）\n", flush=True)

    if args.open:
        open_browser(url)

    asyncio.create_task(watchdog(APP))
    asyncio.create_task(idle_close(APP))

    def _cleanup():
        """Never leave the phone stuck on a simulated position."""
        try:
            if APP.locator and APP.locator.connected:
                APP.call(APP.locator.clear(), timeout=6)
                print("退出前已恢复真实定位", flush=True)
        except Exception:
            pass

    import atexit
    atexit.register(_cleanup)

    try:
        while True:
            await asyncio.sleep(3600)
    except asyncio.CancelledError:
        pass
    finally:
        httpd.shutdown()


def main():
    p = argparse.ArgumentParser(prog="fakelocd", description="fakeloc 地图控制台")
    p.add_argument("--port", type=int, default=8765)
    p.add_argument("--udid")
    p.add_argument("--offline", action="store_true", help="不连接设备，仅启动界面（自测用）")
    p.add_argument("--open", action="store_true", help="启动后自动打开浏览器")
    a = p.parse_args()
    try:
        asyncio.run(amain(a))
    except KeyboardInterrupt:
        print("\n已退出")


if __name__ == "__main__":
    main()
