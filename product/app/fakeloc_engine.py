"""Shared route and device engine. All asynchronous calls belong to one event loop."""
from __future__ import annotations

import asyncio
import bisect
import math
import random
import time
from contextlib import AsyncExitStack
from pathlib import Path

EARTH_R = 6371000.0
MAX_POINTS = 20_000
MIN_SPEED = 0.1
MAX_SPEED = 500.0


def _number(value, field):
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        raise ValueError(f"{field}必须是有效数字")
    if isinstance(value, str) and "_" in value:
        raise ValueError(f"{field}必须是有效数字")
    try:
        n = float(value)
    except (ValueError, OverflowError):
        raise ValueError(f"{field}必须是有效数字") from None
    if not math.isfinite(n):
        raise ValueError(f"{field}必须是有限数字")
    return n


def validate_point(lat, lng):
    lat, lng = _number(lat, "纬度"), _number(lng, "经度")
    if not -90 <= lat <= 90 or not -180 <= lng <= 180:
        raise ValueError("纬度范围为 -90 至 90，经度范围为 -180 至 180")
    return lat, lng


def validate_speed(kmh):
    kmh = _number(kmh, "速度")
    if not MIN_SPEED <= kmh <= MAX_SPEED:
        raise ValueError(f"速度范围为 {MIN_SPEED:g} 至 {MAX_SPEED:g} km/h")
    return kmh


def _boolean(value):
    if not isinstance(value, bool):
        raise ValueError("开关值应为 true 或 false")
    return value


class TunnelDead(RuntimeError):
    """A dead tunnel requires a new, explicit connection."""


def haversine(lat1, lon1, lat2, lon2):
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_R * math.asin(min(1.0, math.sqrt(a)))


def _point(p):
    if isinstance(p, dict) and "lat" in p and "lng" in p:
        return validate_point(p["lat"], p["lng"])
    if isinstance(p, (list, tuple)) and len(p) == 2:
        return validate_point(*p)
    raise ValueError("路线点必须包含纬度和经度")


class Route:
    """Distance-indexed polyline. Toggling loop always updates the closing leg."""

    def __init__(self, name, points, loop=True):
        if not isinstance(points, (list, tuple)) or not 2 <= len(points) <= MAX_POINTS:
            raise ValueError(f"路线需包含 2 至 {MAX_POINTS} 个点")
        self.name = str(name or "未命名路线")
        self.points = [_point(p) for p in points]
        self._loop = _boolean(loop)
        self._rebuild()

    @property
    def loop(self):
        return self._loop

    @loop.setter
    def loop(self, enabled):
        if _boolean(enabled) != self._loop:
            self._loop = enabled
            self._rebuild()

    def _rebuild(self):
        self.segments = []
        self._ends = []
        self.total = 0.0

        def append(a, b):
            length = haversine(*a, *b)
            self.segments.append((a, b, length))
            self.total += length
            self._ends.append(self.total)

        for a, b in zip(self.points, self.points[1:]):
            append(a, b)
        self.open_total = self.total
        if self.open_total < 0.001:
            raise ValueError("路线长度为零，请选择至少两个不同的点")
        if self.loop:
            append(self.points[-1], self.points[0])

    def at(self, traveled):
        """Return latitude, longitude and distance within the current lap."""
        d = max(0.0, _number(traveled, "路线距离"))
        if self.loop:
            d %= self.total
        elif d >= self.total:
            return *self.points[-1], self.total
        if d == 0:
            return *self.points[0], 0.0
        i = bisect.bisect_left(self._ends, d)
        a, b, length = self.segments[i]
        if d == self._ends[i] or length == 0:
            return *b, d
        left = self._ends[i - 1] if i else 0.0
        f = max(0.0, min(1.0, (d - left) / length))
        # Cross the antimeridian via the short arc, not via Greenwich.
        dlng = b[1] - a[1]
        if abs(dlng) > 180:
            dlng -= math.copysign(360, dlng)
        lng = a[1] + dlng * f
        if abs(lng) > 180:
            lng -= math.copysign(360, lng)
        return a[0] + (b[0] - a[0]) * f, lng, d

    def to_dict(self):
        return {"name": self.name, "loop": self.loop, "points": list(self.points)}


