"""Read-only inventory plus an isolated, single-device worker for DVT sessions."""
import asyncio
import hashlib
import json
import os
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FLAGS = 0x08000000 if os.name == 'nt' else 0  # CREATE_NO_WINDOW
import runtime21 as rt
MIN_IOS = (12, 0)
def release(v):
    m=re.match(r"^(\d+)\.(\d+)",str(v))
    return tuple(map(int,m.groups())) if m else (0,0)
def version_ok(v):
    return release(v)>=MIN_IOS
def key_for(serial,transport):
    return hashlib.sha256((serial if transport=='USB' else transport+'|'+serial).encode()).hexdigest()[:16]
def describe_error(e):
    msg = re.sub(r"\b[0-9a-fA-F-]{20,}\b", "[设备]", str(e)).replace(str(ROOT), "app")
    if isinstance(e, TimeoutError):
        return "等待超时，请解锁手机、检查 USB 连接后重试"
    return (type(e).__name__ + (" · "+msg if msg else ""))[:240]

async def bootstrap(dev):
    from pymobiledevice3.remote.tunnel_service import RemotePairingLockdownService
    from pymobiledevice3.exceptions import RemotePairingCompletedError
    channel=await RemotePairingLockdownService.create(dev)
    try:
        try:await channel.connect(autopair=True)
        except RemotePairingCompletedError:pass
    finally:await channel.close()
    from pymobiledevice3.remote.userspace_tunnel import _resolve_remotepairing_record
    return _resolve_remotepairing_record(dev.udid)

async def device_info(usb,request=None):
    from pymobiledevice3.lockdown import create_using_usbmux
    serial=usb.serial
    how='USB' if usb.is_usb else 'Network'
    obj=dict(id=key_for(serial,how),transport=how,name='iPhone',serial=serial,version='',paired=False,developer=None,ready=False)
    try:
        async with asyncio.timeout(45 if request else 9):
            async with await create_using_usbmux(serial,connection_type=how,autopair=request=='pair' and usb.is_usb) as dev:
                inf=dev.short_info
                obj.update(name=inf.get("DeviceName") or "iPhone",version=str(inf.get("ProductVersion") or ""),
                           paired=bool(dev.paired),model=inf.get("ProductType",""))
                v=release(obj['version'])
                if not obj['paired']:
                    obj['message']="请通过 USB 配对并在设备上确认信任"
                elif not version_ok(obj["version"]):
                    obj['message']="需要 iOS 12 或以上版本，或无法确认系统版本"
                else:
                    if usb.is_usb and hasattr(dev,'get_enable_wifi_connections'):
                        if request in ('wifi_on','wifi_off'):
                            await dev.set_enable_wifi_connections(request=='wifi_on')
                        try:obj['wifi']=await dev.get_enable_wifi_connections()
                        except Exception:pass
                    status=True if v<(16,0) else await dev.get_developer_mode_status()
                    obj['developer']=status if v>=(16,0) and isinstance(status,bool) else None
                    if status is True:
                        if request=='remote_pair' and usb.is_usb and v>=(17,0):
                            key=await bootstrap(dev)
                            saved=rt.prefs().get('remotes',{})
                            saved[key]=dict(name=obj["name"],version=obj["version"],model=obj["model"])
                            rt.update(remotes=saved)
                            obj['provisioned']=True
                        if (17,0)<=v<(17,4):
                            obj['message']="iOS 17.0–17.3 需配置无线配对并从 Wi-Fi 列表选择。直接 USB 通道需 17.4 以上"
                        else:
                            obj.update(ready=True,message=("经典开发者镜像 · 兼容模式" if v<(17,0) else "开发者通道就绪检查通过"))
                    elif status is False:
                        if request=="reveal" and usb.is_usb:
                            from pymobiledevice3.services.amfi import AmfiService
                            await AmfiService(dev).reveal_developer_mode_option_in_ui()
                            obj['reveal_sent']=True
                        obj['message']="请在设置 → 隐私与安全性中打开开发者模式，重启后确认"
                    else:obj['message']="开发者模式状态未知，请重新连接"
    except Exception as e:obj['message']=describe_error(e)
    return obj

async def inventory(request=None,key=None,wireless=False):
    from pymobiledevice3 import usbmux
    driver=True
    try:devices=await asyncio.wait_for(usbmux.list_devices(),6)
    except Exception as e:
        if not wireless:return dict(devices=[],driver=False,message="无法连接 Apple USB 服务。请检查 Apple Devices 和服务状态。"+describe_error(e))
        driver=False
        devices=[]
    how='Network' if wireless else 'USB'
    selected={d.serial:d for d in devices if (getattr(d,'is_network',False) if wireless else d.is_usb)}
    rows=list(await asyncio.gather(*(device_info(d,request if key_for(s,how)==key else None) for s,d in selected.items())))
    if wireless:
        from pymobiledevice3.pair_records import iter_remote_paired_identifiers
        known=set(iter_remote_paired_identifiers())
        for s,meta in rt.prefs().get('remotes',{}).items():
            if s in known:
                rows.append(dict(**meta,serial=s,id=key_for(s,'Remote'),transport='Remote',paired=True,
                                ready=True,developer=None,message='已保存的无线配对 · 连接时检查在线状态'))
    label='无线' if wireless else 'USB'
    msg=f"找到 {len(rows)} 个{label}目标" if rows else ("请先用数据线配置 Wi-Fi，再连接同一可信局域网。" if wireless else "USB 服务正常，未检测到设备。请检查数据线、解锁手机并信任电脑。")
    return dict(devices=rows,driver=driver,message=msg)

