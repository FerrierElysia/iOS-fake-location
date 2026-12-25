from pathlib import Path
import shutil,sys,zipfile
old=Path(sys.argv[1] if len(sys.argv)>1 else '../../FakeLoc-2.1.1/product')
b=Path('build/USB')
Path('release').mkdir(exist_ok=True)
b.mkdir(parents=True,exist_ok=True)
for name in ['python','app/libs','app/home/.pymobiledevice3/Xcode_iOS_DDI_Personalized']:
    dst=b/('app/DDI' if 'DDI' in name else name)
    if not dst.exists():shutil.copytree(old/name,dst,ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
shutil.copy('Setup/first.py',b/'app')
(b/'Start.cmd').write_text(Path('Setup/Start.cmd').read_text())
if '--zip' in sys.argv:
    with zipfile.ZipFile('release/FakeLoc-3.0.0-beta8-USB-Win64.zip','w',compression=zipfile.ZIP_DEFLATED,compresslevel=5) as z:
        for f in b.rglob('*'):
            if f.is_file() and f.suffix!='.pyc':z.write(f,'FakeLoc-USB/'+f.relative_to(b).as_posix())
        z.write('Guide.md','FakeLoc-USB/Guide.md')
        guide=Path('release/FakeLoc-3-iPhone-Guide.html')
        if guide.exists():z.write(guide,'FakeLoc-USB/Guide.html')

