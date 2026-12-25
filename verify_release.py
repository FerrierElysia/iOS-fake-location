"""Execute against a clean extraction, not the build tree. Run under a Windows x64 Python 3.12."""
from pathlib import Path
import os,sys,time,subprocess,hashlib,tempfile,zipfile,shutil,re,json,concurrent.futures
base=Path(__file__).resolve().parent
src=base/'release/fakeloc-portable-v2.1.1.zip'
old=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else None
logs=base/'verification'
logs.mkdir(exist_ok=True)
digest=hashlib.sha256(src.read_bytes()).hexdigest()
assert digest==Path(str(src)+'.sha256').read_text('ascii').split()[0]
print('SHA256',digest,flush=True)
if not __debug__:raise RuntimeError("Run with assertions enabled")
(logs/'status.json').write_text(json.dumps({'sha256':digest,'complete':False}),encoding='utf8')
result={}
with tempfile.TemporaryDirectory(prefix="复测 2.1 ",dir=base) as tmp:
    tmp=Path(tmp)
    prod=tmp/'product'
    with zipfile.ZipFile(src) as z:
        assert z.testzip()==None
        assert not any('__pycache__' in n or n.endswith('.pyc') for n in z.namelist())
        z.extractall(prod)
        assert all((prod/n).is_file() for n in z.namelist() if not n.endswith('/'))
    shutil.copytree(base/'tests',tmp/'tests')
    env=dict(os.environ,LOCALAPPDATA=str(tmp/'profile'),PYTHONUTF8="1",PYTHONDONTWRITEBYTECODE="1",QA_SHOTS="1")
    Path(env["LOCALAPPDATA"]).mkdir()
    py=[str(prod/'python/python.exe'),'-B','-X','utf8']
    def run(name,cmd):
        print('RUN',name,flush=True)
        sub=subprocess.run(cmd,cwd=tmp,capture_output=True,timeout=150,env=env)
        txt=(sub.stdout+sub.stderr).decode('utf8','replace').replace(str(tmp),'[test-dir]').replace(os.environ['USERPROFILE'],'[user]')
        (logs/(name+'.txt')).write_text(txt.replace('\r\n','\n'),encoding='utf-8')
        if sub.returncode:
            print(name,'FAILED',txt[-1300:],flush=True)
            result[name]=False
            return
        rows=re.findall(r'Ran (\d+) tests|PASS TOTAL (\d+)',txt)
        result[name]=int(''.join(rows[-1])) if rows else True
        print(name,'OK',result[name],flush=True)
    def desk():
        run('test_desktop',py+['tests/test_desktop.py'])
        run('test_tray',py+['tests/test_tray.py'])
        run('test_release_desktop',py+['tests/test_release_desktop.py','product'])
    def unit():
        for name in ['test_engine','test_routes','test_controller','test_cli']:
            run(name,py+['tests/'+name+'.py'])
        run('test_real_versions',py+['tests/test_real_versions.py']+([str(old)] if old else [])+[str(src)])
    def web():
        run('panel',['node','tests/panel.cjs','product'])
        run('map_modes',['node','tests/map_modes.cjs','product'])
        run('mobile',['node','tests/mobile.cjs'])
        for name in ['desktop','phone','main','library','w1366','w390','playing']:
            p=tmp/(name+'.png')
            if p.exists():shutil.copy2(p,logs/p.name)
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        futures=[pool.submit(f) for f in [unit,web,desk]]
        for fut in futures:fut.result()
print(result)
assert len(result)==11 and all(result.values()),result
for suite,count in {'test_engine':22,'test_routes':17,'test_controller':37,'test_cli':17,'panel':44}.items():
    assert type(result[suite]) is int and result[suite]>=count,(suite,result[suite])
(logs/'status.json').write_text(json.dumps({'sha256':digest,'complete':True,'results':result},indent=2),encoding='utf8')
