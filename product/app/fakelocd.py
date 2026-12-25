"""FakeLoc 2.1 local panel. Single asyncio command loop and per-launch port."""
import argparse
import secrets
import runtime21 as rt
import asyncio
import concurrent.futures
import json
import os
import sys
import threading
import urllib.parse
import urllib.request
import mimetypes
import tempfile
import shutil
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
ROOT=Path(__file__).resolve().parent
STATIC=ROOT/'static'
for stream in (sys.stdout,sys.stderr):
    if stream:
        stream.reconfigure(encoding='utf8',errors='replace')
from controller import Controller
from device_link import describe_error
import plat

def search(q):
    if not 1<=len(q)<=140:
        raise ValueError("请输入 1 到 140 个字符")
    url='https://photon.komoot.io/api/?limit=8&q='+urllib.parse.quote(q)
    req=urllib.request.Request(url,headers={'User-Agent':'FakeLoc/2.1 local desktop'})
    with urllib.request.urlopen(req,timeout=9) as r:
        data=json.loads(r.read(1024*1024))
    places=[]
    for item in data.get('features',[]):
        p=item.get('properties') or {}
        c=(item.get("geometry") or {}).get("coordinates") or []
        if len(c)<2:
            continue
        pieces=[p.get('name') or p.get('street') or '',p.get('city') or p.get('district') or '',p.get('state'),p.get('country')]
        places.append(dict(name=" · ".join(dict.fromkeys(v for v in pieces if v)) or "未知地点",lat=c[1],lng=c[0]))
    return places

class LocalServer(ThreadingHTTPServer):
    daemon_threads=True
    allow_reuse_address=False
    def __init__(self,port,app):
        super().__init__(("127.0.0.1",port),Handler)
        self.app=app
        self.token=secrets.token_urlsafe(32)
        self.hostkey=None
        self.loop=asyncio.get_running_loop()
        self.done=asyncio.Event()
        self.url=f"http://127.0.0.1:{self.server_port}"
        self.cleanup=None
        self.error=None
    async def process(self,request):
        return await self.app.action(request)
    async def snapshot(self,full):
        return self.app.state(full)
    async def close_app(self):
        if self.cleanup is None:
            self.cleanup=asyncio.create_task(self._finish())
        return await asyncio.shield(self.cleanup)
    async def _finish(self):
        try:
            await asyncio.wait_for(self.app.shutdown(),15)
        except Exception as e:
            self.error="恢复状态未确认，请在手机地图核对。"+describe_error(e)
            return dict(ok=False,error=self.error)
        return dict(ok=True)
    def run(self,coro,seconds=155):
        task=asyncio.run_coroutine_threadsafe(coro,self.loop)
        try:
            return task.result(timeout=seconds)
        except concurrent.futures.CancelledError:
            raise RuntimeError("操作已取消，请核对设备状态")
        except concurrent.futures.TimeoutError:
            task.cancel()
            raise TimeoutError("请求超时")

