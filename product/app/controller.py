"""Application state. All device commands are serialized on the same asyncio loop."""
import asyncio, json, math, os, platform, time, sys
import datetime as dt
from pathlib import Path
import fakeloc_engine as eng
import device_link as links
import plat, versions
import runtime21 as rt
from routes_store import RouteStore,validate_points

PRESETS=[
 ("上海 · 人民广场",31.230416,121.473701),("上海 · 外滩",31.239703,121.490300),
 ("上海 · 陆家嘴",31.239700,121.499800),("北京 · 天安门",39.908722,116.397499),
 ("深圳 · 市民中心",22.543099,114.057869),("杭州 · 西湖",30.246136,120.155130)]
def iso():
    return dt.datetime.now().astimezone().isoformat(timespec='seconds')

def boolean(p,k,default):
    x=p.get(k,default)
    if type(x) is not bool:
        raise ValueError("无效开关")
    return x

class Controller:
    def __init__(self,offline=False,store=None):
        self.store=store or RouteStore()
        self.lock=asyncio.Lock()
        self.disk=asyncio.Lock()
        self.scan_lock=asyncio.Lock()
        self.offline=offline
        self.auto_idle=rt.prefs().get("auto_idle",True) is not False
        self.speeds={**eng.Motion.DEFAULTS,**rt.prefs().get('speeds',{})}
        self.sleeping=False
        self.mobile=None
        self.phase=""
        self.cancelled=None
        self.locator=links.Preview()
        self.player=eng.Player(self.locator)
        self.selected=None
        self.devices=[]
        self.scan_data=dict(devices=[],message="未检查 USB",driver=None)
        self.busy=""
        self.notice=""
        self.recovery=""
        self.revision=0
        self.closing=False
        self.inflight=None
        self.events=[]
        self.active_points=[]
        self.session=None
        self.package=None
        self.last_scan=0.
        self.missing=False
        self.trace=[]
        self.started=time.monotonic()
        self.draft_epoch=0

    def log(self,event,**detail):
        self.events.append(dict(time=iso(),event=event,**detail))
        self.events=self.events[-300:]
        self.revision+=1

    def state(self,full=False):
        st=self.player.state()
        st.update(version=versions.VERSION,preview=self.locator.preview,
                  connected=self.locator.connected,device=(self.selected or {}).get('name'),
                  device_id=(self.selected or {}).get('id'),busy=self.busy,notice=self.notice,
                  recovery=self.recovery,offline=self.offline,missing=self.missing,
                  revision=self.revision,draft_epoch=self.draft_epoch,
                  transport=(self.selected or {}).get("transport","USB"),
                  auto_idle=self.auto_idle,sleeping=self.sleeping,
                  stage=(getattr(self.locator,"phase","") or self.phase) if self.busy else "",
                  idle_seconds=max(0,math.ceil(90-(time.time()-self.locator.last_activity)))
                      if self.auto_idle and not self.locator.preview and self.locator.connected and not st['playing'] else None)
        if not self.locator.preview:
            interrupted = self.locator.dead and getattr(self.locator,'pending',False)
            if self.missing or interrupted or self.recovery:
                st.update(connected=False,lat=None,lng=None,idle_seconds=None)
                if interrupted and not st["recovery"]:
                    st["recovery"]="设备会话中断。请点击恢复定位，核对手机状态。"
        if full:
            st.update(speeds=self.speeds,points=self.active_points,events=self.events[-20:],
                      presets=[dict(name=n,lat=x,lng=y) for n,x,y in PRESETS])
        return st

    async def scan(self,request=None,key=None,wireless=False):
        if self.offline:
            self.devices=[]
            return dict(devices=[],message="离线演练已禁用 USB 检查",driver=None)
        async with self.scan_lock:
            data=await links.inventory(request,key,wireless=True) if wireless else await links.inventory(request,key)
            self.devices=data['devices']
            self.scan_data={**data,'devices':[{k:v for k,v in d.items() if k!='serial'} for d in self.devices]}
            return self.scan_data

    async def diagnostics(self,wireless=False):
        root=Path(__file__).resolve().parent
        ddi=root/'home/.pymobiledevice3/Xcode_iOS_DDI_Personalized'
        windows='离线模式未枚举设备' if self.offline else await asyncio.to_thread(rt.windows_probe)
        return dict(**await self.scan(wireless=wireless),windows=windows,wireless=wireless,os=platform.platform(),python=platform.python_version(),
                    arch=platform.machine(),bundled=Path(sys.executable).parent==root.parent/'python',
                    ddi=await asyncio.to_thread(rt.verified),
                    routes=str(getattr(self.store,'user_dir',Path(plat.user_data_dir())/'routes')),
                    version=versions.VERSION)

    def export_log(self,include=False):
        # Construct an allowlist rather than trying to redact arbitrary error text.
        data=dict(version=versions.VERSION,generated=iso(),privacy="包含坐标" if include else "已隐藏设备、位置和路线名称",
                  events=list(self.events),session=dict(self.session or {}),
                  summary=dict(getattr(self,"last_summary",{})))
        if self.player.route:
            data['summary']=self.summary()
        if include:
            data.update(samples=list(self.trace))
        else:
            for key in ('name','points','point'):
                data['session'].pop(key,None)
        return data

    def summary(self):
        state=self.player.state()
        return {k:state[k] for k in ('elapsed_s','distance_m','total_m','laps','finished','speed_kmh','mode','deterministic')}

    async def files(self,action,p):
        async with self.disk:
            rs=self.store
            async def run(fn,*args):
                return await asyncio.to_thread(fn,*args)
            if action=='list':
                return dict(routes=await run(rs.list),history=await run(rs.history))
            key=str(p.get('id',''))
            if action=='route':
                return await run(rs.get,key)
            if action=='export':
                return dict(text=await run(rs.export,key,p.get('format','json')))
            if action=='save':
                return await run(rs.save,p.get('name',''),p.get('points',[]),boolean(p,'loop',False),p.get('overwrite_id'))
            if action=='import':
                return await run(rs.import_file,p.get('filename',''),p.get('text',''))
            if action=='rename':
                return await run(rs.rename,key,p.get('new_name',''))
            if action=='delete':
                await run(rs.delete,key)
                return {"deleted":key}
            if action=='restore':
                return await run(rs.restore,key)
        raise ValueError("不支持的文件操作")

    async def recover(self,force=False,reason="手动恢复",timeout=16):
        await self.player.stop_and_wait()
        loc=self.locator
        uncertain=bool(getattr(loc,'pending',False)) or bool(self.recovery)
        needs=loc.connected or uncertain or force
        error=None
        if needs:
            try:
                async with asyncio.timeout(timeout):
                    await loc.clear()
            except Exception as e:
                error=links.describe_error(e)
            finally:
                try:
                    await asyncio.wait_for(loc.close(),4)
                except Exception as e:
                    error=error or links.describe_error(e)
        if self.player.route:
            self.last_summary=self.summary()
        self.sleeping=False
        self.player.reset_session()
        self.active_points=[]
        self.draft_epoch+=1
        self.recovery=("清除未确认，请检查手机位置并重试。"+error) if error else ""
        self.notice=("演练已结束，未操作手机" if loc.preview else "恢复指令已发送，请在手机地图中核对") if needs else ""
        if error:
            self.notice=""
        self.log(reason,ok=not error)
        if error:
            raise RuntimeError(self.recovery)
        return self.state()|{"cleared":True}

    async def select(self,key,wireless=False):
        if key=='preview':
            row=None
        else:
            await self.scan(wireless=wireless)
            row=next((x for x in self.devices if x['id']==key),None)
            if not row or not row['ready']:
                raise ValueError((row or {}).get('message','未找到已就绪的设备'))
        if self.selected or self.locator.connected or self.player.route:
            await self.recover(reason="切换会话")
        self.selected=row
        self.missing=False
        self.locator=links.Phone(row["serial"]) if row else links.Preview()
        self.player=eng.Player(self.locator)
        if row:
            self.locator.transport=row.get('transport','USB')
            self.locator.version=row['version']
        self.notice="已选中设备，尚未写入位置" if row else "已切换至本地演练"
        self.log("选择设备" if row else "进入演练")
        return self.state()

    async def perform(self,op,p):
        pl=self.player
        if op=='select':
            return await self.select(p.get("id"),boolean(p,'wireless',False))
        if op=="idle":
            enabled=boolean(p,"enabled",True)
            rt.update(auto_idle=enabled)
            self.auto_idle=enabled
            if self.locator.connected:self.locator.last_activity=time.time()
            self.log("空闲断连设置",enabled=enabled)
            return self.state()
        if op=='clear':
            if not self.locator.preview and not self.locator.connected:
                return await self.recover(True,timeout=115)
            return await self.recover(True)
        if self.sleeping and op in ('resume','reset') and p.get("confirm") is not True:
            raise ValueError('设备已空闲断开，请确认目标后重新连接')
        if op=='stop':
            self.sleeping=False
            await pl.stop_and_wait()
            self.notice="已停止播放，最后位置可能保留。可选择恢复定位。"
        elif op=='pause':
            if not pl.playing:
                raise ValueError("只有播放中可以暂停")
            pl.pause()
            self.locator.last_activity=time.time()
        elif op in ('set','start','reset','resume'):
            if self.missing or self.recovery or (self.locator.dead and getattr(self.locator,'pending',False)):
                raise RuntimeError("请先检查设备连接并完成恢复")
            self.notice=""
            if op=='set':
                lat,lng=eng.validate_point(p["lat"],p["lng"])
                await pl.stop_and_wait()
                self.sleeping=False
                pl.reset_session()
                self.active_points=[]
                self.draft_epoch+=1
                await self.locator.set(lat,lng)
                pl.lat,pl.lng=lat,lng
                self.last_summary={}
                self.session=dict(point=[lat,lng],started=iso(),preview=self.locator.preview)
                self.trace=[]
            elif op=='start':
                pts=validate_points(p.get('points',[]))
                loop=boolean(p,'loop',False)
                name=str(p.get('label') or "手绘路线")[:100]
                route=eng.Route(name,pts,loop=loop)
                mode=p.get('mode','running')
                if mode not in ('running','cycling','driving'):
                    raise ValueError("请选择有效的运动模式")
                speed=eng.validate_speed(p.get('speed_kmh',self.speeds[mode]))
                det=boolean(p,'deterministic',True)
                jitter=boolean(p,'jitter',False) and not det
                await pl.stop_and_wait()
                self.sleeping=False
                pl.reset_session()
                self.active_points=[]
                self.draft_epoch+=1
                # A successful start always places the device at the actual start first.
                await self.locator.set(*pts[0])
                pl.start(route,speed_kmh=speed,mode=mode,deterministic=det,jitter=jitter,already_set=True)
                pl.lat,pl.lng=pts[0]
                self.active_points=pts
                self.session=dict(points=pts,name=name,started=iso(),preview=self.locator.preview,loop=loop,
                                  speed_kmh=speed,mode=mode,deterministic=det,jitter=jitter)
                self.trace=[]
            elif op=='resume':
                if not pl.paused:
                    raise ValueError("只有已暂停的路线可以继续，请重新开始")
                if self.sleeping:
                    lat,lng,_=pl.route.at(pl.along)
                    await self.locator.set(lat,lng)
                    pl.lat,pl.lng=lat,lng
                    self.sleeping=False
                pl.resume()
            else:
                if not pl.route:
                    raise ValueError("请先开始路线")
                await pl.seek_start()
                self.sleeping=False
        elif op in ('speed','mode','loop','options'):
            if op=="mode":
                mode=p.get('mode')
                if mode not in ('running','driving','cycling'):
                    raise ValueError("模式不正确")
                value=eng.validate_speed(p.get("speed_kmh",self.speeds[mode]))
                pl.set_mode(mode)
                pl.set_speed(value)
            if op=="speed":
                pl.set_speed(eng.validate_speed(p.get("speed_kmh")))
            if op=="loop":
                if not pl.route:
                    raise ValueError("无正在回放的路线")
                pl.set_loop(boolean(p,'loop',False))
            if op=="options":
                pl.set_options(boolean(p,'deterministic',True),boolean(p,'jitter',False))
        else:
            raise ValueError("未知操作")
        if op in ('start','loop','speed','mode','options'):
            values=pl.state()
            self.log(op,**{k:values[k] for k in ('loop','speed_kmh','mode','jitter','deterministic')})
        else:
            self.log(op)
        return self.state()

    async def action(self,p):
        op=p.get('action')
        if self.closing:
            raise ValueError("正在退出")
        if op in ('route','save','import','export','restore','rename','list','delete'):
            return await self.files(op,p)
        if op=='diagnostics':
            return await self.diagnostics(boolean(p,'wireless',False))
        if op in ('check_remote','forget_remote'):
            async with self.lock:
                if self.offline or self.closing or self.selected:
                    raise ValueError("请先进入本地演练，再管理无线设备")
                await self.scan(wireless=True)
                row=next((d for d in self.devices if d['id']==p.get('id') and d['transport']=='Remote'),None)
                if not row:raise ValueError("无线记录不存在，请重新检查")
                return await links.manage_remote(row['serial'],op)
        if op=='cancel':
            if self.inflight and self.busy in ('set','start','select','resume') and not self.locator.connected:
                self.inflight.cancel()
                return dict(cancelled=True)
            raise ValueError("此操作已结束或不能取消")
        if op=='remember':
            mode=p.get('mode')
            if mode not in eng.Motion.DEFAULTS:raise ValueError("模式无效")
            self.speeds[mode]=eng.validate_speed(p.get("speed_kmh"))
            rt.update(speeds=self.speeds)
            return dict(speeds=self.speeds)
        if op=='preferences':return dict(proxy=rt.prefs().get("proxy",""),auto_idle=self.auto_idle)
        if op=='proxy':
            return dict(proxy=rt.profile_proxy(p.get('url',''))['proxy'])
        if op in ('mobile','mobile_stop','mobile_status'):
            from companion import control
            if self.offline:raise ValueError('离线模式不开放局域网分享')
            return await control(self,op,p)
        if op in ('pair','reveal','wifi_on','wifi_off','remote_pair'):
            async with self.lock:
                if self.offline or self.selected or self.closing:
                    raise ValueError("请先结束设备会话并切换到演练模式")
                return await self.scan(op,p.get("id"))
        if op=='session':
            return self.export_log(boolean(p,'include',False))
        if op=='versions':
            return dict(version=versions.VERSION,changes=versions.CHANGES,installed=versions.registered())
        if op=='inspect_version':
            path=await asyncio.to_thread(versions.choose_zip)
            if not path:
                return dict(cancelled=True)
            info=await asyncio.to_thread(versions.inspect_zip,path)
            self.package=(path,info["sha256"])
            return info
        if op=='install_version':
            package,self.package=self.package,None
            if not package or package[1]!=p.get('digest'):
                raise ValueError('请重新选择本地版本')
            return dict(installed=await asyncio.to_thread(versions.install,*package))
        if op=='open_version':
            versions.open_folder(p.get('name'))
            return dict(ok=True)
        async with self.lock:
            if self.closing:
                raise ValueError("正在退出")
            if 'target' in p and p['target']!=((self.selected or {}).get('id') or 'preview'):
                raise ValueError("另一个窗口切换了设备，请核对当前设备后重试")
            self.phase={"select":"正在核对目标设备","clear":"发送恢复指令并释放连接","start":"正在准备回放","set":"正在准备设点","resume":"恢复会话"}.get(op,"正在处理")
            self.busy=str(op)
            self.inflight=asyncio.current_task()
            try:
                result=await self.perform(op,p)
                # Return the completed state, not the transient busy signal.
                result['busy']=""
                return result
            except (Exception,asyncio.CancelledError):
                if self.locator.dead and getattr(self.locator,'pending',False):
                    self.recovery="写入结果未知。请检查连接后点击恢复定位。"
                raise
            finally:
                self.inflight=None
                self.busy=""

    async def shutdown(self):
        self.closing=True
        if self.mobile:self.mobile.stop()
        # Give ordinary writes time to drain. Do not spend the entire shutdown
        # budget waiting on an initial USB handshake or slow DDI download.
        running=self.inflight
        if running and self.busy in ('set','start','reset','select','resume'):
            await asyncio.wait({running},timeout=1.2)
            if not running.done() and self.inflight is running:
                running.cancel()
                await asyncio.gather(running,return_exceptions=True)
        async with self.lock:
            await self.recover(reason="退出",timeout=9)

    async def watch(self):
        last_usb=0
        last_trace=0
        while True:
            await asyncio.sleep(.55)
            loc,pl=self.locator,self.player
            if self.lock.locked() or self.closing:
                continue
            if pl.playing and pl.lat is not None and time.monotonic()-last_trace>=.95:
                state=pl.state()
                self.trace.append([iso(),pl.lat,pl.lng,state['distance_m'],state['speed_kmh']])
                if len(self.trace)>14400:
                    del self.trace[:1000]
                last_trace=time.monotonic()
            if self.auto_idle and not loc.preview and loc.connected and not pl.playing and time.time()-loc.last_activity>=90:
                async with self.lock:
                    if self.auto_idle and self.locator is loc and not pl.playing and time.time()-loc.last_activity>=90:
                        try:
                            if pl.paused and pl.route:
                                # Keep the paused task and elapsed distance in memory.
                                self.busy="idle_clear"
                                self.phase="空闲断连中"
                                try:
                                    await asyncio.wait_for(loc.clear(),17)
                                    self.sleeping=True
                                    pl.lat=pl.lng=None
                                    self.notice="空闲 90 秒，已发送恢复指令。进度已保留，请核对手机。"
                                    self.log("暂停断连")
                                except Exception as e:
                                    self.recovery="空闲清除未确认，请核对位置后手动恢复。"+links.describe_error(e)
                                finally:
                                    try:await asyncio.wait_for(loc.close(),4)
                                    finally:self.busy=""
                            else:
                                await self.recover(reason="空闲关闭")
                                self.notice="空闲超过 90 秒。"+self.notice
                        except Exception:
                            pass
            if loc.preview or time.monotonic()-last_usb<3:
                continue
            last_usb=time.monotonic()
            try:
                from pymobiledevice3 import usbmux
                how=getattr(loc,'transport','USB')
                if how=='Remote':
                    async with self.lock:
                        if self.locator is loc and loc.connected and not pl.playing:
                            try:await loc._request("probe")
                            except Exception:self.recovery="Wi-Fi 通道中断，状态未知，请先恢复并核对。"
                    found=True
                else:
                    found=any(d.serial==loc.serial and (d.is_usb if how=='USB' else getattr(d,'is_network',False)) for d in await asyncio.wait_for(usbmux.list_devices(),3))
            except Exception:
                found=False
            async with self.lock:
                if self.locator is not loc:
                    continue
                if not found and not self.missing:
                    self.missing=True
                    if loc.pending:
                        self.recovery="设备已断开，手机状态未知。重新连接后请先恢复定位。"
                    await pl.stop_and_wait()
                    await loc.close()
                    pl.lat=pl.lng=None
                    self.log("设备中断")
                elif found and self.missing:
                    self.missing=False
                    self.log("设备重连")
                    self.notice="设备已重新连接，未自动重放"
                if loc.dead and loc.pending and not self.recovery:
                    self.recovery="设备会话中断。请点击恢复定位，核对手机状态。"

