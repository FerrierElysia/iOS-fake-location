"""Use the unchanged Windows version as the importer. Pass its product/app folder."""
import sys,zipfile,json
from pathlib import Path
app=Path(sys.argv[1]).resolve()
sys.path[:0]=[str(app),str(app/'libs')]
from routes_store import decode_route
b=Path('build')
a=decode_route((b/'loop.json').read_bytes(),'json','mobile')
g=decode_route((b/'loop.gpx').read_bytes(),'gpx','mobile')
assert a[1] is True and g[1] is True
assert len(a[2])==len(g[2])==8
assert max(abs(x-y) for p,q in zip(a[2],g[2]) for x,y in zip(p,q))<1e-10
with zipfile.ZipFile(b/'export.zip') as z:
    assert not z.testzip()
    for name in z.namelist():
        data=z.read(name)
        parsed=decode_route(data,'json','mobile')
        assert parsed[1] and len(parsed[2])>4
print("PASS 2.1.1 route parser roundtrip: coordinates, loop, GPX, JSON and ZIP")