def load_route(path):
    """Read through the same GPX/JSON decoder as the desktop route manager."""
    from routes_store import MAX_BYTES, decode_route

    path = Path(path)
    with path.open("rb") as f:
        data = f.read(MAX_BYTES + 1)
    name, loop, pts, _ = decode_route(data, path.suffix[1:].lower(), path.stem)
    return Route(name, pts, loop=loop)


def _route_github_through_mirror():
    """Legacy CLI hook. Bound only DDI downloads and keep their upstream origin.

    Older versions patched requests.get process-wide to send traffic to third
    parties. Leave other libraries and any private request headers alone.
    """
    import requests
    from developer_disk_image import repo

    if repo.requests is not requests:
        return

    class DdiRequests:
        @staticmethod
        def get(url, **kwargs):
            kwargs.setdefault("timeout", (8, 25))
            from runtime21 import prefs
            proxy=prefs().get('proxy')
            if proxy:kwargs["proxies"]={"http":proxy,"https":proxy}
            return requests.get(url, **kwargs)

    repo.requests = DdiRequests


class Locator:
    """Own the tunnel, DVT provider and simulation channel on one event loop."""

    def __init__(self, udid=None, verbose=False):
        self.udid = udid
        self.transport = 'USB'
        self.version=(0,0)
        self.phase=lambda message:None
        self.verbose = verbose
        self._tunnel = None
        self._rsd = None
        self._channels = None
        self._io = asyncio.Lock()
        self.sim = None
        self._connected = False
        self._dead = False
        self.last_activity = 0.0
        self.last_error = None

    @property
    def dead(self):
        # UserspaceRsdTunnel's watcher clears rsd on a USB disconnect, even
        # when idle and no command has yet observed the transport error.
        return self._dead or (
            self._connected and self._tunnel is not None and self._tunnel.rsd is None
        )

    @dead.setter
    def dead(self, value):
        self._dead = bool(value)

    @property
    def connected(self):
        return self._connected and not self.dead

    @connected.setter
    def connected(self, value):
        self._connected = bool(value)

    async def connect(self):
        async with self._io:
            await self._connect()

    async def _connect(self):
        if self.connected:
            return
        if self._tunnel is not None:
            await self._close()
        from pymobiledevice3.remote.userspace_tunnel import UserspaceRsdTunnel
        from pymobiledevice3.services.dvt.instruments.dvt_provider import DvtProvider
        from pymobiledevice3.services.dvt.instruments.location_simulation import LocationSimulation

        self.dead = False
        self.last_error = None
        # Use the closeable API, not the CLI convenience handle. A tunnel
        # must be released before reconnecting or moving to a second phone.
        if (12,0)<=self.version<(17,0):
            await self._classic()
            return
        self.phase("正在通过 Wi-Fi 查找已配对设备" if self.transport=='Remote' else "正在建立设备隧道")
        self._tunnel = (UserspaceRsdTunnel(serial=self.udid,autopair=False,remotepairing=True)
                        if self.transport=='Remote' else UserspaceRsdTunnel(serial=self.udid, provider_factory=self._usb_provider))
        try:
            async with asyncio.timeout(120):
                self._rsd = await self._tunnel.aopen()
                if self.transport=='Remote' and getattr(self._rsd,'udid',self.udid)!=self.udid:
                    raise RuntimeError("无线目标不匹配，已中止")
                self.phase("正在打开开发者通道")
                await self._open_dvt(DvtProvider, LocationSimulation)
        except BaseException as exc:
            if isinstance(exc, TimeoutError):
                self.last_error = "设备连接超时，请检查数据线、开发者模式和镜像缓存"
            elif not isinstance(exc, asyncio.CancelledError):
                self.last_error = str(exc) or type(exc).__name__
            try:
                await self._close()
            except Exception:
                pass
            if isinstance(exc, TimeoutError):
                raise TimeoutError(self.last_error) from exc
            raise
        self.connected = True
        self.last_activity = time.time()

    async def _classic(self):
        from pymobiledevice3.lockdown import create_using_usbmux
        from pymobiledevice3.services.simulate_location import DtSimulateLocation
        from pymobiledevice3.services.mobile_image_mounter import auto_mount_developer
        from pymobiledevice3.exceptions import AlreadyMountedError
        async with asyncio.timeout(115), AsyncExitStack() as stack:
            self.phase("连接经典开发者服务")
            client=await create_using_usbmux(serial=self.udid,connection_type=self.transport,autopair=False)
            stack.push_async_callback(client.close)
            if not client.paired:raise RuntimeError("请重新配对设备")
            self.phase("检查或挂载经典开发者镜像")
            _route_github_through_mirror()
            try:await auto_mount_developer(client)
            except AlreadyMountedError:pass
            self.sim=DtSimulateLocation(client)
            self._channels=stack.pop_all()
            self.connected=True
            self.last_activity=time.time()

    async def _usb_provider(self):
        # Explicit USB filter prevents automatic fallback to a wireless mux
        # entry for the same phone after the user unplugs the cable.
        from pymobiledevice3.lockdown import create_using_usbmux
        from pymobiledevice3.remote.tunnel_service import CoreDeviceTunnelProxy
        from pymobiledevice3.remote.userspace_tunnel import TunnelProvider

        device = await create_using_usbmux(
            serial=self.udid, connection_type=self.transport, autopair=False
        )
        try:
            if not device.paired:
                raise RuntimeError("设备未配对，请解锁并信任此电脑")
            return TunnelProvider(await CoreDeviceTunnelProxy.create(device), device)
        except BaseException:
            await device.close()
            raise

    async def _open_dvt(self, provider, simulation):
        try:
            await self._enter(provider, simulation)
            return
        except (ConnectionError, EOFError, TimeoutError):
            raise
        except Exception as exc:
            direct = f"{type(exc).__name__}: {exc}"

        from pymobiledevice3.exceptions import AlreadyMountedError
        from pymobiledevice3.services import mobile_image_mounter as mounter

        try:
            # Only synchronous file/network preparation runs on a worker.
            # RSD and PyTCP must stay on the loop on which they were created.
            self.phase("正在校验开发者镜像")
            _route_github_through_mirror()
            if mounter.uses_cryptex_image(self._rsd):
                from pymobiledevice3.services.cryptexd import fetch_cryptex_ddi
                await asyncio.to_thread(fetch_cryptex_ddi)
            else:
                import runtime21 as rt
                dest=await asyncio.to_thread(rt.prepare_ddi)
                files = await asyncio.to_thread(mounter.fetch_personalized_ddi)
                if not await asyncio.to_thread(rt.verified,dest):raise RuntimeError("镜像缓存与本版不符")
                if not all(p.is_file() and p.stat().st_size for p in files):
                    raise ValueError("镜像缓存不完整，请重新解压完整便携包")
            self.phase("正在挂载开发者镜像")
            await mounter.auto_mount(self._rsd)
        except AlreadyMountedError:
            pass
        except Exception as exc:
            raise RuntimeError(
                f"直连失败 [{direct}]。挂载开发者镜像失败 [{type(exc).__name__}: {exc}]"
            ) from exc
        await self._enter(provider, simulation)

    async def _enter(self, provider, simulation):
        async with AsyncExitStack() as channels:
            dvt = await channels.enter_async_context(provider(self._rsd))
            self.sim = await channels.enter_async_context(simulation(dvt))
            self._channels = channels.pop_all()

    async def set(self, lat, lng):
        lat, lng = validate_point(lat, lng)
        async with self._io:
            if self.dead:
                raise TunnelDead("设备已断开，请重新连接后再操作")
            if not self.connected:
                await self._connect()
            try:
                async with asyncio.timeout(12):
                    await self.sim.set(lat, lng)
            except asyncio.CancelledError:
                # Cancellation is followed by explicit cleanup, never retry.
                raise
            except Exception as exc:
                self.dead = True
                self.last_error = (
                    "设备写入超时，请检查连接" if isinstance(exc, TimeoutError)
                    else f"设备写入失败，请重新连接。{str(exc) or type(exc).__name__}"
                )
                raise TunnelDead(self.last_error) from exc
            self.last_activity = time.time()
            self.last_error = None

    async def clear(self):
        async with self._io:
            if not self.connected:
                raise TunnelDead("未连接设备，无法确认恢复操作")
            try:
                async with asyncio.timeout(6):
                    await self.sim.clear()
            except Exception as exc:
                self.last_error = "发送恢复指令失败，请检查连接后重试"
                raise RuntimeError(self.last_error) from exc
            self.last_activity = time.time()
            self.last_error = None

    async def close(self):
        async with self._io:
            await self._close()

    async def _close(self):
        self.connected = False
        self.sim = self._rsd = None
        channels, self._channels = self._channels, None
        tunnel, self._tunnel = self._tunnel, None
        try:
            if channels is not None:
                async with asyncio.timeout(4):
                    await channels.aclose()
        finally:
            if tunnel is not None:
                async with asyncio.timeout(5):
                    await tunnel.aclose()
            self.dead = False


