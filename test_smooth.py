"""Sample the reported position and check the motion is continuous (no jumps)."""
import json
import math
import sys
import time
import urllib.request

BASE = "http://127.0.0.1:%s" % (sys.argv[1] if len(sys.argv) > 1 else "8765")


def api(path, payload=None):
    data = None
    headers = {}
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json; charset=utf-8"
    req = urllib.request.Request(BASE + path, data=data, headers=headers)
    with urllib.request.urlopen(req, timeout=40) as r:
        return json.loads(r.read().decode("utf-8"))


def hav(a, b, c, d):
    R = 6371000
    p1, p2 = math.radians(a), math.radians(c)
    dp, dl = p2 - p1, math.radians(d - b)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * R * math.asin(min(1, math.sqrt(h)))


def main():
    pts = [[31.2353, 121.4876], [31.2370, 121.4890], [31.2390, 121.4900], [31.2410, 121.4915]]
    api("/api/action", {"action": "start", "points": pts, "label": "smooth",
                        "loop": True, "mode": "running", "speed_kmh": 12})
    time.sleep(1.5)
    prev = None
    steps = []
    for _ in range(12):
        s = api("/api/state")
        cur = (s["lat"], s["lng"])
        if prev:
            steps.append(hav(prev[0], prev[1], cur[0], cur[1]))
        prev = cur
        time.sleep(0.6)
    api("/api/action", {"action": "stop"})

    steps = [round(x, 2) for x in steps]
    print("step distances (m):", steps)
    if steps:
        avg = sum(steps) / len(steps)
        print("avg %.2f  min %.2f  max %.2f" % (avg, min(steps), max(steps)))
        big = [x for x in steps if x > avg * 3 + 1]
        print("outlier jumps:", big if big else "none")
    return 0


if __name__ == "__main__":
    sys.exit(main())
