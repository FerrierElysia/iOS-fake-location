from pathlib import Path
import os, sys, tempfile, shutil, time, subprocess, runpy
tests=Path(__file__).resolve().parent
app=tests.parent/'product'
csc=Path(os.environ['SystemRoot'])/'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
legacy='--legacy' in sys.argv
assert __debug__
with tempfile.TemporaryDirectory(prefix='FakeLoc Tray 测试 ') as d:
    root=Path(d)
    shutil.copytree(app/'python',root/'python')
    shutil.copytree(app/'app/desktop',root/'app/desktop')
    (root/'app/fakelocd.py').write_text(runpy.run_path(str(tests/'test_desktop.py'))['mock'],encoding='utf8')
    for name in ('FakeLoc.exe','FakeLoc.exe.config'):
        shutil.copy2(app/name,root/name)
    shutil.copy2(app/'FakeLoc.exe.config',root/'Harness.exe.config')
    subprocess.run([str(csc),'/nologo','/codepage:65001','/platform:x64','/out:Harness.exe','/r:System.Windows.Forms.dll','/r:System.Drawing.dll',str(tests/'TrayIntegration.cs')],cwd=d,check=True)
    env=dict(os.environ,LOCALAPPDATA=d,TEMP=d,TMP=d,WEBVIEW2_USER_DATA_FOLDER=str(root/'test-wv-profile'))
    result=0
    for opts in ([['--legacy']] if legacy else [[],['--tray-exit']]):
        for file in ('loaded.txt','shutdown.txt','exit.txt','started.txt'):
            (root/file).unlink(missing_ok=True)
        r=subprocess.run([str(root/'Harness.exe')]+opts,env=env,cwd=d,timeout=53,creationflags=subprocess.CREATE_NO_WINDOW,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        print(r.stdout.decode("utf-8","replace"),flush=True)
        result+=r.returncode
        time.sleep(.8)
    sys.exit(result)

