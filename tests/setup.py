import asyncio,sys,plistlib
from first import AppPair,SetupError,transfer,developer_image
import first
class FakeUSB:
    def __init__(self):self.files={'/Documents/FakeLoc.request':b'004233'}
    async def get_file_contents(self,p):return self.files[p]
    async def set_file_contents(self,p,b):self.files[p]=b
    async def rename(self,p,q): self.files[q]=self.files.pop(p)
    async def listdir(self,p):return [n.split('/')[-1] for n in self.files]
    async def rm_single(self,p,force):self.files.pop(p,None)

async def main():
    h=FakeUSB(); issued=[]
    async def fake(dev):
        issued.append(dev)
        return b'MOCK'
    first.issue=fake
    for code in ('','2','001300','zzzzzz'):
        try:await transfer('test',h,code,b'DDI')
        except SetupError:pass
        else:raise AssertionError()
    assert not issued
    await transfer('test',h,'004233',b'DDI')
    try:await transfer('test',h,'004233',b'DDI')
    except SetupError:pass
    else:raise AssertionError()
    assert len(issued)==1
    assert plistlib.loads(h.files['/Documents/FakeLoc.pair'])==dict(code='004233',record=b'MOCK')
    assert '/Documents/FakeLoc.pair.part' not in h.files
    assert plistlib.loads(developer_image(777))['chip']==777
    print('PASS USB matching, cancellation, duplicate prevention, config payload, bundled image digests')
asyncio.run(main())
