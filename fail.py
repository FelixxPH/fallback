import json
import os
import sys
import urllib.error
import urllib.request

CF_URL = f"https://api.cloudflare.com/client/v4/zones/{os.environ['CF_ZONE_ID']}/dns_records/{os.environ['CF_RECORD_ID']}"
HEADERS = {
    "Authorization": f"Bearer {os.environ['CF_API_TOKEN']}",
    "Content-Type": "application/json",
}

def cf(method="GET", body=None):
    data = json.dumps(body).encode() if body else None
    req = urllib.request.Request(CF_URL, data=data, headers=HEADERS, method=method)
    with urllib.request.urlopen(req, timeout=10) as r:
        res = json.loads(r.read())
    if not res.get("success"):
        sys.exit(f"cf api error: {res}")
    return res["result"]

def is_up(url):
    for _ in range(2):
        try:
            with urllib.request.urlopen(url, timeout=8) as r:
                return r.status < 500
        except urllib.error.HTTPError as e:
            if e.code < 500:
                return True
        except (urllib.error.URLError, TimeoutError):
            pass
    return False

up = is_up(os.environ["HEALTHCHECK_URL"])
rtype = os.environ.get("PRIMARY_TYPE", "CNAME") if up else "CNAME"
target = os.environ["PRIMARY_CONTENT"] if up else os.environ["PAGES_TARGET"]

if cf()["content"] != target:
    cf("PATCH", {
        "type": rtype,
        "name": os.environ["DOMAIN_NAME"],
        "content": target,
        "ttl": 60,
        "proxied": True,
    })
    print(f"switched -> {target}")
else:
    print("up" if up else "down")