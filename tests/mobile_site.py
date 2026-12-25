import companion,sys,os
import asyncio
from types import SimpleNamespace
async def run():
    c=SimpleNamespace(closing=False,mobile=None)
    ips=companion.addresses()
    print("private addresses",len(ips),flush=True)
    companion.addresses=lambda:['127.0.0.1']
    s=await companion.control(c,'mobile',dict(ip='127.0.0.1'))
    assert s['qr'].startswith('data:image/png;base64,')
    print(s['url'],flush=True)
    await asyncio.to_thread(sys.stdin.readline)
    await companion.control(c,'mobile_stop',{})
    assert not c.mobile
asyncio.run(run())

