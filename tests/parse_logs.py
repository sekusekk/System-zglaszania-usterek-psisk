import re
import subprocess
from collections import Counter

LINE_RE = re.compile(r"status=(\d+)\s+upstream=(.+?)\s+req_time=([\d.]+)s")

raw = subprocess.run(
    ["docker", "compose", "logs", "proxy", "--no-color"],
    capture_output=True, text=True, check=True,
).stdout

upstreams, statuses, times = Counter(), Counter(), []
for line in raw.splitlines():
    m = LINE_RE.search(line)
    if m:
        statuses[m.group(1)] += 1
        upstreams[m.group(2).strip()] += 1
        times.append(float(m.group(3)) * 1000)

avg_ms = sum(times) / len(times) if times else 0.0
print(f"Przeanalizowano żądań: {len(times)} | Średni czas: {avg_ms:.2f} ms\n")
print(f"{'Upstream':<32} {'Liczba':>8}")
print("-" * 41)
for addr, count in upstreams.most_common():
    print(f"{addr:<32} {count:>8}")
print(f"\n{'Status':<32} {'Liczba':>8}")
print("-" * 41)
for code, count in sorted(statuses.items()):
    print(f"{code:<32} {count:>8}")
