from pathlib import Path
import hashlib,os,subprocess,tempfile,sys,shutil
root=Path(__file__).resolve().parents[1]
target=root/'release/FakeLoc-Setup-2.1.1-x64.exe'
bundle=root/'release/fakeloc-portable-v2.1.1.zip'
csc=Path(os.environ['WINDIR'])/'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
with tempfile.TemporaryDirectory() as tmp:
    source=Path(tmp)/'Setup.cs'
    source.write_text((root/'installer/Setup.cs').read_text('utf8').replace('@@DIGEST@@',hashlib.sha256(bundle.read_bytes()).hexdigest()),encoding='utf-8-sig')
    manifest=Path(tmp)/'installer.manifest'
    manifest.write_text((root/'product/app/desktop/FakeLoc.manifest').read_text('utf8').replace('name="FakeLoc"','name="FakeLoc.Setup"'),'utf8')
    subprocess.run([str(csc),'/nologo','/win32manifest:'+str(manifest),'/target:winexe','/platform:x64','/optimize+','/out:'+str(target),'/resource:'+str(bundle)+',Portable.zip','/win32icon:'+str(root/'product/app/desktop/FakeLoc.ico'),'/reference:System.IO.Compression.dll','/reference:System.Windows.Forms.dll','/reference:System.Drawing.dll','/reference:Microsoft.CSharp.dll',str(source)],check=True)
    check=Path(tmp)/'Verify.exe'
    subprocess.run([str(csc),'/nologo','/codepage:65001','/win32manifest:'+str(manifest),'/platform:x64','/out:'+str(check),'/r:System.Windows.Forms.dll','/r:System.Drawing.dll','/r:Microsoft.CSharp.dll',str(root/'installer/Verify.cs')],check=True)
    logs=root/'verification'
    logs.mkdir(exist_ok=True)
    old=root.parent/'FakeLoc-2.1/product/FakeLoc.exe'
    env=dict(os.environ,TEMP=tmp,TMP=tmp)
    test=subprocess.run([str(check),str(target),tmp,str(logs/'setup.png'),str(old) if old.is_file() else ''],cwd=tmp,env=env,timeout=120,capture_output=True)
    msg=(test.stdout+test.stderr).decode('utf8','replace').replace(tmp,'[temp]')
    print(msg,flush=True)
    test.check_returncode()
    installed=Path(tmp)/'自选 位置/位置 A'
    entries=[p for p in installed.rglob('*') if p.is_file()]
    assert len(entries)>4000
    for f in entries:assert f.read_bytes()==(root/'product'/f.relative_to(installed)).read_bytes(),f
    line=f"PASS installed {len(entries)} files in Unicode path. Desktop .lnk created and resolved."
    print(line)
    if '--launch-test' in sys.argv:
        live=subprocess.run([str(root/'product/python/python.exe'),'-B','-X','utf8',str(root/'tests/test_shortcut.py'),str(installed),str(Path(tmp)/'桌面/FakeLoc 2.1.lnk')],timeout=85,env=env,capture_output=True)
        event=(live.stdout+live.stderr).decode('utf8','replace').replace(tmp,'[temp]')
        print(event,flush=True)
        live.check_returncode()
        msg+=event
    (logs/'installer.txt').write_text(msg.replace('\r\n','\n')+line+'\n',encoding='utf8')
target.with_suffix('.exe.sha256').write_text(hashlib.sha256(target.read_bytes()).hexdigest()+'  '+target.name+'\n',encoding='ascii')

