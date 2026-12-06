"""One-off connectivity test: establish tunnel, mount DDI if needed, set a point."""
import asyncio
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "libs"))
for sub in ("win32", "win32/lib", "win32comext"):
    p = os.path.join(ROOT, "libs", sub)
    if os.path.isdir(p):
        sys.path.insert(0, p)
dll = os.path.join(ROOT, "libs", "pywin32_system32")
if os.path.isdir(dll):
    os.add_dll_directory(dll)
    os.environ["PATH"] = dll + os.pathsep + os.environ.get("PATH", "")
home = os.path.join(ROOT, "home")
os.makedirs(home, exist_ok=True)
os.environ["USERPROFILE"] = home
os.environ["HOME"] = home

import fakeloc_engine as eng


async def main():
    loc = eng.Locator()
    print("connecting...", flush=True)
    await loc.connect()
    print("connected:", loc.connected, "| err:", loc.last_error, flush=True)
    await loc.set(31.239703, 121.4903)
    print("set ok", flush=True)
    await asyncio.sleep(2)
    await loc.clear()
    await loc.close()
    print("done", flush=True)


if __name__ == "__main__":
    asyncio.run(main())
