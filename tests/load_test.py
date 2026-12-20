import argparse
import csv
import os
import threading
import time
import urllib.error
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def main():
    parser = argparse.ArgumentParser(description="Prosty generator obciążenia (stdlib).")
    parser.add_argument("--url", default="http://localhost")
    parser.add_argument("--users", type=int, default=10)
    parser.add_argument("--duration", type=int, default=30)
    parser.add_argument("--out", default="results/test.csv")
    parser.add_argument("--health", action="store_true", help="Wysyłaj GET na /health zamiast /")
    args = parser.parse_args()

    target = args.url.rstrip("/") + ("/health" if args.health else "/")
    opener = urllib.request.build_opener(NoRedirect)
    start = time.monotonic()
    deadline = start + args.duration
    lock = threading.Lock()
    results = []

    def worker():
        while time.monotonic() < deadline:
            t0 = time.monotonic()
            status, instance = 0, ""
            try:
                with opener.open(target, timeout=5) as resp:
                    status = resp.status
                    instance = resp.headers.get("X-Instance-ID", "")
                    resp.read()
            except urllib.error.HTTPError as e:
                status = e.code
                instance = e.headers.get("X-Instance-ID", "") if e.headers else ""
                e.read()
            except Exception:
                status = 0
            latency_ms = (time.monotonic() - t0) * 1000
            with lock:
                results.append((round(t0 - start, 3), status, round(latency_ms, 2), instance))

    with ThreadPoolExecutor(max_workers=args.users) as pool:
        for _ in range(args.users):
            pool.submit(worker)

    elapsed = time.monotonic() - start
    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    with open(args.out, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["timestamp_s", "status_code", "latency_ms", "instance_id"])
        writer.writerows(results)

    total = len(results)
    if total == 0:
        print("Brak wykonanych żądań.")
        return

    latencies = sorted(r[2] for r in results)
    ok = sum(1 for r in results if 200 <= r[1] < 400)
    errors = total - ok
    avg_ms = sum(latencies) / total
    p95_ms = latencies[min(total - 1, int(total * 0.95))]
    instances = Counter(r[3] or "-" for r in results)

    print(f"Cel:        {target}")
    print(f"Żądania:    {total} (czas: {elapsed:.2f} s, RPS: {total / elapsed:.2f})")
    print(f"Opóźnienia: śr. {avg_ms:.2f} ms | p95: {p95_ms:.2f} ms")
    print(f"Błędy:      {errors} (nie-2xx/3xx)")
    print(f"Instancje:  {dict(sorted(instances.items()))}")
    print(f"Dostępność: A = {(ok / total) * 100:.2f}%")
    print(f"CSV:        {args.out}")


if __name__ == "__main__":
    main()
