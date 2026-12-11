import json
import sys

import httpx

BASE = "http://127.0.0.1:8000"
journey = sys.argv[1]


def show(label, r):
    print(label, r.status_code, json.dumps(r.json()))


def set_rate(name, rate):
    httpx.post(f"{BASE}/admin/stage-provider/{name}", params={"failure_rate": rate})


try:
    # break both LIVENESS providers completely
    set_rate("live-A", 1.0)
    set_rate("live-B", 1.0)
    show("1) run with LIVENESS broken:", httpx.post(f"{BASE}/journey/{journey}", timeout=30))
    show("2) status:", httpx.get(f"{BASE}/journey/{journey}"))
finally:
    set_rate("live-A", 0.2)
    set_rate("live-B", 0.05)

show("3) run again after the fix:", httpx.post(f"{BASE}/journey/{journey}", timeout=30))
