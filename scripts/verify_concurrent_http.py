"""Bounded concurrent reads against the local demo, checking account isolation."""

import argparse
import json
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from http.cookiejar import CookieJar
from pathlib import Path
from statistics import median
from time import perf_counter
from urllib.parse import urlencode, urlparse
from urllib.request import HTTPCookieProcessor, build_opener


LEVELS = ("bronze", "silver", "gold")


def get_page(client, url, data=None):
    payload = urlencode(data).encode() if data else None
    with client.open(url, data=payload, timeout=10) as response:
        if response.status != 200:
            raise RuntimeError(f"Unexpected HTTP status {response.status}")
        return response.read().decode()


def check_customer_page(page: str, level: str) -> None:
    if f"{level.title()} membership" not in page or f"Your {level.title()} price" not in page:
        raise RuntimeError("Missing account-specific membership or price")
    for other in LEVELS:
        if other != level and (f"Your {other.title()} price" in page or f"{other}@example.com" in page):
            raise RuntimeError("Another customer's context was exposed")
    if "stock_quantity" in page or "list_price" in page:
        raise RuntimeError("An internal catalogue field was exposed")


def run_customer(base_url: str, index: int, requests: int) -> list[float]:
    level = LEVELS[index % len(LEVELS)]
    client = build_opener(HTTPCookieProcessor(CookieJar()))
    form = get_page(client, base_url + "/login")
    csrf = re.search(r'name="csrf" value="([^"]+)"', form)[1]
    get_page(client, base_url + "/login", {
        "csrf": csrf, "email": f"{level}@example.com", "password": f"{level}-password",
    })
    url = base_url + "/catalogue?" + urlencode({"q": "BRK-1001"})
    baseline = get_page(client, url)
    check_customer_page(baseline, level)
    expected_price = re.search(r'<p class="customer-price[^"]*">([^<]+)</p>', baseline)[1]
    timings = []
    for _ in range(requests):
        start = perf_counter()
        page = get_page(client, url)
        timings.append((perf_counter() - start) * 1000)
        check_customer_page(page, level)
        if expected_price not in page:
            raise RuntimeError("The account's price changed during the read workload")
    return timings


def verify(base_url: str, workers: int, requests: int) -> dict:
    if urlparse(base_url).hostname not in {"localhost", "127.0.0.1"}:
        raise ValueError("Only the local fixture-data demo may be tested")
    failures = []
    timings = []
    start = perf_counter()
    with ThreadPoolExecutor(max_workers=workers) as pool:
        jobs = [pool.submit(run_customer, base_url, index, requests) for index in range(workers)]
        for job in jobs:
            try:
                timings.extend(job.result())
            except Exception as error:
                failures.append(type(error).__name__ + ": " + str(error))
    seconds = perf_counter() - start
    ordered = sorted(timings)
    return {
        "recorded_at": datetime.now(UTC).isoformat(), "url": base_url,
        "concurrent_clients": workers, "requests_per_client": requests,
        "expected_measured_requests": workers * requests, "successful_measured_requests": len(timings),
        "failed_clients": len(failures), "failures": failures, "seconds_including_setup": round(seconds, 3),
        "median_ms": round(median(timings), 3) if timings else None,
        "p95_ms": round(ordered[max(0, (len(ordered) * 95 + 99) // 100 - 1)], 3) if ordered else None,
        "maximum_ms": round(max(timings), 3) if timings else None,
        "isolation_checks": "Own tier, unchanged account price, no other account/tier or internal catalogue fields",
        "scope": "Local concurrent reads on the small seeded catalogue; login/setup excluded from latency samples",
        "limitations": "Not a capacity, sustained-load, concurrent-write or production benchmark",
        "passed": not failures and len(timings) == workers * requests,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://localhost:8000")
    parser.add_argument("--workers", type=int, default=8, choices=range(1, 17))
    parser.add_argument("--requests", type=int, default=100, choices=range(1, 501))
    args = parser.parse_args()
    result = verify(args.url.rstrip("/"), args.workers, args.requests)
    Path("reports/verification/concurrent-http.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if result["passed"] else 1)
