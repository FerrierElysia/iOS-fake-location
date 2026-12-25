"""FakeLoc 2.1 API, desktop shutdown, worker protocol and managed-version tests.

Run using product/python/python.exe. All writable data is in a temporary
profile. USB, the separate phone process, dialog and browser are stubbed.
The HTTP server binds a new ephemeral IPv4 loopback port per test.
"""
import asyncio
import hashlib
import json
import os
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
import zipfile
from pathlib import Path
from types import SimpleNamespace as Obj
from unittest.mock import AsyncMock, Mock, patch

import controller
import device_link as link
import fakelocd
import plat
import versions

ROUTE = [[31.123456, 121.234567], [31.124456, 121.234567]]
SHORT = [[31., 121.], [31.00001, 121.]]
NAME = "临时路线 AB"
SERIAL = "TEST-PHONE-A-123456789"
SERIAL2 = "TEST-PHONE-B-123456789"
KEY = hashlib.sha256(SERIAL.encode()).hexdigest()[:16]
KEY2 = hashlib.sha256(SERIAL2.encode()).hexdigest()[:16]
REAL_PHONE = link.Phone


async def until(predicate, timeout=2.5):
    async with asyncio.timeout(timeout):
        while not predicate():
            await asyncio.sleep(.01)


class MockDevice:
    def __init__(self, name, version='18.7', paired=True, developer=True):
        self.short_info = dict(DeviceName=name, ProductVersion=version, ProductType="Mock")
        self.paired, self.developer = paired, developer

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        pass

    async def get_developer_mode_status(self):
        if isinstance(self.developer, Exception):
            raise self.developer
        return self.developer


class MockPhone(link.Preview):
    preview = False

    def __init__(self, serial):
        self.serial = serial
        self.pending = False
        self.calls = []
        self.delay = None
        self.in_flight = asyncio.Event()
        self.error = False
        self.fail_set = False

    async def set(self, lat, lng):
        self.pending = True
        if self.fail_set:
            self.dead = True
            raise ConnectionError("模拟 USB 连接中断")
        if self.delay is not None:
            self.in_flight.set()
            await self.delay.wait()
        await self.connect()
        self.calls.append(('set', lat, lng))

    async def clear(self):
        self.calls.append(('clear',))
        if self.error:
            raise RuntimeError("模拟清除失败")
        self.pending = False
        await super().clear()

    async def close(self):
        self.calls.append(('close',))
        await super().close()

    @property
    def events(self):
        return [e[0] for e in self.calls]


class ControllerTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.profile = Path(self.enterContext(tempfile.TemporaryDirectory(prefix='FakeLoc 测试 ')))
        self.enterContext(patch.dict(os.environ, LOCALAPPDATA=str(self.profile), USERPROFILE=str(self.profile),
                                     HOME=str(self.profile), XDG_DATA_HOME=str(self.profile)))
        self.assertTrue(Path(plat.user_data_dir()).resolve().is_relative_to(self.profile))
        self.phones = {SERIAL: MockDevice('甲设备'), SERIAL2: MockDevice('乙设备')}
        self.usb = AsyncMock(return_value=[Obj(serial=s, is_usb=True) for s in self.phones])
        self.lookup = AsyncMock(side_effect=lambda serial, **kw: self.phones[serial])
        self.reveal = AsyncMock()
        mux = Obj(list_devices=self.usb)
        self.enterContext(patch.dict(sys.modules, {
            'pymobiledevice3': Obj(usbmux=mux),
            'pymobiledevice3.usbmux': mux,
            'pymobiledevice3.lockdown': Obj(create_using_usbmux=self.lookup),
            'pymobiledevice3.services.amfi': Obj(AmfiService=lambda dev: Obj(reveal_developer_mode_option_in_ui=self.reveal)),
        }))
        self.enterContext(patch.object(link, 'Phone', MockPhone))
        self.enterContext(patch.object(controller.eng, 'Locator', side_effect=AssertionError("No hardware in tests")))
        self.enterContext(patch.object(versions, 'choose_zip', side_effect=AssertionError("No dialogs in tests")))
        self.enterContext(patch.object(plat, 'open_url', side_effect=AssertionError("No browser in tests")))
        self.app = controller.Controller()
        self.app.player.tick = .02
        self.assertTrue(Path(self.app.store.user_dir).resolve().is_relative_to(self.profile))
        self.threads = []

    async def asyncTearDown(self):
        for server, thread in self.threads:
            await asyncio.to_thread(server.shutdown)
            server.server_close()
            await asyncio.to_thread(thread.join, 2)
        if isinstance(self.app.locator, MockPhone):
            self.app.locator.error = False
            if self.app.locator.delay is not None:
                self.app.locator.delay.set()
        if not self.app.closing:
            await self.app.shutdown()

    async def asyncSetUp(self):
        asyncio.get_running_loop().slow_callback_duration = 2

    async def action(self, op, **kw):
        return await self.app.action(dict(action=op, **kw))

    async def start(self, **options):
        args = dict(label=NAME, points=ROUTE, speed_kmh=36., loop=False,
                    deterministic=True, mode="running", jitter=False)
        args.update(options)
        return await self.action('start', **args)

    async def phone(self, key=KEY):
        st = await self.action('select', id=key)
        self.assertFalse(st['preview'])
        self.assertFalse(st['connected'])
        self.app.player.tick = .02
        return self.app.locator

    def server(self):
        srv = fakelocd.LocalServer(0, self.app)
        worker = threading.Thread(target=lambda: srv.serve_forever(poll_interval=.02), daemon=True)
        worker.start()
        self.threads.append((srv, worker))
        return srv

    async def request(self, srv, path, data=None):
        def send():
            body = json.dumps(data).encode("utf8") if data is not None else None
            req = urllib.request.Request(srv.url+path, data=body, headers={'Content-Type': 'application/json','X-FakeLoc':srv.token})
            client = urllib.request.build_opener(urllib.request.ProxyHandler({}))
            try:
                with client.open(req, timeout=4) as response:
                    return response.status, json.load(response)
            except urllib.error.HTTPError as error:
                with error:
                    return error.code, json.load(error)
        return await asyncio.to_thread(send)

    async def test_offline_preview_diagnostics(self):
        self.app.offline = True
        diag = await self.action('diagnostics')
        self.assertEqual(diag['devices'], [])
        self.assertEqual(diag['version'], versions.VERSION)
        self.assertTrue(diag['bundled'])
        self.assertTrue(diag['ddi'])
        for op in ['pair','reveal','select']:
            with self.assertRaises(ValueError):
                await self.action(op,id=KEY)
        st = await self.action('set', lat=31.25, lng=120.5)
        self.assertTrue(st['preview'] and st['connected'])
        self.assertEqual(st['lat'], 31.25)
        self.usb.assert_not_awaited()
        self.lookup.assert_not_awaited()

    async def test_inventory_multiple_phones_and_permissions(self):
        self.usb.return_value.extend([Obj(serial=SERIAL,is_usb=True), Obj(serial='wifi',is_usb=False)])
        result = await self.action('diagnostics')
        self.assertEqual([r['id'] for r in result['devices']], [KEY,KEY2])
        self.assertNotIn(SERIAL, json.dumps(result))
        self.assertTrue(all(not call.kwargs['autopair'] for call in self.lookup.await_args_list))
        self.phones[SERIAL].developer = False
        self.phones[SERIAL2].paired = False
        diag = await self.action('diagnostics')
        self.assertTrue(all(not d['ready'] for d in diag['devices']))
        self.reveal.assert_not_awaited()
        with self.assertRaises(ValueError):
            await self.action('select',id=KEY)
        await self.action('reveal',id=KEY)
        self.reveal.assert_awaited_once()
        await self.action('pair',id=KEY2)
        self.assertEqual([call.args[0] for call in self.lookup.await_args_list if call.kwargs['autopair']], [SERIAL2])

    async def test_inventory_version_and_failure(self):
        self.assertTrue(link.version_ok('17.4.1'))
        self.assertTrue(link.version_ok('17.3.9'))
        self.assertFalse(link.version_ok('11.3'))
        self.assertTrue(link.version_ok('16.7'))
        self.phones[SERIAL].short_info['ProductVersion']='17.3'
        self.phones[SERIAL2].developer = RuntimeError('读取失败')
        result = await self.action('diagnostics')
        self.assertIn('17.4',result['devices'][0]['message'])
        self.assertIn('读取失败',result['devices'][1]['message'])
        self.reveal.assert_not_awaited()
        self.usb.side_effect = ConnectionError("unavailable")
        err = await self.action('diagnostics')
        self.assertFalse(err['driver'])
        self.assertEqual(err['devices'],[])

    async def test_single_and_elapsed(self):
        st = await self.start(points=SHORT)
        self.assertEqual(st['total_m'],1.1)
        self.assertFalse(st['loop'])
        self.assertTrue(st['deterministic'])
        await until(lambda: self.app.state()['finished'])
        st = self.app.state()
        self.assertFalse(st['playing'])
        self.assertEqual(st['progress'],1.)
        self.assertAlmostEqual(st['lat'],SHORT[-1][0],places=7)
        self.assertEqual(st['elapsed_s'],.12)
        self.assertEqual(st['distance_m'],1.1)

    async def test_pause_resume_reset_stop(self):
        await self.start()
        await until(lambda: self.app.state()['distance_m'] > 0)
        paused = await self.action('pause')
        await asyncio.sleep(.12)
        self.assertTrue(paused['paused'])
        self.assertEqual(paused['elapsed_s'],self.app.state()['elapsed_s'])
        self.assertEqual(paused['progress'],self.app.state()['progress'])
        await self.action('resume')
        await until(lambda: self.app.state()['progress']>paused['progress'])
        reset = await self.action('reset')
        self.assertEqual(reset['distance_m'],0.)
        self.assertEqual(reset['lat'],ROUTE[0][0])
        self.assertTrue(reset['playing'])
        stopped = await self.action('stop')
        self.assertFalse(stopped['playing'])
        with self.assertRaises(ValueError):
            await self.action('resume')
        self.assertFalse(self.app.state()['playing'])

    async def test_live_controls_and_loop(self):
        initial = await self.start()
        self.assertEqual(initial['total_m'],111.2)
        self.assertEqual((await self.action('speed',speed_kmh=15.5))['speed_kmh'],15.5)
        self.assertEqual((await self.action('mode',mode='cycling'))['mode'],'cycling')
        changed = await self.action('loop',loop=True)
        self.assertEqual(changed['total_m'],222.4)
        changed = await self.action('options',deterministic=False,jitter=True)
        self.assertTrue(changed['jitter'] and not changed['deterministic'])
        self.assertEqual((await self.action('loop',loop=False))['total_m'],111.2)
        await self.start(points=SHORT,speed_kmh=72,loop=True)
        await until(lambda: self.app.state()['laps']>=1)
        st = self.app.state()
        self.assertGreaterEqual(st['distance_m'],st['total_m'])
        self.assertLess(st['lap_m'],st['total_m'])

    async def test_switch_targets(self):
        await self.start()
        a = await self.phone()
        self.assertEqual(a.calls,[])
        await self.action('set',lat=31,lng=121)
        b = await self.phone(KEY2)
        self.assertEqual(a.events,['set','clear','close'])
        self.assertEqual(b.calls,[])
        await self.action('set',lat=32,lng=122)
        result = await self.action('select',id='preview')
        self.assertTrue(result['preview'])
        self.assertIsNone(result['lat'])
        self.assertEqual(b.events,['set','clear','close'])

    async def test_first_point_sent_once(self):
        device = await self.phone()
        await self.start()
        await until(lambda: self.app.state()['distance_m']>0)
        self.assertEqual(device.calls.count(('set',*ROUTE[0])),1)

    async def test_rejected_start_does_not_damage_playback(self):
        await self.start()
        for change in [dict(points=[[91,120],[92,120]]),dict(speed_kmh=float('nan')),
                       dict(points=[ROUTE[0]]*2),dict(mode='invalid'),dict(loop="false")]:
            with self.assertRaises(ValueError):
                await self.start(**change)
        self.assertTrue(self.app.state()['playing'])

    async def test_start_transport_failure_clears_route(self):
        device = await self.phone()
        await self.start()
        await self.action('pause')
        device.fail_set=True
        with self.assertRaises(ConnectionError):
            await self.start(points=SHORT)
        state=self.app.state(True)
        self.assertFalse(state['playing'])
        self.assertFalse(state['route'])
        self.assertFalse(state['points'])
        self.assertTrue(state['recovery'])

    async def test_session_default_privacy_and_opt_in(self):
        await self.phone()
        await self.start()
        watch=asyncio.create_task(self.app.watch())
        try:
            await until(lambda: len(self.app.trace)>0)
            report=await self.action('session')
            json_data=json.dumps(report,ensure_ascii=False)
            for secret in [NAME,SERIAL,KEY,'甲设备','31.123456','121.234567','"samples"','"points"']:
                self.assertNotIn(secret,json_data)
            full=await self.action('session',include=True)
            self.assertTrue(full['samples'])
            self.assertEqual(full['session']['name'],NAME)
            self.assertEqual(full['session']['points'][0][0],ROUTE[0][0])
            self.assertNotIn(SERIAL,json.dumps(full))
            await self.action('set',lat=31.123456,lng=121.234567)
            self.assertNotIn('point',(await self.action('session'))['session'])
            self.assertIn('point',(await self.action('session',include=True))['session'])
        finally:
            watch.cancel()
            await asyncio.gather(watch,return_exceptions=True)

    async def age(self):
        self.app.locator.last_activity=time.time()-96
        t=asyncio.create_task(self.app.watch())
        try:await asyncio.sleep(.75)
        finally:
            t.cancel()
            await asyncio.gather(t,return_exceptions=True)

    async def test_preview_waits_forever(self):
        await self.start()
        await self.action('pause')
        await self.age()
        self.assertTrue(self.app.state()['paused'])
        self.assertIsNone(self.app.state()['idle_seconds'])

    async def test_disable_auto_disconnect(self):
        phone=await self.phone()
        await self.action('idle',enabled=False)
        await self.action('set',lat=31,lng=121)
        await self.age()
        self.assertTrue(phone.connected)
        self.assertFalse(controller.Controller().auto_idle)
        await self.start()
        await self.action('pause')
        await self.age()
        self.assertTrue(phone.connected and self.app.state()['paused'])
        await self.action('idle',enabled=True)
        self.assertEqual(self.app.state()['idle_seconds'],90)
        await self.action('clear')
        self.assertFalse(phone.pending)

    async def test_pause_checkpoint(self):
        phone=await self.phone()
        await self.start()
        await until(lambda:self.app.state()['distance_m']>0)
        a=await self.action('pause')
        await self.age()
        b=self.app.state()
        self.assertTrue(b['paused'] and b['sleeping'] and not phone.connected)
        self.assertEqual(b['distance_m'],a['distance_m'])
        self.assertFalse(phone.pending)
        with self.assertRaises(ValueError):await self.action('resume')
        await self.action('resume',confirm=True)
        await until(lambda:self.app.state()['distance_m']>a['distance_m'])
        self.assertTrue(phone.connected)
        self.assertFalse(self.app.state()['sleeping'])

    async def test_check_remote_uses_selected_identity_and_closes(self):
        channel = Obj(remote_identifier=SERIAL2, close=AsyncMock())
        connector = AsyncMock(return_value=channel)
        api = Obj(_connect_remotepairing_record=connector, _resolve_remotepairing_record=lambda s: s)
        with patch.dict(sys.modules, {'pymobiledevice3.remote.userspace_tunnel': api}):
            self.assertEqual(await link.manage_remote(SERIAL, 'check_remote'), {'online': False})
            connector.assert_awaited_once_with(SERIAL)
            channel.close.assert_awaited_once()
            channel.remote_identifier = SERIAL
            self.assertEqual(await link.manage_remote(SERIAL, 'check_remote'), {'online': True})
            self.assertEqual(channel.close.await_count, 2)

    async def test_forget_remote_keeps_other_records(self):
        folder = link.rt.base() / 'device-cache'
        folder.mkdir(parents=True, exist_ok=True)
        self.assertTrue(folder.resolve().is_relative_to(self.profile))
        link.rt.update(remotes={SERIAL: {}, SERIAL2: {}})
        names = [folder / ('remote_' + s + '.plist') for s in (SERIAL, SERIAL2)]
        for path in names:
            path.write_bytes(b'test')
        with patch.dict(sys.modules, {
            'pymobiledevice3.common': Obj(get_home_folder=lambda: folder),
            'pymobiledevice3.pair_records': Obj(get_remote_pairing_record_filename=lambda s: 'remote_' + s),
            'pymobiledevice3.remote.userspace_tunnel': Obj(_connect_remotepairing_record=None, _resolve_remotepairing_record=None)
        }):
            self.assertEqual(await link.manage_remote(SERIAL, 'forget_remote'), {'removed': True})
            self.assertFalse(names[0].exists())
            self.assertEqual(names[1].read_bytes(), b'test')
            self.assertEqual(link.rt.prefs()['remotes'], {SERIAL2: {}})
            with self.assertRaises(ValueError):
                await link.manage_remote(SERIAL, 'forget_remote')

    async def test_explicit_wifi_transport(self):
        self.usb.return_value.append(Obj(serial=SERIAL,is_usb=False,is_network=True))
        with patch.dict(sys.modules,{'pymobiledevice3.pair_records':Obj(iter_remote_paired_identifiers=lambda:[])}):
            opts=await self.app.scan(wireless=True)
            self.assertEqual(len(opts['devices']),1)
            key=opts['devices'][0]['id']
            self.assertNotEqual(key,KEY)
            await self.action('select',id=key,wireless=True)
            self.assertEqual(self.app.locator.transport,"Network")
            self.assertEqual(self.lookup.call_args.kwargs['connection_type'],'Network')

    async def test_legacy_diagnostics(self):
        self.phones[SERIAL].short_info['ProductVersion']='15.8'
        self.phones[SERIAL].developer=RuntimeError("not supported")
        self.phones[SERIAL2].short_info['ProductVersion']='16.6'
        self.phones[SERIAL2].developer=False
        a,b=(await self.app.scan())['devices']
        self.assertTrue(a['ready'])
        self.assertFalse(b['ready'])

    async def test_persist_speed_and_kml(self):
        await self.action('remember',mode="cycling",speed_kmh=23)
        self.assertEqual(controller.Controller().speeds["cycling"],23)
        src='<kml><LineString><coordinates>121,31,0 121.1,31.1,100</coordinates></LineString></kml>'
        r=await self.action("import",filename="route.kml",text=src)
        self.assertEqual(r['format'],"json")
        info=await self.action("route",id=r['id'])
        self.assertEqual(info['points'][0],dict(lat=31,lng=121))
        self.assertFalse(info['loop'])
        with self.assertRaises(ValueError):await self.action("import",filename="invalid.kml",text="<kml/>")

    async def test_idle_timeout(self):
        await self.phone()
        await self.action('set',lat=31,lng=121)
        self.app.locator.last_activity = time.time()-96
        task=asyncio.create_task(self.app.watch())
        try:
            await until(lambda: not self.app.locator.connected)
            self.assertIsNone(self.app.state()['lat'])
            self.assertIsNone(self.app.state()['lng'])
            self.assertIn('90',self.app.notice)
        finally:
            task.cancel()
            await asyncio.gather(task,return_exceptions=True)

    async def test_disconnect_and_reconnect_require_clear(self):
        device=await self.phone()
        await self.start()
        self.usb.return_value = []
        async def observe(expected):
            watch=asyncio.create_task(self.app.watch())
            try:await until(lambda: self.app.missing==expected)
            finally:
                watch.cancel()
                await asyncio.gather(watch,return_exceptions=True)
        await observe(True)
        st = self.app.state()
        self.assertTrue(st['missing'] and st['recovery'])
        self.assertFalse(st['playing'] or st['connected'])
        self.assertIsNone(st['lat'])
        self.usb.return_value=[Obj(serial=SERIAL,is_usb=True)]
        await observe(False)
        self.assertFalse(self.app.state()['playing'])
        with self.assertRaises(RuntimeError):
            await self.start()
        clear = await self.action('clear')
        self.assertTrue(clear['cleared'])
        self.assertFalse(device.pending or clear['recovery'])

    async def test_late_set_finishes_before_recover(self):
        device=await self.phone()
        await self.start()
        device.delay=asyncio.Event()
        await asyncio.wait_for(device.in_flight.wait(),1)
        clear=asyncio.create_task(self.action('clear'))
        await asyncio.sleep(.06)
        self.assertFalse(clear.done())
        device.delay.set()
        result=await asyncio.wait_for(clear,2)
        self.assertTrue(result['cleared'])
        await asyncio.sleep(.06)
        self.assertEqual(device.events[-2:],['clear','close'])
        self.assertFalse(self.app.state()['playing'])
        self.assertIsNone(self.app.state()['lat'])

    async def test_late_set_is_cancelled_when_blocked(self):
        device=await self.phone()
        await self.start()
        device.delay=asyncio.Event()
        await asyncio.wait_for(device.in_flight.wait(),1)
        await asyncio.wait_for(self.action('clear'),2)
        actions=list(device.calls)
        device.delay.set()
        await asyncio.sleep(.1)
        self.assertEqual(actions,device.calls)
        self.assertEqual(device.events[-2:],['clear','close'])

    async def test_failure_does_not_report_recovery(self):
        device=await self.phone()
        await self.action('set',lat=31,lng=121)
        device.error=True
        with self.assertRaises(RuntimeError):
            await self.action('clear')
        self.assertTrue(self.app.state()['recovery'])
        self.assertFalse(self.app.state()['notice'])
        with self.assertRaises(RuntimeError):
            await self.start()
        device.error=False
        self.assertTrue((await self.action('clear'))['cleared'])

    async def test_server_request_timeout_cancels_coroutine(self):
        server=self.server()
        done=[]
        started=asyncio.Event()
        async def delayed():
            started.set()
            await asyncio.sleep(.22)
            done.append(True)
        with self.assertRaises(TimeoutError):
            await asyncio.to_thread(server.run,delayed(),.07)
        self.assertTrue(started.is_set())
        await asyncio.sleep(.28)
        self.assertEqual(done,[])

    async def test_http_file_and_snapshot(self):
        srv=self.server()
        code,saved=await self.request(srv,'/api/action',dict(action='save',name=NAME,points=ROUTE,loop=False))
        self.assertEqual(code,200)
        code,record=await self.request(srv,'/api/action',dict(action='route',id=saved['id']))
        self.assertEqual(code,200)
        self.assertFalse(record['loop'])
        code,start=await self.request(srv,'/api/action',dict(action='start',label=record['name'],points=record['points'],loop=False))
        self.assertEqual(code,200)
        code,full=await self.request(srv,'/api/state?full=1')
        self.assertEqual(code,200)
        self.assertTrue(full['playing'])
        self.assertEqual(full['route'],NAME)
        self.assertEqual(full['points'],ROUTE)
        self.assertIn('presets',full)

    async def test_desktop_shutdown(self):
        srv=self.server()
        device=await self.phone()
        await self.start()
        code,reply=await self.request(srv,'/api/shutdown',{})
        self.assertEqual((code,reply),(200,dict(ok=True)))
        await asyncio.wait_for(srv.done.wait(),1)
        self.assertTrue(self.app.closing)
        self.assertEqual(device.events[-2:],['clear','close'])
        self.assertFalse(self.app.state()['playing'])
        self.assertIsNone(self.app.state()['lat'])
        self.assertEqual((await srv.close_app()),dict(ok=True))
        self.assertEqual(device.events.count('clear'),1)
        with self.assertRaises(ValueError):
            await self.action('set',lat=31,lng=121)

    async def test_desktop_shutdown_failure(self):
        srv=self.server()
        device=await self.phone()
        await self.action('set',lat=31,lng=121)
        device.error=True
        code,reply=await self.request(srv,'/api/shutdown',{})
        self.assertEqual(code,200)
        self.assertFalse(reply['ok'])
        self.assertIn('未确认',reply['error'])
        self.assertEqual(device.events[-2:],['clear','close'])

    async def test_desktop_startup_ready_file_and_shutdown(self):
        # Same serve() lifecycle as the desktop child, offline and in-process.
        ready = self.profile/'浏览器 测试.url.txt'
        args = Obj(port=0,offline=True,ready_file=str(ready),open=False,desktop=True)
        task = asyncio.create_task(fakelocd.serve(args))
        try:
            await until(ready.is_file)
            server=Obj(url=ready.read_text(encoding='utf8').rstrip('/'))
            def session():
                import re
                with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(server.url,timeout=4) as res:
                    return re.search('name="fakeloc-session" content="([^"]+)"',res.read().decode()).group(1)
            server.token=await asyncio.to_thread(session)
            self.assertTrue(server.url.startswith('http://127.0.0.1:'))
            code,state=await self.request(server,'/api/state')
            self.assertEqual(code,200)
            self.assertTrue(state['preview'] and state['offline'])
            code,state=await self.request(server,'/api/action',dict(action="set",lat=31,lng=121))
            self.assertEqual(code,200)
            self.assertTrue(state['connected'])
            code,reply=await self.request(server,'/api/shutdown',{})
            self.assertEqual((code,reply),(200,{'ok':True}))
            self.assertEqual(await asyncio.wait_for(task,3),0)
            self.usb.assert_not_awaited()
            self.lookup.assert_not_awaited()
        finally:
            if not task.done(): task.cancel()
            await asyncio.gather(task,return_exceptions=True)

    async def test_desktop_shutdown_serializes_concurrent_write(self):
        srv=self.server()
        device=await self.phone()
        device.delay=asyncio.Event()
        action=asyncio.create_task(self.action('set',lat=31,lng=121))
        await asyncio.wait_for(device.in_flight.wait(),1)
        shutdown=asyncio.create_task(self.request(srv,'/api/shutdown',{}))
        try:
            await until(lambda: self.app.closing)
            self.assertFalse(shutdown.done())
            device.delay.set()
            await asyncio.gather(action,return_exceptions=True)
            self.assertEqual(await asyncio.wait_for(shutdown,3),(200,{'ok':True}))
            self.assertEqual(device.events[-2:],['clear','close'])
            self.assertIsNone(self.app.state()['lat'])
        finally:
            device.delay.set()
            await asyncio.gather(action,shutdown,return_exceptions=True)

    async def test_interrupted_device_stops_reporting_current_position(self):
        device=await self.phone()
        await self.action("set",lat=31,lng=121)
        device.dead=True
        s=self.app.state()
        self.assertFalse(s["connected"])
        self.assertIsNone(s["lat"])
        self.assertIsNone(s["lng"])
        self.assertTrue(s["recovery"])
        with self.assertRaises(RuntimeError):
            await self.start()
        self.assertEqual(device.events,["set"])
        self.assertTrue((await self.action("clear"))["cleared"])

    async def test_stale_browser_cannot_target_another_phone(self):
        first=await self.phone()
        second=await self.phone(KEY2)
        with self.assertRaisesRegex(ValueError,'切换了设备'):
            await self.action('set',lat=31,lng=121,target=KEY)
        with self.assertRaises(ValueError):
            await self.action('start',points=SHORT,target='preview')
        self.assertFalse(first.calls or second.calls)
        result=await self.action('set',lat=31,lng=121,target=KEY2)
        self.assertEqual(result['busy'],'')
        self.assertEqual(second.events,['set'])

    async def test_shutdown_cancels_stalled_handshake(self):
        srv=self.server()
        device=await self.phone()
        device.delay=asyncio.Event()
        action=asyncio.create_task(self.action('start',points=ROUTE))
        await asyncio.wait_for(device.in_flight.wait(),1)
        reply=await self.request(srv,'/api/shutdown',{})
        self.assertEqual(reply,(200,{'ok':True}))
        self.assertTrue(action.cancelled())
        device.delay.set()
        await asyncio.sleep(.03)
        self.assertEqual(device.events,['clear','close'])
        self.assertIsNone(self.app.state()['lat'])

    async def test_worker_interruption(self):
        # Exercise real Phone IPC code with a memory-only subprocess double.
        writes=[]
        proc=Obj(returncode=None,stdin=Obj(write=writes.append,drain=AsyncMock()),stdout=Obj(readline=AsyncMock(return_value=b'')),
                 kill=Mock(),wait=AsyncMock(return_value=1))
        phone=REAL_PHONE(SERIAL)
        with patch.object(asyncio,'create_subprocess_exec',AsyncMock(return_value=proc)):
            with self.assertRaises(ConnectionError):
                await phone.set(31.,121.)
        self.assertEqual(json.loads(writes[0]),[SERIAL,'set',31.,121.])
        self.assertTrue(phone.dead and phone.pending)
        self.assertFalse(phone.connected)
        self.assertIsNone(phone.proc)
        proc.kill.assert_called_once()

    async def test_worker_clear_sends_twice(self):
        loc=MockPhone(SERIAL)
        await link.clear_session(loc)
        self.assertEqual(loc.events,['clear','clear'])

    def package(self, version, legacy=False):
        path=self.profile/f"fakeloc-portable-v{version}.zip"
        with zipfile.ZipFile(path,'w') as z:
            for filename in ['Start.cmd','python/python.exe','app/fakelocd.py','app/static/index.html']:
                z.writestr(filename,b'fixture only, no executable')
            if not legacy:
                z.writestr('app/release.json',json.dumps(dict(product="fakeloc",version=version)))
        return path

    async def inspect(self,path):
        with patch.object(versions,'choose_zip',return_value=path):
            return await self.action('inspect_version')

    async def test_side_by_side(self):
        ids=[]
        for ver in ('1.6.7','2.1.1'):
            path=self.package(ver,ver=='1.6.7')
            report=await self.inspect(path)
            self.assertEqual(report['version'],ver)
            self.assertEqual(report['sha256'],hashlib.sha256(path.read_bytes()).hexdigest())
            installed=(await self.action('install_version',digest=report['sha256']))['installed']
            ids.append(installed)
            dest=versions.releases_dir()/installed
            self.assertTrue(dest.resolve().is_relative_to(self.profile))
            self.assertEqual((dest/'Start.cmd').read_bytes(),b'fixture only, no executable')
            await self.inspect(path)
            with self.assertRaises(ValueError):
                await self.action('install_version',digest=report['sha256'])
        self.assertEqual(sorted((await self.action('versions'))['installed']),sorted(ids))

    async def test_version_rechecks_selected_package(self):
        path=self.package('2.1.1')
        report=await self.inspect(path)
        with zipfile.ZipFile(path,'a') as z:
            z.writestr("extra.txt","changed after inspection")
        with self.assertRaises(ValueError):
            await self.action('install_version',digest=report['sha256'])
        self.assertEqual(versions.registered(),[])

if __name__=='__main__':
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    unittest.main(verbosity=2)

