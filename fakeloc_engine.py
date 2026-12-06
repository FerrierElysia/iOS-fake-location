"""Core engine: one long-lived DVT session + a route player.

Kept separate from the CLI and from the HTTP daemon so both drive exactly the
same code path.  The session holds a single LocationSimulation channel open for
the whole process lifetime, which is what makes seamless looping possible: the
device keeps the last injected coordinate until we send the next one.
"""
from __future__ import annotations

import asyncio
import json
import math
import os
import random
import time

EARTH_R = 6371000.0

# raw.githubusercontent.com is reset on many networks; these mirrors serve the
# same paths with the original URL appended.
GITHUB_MIRRORS = [
    "https://gh-proxy.com/",
    "https://ghproxy.net/",
    "https://ghfast.top/",
]


def _route_github_through_mirror():
    """Rewrite requests for raw.githubusercontent.com to the first working mirror."""
    try:
        import requests
    except Exception:
        return
    if getattr(requests, "_fakeloc_patched", False):
        return
    original = requests.get
    state = {"mirror": GITHUB_MIRRORS[0]}

    def get(url, *args, **kwargs):
        if isinstance(url, str) and url.startswith("https://raw.githubusercontent.com/"):
            mirrors = [state["mirror"]] + [m for m in GITHUB_MIRRORS if m != state["mirror"]]
            last = None
            for m in mirrors:
                try:
                    r = original(m + url, *args, **kwargs)
                    if r.status_code == 200:
                        state["mirror"] = m
                        return r
                    last = r
                except Exception as e:
                    last = e
            if isinstance(last, Exception):
                raise last
            return last
        return original(url, *args, **kwargs)

    requests.get = get
    requests._fakeloc_patched = True


class TunnelDead(RuntimeError):
    """The userspace tunnel died and cannot be rebuilt inside this process."""


def haversine(lat1, lon1, lat2, lon2):
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_R * math.asin(min(1.0, math.sqrt(a)))


class Route:
    """A polyline with an optional closing segment, sampled by distance."""

    def __init__(self, name, points, loop=True):
        if len(points) < 2:
            raise ValueError("路线至少需要 2 个点")
        self.name = name
        self.points = [(float(a), float(b)) for a, b in points]
        self.loop = loop
        self._rebuild()

    def _rebuild(self):
        pts = self.points
        segs = []
        for i in range(len(pts) - 1):
            segs.append((pts[i], pts[i + 1], haversine(*pts[i], *pts[i + 1])))
        if self.loop:
            segs.append((pts[-1], pts[0], haversine(*pts[-1], *pts[0])))
        self.segments = segs
        self.total = sum(s[2] for s in segs) or 1e-6

    def at(self, traveled):
        """Return (lat, lon, cum_distance) for a distance along the path."""
        if self.loop:
            traveled = traveled % self.total
        else:
            traveled = min(traveled, self.total - 1e-9)
        acc = 0.0
        for (a, b, seg_len) in self.segments:
            if acc + seg_len >= traveled:
                f = 0.0 if seg_len <= 0 else (traveled - acc) / seg_len
                return (a[0] + (b[0] - a[0]) * f,
                        a[1] + (b[1] - a[1]) * f,
                        traveled)
            acc += seg_len
        a, b, _ = self.segments[-1]
        return b[0], b[1], self.total

    def to_dict(self):
        return {"name": self.name, "loop": self.loop, "points": self.points}


def load_route(path):
    """Load a .json route or a .gpx track."""
    if path.lower().endswith(".gpx"):
        from pymobiledevice3.services.dvt.instruments.location_simulation_base import (
            iter_gpx_track_points,
        )
        pts = [(p.latitude, p.longitude) for p in iter_gpx_track_points(path)]
        return Route(os.path.splitext(os.path.basename(path))[0], pts)
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    pts = [(p["lat"], p["lng"]) for p in data["points"]]
    return Route(data.get("name") or os.path.basename(path), pts,
                 loop=bool(data.get("loop", True)))


FATAL_HINTS = (
    "dial plane",
    "dtx service channel is closed",
    "channel is closed",
    "connection reset",
    "broken pipe",
    "invalid service",
    "not connected",
)


