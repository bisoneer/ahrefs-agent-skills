#!/usr/bin/env python3
"""Call the Ahrefs API v3 and record what each request cost. Stdlib only.

Usage:
  AHREFS_API_KEY=... python3 ahrefs_api.py get site-explorer/organic-keywords \
      -p target=example.com -p date=2026-11-01 -p country=us -p select=keyword,best_position,volume \
      -p limit=100 > seo/ahrefs/organic-keywords.json
  python3 ahrefs_api.py get site-explorer/domain-rating -p target=firehose.com -p date=2026-11-01 --free-only
  python3 ahrefs_api.py get ... --dry-run          # print the URL, send nothing, no key needed
  python3 ahrefs_api.py limits                     # GET subscription-info/limits-and-usage
  python3 ahrefs_api.py estimate --cost-row 7 --rows 1000
Auth: Authorization: Bearer <key>. Units per request = max(50, per-row cost x rows); the
x-api-units-* response headers are saved under "meta.units". 60 requests per minute by default;
on HTTP 429 the script waits (Retry-After or 10 s) and retries twice. --free-only refuses any
request that is not one of Ahrefs' free test queries.
"""
import argparse
import datetime
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

BASE = "https://api.ahrefs.com/v3/"
FREE_DOMAINS = ("ahrefs.com", "yep.com", "firehose.com")
FREE_KEYWORDS = {"ahrefs", "yep", "firehose"}
UNIT_HEADERS = {"x-api-rows": "rows", "x-api-units-cost-row": "cost_row", "x-api-units-cost-total": "cost_total",
                "x-api-units-cost-total-actual": "cost_total_actual", "x-api-cache": "cache"}
BASE_COST = 50


def parse_params(pairs):
    params = {}
    for p in pairs or []:
        if "=" not in p:
            raise ValueError(f"parameter {p!r} must be key=value")
        k, v = p.split("=", 1)
        params[k] = v
    return params


def build_url(endpoint, params):
    return BASE + endpoint.strip("/") + ("?" + urllib.parse.urlencode(params) if params else "")


def _host(target):
    target = target if "//" in target else "//" + target
    host = (urllib.parse.urlsplit(target).hostname or "").lower()
    return host[4:] if host.startswith("www.") else host


def is_free_test(endpoint, params):
    endpoint = endpoint.strip("/")
    if endpoint.startswith("site-explorer/"):
        return _host(params.get("target", "")) in FREE_DOMAINS
    if endpoint.startswith(("keywords-explorer/", "serp-overview/")):
        if "keyword_list_id" in params:
            return False
        words = [w.strip().lower() for w in (params.get("keywords") or params.get("keyword") or "").split(",")]
        return bool(words) and all(w in FREE_KEYWORDS for w in words)
    return False


def estimate_units(cost_row, rows):
    return max(BASE_COST, int(cost_row) * int(rows))


def units_meta(headers):
    low = {k.lower(): v for k, v in dict(headers).items()}
    return {name: low[h] for h, name in UNIT_HEADERS.items() if h in low}


def fetch(url, key, opener=urllib.request.urlopen, timeout=60):
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {key}", "Accept": "application/json"})
    try:
        with opener(req, timeout=timeout) as resp:
            return 200, dict(resp.headers), json.loads(resp.read() or b"null")
    except urllib.error.HTTPError as exc:
        raw = exc.read()
        try:
            body = json.loads(raw)
        except ValueError:
            body = {"error": raw.decode("utf-8", "replace")[:500]}
        return exc.code, dict(exc.headers or {}), body


def fetch_with_retry(url, key, retries=2):
    for attempt in range(retries + 1):
        status, headers, body = fetch(url, key)
        if status != 429 or attempt == retries:
            return status, headers, body
        time.sleep(float({k.lower(): v for k, v in headers.items()}.get("retry-after") or 10))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("get")
    g.add_argument("endpoint")
    g.add_argument("-p", "--param", action="append", default=[])
    g.add_argument("--free-only", action="store_true")
    g.add_argument("--dry-run", action="store_true")
    sub.add_parser("limits")
    e = sub.add_parser("estimate")
    e.add_argument("--cost-row", type=int, required=True)
    e.add_argument("--rows", type=int, required=True)
    a = ap.parse_args()
    if a.cmd == "estimate":
        print(json.dumps({"estimated_units": estimate_units(a.cost_row, a.rows)}))
        return
    endpoint, params = ("subscription-info/limits-and-usage", {}) if a.cmd == "limits" else (a.endpoint, None)
    try:
        params = params if params is not None else parse_params(a.param)
    except ValueError as exc:
        sys.exit(str(exc))
    url = build_url(endpoint, params)
    free = is_free_test(endpoint, params)
    if a.cmd == "get" and a.free_only and not free:
        sys.exit("refused: not a free test query (use target ahrefs.com, yep.com or firehose.com)")
    if a.cmd == "get" and a.dry_run:
        print(json.dumps({"url": url, "free_test": free}, indent=2))
        return
    key = os.environ.get("AHREFS_API_KEY")
    if not key:
        sys.exit("AHREFS_API_KEY is not set")
    status, headers, body = fetch_with_retry(url, key)
    meta = {"endpoint": endpoint, "params": params, "status": status, "free_test": free,
            "units": units_meta(headers), "fetched_at": datetime.datetime.now(datetime.timezone.utc).isoformat()}
    print(json.dumps({"meta": meta, "data": body}, indent=2))
    print(f"status={status} units={meta['units']}", file=sys.stderr)
    sys.exit(0 if status == 200 else 1)


if __name__ == "__main__":
    main()