class Motion:
    """Per-mode speed model.

    Running gets a stride-level oscillation tied to cadence, a slow fatigue
    fade, and a little GPS noise, so the recorded track looks like a real run
    instead of a constant-speed line.  Driving stops now and then (traffic),
    cycling wobbles mildly.
    """

    DEFAULTS = {"running": 10.0, "cycling": 20.0, "driving": 50.0}
    SIGMA = {"running": 1.2, "cycling": 1.0, "driving": 2.0}

    def __init__(self, mode="running", speed_kmh=None):
        self.mode = mode if mode in self.DEFAULTS else "running"
        self.base = validate_speed(speed_kmh if speed_kmh is not None else self.DEFAULTS[self.mode])
        self.last_speed = self.base
        self.t = 0.0
        self.cadence = random.uniform(166, 178) if self.mode == "running" else 0.0
        self._stop_until = 0.0
        self._next_stop = random.uniform(20, 45) if self.mode == "driving" else None
        self.phase = random.uniform(0, 2 * math.pi)
        self._wander = 0.0          # slow random pace drift (running)
        self._jx = 0.0              # correlated GPS error (metres)
        self._jy = 0.0

    def current_speed(self):
        v = self.base
        if self.mode == "running":
            f = self.cadence / 60.0                      # strides per second
            v *= 1 + 0.045 * math.sin(2 * math.pi * f * self.t + self.phase)
            v *= 1 + self._wander                        # slow drift, mimics effort changes
            v *= 1 - 0.03 * min(1.0, self.t / 1800.0)    # fade over ~30 min
            v *= 1 + random.uniform(-0.015, 0.015)
            v *= min(1.0, 0.25 + self.t / 10.0)          # ~10 s warm-up
        elif self.mode == "cycling":
            v *= 1 + 0.05 * math.sin(2 * math.pi * self.t / 25.0)
            v *= 1 + random.uniform(-0.03, 0.03)
        else:
            if (self._next_stop is not None and self.t >= self._next_stop
                    and self.t > self._stop_until):
                self._stop_until = self.t + random.uniform(6, 18)
                self._next_stop = self._stop_until + random.uniform(25, 70)
            if self.t < self._stop_until:
                return 0.0
            v *= 1 + 0.08 * math.sin(2 * math.pi * self.t / 40.0)
        return max(0.0, v)

    def advance(self, dt):
        self.t += dt
        if self.mode == "running":
            # slow drift so the pace wanders like a real run instead of
            # oscillating around a fixed value
            self._wander += random.gauss(0, 0.006 * dt)
            self._wander = max(-0.06, min(0.06, self._wander))
        self.last_speed = self.current_speed()
        return self.last_speed / 3.6 * dt

    def speed_kmh(self):
        return self.last_speed

    def jitter(self, lat):
        """Small position error, in degrees, shaped like consumer GPS noise.

        The error is temporally correlated (AR(1)) so consecutive samples drift
        smoothly instead of teleporting around the true track.
        """
        a = 0.85
        sigma = self.SIGMA[self.mode] * math.sqrt(1 - a * a)
        self._jx = a * self._jx + random.gauss(0, sigma)
        self._jy = a * self._jy + random.gauss(0, sigma)
        dlat = self._jx / 111320.0
        dlng = self._jy / (111320.0 * max(0.2, math.cos(math.radians(lat))))
        return dlat, dlng

    def describe(self, active=True, fixed=False):
        v = self.last_speed if active else 0.0
        if self.mode == "running":
            cad = 0 if fixed else self.cadence * (v / self.base if self.base else 1)
            pace = 60.0 / v if v > 0.1 else 0
            return {"mode": "running", "speed_kmh": round(v, 2),
                    "cadence": round(cad), "pace": round(pace, 2)}
        return {"mode": self.mode, "speed_kmh": round(v, 2), "cadence": 0, "pace": 0}


