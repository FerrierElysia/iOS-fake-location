"""Exercise Windows shell activation of the real installer-produced .lnk using only a temporary profile."""
import sys, ctypes as ct, os, subprocess, socket, time, runpy, tempfile
from ctypes import wintypes as w
from pathlib import Path
probe=runpy.run_path(str(Path(__file__).with_name('test_release_desktop.py')))
root=Path(sys.argv[1]).resolve()
link=Path(sys.argv[2]).resolve()
assert link.is_file() and not probe['existing_instance']()
win=ct.windll.user32
def wait(check, seconds=8):
    limit=time.monotonic()+seconds
    while time.monotonic()<limit:
        if check():return
        time.sleep(.08)
    raise TimeoutError('window did not reach expected state')
with tempfile.TemporaryDirectory() as d, socket.socket() as s:
    s.bind(('127.0.0.1',0))
    unavailable='127.0.0.1:%d'%s.getsockname()[1]
    os.environ.update(TEMP=d,TMP=d,LOCALAPPDATA=d,USBMUXD_SOCKET_ADDRESS=unavailable,PYMOBILEDEVICE3_USBMUX=unavailable,WEBVIEW2_USER_DATA_FOLDER=os.path.join(d,'test-profile'),PYTHONDONTWRITEBYTECODE='1')
    si=subprocess.STARTUPINFO()
    si.dwFlags|=subprocess.STARTF_USESHOWWINDOW
    si.wShowWindow=subprocess.SW_HIDE
    proc=subprocess.Popen([str(root/'FakeLoc.exe')],cwd=root,startupinfo=si)
    try:
        h=w.HWND(probe['embedded_window'](proc))
        time.sleep(3)
        for j in range(3):
            if j==1:win.ShowWindow(h,3)
            if j==2:
                win.ShowWindow(h,9)
                win.SendMessageTimeoutW(h,0x112,0xf020,0,2,2500,None)
            else:win.ShowWindow(h,6)
            wait(lambda:not win.IsWindowVisible(h))
            os.startfile(str(link))
            wait(lambda:win.IsWindowVisible(h) and not win.IsIconic(h))
            time.sleep(.65)
            rect=w.RECT()
            assert win.GetWindowRect(h,ct.byref(rect)) and rect.right>0 and rect.bottom>0
            assert win.IsWindowVisible(h) and not win.IsIconic(h)
            assert bool(win.IsZoomed(h))==(j==1)
            assert probe['window_for'](proc.pid)==h.value and proc.poll() is None
            print('PASS shell shortcut recovery',j+1,'same window, visible, maximized',bool(win.IsZoomed(h)))
        assert win.SendMessageTimeoutW(h,0x112,0xf060,0,2,3000,None)
        assert proc.wait(timeout=26)==0
        assert not probe['existing_instance']()
        print('PASS custom installation desktop exit and mutex release')
    finally:
        if proc.poll() is None:
            proc.terminate()
            proc.wait(6)
        time.sleep(1)