async def manage_remote(serial,op):
    from pymobiledevice3.remote.userspace_tunnel import _connect_remotepairing_record,_resolve_remotepairing_record
    if op=='forget_remote':
        from pymobiledevice3.pair_records import get_remote_pairing_record_filename
        from pymobiledevice3.common import get_home_folder
        home=get_home_folder().resolve()
        if home!=(rt.base()/'device-cache').resolve():raise RuntimeError("配对目录不可用")
        saved=rt.prefs().get("remotes",{})
        if serial not in saved:raise ValueError("未找到该设备的配对记录")
        path=home/(get_remote_pairing_record_filename(serial)+'.plist')
        if path.is_symlink() or path.parent!=home:raise ValueError("配对文件无效")
        path.unlink(missing_ok=True)
        saved.pop(serial)
        rt.update(remotes=saved)
        return dict(removed=True)
    async with asyncio.timeout(14):
        service=await _connect_remotepairing_record(_resolve_remotepairing_record(serial))
        if service is None:return dict(online=False)
        try:return dict(online=service.remote_identifier==serial)
        finally:await service.close()

class Preview:
    """No device imports, transport, or changes to a real phone."""
    preview=True
    connected=False
    dead=False
    last_activity=0.
    async def connect(self):
        self.connected=True
        self.last_activity=time.time()
    async def set(self,lat,lng):
        await self.connect()
    async def clear(self):
        self.last_activity=time.time()
    async def close(self):
        self.connected=False

async def clear_session(locator):
    """Send stop before closing, including the manual recovery case."""
    if not locator.connected:
        await locator.connect()
    sent=0
    error=None
    for _ in range(2):
        try:
            await locator.clear()
            sent+=1
        except Exception as exc:
            error=exc
        await asyncio.sleep(.18)
    if not sent:
        raise RuntimeError("两次清除均失败，手机状态未知。"+describe_error(error))

class Phone:
    """All writes for one USB device use a dedicated process and a FIFO.
    The bundled tunnel stack cannot reliably change phones within one process.
    """
    preview=False
    def __init__(self, serial):
        self.serial=serial
        self.transport="USB"
        self.version=""
        self.phase=""
        self.proc=None
        self.mutex=asyncio.Lock()
        self.connected=self.dead=False
        self.last_activity=0.
        self.pending=False

    async def _drop(self,force=False):
        p,self.proc=self.proc,None
        self.connected=False
        if not p or p.returncode is not None:
            return
        if force:
            p.kill()
        else:
            p.stdin.close()
        try:
            await asyncio.wait_for(p.wait(),3)
        except TimeoutError:
            p.kill()
            await p.wait()

    async def _request(self,action,*args):
        async with self.mutex:
            try:
                async with asyncio.timeout(15 if self.connected else 135):
                    if self.connected and action in ("set","probe") and (not self.proc or self.proc.returncode is not None):
                        raise ConnectionError("设备进程已结束，请恢复定位后重新开始")
                    if not self.proc or self.proc.returncode is not None:
                        self.proc=await asyncio.create_subprocess_exec(
                            sys.executable,"-u",str(Path(__file__).resolve()),"--worker",
                            stdin=asyncio.subprocess.PIPE,stdout=asyncio.subprocess.PIPE,
                            stderr=asyncio.subprocess.DEVNULL,cwd=ROOT,creationflags=FLAGS)
                    p=self.proc
                    packet=[self.serial,action,*args]
                    if self.version:packet.append(dict(transport=self.transport,version=self.version))
                    p.stdin.write((json.dumps(packet)+"\n").encode())
                    await p.stdin.drain()
                    while True:
                        line=await p.stdout.readline()
                        if not line:
                            raise ConnectionError("设备会话中断，请检查数据线")
                        if line.startswith(b'STAGE '):
                            self.phase=json.loads(line[6:])
                            continue
                        if line.startswith(b'FL2 '):
                            break
                    reply=json.loads(line[4:])
                    if reply.get('error'):
                        raise RuntimeError(reply['error'])
                    self.connected=True
                    self.dead=False
                    if action!='probe':self.last_activity=time.time()
                    self.phase=""
            except (Exception,asyncio.CancelledError):
                self.dead=True
                self.phase=""
                await self._drop(force=True)
                raise

    async def set(self,lat,lng):
        self.pending=True
        await self._request('set',lat,lng)

    async def clear(self):
        # The worker itself sends both stop commands before acknowledging.
        await self._request('clear')
        self.pending=False

    async def close(self):
        async with self.mutex:
            await self._drop()

async def worker():
    import fakeloc_engine as eng
    locator=None
    active=False
    try:
        while True:
            line=await asyncio.to_thread(sys.stdin.buffer.readline)
            if not line:
                break
            try:
                serial,op,*args=json.loads(line)
                if not serial:
                    raise ValueError("缺少设备标识")
                if locator is None:
                    locator=eng.Locator(serial)
                conf=args.pop() if args and isinstance(args[-1],dict) else {}
                locator.transport=conf.get('transport','USB')
                locator.version=release(conf.get('version')) or (0,0)
                locator.phase=lambda text:print('STAGE '+json.dumps(text),flush=True)
                if op=='set':
                    active=True
                    await locator.set(*eng.validate_point(*args))
                elif op=='probe':
                    if not locator.connected:raise ConnectionError("设备通道已中断")
                elif op=='clear':
                    await clear_session(locator)
                    active=False
                else:
                    raise ValueError("无效请求")
                out={'ok':True}
            except Exception as exc:
                out={'error':describe_error(exc)}
            print('FL2 '+json.dumps(out),flush=True)
    finally:
        if locator:
            try:
                if active and locator.connected:
                    await asyncio.wait_for(clear_session(locator),4)
            finally:
                await locator.close()

if __name__=="__main__" and sys.argv[1:]==['--worker']:
    rt.configure()
    asyncio.run(worker())