def _is_fatal_tunnel_error(msg):
    m = (msg or "").lower()
    return any(h in m for h in FATAL_HINTS)


class Locator:
    """Owns the tunnel + DVT session."""

    def __init__(self, udid=None, verbose=False):
        self.udid = udid
        self.verbose = verbose
        self._rsd = None
        self._dvt_cm = None
        self._sim_cm = None
        self.sim = None
        self.connected = False
        self.dead = False
        self._fails = 0
        self.last_activity = 0.0
        self.last_error = None

    async def connect(self):
        from pymobiledevice3.remote import userspace_tunnel
        from pymobiledevice3.services.dvt.instruments.dvt_provider import DvtProvider
        from pymobiledevice3.services.dvt.instruments.location_simulation import LocationSimulation

        if self._rsd is None:
            self._rsd = await userspace_tunnel.establish_userspace_rsd(serial=self.udid)
        await self._open_dvt(DvtProvider, LocationSimulation)

    async def _open_dvt(self, DvtProvider, LocationSimulation):
        """Open the DVT channel.

        The Developer Disk Image is normally already mounted once developer mode
        is on, so try the direct path first.  Only if that fails do we let
        pymobiledevice3 fetch/mount the image — on a restricted network that
        download can hang for minutes, so it is bounded and non-fatal.
        """
        try:
            await self._enter(DvtProvider, LocationSimulation)
            return
        except Exception as e:
            direct = f"{type(e).__name__}: {e}"
        ok = await asyncio.get_running_loop().run_in_executor(None, self._mount_ddi_blocking)
        if not ok:
            raise RuntimeError(f"直连失败 [{direct}]；挂载 DDI 失败 [{self.last_error}]")
        await self._enter(DvtProvider, LocationSimulation)

    async def _enter(self, DvtProvider, LocationSimulation):
        self._dvt_cm = DvtProvider(self._rsd)
        dvt = await self._dvt_cm.__aenter__()
        self._sim_cm = LocationSimulation(dvt)
        self.sim = await self._sim_cm.__aenter__()
        self.connected = True
        self.last_activity = time.time()
        self.last_error = None

    def _mount_ddi_blocking(self):
        """Mount the DDI in a worker thread with a hard bound; never blocks the UI.

        pymobiledevice3 pulls the image from raw.githubusercontent.com, which is
        reset on many networks; route those requests through a reachable mirror.
        """
        import threading
        result = {"ok": False, "err": None}

        def work():
            _route_github_through_mirror()
            from pymobiledevice3.services.mobile_image_mounter import auto_mount
            loop = asyncio.new_event_loop()
            try:
                loop.run_until_complete(auto_mount(self._rsd))
                result["ok"] = True
            except Exception as e:
                result["err"] = f"{type(e).__name__}: {e}"
            finally:
                loop.close()

        t = threading.Thread(target=work, daemon=True)
        t.start()
        t.join(timeout=120)
        if t.is_alive():
            self.last_error = "Developer Disk Image 下载/挂载超时（120s），可能是网络无法访问 GitHub"
            return False
        if not result["ok"]:
            self.last_error = f"auto_mount: {result['err']}"
        return result["ok"]

    async def set(self, lat, lng):
        self.last_activity = time.time()
        try:
            if not self.connected:
                await self.connect()
            await self.sim.set(lat, lng)
            self._fails = 0
        except Exception as e:
            msg = str(e)
            self._fails += 1
            if _is_fatal_tunnel_error(msg) or self._fails >= 6:
                # The process-global PyTCP stack cannot be rebuilt in place;
                # the daemon has to restart itself.
                self.connected = False
                self.dead = True
                raise TunnelDead(msg) from e
            raise

    async def clear(self):
        self.last_activity = time.time()
        if self.connected:
            await self.sim.clear()

    async def close(self):
        for cm in (self._sim_cm, self._dvt_cm):
            if cm is not None:
                try:
                    await cm.__aexit__(None, None, None)
                except Exception:
                    pass
        self._sim_cm = self._dvt_cm = None
        self.sim = None
        self.connected = False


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
        self.base = float(speed_kmh or self.DEFAULTS[self.mode])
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
        return self.current_speed() / 3.6 * dt

    def speed_kmh(self):
        return self.current_speed()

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

    def describe(self):
        v = self.current_speed()
        if self.mode == "running":
            cad = self.cadence * (v / self.base if self.base else 1)
            pace = 60.0 / v if v > 0.1 else 0
            return {"mode": "running", "speed_kmh": round(v, 2),
                    "cadence": round(cad), "pace": round(pace, 2)}
        return {"mode": self.mode, "speed_kmh": round(v, 2), "cadence": 0, "pace": 0}


