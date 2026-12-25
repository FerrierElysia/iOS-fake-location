"""Local-only integration test. Test the shipped desktop binary against a distinct mock, never the real Python service or a phone."""
from pathlib import Path
import subprocess,os,tempfile,ctypes,ctypes.wintypes,json,time,shutil,sys
APP=Path(__file__).resolve().parents[1]/'product'
mock=r'''
from pathlib import Path
import argparse,sys,os,time,urllib.parse,json
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
args=argparse.ArgumentParser()
args.add_argument('--desktop',action='store_true',required=True)
args.add_argument('--ready-file',required=True)
args.add_argument('--port',type=int,required=True)
p=args.parse_args()
def record(name,data):
 Path(name+'.txt').write_text(str(data),encoding='utf8')
record("started",os.getpid())
class Handler(BaseHTTPRequestHandler):
 def do_GET(self):
  if self.path=='/':
   record("get",self.headers.get('User-Agent'))
   html=b'<!doctype html><title>Mock</title><script>fetch("/loaded")</script>'
  else:
   if self.path=='/loaded':record("loaded",self.headers.get('User-Agent'))
   html=b'OK'
  self.send_response(200)
  self.send_header("Content-Type","text/html")
  self.send_header("Content-Length",str(len(html)))
  self.end_headers()
  self.wfile.write(html)
 def do_POST(self):
  assert self.path=='/api/shutdown' and self.headers['Content-Type']=='application/json'
  assert json.loads(self.rfile.read(int(self.headers['Content-Length'])))=={}
  record("closing", "yes")
  time.sleep(1.4)
  record("shutdown",self.path)
  self.send_response(200)
  self.send_header("Content-Type","application/json")
  self.end_headers()
  self.wfile.write(b'{"ok": true}')
  self.server.shutdown()
srv=ThreadingHTTPServer(('127.0.0.1',p.port),Handler)
Path(p.ready_file).write_text("http://127.0.0.1:%d/" % srv.server_port,encoding='utf8')
record("ready",p.ready_file)
srv.serve_forever(poll_interval=.02)
record("exit",os.getpid())
'''
def run():
 import runpy
 ensure=runpy.run_path(str(Path(__file__).with_name('test_release_desktop.py')))
 if ensure['existing_instance']():raise RuntimeError("FakeLoc already running, no change made.")
 ensure['runtime_version'](APP)
 desktop=ctypes.windll.user32
 def windows(pid):
  found=[]
  callback=ctypes.WINFUNCTYPE(ctypes.c_bool,ctypes.wintypes.HWND,ctypes.wintypes.LPARAM)
  def visit(h,p):
   owner=ctypes.wintypes.DWORD()
   desktop.GetWindowThreadProcessId(h,ctypes.byref(owner))
   if owner.value==pid:
    title=ctypes.create_unicode_buffer(256)
    desktop.GetWindowTextW(h,title,256)
    if title.value:found.append((h,title.value))
   return True
  desktop.EnumWindows(callback(visit),0)
  return found
 def hidden(exe,env):
  si=subprocess.STARTUPINFO()
  si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
  si.wShowWindow = subprocess.SW_HIDE
  return subprocess.Popen([str(exe)],cwd=exe.parent,env=env,startupinfo=si)
 with tempfile.TemporaryDirectory(prefix='双击 测试 2.1 ') as d:
  root=Path(d)
  shutil.copytree(APP/'python',root/'python')
  shutil.copytree(APP/'app/desktop',root/'app/desktop')
  (root/'app/fakelocd.py').write_text(mock,encoding='utf8')
  for name in ['FakeLoc.exe','FakeLoc.exe.config']:
   shutil.copy2(APP/name,root/name)
  exe=root/'FakeLoc.exe'
  env=dict(os.environ,LOCALAPPDATA=d,TEMP=d,TMP=d,WEBVIEW2_USER_DATA_FOLDER=str(root/"test-wv-profile"))
  desktop_process=hidden(exe,env)
  try:
   for _ in range(200):
    if (root/'loaded.txt').exists() or desktop_process.poll() is not None: break
    time.sleep(.1)
   print("windows",windows(desktop_process.pid))
   print("mock",[p.name for p in root.glob('*.txt')])
   assert (root/'loaded.txt').exists()
   assert desktop_process.poll() is None
   original=(root/'started.txt').read_text(encoding='utf8')
   handle=next(h for h,t in windows(desktop_process.pid) if t=='FakeLoc 2.1')
   h=ctypes.wintypes.HWND(handle)
   desktop.ShowWindow(h,6)
   time.sleep(.35)
   assert not desktop.IsWindowVisible(h)
   duplicate=hidden(exe,env)
   try:assert duplicate.wait(timeout=3)==0
   finally:
    if duplicate.poll() is None: duplicate.terminate()
   assert (root/'started.txt').read_text(encoding='utf8')==original
   for _ in range(30):
    if desktop.IsWindowVisible(h) and not desktop.IsIconic(h):break
    time.sleep(.1)
   assert desktop.IsWindowVisible(h) and not desktop.IsIconic(h)
   assert desktop.SendMessageTimeoutW(h,0x112,0xf060,0,2,3000,None)
   for _ in range(60):
    if (root/'closing.txt').exists():break
    time.sleep(.05)
   if not (root/'closing.txt').exists():
    print('close wait timed out, responsive',desktop.SendMessageTimeoutW(h,0,0,0,2,500,None), 'state',desktop.IsIconic(h),desktop.IsWindowVisible(h))
   assert (root/'closing.txt').exists()
   (root/'loaded.txt').unlink()
   fresh=hidden(exe,env)
   try:
    assert desktop_process.wait(timeout=24)==0
    assert (root/'shutdown.txt').read_text(encoding='utf8')=='/api/shutdown'
    assert (root/'exit.txt').read_text(encoding='utf8')==original
    for _ in range(150):
     if (root/'loaded.txt').exists() or fresh.poll() is not None:break
     time.sleep(.1)
    assert (root/'loaded.txt').exists() and fresh.poll() is None
    assert (root/'started.txt').read_text(encoding='utf8')!=original
    h=next(h for h,t in windows(fresh.pid) if t=='FakeLoc 2.1')
    desktop.PostMessageW(ctypes.wintypes.HWND(h),0x10,0,0)
    assert fresh.wait(timeout=24)==0
    assert not Path((root/'ready.txt').read_text(encoding='utf8')).exists()
    print('PASS hidden duplicate restore and immediate relaunch during slow shutdown')
   finally:
    if fresh.poll() is None:fresh.terminate();fresh.wait(5)
   print("PASS WebView2 navigation + JavaScript + duplicate activation + shutdown + cleanup")
  finally:
   if desktop_process.poll() is None:
    print("remaining",windows(desktop_process.pid))
    desktop_process.terminate()
    desktop_process.wait(5)
   time.sleep(.7)
if __name__=="__main__":run()

