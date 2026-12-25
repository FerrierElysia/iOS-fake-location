"""Command-line tests. Real USB inventory, device workers and DDI fetches are mocked."""
import asyncio
import contextlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import AsyncMock, patch

import fakeloc as cli
import setup as launcher


def device(serial="X", **kw):
    row = dict(id=f"id-{serial}", serial=serial, name="模拟机", version="18.7", paired=True,
               developer=True, ready=True, message="正常", model="Test")
    row.update(kw)
    return row


def scan(*devs, msg="正常", driver=True):
    return dict(devices=list(devs), message=msg, driver=driver)


class RecordPhone:
    preview = False
    dead = pending = False

    def __init__(self):
        self.events = []
        self.fail_clear = False
        self.fail_set = False

    async def set(self, lat, lng):
        self.pending = True
        self.events.append(("set",lat,lng))
        if self.fail_set:
            raise RuntimeError("写入中断")

    async def clear(self):
        self.events.append("clear")
        if self.fail_clear:
            raise RuntimeError("断线")
        self.pending = False

    async def close(self):
        self.events.append("close")


class CliTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="FakeLoc CLI ")
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "测试路线.json"
        self.path.write_text(json.dumps(dict(name="测试",loop=True,
            points=[[31,121],[31.00001,121]])), encoding="utf-8-sig")
        self.phone = RecordPhone()
        self.inv = self.enterContext(patch.object(cli.links,"inventory",new_callable=AsyncMock))
        self.inv.return_value = scan(device())
        self.open = self.enterContext(patch.object(cli.links,"Phone",return_value=self.phone))
        self.ddi = self.enterContext(patch.object(cli,"ddi"))

    def invoke(self, *args):
        buf=io.StringIO()
        with contextlib.redirect_stdout(buf),contextlib.redirect_stderr(buf):
            code=cli.main(list(args))
        return code,buf.getvalue()

    def test_missing_driver(self):
        self.inv.return_value=scan(msg="服务未启动",driver=False)
        code,text=self.invoke("doctor")
        self.assertEqual(code,1)
        self.assertIn("服务未启动",text)
        self.open.assert_not_called()

    def test_absent_phone(self):
        self.inv.return_value=scan(msg="未检测到 USB 设备")
        code,text=self.invoke("devices")
        self.assertEqual(code,1)
        self.assertIn("未检测到",text)
        self.open.assert_not_called()

    def test_device_listing_and_multi_selection(self):
        self.inv.return_value=scan(device(),device("Y"))
        self.assertIn("udid=Y",self.invoke("devices")[1])
        self.assertEqual(self.invoke("clear")[0],1)
        self.assertEqual(self.invoke("--udid","z","info")[0],1)
        self.assertEqual(self.invoke("--udid","X","clear","--udid","Y")[0],1)
        self.open.assert_not_called()
        self.assertEqual(self.invoke("info","--udid","Y")[0],0)
        self.assertEqual(self.invoke("--udid","Y","clear")[0],0)
        self.open.assert_called_once_with("Y")
        self.assertEqual(self.phone.events,["clear","close"])

    def test_bad_version_and_unknown_status(self):
        for msg in ("需要 iOS 17.4 或更高版本","设备未配对","读取失败"):
            self.inv.return_value=scan(device(ready=False,developer=None,message=msg))
            for args in [("doctor",),("devmode",),("reveal",),("set","31","121")]:
                self.inv.reset_mock()
                code,text=self.invoke(*args)
                self.assertEqual(code,1)
                self.assertIn(msg,text)
                self.inv.assert_awaited_once_with()
        self.open.assert_not_called()

    def test_no_implicit_reveal(self):
        off=device(developer=False,ready=False,message="未开启")
        self.inv.return_value=scan(off)
        self.assertEqual(self.invoke("devmode"),(0,"false\n"))
        self.inv.assert_awaited_once_with()
        self.assertEqual(self.invoke("doctor")[0],1)
        self.assertEqual(self.invoke("clear")[0],1)
        self.assertTrue(all(not c.args for c in self.inv.await_args_list))
        self.open.assert_not_called()

    def test_explicit_reveal(self):
        for ok in (True,False):
            off=device(developer=False,ready=False)
            self.inv.side_effect=[scan(off),scan(dict(off,reveal_sent=ok))]
            self.assertEqual(self.invoke("reveal")[0],0 if ok else 1)
            self.inv.assert_awaited_with("reveal","id-X")
        self.open.assert_not_called()

    def test_validation_before_usb(self):
        for args in [("set","91","121"),("set","31","-181"),("set","nan","121"),
                     ("set","31","121","--minutes","0"),("set","31","121","--minutes","inf"),
                     ("route",str(self.path),"--speed","-5"),("route",str(self.path),"--fixed","--jitter"),
                     ("route",str(self.path)+"x"),("--preview","devices"),("clear","--preview","--udid","X")]:
            self.assertEqual(self.invoke(*args)[0],1)
        self.inv.assert_not_called()
        self.open.assert_not_called()

    def test_duration_and_cleanup(self):
        self.assertEqual(self.invoke("set","-31.2","-121","--minutes","0.0001")[0],0)
        self.assertEqual(self.phone.events,[("set",-31.2,-121.),"clear","close"])

    def test_write_error_still_clears(self):
        self.phone.fail_set=True
        self.assertEqual(self.invoke("set","31","120")[0],1)
        self.assertEqual(self.phone.events[-2:],["clear","close"])

    def test_restore_failure_nonzero(self):
        self.phone.fail_clear=True
        code,text=self.invoke("set","31","121","--minutes","0.0001")
        self.assertEqual(code,1)
        self.assertIn("恢复未确认",text)
        self.assertEqual(self.phone.events[-1],"close")

    def test_interruption(self):
        async def run():
            args=cli.parser().parse_args(["set","31","120"])
            t=asyncio.create_task(cli.dispatch(args))
            await asyncio.sleep(.01)
            t.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await t
        with contextlib.redirect_stdout(io.StringIO()):
            asyncio.run(run())
        self.assertEqual(self.phone.events,[("set",31.,120.),"clear","close"])

    def test_route_endpoint_and_stop(self):
        code,text=self.invoke("route",str(self.path),"--no-loop","--fixed","--speed","100","--no-jitter")
        self.assertEqual(code,0,text)
        self.assertEqual(self.phone.events,[("set",31.,121.),("set",31.00001,121.),"clear","close"])

    def test_loop_and_modes(self):
        args=cli.parser().parse_args(["route",str(self.path),"--loop","--jitter","--mode","cycling"])
        route,opts=cli.prepare_route(args)
        self.assertTrue(route.loop)
        self.assertAlmostEqual(route.total,2*route.open_total)
        self.assertEqual(opts,dict(speed_kmh=20.0,mode="cycling",deterministic=False,jitter=True))
        self.inv.assert_not_called()

    def test_preview_never_probes(self):
        self.assertEqual(self.invoke("--preview","set","31","121","--minutes","0.0001")[0],0)
        self.assertEqual(self.invoke("clear","--preview")[0],0)
        self.assertEqual(self.invoke("route",str(self.path),"--once","--speed","100","--preview")[0],0)
        self.inv.assert_not_called()
        self.open.assert_not_called()

    def test_ddi_explicit_only(self):
        self.assertEqual(self.invoke("doctor")[0],0)
        self.ddi.assert_not_called()
        self.assertEqual(self.invoke("ddi")[0],0)
        self.ddi.assert_called_once_with()

    def test_setup_delegates(self):
        with patch.object(launcher.subprocess,"call",return_value=7) as launch:
            self.assertEqual(launcher.main(["--browser"]),7)
            self.assertEqual(Path(launch.call_args.args[0][0]).name,"FakeLoc.exe")
            self.assertEqual(launch.call_args.args[0][1],"--browser")
        self.inv.assert_not_called()

    def test_cmd_bundled_python_and_exit(self):
        self.assertEqual(Path(cli.python_exe()).resolve(),Path(sys.executable).resolve())
        cmd=cli.ROOT/"fakeloc.cmd"
        for args,code in [(["--version"],0),(["--preview","set","0","200"],1)]:
            r=subprocess.run(["cmd.exe","/d","/c","fakeloc.cmd",*args],cwd=cmd.parent,
                             capture_output=True,timeout=10)
            self.assertEqual(r.returncode,code)
        self.inv.assert_not_called()


if __name__=="__main__":
    unittest.main(verbosity=2)

