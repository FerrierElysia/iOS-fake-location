"""Fetch wheels from PyPI with real wheel-tag matching, then extract to ./libs.

pip's own install path is blocked in this sandbox (it cannot create its temp
.metadata files), so this script resolves and unpacks wheels itself.

Unlike a naive "newest wheel" pick, it filters candidates by the interpreter's
supported tags (sys_tags) and by each requirement's version specifier, which
matters for packages like qh3 (needs <2) and psutil/pycryptodome (abi3 wheels).
"""
import json
import time
import os
import re
import sys
import urllib.request
import zipfile

ROOT = os.path.dirname(os.path.abspath(__file__))
WHEELS = os.path.join(ROOT, "wheels")
LIBS = os.path.join(ROOT, "libs")
os.makedirs(WHEELS, exist_ok=True)

SITE = os.path.join(
    r"C:\Users\0\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python",
    "Lib", "site-packages")
sys.path.insert(0, SITE)
from pip._vendor.packaging.requirements import Requirement  # noqa: E402
from pip._vendor.packaging.markers import default_environment  # noqa: E402
from pip._vendor.packaging.specifiers import SpecifierSet  # noqa: E402
from pip._vendor.packaging.tags import sys_tags  # noqa: E402
from pip._vendor.packaging.utils import parse_wheel_filename  # noqa: E402
from pip._vendor.packaging.version import InvalidVersion, Version  # noqa: E402

TAG_LIST = list(sys_tags())
TAG_INDEX = {t: i for i, t in enumerate(TAG_LIST)}
TAG_SET = set(TAG_LIST)
ENV = default_environment()

# Dependency name (normalised) -> version specifier that overrides whatever the
# parent package asks for. Keep this list short and documented.
PINS = {
    # 4.x Windows builds ship a _cpuid_c.pyd that cannot initialise on CPython
    # 3.12 (the loader pops a "bad image" dialog). 3.23.0 verified working.
    "pycryptodome": "<4",
}


def http_get(url, timeout=180):
    last = None
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "pip/26"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except Exception as e:  # transient resets are common on this link
            last = e
            time.sleep(1.5 * (attempt + 1))
    raise last


def project(name):
    return json.loads(http_get("https://pypi.org/pypi/%s/json" % name))


def wheel_priority(filename):
    """Lower is better: index of the most specific compatible tag."""
    try:
        _, _, _, tags = parse_wheel_filename(filename)
    except Exception:
        return None
    best = min((TAG_INDEX[t] for t in tags if t in TAG_INDEX), default=None)
    return best


def pick_file(files, spec):
    """Choose the best compatible wheel for one release."""
    cands = []
    for f in files:
        if f["packagetype"] != "bdist_wheel":
            continue
        if spec and not spec.contains(_ver_of(f["filename"]), prereleases=True):
            continue
        prio = wheel_priority(f["filename"])
        if prio is None:
            continue
        cands.append((prio, f["filename"], f))
    if not cands:
        return None
    cands.sort(key=lambda c: (c[0], c[1]))
    return cands[0][2]


def _ver_of(filename):
    try:
        parsed = parse_wheel_filename(filename)[1]
        return parsed if isinstance(parsed, Version) else Version(parsed)
    except Exception:
        return Version("0")


def resolve(name, spec_text=""):
    """Newest release of `name` matching `spec_text` that has a usable wheel."""
    spec = SpecifierSet(spec_text or "")
    info = project(name)
    releases = info["releases"]
    order = []
    for v in releases:
        try:
            order.append((Version(v), v))
        except InvalidVersion:
            continue
    order.sort(reverse=True)
    for ver, raw in order:
        if ver.is_prerelease:
            continue
        if spec and not spec.contains(ver, prereleases=True):
            continue
        f = pick_file(releases[raw], spec)
        if f:
            return ver, f
    return None, None


def deps_of(zip_path):
    out = []
    with zipfile.ZipFile(zip_path) as z:
        meta = [n for n in z.namelist() if n.endswith(".dist-info/METADATA")]
        if not meta:
            return out
        text = z.read(meta[0]).decode("utf-8", "replace")
    for line in text.splitlines():
        if not line.startswith("Requires-Dist:"):
            continue
        raw = line.split(":", 1)[1].strip()
        try:
            req = Requirement(raw)
        except Exception:
            continue
        if req.marker is not None:
            try:
                if not req.marker.evaluate(ENV):
                    continue
            except Exception:
                continue
        out.append((req.name, str(req.specifier)))
    return out


def main():
    roots = sys.argv[1:] or ["pymobiledevice3"]
    queue = [(n, "") for n in roots]
    seen = {}
    selected = []
    failed = []
    while queue:
        name, spec = queue.pop(0)
        key = re.sub(r"[-_.]+", "-", name).lower()
        if key in seen:
            continue
        # Hard pins: version 4.x of pycryptodome ships Windows binaries whose
        # _cpuid_c.pyd fails to initialise on CPython 3.12 (Windows shows a
        # "bad image" dialog). 3.x works, so stay on it.
        spec = PINS.get(key, spec)
        ver, f = resolve(name, spec)
        if not f:
            failed.append((name, spec))
            continue
        seen[key] = ver
        dest = os.path.join(WHEELS, f["filename"])
        selected.append(dest)
        if not os.path.exists(dest) or os.path.getsize(dest) != f["size"]:
            data = http_get(f["url"])
            with open(dest, "wb") as fh:
                fh.write(data)
            print("got  %-40s %s" % (f["filename"], len(data)))
        else:
            print("have %-40s" % f["filename"])
        for dname, dspec in deps_of(dest):
            queue.append((dname, dspec))

    print("\nresolved %d projects" % len(seen))
    if failed:
        print("NO WHEEL FOR:", failed)

    # rebuild libs from scratch so a bad earlier pick cannot survive
    import shutil
    shutil.rmtree(LIBS, ignore_errors=True)
    os.makedirs(LIBS, exist_ok=True)
    n = 0
    for path in selected:
        name = os.path.basename(path)
        try:
            with zipfile.ZipFile(path) as z:
                z.extractall(LIBS)
            n += 1
        except Exception as e:
            print("extract failed", name, e)
    print("extracted %d wheels" % n)
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())

