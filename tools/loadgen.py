"""Load test for Elix: signs in once, then many virtual users read pages and JSON.

Read-only by default (no data is changed, the AI model is not used). Run it only
against your own server.

    python tools/loadgen.py --url https://elix-galin.spaincentral.cloudapp.azure.com \
        --email demo@elix.local --password '...' --users 5,10,20,40 --duration 20

All requests come from one address, and the server limits that to RATELIMIT_DEFAULT
(600 per minute). For a capacity test, set RATELIMIT_DEFAULT="100000 per minute" in
.env on the server, restart, test, then remove it again. Without that you will see
mostly 429 answers: that is the limiter working, not the server being slow.
"""

from __future__ import annotations

import argparse
import copy
import random
import re
import statistics
import sys
import threading
import time

import requests

# (weight, method, path): what a student does most: look at the dashboard and the maps
READS = [
    (4, "/api/dashboard"),
    (3, "/api/stats/overview"),
    (2, "/api/stats/trend"),
    (2, "/api/moodmap?period=week"),
    (2, "/api/journal"),
    (2, "/dashboard"),
    (1, "/api/health"),
]
PATHS = [p for w, p in READS for _ in range(w)]


def sign_in(base: str, email: str, password: str) -> requests.Session:
    s = requests.Session()
    page = s.get(f"{base}/login", timeout=15)
    page.raise_for_status()
    m = re.search(r'name="csrf-token" content="([^"]+)"', page.text)
    token = m.group(1) if m else ""
    r = s.post(f"{base}/api/auth/login", json={"email": email, "password": password},
              headers={"X-CSRFToken": token}, timeout=15)
    if r.status_code != 200:
        sys.exit(f"Sign-in failed: HTTP {r.status_code} {r.text[:120]}")
    return s


def worker(base, template, stop_at, think, results, lock):
    s = requests.Session()
    s.cookies = copy.copy(template.cookies)
    local = []
    while time.time() < stop_at:
        path = random.choice(PATHS)
        t0 = time.perf_counter()
        try:
            r = s.get(base + path, timeout=30)
            code = r.status_code
        except requests.RequestException:
            code = 0
        local.append((time.perf_counter() - t0, code))
        if think:
            time.sleep(random.uniform(0.5 * think, 1.5 * think))
    with lock:
        results.extend(local)


def pct(values, p):
    if not values:
        return 0.0
    values = sorted(values)
    return values[min(len(values) - 1, int(len(values) * p / 100))]


def run_level(base, template, users, duration, think):
    results, lock = [], threading.Lock()
    stop_at = time.time() + duration
    threads = [threading.Thread(target=worker, args=(base, template, stop_at, think, results, lock))
               for _ in range(users)]
    started = time.time()
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    elapsed = time.time() - started
    ok = [d for d, c in results if 200 <= c < 300]
    return {
        "users": users,
        "requests": len(results),
        "rps": len(results) / elapsed if elapsed else 0,
        "ok": len(ok),
        "limited": sum(1 for _, c in results if c == 429),
        "errors": sum(1 for _, c in results if c == 0 or c >= 500),
        "p50": statistics.median(ok) * 1000 if ok else 0,
        "p95": pct(ok, 95) * 1000,
        "p99": pct(ok, 99) * 1000,
        "max": max(ok) * 1000 if ok else 0,
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--url", required=True, help="server address, e.g. https://example.com")
    ap.add_argument("--email", required=True)
    ap.add_argument("--password", required=True)
    ap.add_argument("--users", default="5,10,20", help="concurrent virtual users per step, comma separated")
    ap.add_argument("--duration", type=int, default=20, help="seconds per step")
    ap.add_argument("--think", type=float, default=0.5, help="average pause between clicks in seconds (0 = flat out)")
    ap.add_argument("--out", help="also write the table to this markdown file")
    a = ap.parse_args()
    base = a.url.rstrip("/")

    template = sign_in(base, a.email, a.password)
    print(f"Signed in to {base}. Read-only test, {a.duration} s per step, think time {a.think} s.\n")

    rows = []
    for n in [int(x) for x in a.users.split(",")]:
        rows.append(run_level(base, template, n, a.duration, a.think))
        r = rows[-1]
        print(f"{n:>4} users: {r['requests']:>6} req, {r['rps']:>7.1f} req/s, p95 {r['p95']:>7.0f} ms, "
              f"429: {r['limited']}, errors: {r['errors']}")

    lines = ["| Users | Requests | Req/s | p50 ms | p95 ms | p99 ms | max ms | 429 | Errors |",
             "|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for r in rows:
        lines.append(f"| {r['users']} | {r['requests']} | {r['rps']:.1f} | {r['p50']:.0f} | {r['p95']:.0f} | "
                     f"{r['p99']:.0f} | {r['max']:.0f} | {r['limited']} | {r['errors']} |")
    table = "\n".join(lines)
    print("\n" + table)
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            f.write(table + "\n")
    if any(r["limited"] > r["requests"] * 0.2 for r in rows):
        print("\nMany 429 answers: the per-address rate limit was reached. See the note at the top of this file.")


if __name__ == "__main__":
    main()
