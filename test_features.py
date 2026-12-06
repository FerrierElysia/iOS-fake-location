"""Checks the motion modes and route management endpoints (bundled Python)."""
import json
import sys
import time
import urllib.parse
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


def main():
    st = api("/api/state")
    print("connected:", st["connected"], "| err:", st.get("error"))
    if not st["connected"]:
        return 1

    pts = [[31.2353, 121.4876], [31.2370, 121.4890], [31.2390, 121.4900], [31.2410, 121.4915]]

    print("\n-- running mode --")
    r = api("/api/action", {"action": "mode", "mode": "running"})
    print("mode ->", r.get("mode"), "default speed:", r.get("speed_kmh"))
    r = api("/api/action", {"action": "start", "points": pts, "label": "run",
                            "loop": True, "mode": "running", "speed_kmh": 10})
    print("start -> playing:", r.get("playing"), "total:", r.get("total_m"))
    samples = []
    for _ in range(4):
        time.sleep(1.2)
        s = api("/api/state")
        m = s.get("motion") or {}
        samples.append(m.get("speed_kmh"))
        print("  t=%4.1fs  v=%5.2f km/h  cadence=%3s  pace=%5.2f min/km  dist=%6.1f m" % (
            m.get("speed_kmh") and time.time() % 100 or 0, m.get("speed_kmh", 0),
            m.get("cadence"), m.get("pace", 0), s.get("distance_m", 0)))
    spread = (max(samples) - min(samples)) if samples else 0
    print("  speed variation over samples: %.2f km/h" % spread)

    print("\n-- cycling mode --")
    r = api("/api/action", {"action": "start", "points": pts, "label": "bike",
                            "loop": True, "mode": "cycling", "speed_kmh": 20})
    time.sleep(1.5)
    s = api("/api/state")
    print("  mode:", s["mode"], "v:", s["motion"]["speed_kmh"], "cadence:", s["motion"]["cadence"])

    print("\n-- driving mode --")
    r = api("/api/action", {"action": "start", "points": pts, "label": "car",
                            "loop": True, "mode": "driving", "speed_kmh": 50})
    time.sleep(1.5)
    s = api("/api/state")
    print("  mode:", s["mode"], "v:", s["motion"]["speed_kmh"])
    api("/api/action", {"action": "stop"})

    print("\n-- route management --")
    r = api("/api/action", {"action": "save", "name": "临时测试", "points": pts, "loop": True})
    name = r.get("saved")
    print("saved:", name)
    r = api("/api/action", {"action": "rename", "name": name, "new_name": "改名后的路线"})
    print("renamed ->", r.get("renamed"))
    r2 = api("/api/action", {"action": "delete", "name": r.get("renamed")})
    print("deleted ->", r2.get("deleted"))
    print("routes left:", api("/api/state")["routes"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
