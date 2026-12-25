"""Re-extract the deliverable in an isolated folder and run package smoke checks."""
import tempfile,zipfile,subprocess,os
from pathlib import Path
with zipfile.ZipFile('release/FakeLoc-3.0.0-beta8-USB-Win64.zip') as kit:
    assert all('\\' not in n and '..' not in n and n.startswith('FakeLoc-USB/') for n in kit.namelist())
    assert not any(n.lower().endswith(('.pair','.p12','.mobileprovision','.mobiledevicepairing','.pyc','.request')) or '.pymobiledevice3/' in n for n in kit.namelist())
    assert kit.read('FakeLoc-USB/app/first.py')==Path('Setup/first.py').read_bytes()
    with tempfile.TemporaryDirectory(prefix='FakeLoc USB ',dir=Path('build').resolve()) as d:
        kit.extractall(d)
        root=Path(d)/'FakeLoc-USB'
        exe=root/'python/python.exe'
        for cmd in [['app/first.py','--self-test'],[Path('tests/setup.py').resolve()]]:
            subprocess.run([exe,'-B','-X','utf8',*cmd],check=True,cwd=root)
    print('PASS clean Windows extraction and startup',len(kit.namelist()),'files')

