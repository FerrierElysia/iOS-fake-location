"""Exercise the local control API end to end (run with the bundled Python)."""
import json
import sys
import time
import urllib.request

BASE = "http://127.0.0.1:%s" % (sys.argv[1] if len(sys.argv) > 1 else "8766")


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

    r = api("/api/action", {"action": "set", "lat": 31.2353, "lng": 121.4876})
    print("set ->", r.get("lat"), r.get("lng"), "| err:", r.get("error"))

    pts = [[31.2353, 121.4876], [31.2370, 121.4890], [31.2390, 121.4900], [31.2410, 121.4915]]
    r = api("/api/action", {"action": "start", "points": pts, "label": "test",
                            "loop": True, "speed_kmh": 30})
    print("start -> playing:", r.get("playing"), "total:", r.get("total_m"), "| err:", r.get("error"))

    time.sleep(4)
    st = api("/api/state")
    print("t+4s -> lat:", round(st["lat"], 5) if st.get("lat") else None,
          "lng:", round(st["lng"], 5) if st.get("lng") else None,
          "dist:", st["distance_m"], "progress:", st["progress"], "| err:", st.get("error"))

    r = api("/api/action", {"action": "stop"})
    print("stop -> playing:", r.get("playing"))


if __name__ == "__main__":
    main()
