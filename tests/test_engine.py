"""Regression tests for the embedded runtime. No real device or network is used."""
import asyncio
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch

import fakeloc_engine as eng

AB = [(31., 121.), (31.001, 121.)]


class RouteTests(unittest.TestCase):
    def test_bounds(self):
        self.assertEqual(eng.validate_point("-90", "+180.0"), (-90., 180.))
        for value in ("31abc", "1_2", "NaN", float("inf"), True, None, [1], "", 10**1000):
            self.assertRaises(ValueError, eng.validate_point, value, 0)
        for point in ((91, 0), (0, 181), (-91, -181)):
            self.assertRaises(ValueError, eng.validate_point, *point)
        for speed in (0, -1, 0.09, 501, float("nan"), "-inf", True, None, "20km/h"):
            self.assertRaises(ValueError, eng.validate_speed, speed)
        self.assertEqual(eng.validate_speed("12.5"), 12.5)

    def test_ill_formed(self):
        for pts in ([AB[0]], [AB[0], AB[0]], [AB[0], None], AB * 10001,
                    [[90, 121], [90, 130]], [[0, 180], [0, -180]],
                    [[0, 0], [1, float("nan")]]):
            self.assertRaises(ValueError, eng.Route, "invalid", pts)
        self.assertRaises(ValueError, eng.Route, "invalid", AB, "false")

    def test_geometry(self):
        route = eng.Route("折返", AB, loop=True)
        self.assertAlmostEqual(route.total, 222.39, places=2)
        route.loop = False
        self.assertAlmostEqual(route.total, 111.195, places=3)
        self.assertEqual(route.at(1000)[:2], AB[-1])
        self.assertEqual(route.at(-1)[:2], AB[0])
        route.loop = True
        self.assertEqual(route.at(route.total)[:2], AB[0])
        self.assertEqual(route.at(route.total / 2)[:2], AB[-1])
        self.assertAlmostEqual(route.at(route.total * .75)[0], 31.0005, places=6)

    def test_wrap_longitude(self):
        route = eng.Route("跨日界线", [(0,179.99), (0,-179.99)], loop=False)
        self.assertAlmostEqual(abs(route.at(route.total / 2)[1]), 180., places=8)
        self.assertEqual(route.at(route.total)[:2], route.points[-1])

    def test_route_load(self):
        with TemporaryDirectory() as tmp:
            f = Path(tmp) / "有空格 路线.JSON"
            f.write_text(json.dumps({"points":AB, "loop":False}), encoding="utf-8-sig")
            self.assertFalse(eng.load_route(f).loop)
            f.write_text(json.dumps(eng.load_route(f).to_dict()), encoding="utf8")
            self.assertEqual(eng.load_route(f).points, AB)
            g = Path(tmp) / "两点.gpx"
            g.write_text('<gpx><rte><rtept lat="31" lon="121"/><rtept lat="31.001" lon="121"/></rte></gpx>')
            self.assertFalse(eng.load_route(g).loop)
            self.assertEqual(eng.load_route(g).points, AB)


class Device:
    dead = False
    def __init__(self):
        self.calls = []
        self.wrote = asyncio.Event()

    async def set(self, lat, lng):
        self.calls.append((lat, lng))
        self.wrote.set()

    async def clear(self):
        self.calls.append("clear")


class PlaybackTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.dev = Device()
        self.pl = eng.Player(self.dev, tick=.012)
        self.route = eng.Route("测试", AB, loop=False)
        self.addAsyncCleanup(self.pl.stop_and_wait)

    async def wait_sample(self):
        await asyncio.wait_for(self.dev.wrote.wait(), 1.)
        self.dev.wrote.clear()

    async def test_first_and_last_exact(self):
        pl = self.pl
        pl.start(self.route, speed_kmh=20)
        pl.motion.advance = lambda _: 300
        await asyncio.wait_for(pl._task, 1.)
        self.assertEqual(self.dev.calls, AB)
        self.assertTrue(pl.finished)
        self.assertEqual(pl.state()["distance_m"], 111.2)
        self.assertEqual(pl.state()["progress"], 1.0)
        self.assertFalse(pl.resume()["playing"])
        self.assertEqual(pl.state()["motion"]["speed_kmh"], 0.)

    async def test_repeatable(self):
        pl = self.pl
        samples = []
        tiny = eng.Route("固定", [(31.,121.), (31.000002,121.)], False)
        for _ in range(2):
            self.dev.calls.clear()
            pl.start(tiny, speed_kmh=18., deterministic=True, jitter=True)
            self.assertFalse(pl.jitter)
            await asyncio.wait_for(pl._task, 1.)
            samples.append(list(self.dev.calls))
        self.assertEqual(samples[0], samples[1])
        self.assertGreater(len(samples[0]), 2)
        self.assertAlmostEqual(eng.haversine(*samples[0][0], *samples[0][1]), .06, places=6)

    async def test_pause_stop_resume(self):
        pl = self.pl
        pl.start(self.route, deterministic=True)
        await self.wait_sample()
        await self.wait_sample()
        pl.pause()
        frozen = pl.traveled
        await asyncio.sleep(.05)
        self.assertEqual(pl.traveled, frozen)
        self.assertTrue(pl.resume()["playing"])
        await self.wait_sample()
        self.assertGreater(pl.traveled, frozen)
        await pl.stop_and_wait()
        self.assertFalse(pl.resume()["playing"])
        self.assertFalse(pl.paused)
        self.assertIsNone(pl._task)
        self.assertFalse(pl.reset_session()["lat"])
        self.assertIsNone(pl.route)

    async def test_seek_preserves_status(self):
        pl = self.pl
        pl.start(self.route, deterministic=True)
        await self.wait_sample()
        await self.wait_sample()
        pl.pause()
        await pl.seek_start()
        self.assertTrue(pl.paused)
        self.assertEqual(pl.traveled, 0.)
        self.assertEqual(self.dev.calls[-1], AB[0])
        pl.resume()
        await pl.seek_start()
        self.assertTrue(pl.playing)
        await pl.stop_and_wait()
        await pl.seek_start()
        self.assertFalse(pl.playing)
        self.assertFalse(pl.paused)

    async def test_laps_and_switching(self):
        pl = self.pl
        pl.start(self.route, loop=True, jitter=False)
        pl.motion.advance = lambda _: 150.
        await self.wait_sample()
        await self.wait_sample()
        self.assertTrue(pl.set_loop(False)["pending_single"])
        await self.wait_sample()
        self.assertEqual(pl.laps, 1)
        self.assertFalse(pl.route.loop)
        self.assertEqual(self.dev.calls[-1], AB[0])
        await asyncio.wait_for(pl._task, 1.)
        self.assertEqual(self.dev.calls[-1], AB[-1])
        self.assertAlmostEqual(pl.traveled, 333.585, places=3)

    async def test_multiple_laps(self):
        pl = self.pl
        pl.start(self.route, loop=True, jitter=False)
        pl.motion.advance = lambda _: 500.
        await self.wait_sample()
        await self.wait_sample()
        self.assertEqual(pl.laps, 2)
        self.assertEqual(pl.state()["distance_m"], 500.)
        self.assertEqual(pl.state()["lap_m"], 55.2)

    async def test_already_placed(self):
        pl = self.pl
        pl.start(self.route, speed_kmh=12, deterministic=True, already_set=True)
        await self.wait_sample()
        self.assertNotEqual(self.dev.calls[0], AB[0])
        self.assertGreater(pl.traveled, 0.)
        pl.set_mode("driving")
        self.assertEqual(pl.speed_kmh, 50.)
        pl.set_speed("30")
        self.assertEqual(pl.speed_kmh, 30.)
        self.assertFalse(pl.set_options(True, True)["jitter"])
        self.assertTrue(pl.set_options(False, True)["jitter"])
        self.assertTrue(pl.set_loop(True)["loop"])
        self.assertEqual(pl.state()["total_m"], 222.4)
        self.assertRaises(RuntimeError, pl.start, self.route)

    async def test_late_writer(self):
        done = asyncio.Event()
        release = asyncio.Event()
        async def block(lat, lng):
            done.set()
            await release.wait()
            self.dev.calls.append((lat,lng))
        self.dev.set = block
        self.pl.start(self.route)
        await asyncio.wait_for(done.wait(), 1.)
        waiting = asyncio.create_task(self.pl.stop_and_wait())
        await asyncio.sleep(.02)
        self.assertFalse(waiting.done())
        release.set()
        await waiting
        await self.dev.clear()
        await asyncio.sleep(.05)
        self.assertEqual(self.dev.calls, [AB[0], 'clear'])

    async def test_cancel_stalled_writer(self):
        started, stopped = asyncio.Event(), asyncio.Event()
        async def hang(*_):
            started.set()
            try:
                await asyncio.Future()
            finally:
                stopped.set()
        self.dev.set = hang
        self.pl.start(self.route)
        await asyncio.wait_for(started.wait(), 1.)
        await asyncio.wait_for(self.pl.stop_and_wait(), 2.)
        self.assertTrue(stopped.is_set())
        self.assertIsNone(self.pl._task)

    async def test_unplug_no_automatic_replay(self):
        self.dev.set = AsyncMock(side_effect=ConnectionResetError("USB lost"))
        self.pl.start(self.route)
        await asyncio.wait_for(self.pl._task, 1.)
        self.assertTrue(self.pl.dead)
        self.assertFalse(self.pl.playing)
        self.assertEqual(self.pl.error, "USB lost")
        self.dev.set.side_effect = None
        self.pl.resume()
        await asyncio.sleep(.06)
        self.dev.set.assert_awaited_once()


