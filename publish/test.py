from pack import *
import sys,tempfile,subprocess,hashlib,base64
from pypdf import PdfReader
from PIL import Image
from manual import URL
sys.path.insert(0,'build/qr-test')
import zxingcpp
for line in (DEST/'SHA256SUMS.txt').read_text('ascii').splitlines():
    h,name=line.split('  ',1)
    assert sha((DEST/name).read_bytes())==h
r=PdfReader(PDF)
assert len(r.pages)==7
links={a.get_object().get('/A',{}).get('/URI') for p in r.pages for a in p.get('/Annots',[])}
assert set(URL.values())<=links,links
assert all(k in ''.join(p.extract_text() for p in r.pages) for k in ('下载与配置手册','生成确认码','FakeLoc5.conf','90 秒断连','恢复原位','Check.cmd','30008'))
subprocess.run(['pdftoppm','-scale-to','1754','-png','-f','2','-l','2',str(PDF),'tmp/pdfs/qr'],check=True)
assert {x.text for x in zxingcpp.read_barcodes(Image.open("tmp/pdfs/qr-2.png"))}=={URL['wg'],URL['awg']}
print('PASS PDF text, links, count and decoded QR codes')
with tempfile.TemporaryDirectory(prefix='新版 下载 ',dir=TEMP.resolve()) as t:
    with zipfile.ZipFile(PACK) as z:
        names=z.namelist()
        assert len(names)==len(set(n.casefold() for n in names)) and all(n.startswith(ROOT+'/') and '..' not in n and '\\' not in n for n in names)
        for name in names:
            assert '.pymobiledevice3' not in name and 'credentials.json' not in name and not name.endswith(('pair','request','direct_url.json'))
            data=z.read(name)
            assert not re.search(rb'-----BEGIN [A-Z ]*PRIVATE KEY-----\s+[A-Za-z0-9+/]{35}',data),name
        z.extractall(t)
        print('PASS archive layout and local path checks',len(names), max(map(len,names)))
    directory=Path(t)/ROOT
    assert (directory/'01-iPhone'/APP).read_bytes()==(S/APP).read_bytes()
    assert (directory/'00-下载与配置手册.pdf').read_bytes()==PDF.read_bytes()
    wd=directory/USB
    assert (wd/'app/first.py').read_bytes()==Path('Setup/first.py').read_bytes()
    def verify(code):
        app=subprocess.run([os.environ['ComSpec'],'/d','/c','Check.cmd','--no-pause'],cwd=wd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=105)
        msg=app.stdout.decode('utf-8','replace')
        print(app.returncode,msg[:290])
        assert app.returncode==code,(msg,code)
        return msg
    assert '校验通过' in verify(0)
    subprocess.run([wd/'python/python.exe','-B','-X','utf8',Path('tests/setup.py').resolve()],check=True,cwd=wd)
    (directory/'03-Map-Preview.html').write_text('damage test in ephemeral unpacking directory',encoding='ascii')
    assert '03-Map-Preview.html' in verify(1)
print('PASS exact IPA, clean install check, simulated setup and damaged file handling')