class Player:
    """Drives a Route through a Locator at a given speed."""

    def __init__(self, locator, tick=0.5):
        self.locator = locator
        self.tick = tick
        self.route = None
        self.playing = False
        self.paused = False
        self.speed_kmh = 5.0
        self.traveled = 0.0
        self.lat = None
        self.lng = None
        self.error = None
        self.dead = False
        self._task = None
        self._stop = False
        self._started_at = None
        self.mode = "running"
        self.motion = Motion("running", 5.0)

    # ---- controls -----------------------------------------------------
    def start(self, route, speed_kmh=None, loop=None, mode=None):
        if loop is not None:
            route.loop = loop
        if mode:
            self.mode = mode
        if speed_kmh:
            self.speed_kmh = float(speed_kmh)
        self.motion = Motion(self.mode, self.speed_kmh)
        self.route = route
        self.traveled = 0.0
        self._stop = False
        self.paused = False
        self.playing = True
        self.dead = False
        self._started_at = time.time()
        if self._task is None or self._task.done():
            self._task = asyncio.get_event_loop().create_task(self._run())
        return self.state()

    def pause(self):
        self.paused = True; self.playing = False
        return self.state()

    def resume(self):
        if self.route:
            self.paused = False; self.playing = True
        return self.state()

    def stop(self):
        self._stop = True
        self.playing = False
        self.paused = False
        return self.state()

    def set_speed(self, kmh):
        self.speed_kmh = max(0.1, float(kmh))
        self.motion.base = self.speed_kmh
        return self.state()

    def set_mode(self, mode):
        self.mode = mode if mode in Motion.DEFAULTS else "running"
        self.speed_kmh = Motion.DEFAULTS[self.mode]
        self.motion = Motion(self.mode, self.speed_kmh)
        return self.state()

    # ---- loop ---------------------------------------------------------
    async def _run(self):
        loop = asyncio.get_event_loop()
        last = loop.time()
        try:
            while not self._stop:
                await asyncio.sleep(self.tick)
                now = loop.time()
                dt = now - last
                last = now
                if self.paused or not self.playing:
                    continue
                step = self.motion.advance(dt)
                lat, lng, along = self.route.at(self.traveled + step)
                dlat, dlng = self.motion.jitter(lat)
                jlat, jlng = lat + dlat, lng + dlng
                try:
                    await self.locator.set(jlat, jlng)
                except TunnelDead as e:
                    # cannot be recovered in-process; the daemon restarts itself
                    self.error = str(e)
                    self.playing = False
                    self.dead = True
                    return
                except Exception as e:
                    # Do not advance: keep the model where the device actually is,
                    # otherwise the marker drifts and jumps when a set succeeds.
                    self.error = str(e)
                    await asyncio.sleep(1.0)
                    continue
                self.error = None
                self.traveled = along
                self.lat, self.lng = jlat, jlng
                if not self.route.loop and self.traveled >= self.route.total - 1e-6:
                    self.playing = False
                    self._stop = True
        except asyncio.CancelledError:
            pass
        finally:
            self.playing = False

    # ---- ui -----------------------------------------------------------
    def state(self):
        prog = 0.0
        if self.route and self.route.total:
            prog = (self.traveled % self.route.total) / self.route.total
        return {
            "playing": self.playing,
            "paused": self.paused,
            "loop": bool(self.route.loop) if self.route else True,
            "speed_kmh": self.speed_kmh,
            "lat": self.lat,
            "lng": self.lng,
            "route": self.route.name if self.route else None,
            "progress": round(prog, 4),
            "distance_m": round(self.traveled, 1),
            "total_m": round(self.route.total, 1) if self.route else 0,
            "error": self.error,
            "mode": self.mode,
            "motion": self.motion.describe(),
        }
