import json
import os
import sys
import urllib.error
import urllib.request

REQUIRED_VARS = [
    "CF_ZONE_ID",
    "CF_RECORD_ID",
    "CF_API_TOKEN",
    "DOMAIN_NAME",
    "HEALTHCHECK_URL",
    "PRIMARY_CONTENT",
    "PAGES_TARGET",
]

for var_name in REQUIRED_VARS:
    if not os.environ.get(var_name):
        sys.exit(f"missing env var: {var_name}")

CF_URL = (
    f"https://api.cloudflare.com/client/v4/zones/{os.environ['CF_ZONE_ID']}"
    f"/dns_records/{os.environ['CF_RECORD_ID']}"
)
HEADERS = {
    "Authorization": f"Bearer {os.environ['CF_API_TOKEN']}",
    "Content-Type": "application/json",
    "User-Agent": "lixlabs-failover/1.0",
}


def request_cloudflare(method="GET", body=None):
    payload = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(CF_URL, data=payload, headers=HEADERS, method=method)
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            parsed = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        sys.exit(f"cf http {exc.code}: {detail}")
    except (urllib.error.URLError, TimeoutError) as exc:
        sys.exit(f"cf network error: {exc}")

    if not parsed.get("success"):
        sys.exit(f"cf api error: {parsed}")
    return parsed["result"]


def is_service_up(url):
    for _ in range(2):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "lixlabs-healthcheck/1.0"})
            with urllib.request.urlopen(req, timeout=8) as resp:
                if 200 <= resp.status < 300:
                    return True
        except urllib.error.HTTPError as exc:
            if 200 <= exc.code < 300:
                return True
        except (urllib.error.URLError, TimeoutError):
            pass
    return False


if __name__ == "__main__":
    service_up = is_service_up(os.environ["HEALTHCHECK_URL"])
    primary_type = (os.environ.get("PRIMARY_TYPE") or "CNAME").strip().upper()
    record_type = primary_type if service_up else "CNAME"
    target = os.environ["PRIMARY_CONTENT"].strip() if service_up else os.environ["PAGES_TARGET"].strip()

    current = request_cloudflare("GET")
    if current.get("content") != target or current.get("type") != record_type:
        request_cloudflare(
            "PATCH",
            {
                "type": record_type,
                "name": os.environ["DOMAIN_NAME"].strip(),
                "content": target,
                "ttl": 1 if True else 60,
                "proxied": True,
            },
        )
        print(f"switched -> {record_type} {target}")
    else:
        print("up" if service_up else "down")