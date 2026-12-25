"""Exercise four isolated fake device sessions with the real watch clock. No phone access."""
import asyncio
import sys
import time
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_controller as harness

class TimedIdle(harness.ControllerTests):
    async def test_real_time(self):
        cases = []
        tasks = []
        try:
            for paused in (False, True):
                for enabled in (True, False):
                    self.app = harness.controller.Controller()
                    phone = await self.phone()
                    await self.action("idle", enabled=enabled)
                    if paused:
                        await self.start()
                        await harness.until(lambda: self.app.state()["distance_m"] > 0)
                        await self.action("pause")
                    else:
                        await self.action("set", lat=31, lng=121)
                    cases.append((self.app, phone, paused, enabled, self.app.state()['distance_m']))
                    tasks.append(asyncio.create_task(self.app.watch()))
            start = time.monotonic()
            await asyncio.sleep(87)
            for app, phone, paused, enabled, distance in cases:
                self.assertTrue(phone.pending and phone.connected)
                self.assertEqual(app.state()['paused'], paused)
            print('PASS @ %.1fs all four sessions still connected' % (time.monotonic() - start), flush=True)
            await asyncio.sleep(7)
            for app, phone, paused, enabled, distance in cases:
                self.app = app
                s = app.state()
                self.assertEqual(phone.connected, not enabled)
                self.assertEqual(phone.pending, not enabled)
                self.assertEqual(s['paused'], paused)
                self.assertEqual(s['sleeping'], paused and enabled)
                if paused:
                    self.assertEqual(s['distance_m'], distance)
                    if enabled:
                        with self.assertRaises(ValueError):
                            await self.action('resume')
                    await self.action('resume', confirm=enabled)
                    await harness.until(lambda: app.state()['distance_m'] > distance)
                    self.assertTrue(phone.connected)
                print('PASS @ %.1fs %s auto=%s expected idle disconnect=%s, progress OK' %
                      (time.monotonic()-start, 'pause' if paused else 'fixed', enabled, enabled),flush=True)
        finally:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks,return_exceptions=True)
            for app, *_ in cases:
                await app.shutdown()

if __name__ == "__main__":
    outcome = unittest.TextTestRunner(verbosity=2).run(TimedIdle("test_real_time"))
    sys.exit(0 if outcome.wasSuccessful() else 1)

