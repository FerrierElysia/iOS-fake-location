"""Optional temporary static site, isolated from the desktop API and all personal files."""
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
import socket,ipaddress,threading,time,io,asyncio,base64
from urllib.parse import urlsplit
ROOT=Path(__file__).resolve().parent
FILES={"index.html":"text/html; charset=utf-8","app.js":"application/javascript","mobile.css":"text/css",
       "icon.png":"image/png","manifest.webmanifest":"application/manifest+json","sw.js":"application/javascript",
       "leaflet.css":"text/css","leaflet.js":"application/javascript","LICENSE.txt":"text/plain; charset=utf-8"}
def addresses():
    import ifaddr
    result=set()
    for adapter in ifaddr.get_adapters():
        for ip in adapter.ips:
            if ip.is_IPv4:
                a=ipaddress.IPv4Address(ip.ip)
                if any(a in ipaddress.ip_network(net) for net in ('10.0.0.0/8','192.168.0.0/16','172.16.0.0/12')):
                    result.add(str(a))
    return sorted(result)
class Static(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def setup(self):
        super().setup()
        self.connection.settimeout(5)
    def do_GET(self):
        n=urlsplit(self.path).path[1:] or 'index.html'
        if n not in FILES or self.headers.get('Host')!=self.server.address:return self.send_error(404)
        data=(ROOT/'mobile'/n).read_bytes()
        self.send_response(200)
        self.send_header('Content-Type',FILES[n])
        self.send_header('Content-Length',str(len(data)))
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('Content-Security-Policy',"default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: https://tile.openstreetmap.org; object-src 'none'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(data)
class Site:
    def __init__(self,ip):
        import segno
        self.srv=ThreadingHTTPServer((ip,0),Static)
        self.srv.address=f"{ip}:{self.srv.server_port}"
        self.url='http://'+self.srv.address+'/'
        buf=io.BytesIO()
        segno.make(self.url,micro=False).save(buf,kind='png',scale=7)
        self.qr='data:image/png;base64,'+base64.b64encode(buf.getvalue()).decode()
        self.until=time.monotonic()+600
        self.lock=threading.Lock()
        self.stopped=False
        threading.Thread(target=self.srv.serve_forever,args=(.1,),daemon=True).start()
        self.timer=threading.Timer(600,self.stop)
        self.timer.daemon=True
        self.timer.start()
    def stop(self):
        with self.lock:
            if self.stopped:return
            self.stopped=True
            self.timer.cancel()
            self.srv.shutdown()
            self.srv.server_close()
async def control(app,op,p):
    ips=await asyncio.to_thread(addresses)
    if app.closing:raise RuntimeError("正在退出")
    if op=='mobile':
        if p.get('ip') not in ips:raise ValueError("请选择可用的局域网地址")
        if app.mobile:app.mobile.stop()
        app.mobile=Site(p["ip"])
    elif op=='mobile_stop' and app.mobile:
        app.mobile.stop()
        app.mobile=None
    if app.mobile and not app.mobile.stopped:
        return dict(url=app.mobile.url,qr=app.mobile.qr,remaining=int(app.mobile.until-time.monotonic()))
    return dict(addresses=ips)