class Handler(BaseHTTPRequestHandler):
    protocol_version="HTTP/1.1"
    def setup(self):
        super().setup()
        self.connection.settimeout(20)
    def log_message(self,*a):
        pass
    def send(self,data,status=200,mime=None):
        if mime is None:
            data=json.dumps(data,ensure_ascii=False,allow_nan=False).encode()
            mime='application/json; charset=utf-8'
        try:
            self.send_response(status)
            for key,value in [('Content-Length',str(len(data))),('Content-Type',mime),
                              ('X-Content-Type-Options','nosniff'),('X-Frame-Options','DENY'),
                              ('Referrer-Policy','no-referrer'),('Cache-Control','no-store'),
                              ('Content-Security-Policy',"default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob: https://*.is.autonavi.com https://tile.openstreetmap.org; connect-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'")]:
                self.send_header(key,value)
            self.end_headers()
            self.wfile.write(data)
        except OSError:
            self.close_connection=True
    def valid(self):
        origin=self.headers.get("Origin")
        ok=self.headers.get("Host")==self.server.url[7:] and (not origin or origin==self.server.url)
        if not ok:
            self.close_connection=True
            self.send(dict(error="只接受本机控制台请求"),403)
        return ok
    def authorized(self,host=False):
        candidate=self.headers.get('X-FakeLoc','')
        expected=self.server.hostkey if host and self.server.hostkey else self.server.token
        if candidate.isascii() and secrets.compare_digest(candidate,expected):return True
        self.close_connection=True
        self.send(dict(error="会话已失效，请重新打开控制台",code="SESSION"),403)
        return False
    def problem(self,e):
        if isinstance(e,TimeoutError):status,code=504,'TIMEOUT'
        elif isinstance(e,FileNotFoundError):status,code=404,'MISSING'
        elif isinstance(e,RuntimeError):status,code=409,'STATE'
        elif isinstance(e,(ValueError,KeyError,TypeError)):status,code=400,'INPUT'
        elif isinstance(e,ConnectionError):status,code=503,'DEVICE'
        else:status,code=500,'INTERNAL'
        self.send(dict(error=describe_error(e) if status>=500 else str(e)[:300],code=code),status)
    def do_GET(self):
        if not self.valid():
            return
        parts=urllib.parse.urlsplit(self.path)
        path=parts.path
        params=urllib.parse.parse_qs(parts.query)
        try:
            if path.startswith('/api/') and not self.authorized():return
            if path=='/api/state':
                return self.send(self.server.run(self.server.snapshot('full' in params),5))
            if path=='/api/search':
                if self.server.app.offline:
                    raise ValueError("离线模式下无法联网搜索")
                return self.send(search(params.get('q',[''])[0].strip()))
            if path in ('/','/index.html'):
                path='/static/index.html'
            if path.startswith('/static/'):
                f=(STATIC/path[8:]).resolve()
                if STATIC in f.parents and f.is_file():
                    mime={'.js':'application/javascript','.html':'text/html; charset=utf-8','.css':'text/css; charset=utf-8'}.get(f.suffix)
                    raw=f.read_bytes()
                    if f.name=='index.html':
                        raw=raw.replace(b'__SESSION__',self.server.token.encode())
                    return self.send(raw,mime=mime or mimetypes.guess_type(str(f))[0] or 'application/octet-stream')
            self.send(dict(error='没有此资源'),404)
        except Exception as e:
            self.problem(e)
    def do_POST(self):
        if not self.valid():
            return
        if not self.authorized(self.path=='/api/shutdown'):return
        try:
            if self.headers.get_content_type()!='application/json':
                self.close_connection=True
                return self.send(dict(error="请选择 JSON 格式",code="TYPE"),415)
            n=int(self.headers.get("Content-Length",0))
            if not 0<=n<=20*1024**2:
                self.close_connection=True
                return self.send(dict(error="请求过大",code="SIZE"),413)
            obj=json.loads(self.rfile.read(n) or b'{}')
            if not isinstance(obj,dict):
                raise ValueError("请求格式错误")
            if self.path=='/api/backup':
                with tempfile.SpooledTemporaryFile(max_size=8*1024**2) as buf:
                    self.server.app.store.backup(buf)
                    size=buf.seek(0,2)
                    buf.seek(0)
                    try:
                        self.send_response(200)
                        self.send_header('Content-Type','application/zip')
                        self.send_header('Content-Length',str(size))
                        self.send_header('Cache-Control','no-store')
                        self.end_headers()
                        shutil.copyfileobj(buf,self.wfile)
                    except OSError:
                        self.close_connection=True
                return
            if self.path=='/api/shutdown':
                try:
                    self.send(self.server.run(self.server.close_app(),18))
                finally:
                    self.server.loop.call_soon_threadsafe(self.server.done.set)
                return
            if self.path!='/api/action':
                return self.send(dict(error='无此操作'),404)
            self.send(self.server.run(self.server.process(obj),600 if obj.get('action')=='inspect_version' else 155))
        except Exception as e:
            self.problem(e)

async def serve(args):
    app=Controller(offline=args.offline)
    try:
        server=LocalServer(args.port,app)
    except OSError:
        if args.port==0:
            raise
        print(f"端口 {args.port} 已占用，将使用系统分配的本机端口。")
        server=LocalServer(0,app)
    if args.desktop:
        server.hostkey=os.environ.pop("FAKELOC_HOST_KEY",None)
    threading.Thread(target=server.serve_forever,kwargs={'poll_interval':.1},daemon=True).start()
    url=server.url+'/'
    print("FakeLoc 2.1 ·",url,"· 默认本地演练",flush=True)
    watcher=asyncio.create_task(app.watch())
    try:
        if args.ready_file:
            path=Path(args.ready_file)
            temp=path.with_suffix('.pending')
            temp.write_text(url,encoding='utf8')
            os.replace(temp,path)
        if args.open:
            plat.open_url(url)
        await server.done.wait()
    finally:
        watcher.cancel()
        await asyncio.gather(watcher,return_exceptions=True)
        await server.close_app()
        server.shutdown()
        server.server_close()
        if server.error:
            print(server.error,file=sys.stderr)
    return 1 if server.error else 0

def main():
    rt.configure()
    p=argparse.ArgumentParser()
    p.add_argument("--port",type=int,default=8765)
    p.add_argument("--desktop",action="store_true")
    p.add_argument("--ready-file")
    p.add_argument("--offline",action="store_true",help="仅本地演练，禁用 USB 与在线地图")
    p.add_argument("--open",action="store_true")
    args=p.parse_args()
    try:
        return asyncio.run(serve(args))
    except KeyboardInterrupt:
        return 130
if __name__=='__main__':
    sys.exit(main())