class Player:
    """Only this task advances playback. Public controls run on its event loop."""

    def __init__(self, locator, tick=0.5):
        self.locator = locator
        self.tick = _number(tick, "更新间隔")
        if self.tick <= 0:
            raise ValueError("更新间隔必须大于零")
        self._task = None
        self._stop = True
        self.mode = "running"
        self.speed_kmh = Motion.DEFAULTS["running"]
        self.deterministic = False
        self.jitter = True
        self.reset_session()

    def _reset_clock(self):
        self.traveled = 0.0
        self.along = 0.0
        self.elapsed = 0.0
        self.laps = 0
        self.finished = False
        self._pending_single = False
        self._queued_loop = None
        self.motion = Motion(self.mode, self.speed_kmh)

    def reset_session(self):
        """Clear local state after the caller has stopped and cleared the device."""
        if self._task and not self._task.done():
            raise RuntimeError("请先等待播放任务停止")
        self._task = None
        self._stop = True
        self._writing = False
        self.route = None
        self.lat = self.lng = None
        self.error = None
        self.playing = self.paused = self.dead = False
        self._reset_clock()
        return self.state()

    def start(self, route, speed_kmh=None, loop=None, mode=None,
              deterministic=False, jitter=True, already_set=False):
        if self._task and not self._task.done():
            raise RuntimeError("上一条路线还在运行，请先停止")
        if not isinstance(route, Route):
            raise ValueError("请选择有效路线")
        mode = self.mode if mode is None else mode
        if mode not in Motion.DEFAULTS:
            raise ValueError("无效的运动模式")
        speed = validate_speed(Motion.DEFAULTS[mode] if speed_kmh is None and mode!=self.mode else self.speed_kmh if speed_kmh is None else speed_kmh)
        fixed, jitter = _boolean(deterministic), _boolean(jitter)
        event_loop = asyncio.get_running_loop()
        if loop is not None:
            route.loop = loop
        self.route = route
        self.mode, self.speed_kmh = mode, speed
        self.deterministic, self.jitter = fixed, jitter and not fixed
        self._reset_clock()
        self.error = None
        self.dead = self._stop = self.paused = False
        self.playing = True
        if already_set:
            self.lat, self.lng = route.points[0]
        else:
            self.lat = self.lng = None
        self._task = event_loop.create_task(self._run(initial=not already_set), name="fakeloc-player")
        return self.state()

    def pause(self):
        if self.playing:
            self.paused = True
            self.playing = False
        return self.state()

    def resume(self):
        if self.paused and self._task and not self._task.done() and not self._stop:
            self.playing = True
            self.paused = False
        return self.state()

    def stop(self):
        self._stop = True
        self.playing = self.paused = False
        return self.state()

    async def stop_and_wait(self):
        """Join even a slow writer that catches cancellation before it exits."""
        self.stop()
        task = self._task
        if task and not task.done() and task is not asyncio.current_task():
            try:
                # The USB worker owns a FIFO. Let an ordinary in-flight
                # response finish before resorting to cancellation.
                if self._writing:
                    await asyncio.wait({task}, timeout=0.65)
            finally:
                if not task.done():
                    task.cancel()
                await asyncio.gather(task, return_exceptions=True)
        if self._task is task:
            self._task = None
        self._writing = False
        if self._queued_loop is not None:
            self.set_loop(self._queued_loop)
        return self.state()

    async def seek_start(self):
        """Rewind, preserving whether the route was paused, playing or stopped."""
        if not self.route:
            raise ValueError("当前没有路线")
        playing, paused = self.playing, self.paused
        await self.stop_and_wait()
        lat, lng = self.route.points[0]
        try:
            await self.locator.set(lat, lng)
        except Exception as exc:
            self._failed(exc)
            raise
        self.lat, self.lng = lat, lng
        if self._pending_single:
            self.route.loop = False
        self._reset_clock()
        self.error = None
        self.dead = False
        if playing or paused:
            self._stop = False
            self.playing, self.paused = playing, paused
            self._task = asyncio.create_task(self._run(initial=False), name="fakeloc-player")
        return self.state()

    def set_speed(self, kmh):
        self.speed_kmh = validate_speed(kmh)
        self.motion.base = self.motion.last_speed = self.speed_kmh
        return self.state()

    def set_mode(self, mode):
        if mode not in Motion.DEFAULTS:
            raise ValueError("无效的运动模式")
        self.mode = mode
        self.speed_kmh = Motion.DEFAULTS[mode]
        self.motion = Motion(mode, self.speed_kmh)
        return self.state()

    def set_options(self, deterministic=None, jitter=None):
        fixed = self.deterministic if deterministic is None else _boolean(deterministic)
        jitter = self.jitter if jitter is None else _boolean(jitter)
        if fixed != self.deterministic:
            self.motion = Motion(self.mode, self.speed_kmh)
        self.deterministic = fixed
        self.jitter = jitter and not fixed
        return self.state()

    def set_loop(self, enabled):
        enabled = _boolean(enabled)
        if not self.route:
            raise ValueError("当前没有路线")
        if self._writing:
            # Commit this sample with the geometry it used, then switch.
            self._queued_loop = enabled
            return self.state()
        self._queued_loop = None
        if not enabled and self.route.loop and self.along > self.route.open_total:
            # Finish a return leg already in progress instead of jumping back.
            self._pending_single = True
        else:
            self._pending_single = False
            self.route.loop = enabled
        return self.state()

    def _failed(self, exc):
        self.error = str(exc) or type(exc).__name__
        self.dead = isinstance(exc, (TunnelDead, ConnectionError, EOFError, TimeoutError))
        self._stop = True
        self.playing = self.paused = False

    async def _run(self, initial=True):
        loop = asyncio.get_running_loop()
        last = loop.time()
        try:
            while not self._stop:
                first = initial
                if not first or self.paused:
                    # Account for the previous device round-trip without
                    # issuing catch-up bursts after the transport stalls.
                    await asyncio.sleep(max(0., last + self.tick - loop.time()))
                if self._stop:
                    return
                if getattr(self.locator, "dead", False):
                    raise TunnelDead("设备连接已断开，请重新连接并开始播放")
                now = loop.time()
                if self.paused:
                    last = now
                    continue
                # Deterministic playback advances exactly one fixed tick per
                # accepted sample, independent of polling, USB or CPU latency.
                dt = 0.0 if first else (self.tick if self.deterministic else min(now - last, self.tick * 2))
                last = now
                route = self.route
                step = (dt * self.speed_kmh / 3.6 if self.deterministic
                        else self.motion.advance(dt) if not first else 0.0)
                travel = self.along + step
                if not route.loop or self._pending_single:
                    # Do not skip the endpoint or a pending loop junction.
                    travel = min(travel, route.total)
                    step = travel - self.along
                lat, lng, along = route.at(travel)
                done = not route.loop and travel >= route.total
                if self.jitter and not first and not done and along:
                    dlat, dlng = self.motion.jitter(lat)
                    lat = min(90.0, max(-90.0, lat + dlat))
                    lng = (lng + dlng + 180.0) % 360.0 - 180.0
                self._writing = True
                try:
                    await self.locator.set(lat, lng)
                finally:
                    self._writing = False
                if first:
                    last = loop.time()
                initial = False
                self.error = None
                self.lat, self.lng = lat, lng
                self.traveled += step
                self.elapsed += dt
                self.along = along
                queued = self._queued_loop
                if route.loop and travel >= route.total:
                    self.laps += int(travel // route.total)
                    if self._pending_single:
                        self.set_loop(False)
                if queued is not None:
                    self.set_loop(queued)
                if not route.loop and self.along >= route.total:
                    self.finished = True
                    return
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            # Never replay stale positions after a disconnect.
            self._failed(exc)
        finally:
            self.playing = self.paused = False
            self._stop = True

    def state(self):
        route = self.route
        length = route.total if route else 0.0
        progress = min(1.0, self.along / length) if length else 0.0
        loop = (route.loop and not self._pending_single) if route else True
        return {
            "playing": self.playing,
            "paused": self.paused,
            "finished": self.finished,
            "loop": self._queued_loop if self._queued_loop is not None else loop,
            "pending_single": self._pending_single,
            "speed_kmh": self.speed_kmh,
            "lat": self.lat,
            "lng": self.lng,
            "route": route.name if route else None,
            "progress": round(progress, 6),
            "distance_m": round(self.traveled, 1),
            "lap_m": round(self.along, 1),
            "total_m": round(length, 1),
            "laps": self.laps,
            "elapsed_s": round(self.elapsed, 3),
            "error": self.error,
            "mode": self.mode,
            "motion": self.motion.describe(self.playing, self.deterministic),
            "deterministic": self.deterministic,
            "jitter": self.jitter,
        }
