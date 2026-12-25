"""Use the actual ZIPs for a side-by-side installation in a temporary profile. No launcher is executed."""
from pathlib import Path
import tempfile,sys,os,zipfile
import versions
with tempfile.TemporaryDirectory(prefix='FakeLoc 版本测试 ') as d:
    os.environ['LOCALAPPDATA']=d
    assert versions.releases_dir().resolve().is_relative_to(Path(d).resolve())
    for payload in sys.argv[1:]:
        path=Path(payload)
        info=versions.inspect_zip(path)
        print("verified",info['version'],info['sha256'],flush=True)
        folder=versions.install(path,info["sha256"])
        install=versions.releases_dir()/folder
        assert (install/"Start.cmd").is_file()
        assert (install/"python/python.exe").is_file()
        with zipfile.ZipFile(path) as z:
            for n in ['app/fakelocd.py','python/python.exe','app/static/index.html','Start.cmd']:
                assert (install/n).read_bytes()==z.read(n)
            if info['version']=='2.1.1':
                assert (install/"FakeLoc.exe").read_bytes()==z.read('FakeLoc.exe')
        assert folder in versions.registered()
        print('PASS portable side-by-side',info['version'],flush=True)
    assert len(versions.registered())==len(sys.argv)-1

