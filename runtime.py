"""Populate the original 2.1.1 runtime dependencies without overwriting edited source."""
import hashlib,sys,zipfile
from pathlib import Path
base=Path(__file__).resolve().parent/'product'
archive=Path(sys.argv[1]) if len(sys.argv)>1 else Path('fakeloc-portable-v2.1.1.zip')
if hashlib.sha256(archive.read_bytes()).hexdigest()!='d6efdec2844eee28900d3ef8aeddd403d72967a4b04d8fbd7d620162fb3d2c03':
    raise SystemExit('Expected the original v2.1.1 portable ZIP. Check its SHA256.')
with zipfile.ZipFile(archive) as z:
    out=[]
    for n in z.namelist():
        if not (n.startswith(('python/','app/home/','app/libs/','app/segno/')) or n.startswith('app/desktop/') and n.endswith('.dll')):
            continue
        if n.endswith('/'):continue
        dst=base/n
        if not dst.resolve().is_relative_to(base.resolve()):raise SystemExit('Unexpected path')
        if dst.exists():
            if dst.read_bytes()!=z.read(n):raise SystemExit('Refusing to overwrite '+n)
        else:out.append((dst,n))
    for dst,n in out:
        dst.parent.mkdir(exist_ok=True,parents=True)
        with dst.open('xb') as f:f.write(z.read(n))
print('Runtime files restored:',len(out))