class LocatorTests(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        # Load bundled modules outside the per-test debug loop.
        tmp = TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        with patch.dict(os.environ, USERPROFILE=tmp.name, HOME=tmp.name):
            from pymobiledevice3 import lockdown
            from pymobiledevice3.remote.tunnel_service import CoreDeviceTunnelProxy
            from pymobiledevice3.remote.userspace_tunnel import TunnelProvider
            from pymobiledevice3.services import mobile_image_mounter

    async def test_usb_only_and_no_pairing(self):
        with TemporaryDirectory() as td, patch.dict(os.environ, USERPROFILE=td, HOME=td):
            from pymobiledevice3 import lockdown
            from pymobiledevice3.remote.tunnel_service import CoreDeviceTunnelProxy
            with patch.object(lockdown, "create_using_usbmux", new_callable=AsyncMock) as open_usb, \
                 patch.object(CoreDeviceTunnelProxy, "create", new_callable=AsyncMock) as create:
                dev = SimpleNamespace(paired=False, close=AsyncMock())
                open_usb.return_value = dev
                loc = eng.Locator("fake-usb")
                with self.assertRaisesRegex(RuntimeError, "未配对"):
                    await loc._usb_provider()
                open_usb.assert_awaited_once_with(serial="fake-usb", connection_type="USB",
                                                   autopair=False)
                dev.close.assert_awaited_once()
                create.assert_not_awaited()
                dev.paired = True
                provider = await loc._usb_provider()
                self.assertIs(provider.lockdown, dev)
                create.assert_awaited_once_with(dev)

    async def test_classic_lifecycle(self):
        from pymobiledevice3 import lockdown
        from pymobiledevice3.services import mobile_image_mounter as m
        from pymobiledevice3.services import simulate_location as sl
        client=SimpleNamespace(paired=True,close=AsyncMock())
        sim=SimpleNamespace(set=AsyncMock(),clear=AsyncMock())
        loc=eng.Locator('fixture')
        loc.version=(16,6)
        with patch.object(lockdown,"create_using_usbmux",AsyncMock(return_value=client)),patch.object(m,'auto_mount_developer',AsyncMock()) as mount,patch.object(sl,'DtSimulateLocation',return_value=sim),patch.object(eng,'_route_github_through_mirror'):
            await loc.set(31,121)
            await loc.clear()
            await loc.close()
            mount.assert_awaited_once_with(client)
            sim.set.assert_awaited_once_with(31,121)
            sim.clear.assert_awaited_once()
            client.close.assert_awaited_once()

    async def test_remote_tunnel_contract(self):
        from pymobiledevice3.remote import userspace_tunnel
        loc=eng.Locator('mock')
        loc.version=(17,2)
        loc.transport='Remote'
        tunnel=SimpleNamespace(rsd=object(),aopen=AsyncMock(return_value=object()),aclose=AsyncMock())
        with patch.object(userspace_tunnel,'UserspaceRsdTunnel',return_value=tunnel) as start,patch.object(loc,'_open_dvt',AsyncMock()):
            await loc.connect()
            start.assert_called_once_with(serial='mock',autopair=False,remotepairing=True)
            await loc.close()
            tunnel.aclose.assert_awaited_once()

    async def test_ddi_uses_original_event_loop(self):
        with TemporaryDirectory() as td, patch.dict(os.environ, USERPROFILE=td, HOME=td):
            from pymobiledevice3.services import mobile_image_mounter as mount
            loc = eng.Locator("fake-usb")
            loc._rsd = object()
            loop = asyncio.get_running_loop()
            async def mount_here(rsd):
                self.assertIs(rsd, loc._rsd)
                self.assertIs(asyncio.get_running_loop(), loop)
            with patch.object(eng, "_route_github_through_mirror"), \
                 patch.object(loc, "_enter", side_effect=[RuntimeError("Needs DDI"), None]), \
                 patch.object(mount, "uses_cryptex_image", return_value=False), \
                 patch.object(mount, "fetch_personalized_ddi", return_value=[Path(__file__)]), \
                 patch.object(mount, "auto_mount", side_effect=mount_here) as install:
                await loc._open_dvt(object, object)
                install.assert_awaited_once_with(loc._rsd)
                self.assertEqual(loc._enter.await_count, 2)

    async def test_invalid_point_before_connection(self):
        loc = eng.Locator()
        with patch.object(loc, "_connect", new=AsyncMock()) as connect:
            with self.assertRaises(ValueError):
                await loc.set(100, -10)
            connect.assert_not_awaited()

    async def test_release_channel_on_partial_open(self):
        loc = eng.Locator()
        dvt, sim = AsyncMock(), AsyncMock()
        sim.__aenter__.side_effect = RuntimeError("failed")
        with self.assertRaises(RuntimeError):
            await loc._enter(lambda _:dvt, lambda _:sim)
        dvt.__aexit__.assert_awaited_once()
        self.assertIsNone(loc.sim)

    async def test_transport_watcher(self):
        loc = eng.Locator()
        loc._tunnel = SimpleNamespace(rsd=object(), aclose=AsyncMock())
        loc._channels = SimpleNamespace(aclose=AsyncMock())
        loc.sim = AsyncMock()
        loc.connected = True
        await loc.set(*AB[0])
        await loc.clear()
        loc.sim.set.assert_awaited_once()
        loc.sim.clear.assert_awaited_once()
        t = loc._tunnel
        t.rsd = None
        self.assertFalse(loc.connected)
        self.assertTrue(loc.dead)
        with self.assertRaises(eng.TunnelDead):
            await loc.set(*AB[1])
        await loc.close()
        t.aclose.assert_awaited_once()
        self.assertFalse(loc.dead)


if __name__ == "__main__":
    unittest.main(verbosity=2)
