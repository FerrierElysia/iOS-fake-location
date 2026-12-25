from pathlib import Path
import hashlib,json,zipfile,re
B=Path(__file__).resolve().parent
dest=B/'release'
app=dest/'fakeloc-portable-v2.1.1.zip'
setup=dest/'FakeLoc-Setup-2.1.1-x64.exe'
web=dest/'FakeLoc-Mobile-2.1.1.zip'
qa=dest/'FakeLoc-2.1.1-QA.zip'
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def line(p):return digest(p)+'  '+p.name+'\n'
for file in (app,setup,web):
    assert Path(str(file)+'.sha256').read_text('ascii')==line(file)
with zipfile.ZipFile(app) as z:
    assert z.testzip()==None
    assert json.loads(z.read('app/release.json'))['version']=='2.1.1'
    for i in z.infolist():
        if not i.is_dir():assert z.read(i)==(B/'product'/i.filename).read_bytes()
    assert sum(not i.is_dir() for i in z.infolist())==4545
with zipfile.ZipFile(web) as z:
    assert z.testzip()==None
assert app.read_bytes() in setup.read_bytes()
t=json.loads((B/'verification/status.json').read_text('utf-8'))
assert t['complete'] and len(t['results'])==11 and all(t['results'].values()) and t['sha256']==digest(app)
log=(B/'verification/installer.txt').read_text('utf-8')
assert "PASS installed 4545" in log and log.count("PASS shell shortcut recovery")==3
files=[B/n for n in ('README.md','package.py','verify_release.py','guide.txt','finalize.py','release/升级与验收说明.md')]
for p in (app,setup,web):files.append(Path(str(p)+'.sha256'))
for folder,extensions in [('installer',('.cs','.py')),('verification',('.json','.png','.txt')),('tests',('.py','.cs','.cjs'))]:
    files.extend(sorted(p for p in (B/folder).iterdir() if p.suffix in extensions))
with zipfile.ZipFile(qa,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=7) as z:
    for f in files:
        if f.suffix!='.png':
            assert not re.search(r'[A-Z]:\\Users\\[^\\\n]+\\',f.read_text('utf-8'),re.I),f
        z.write(f,f.relative_to(B).as_posix())
with zipfile.ZipFile(qa) as z:assert z.testzip()==None
Path(str(qa)+'.sha256').write_text(line(qa),'ascii')
manifest=''.join(line(p) for p in [setup,app,web,qa])
(dest/'SHA256SUMS.txt').write_text(manifest,'ascii')
print('Verified installation bundle bytes, extracted files, checksums, QA and web ZIPs')
print(manifest)

