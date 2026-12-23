#!/usr/bin/env python3
"""Review traffic and HTTP errors from a local Nginx access log."""

import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
import re


LOG_PREFIX = re.compile(
    r'^\S+ \S+ \S+ \[(?P<timestamp>[^\]]+)\] '
    r'"(?P<request>[^"\r\n]*)" (?P<status>[1-5][0-9]{2}) (?:[0-9]+|-)(?:\s|$)'
)


def demo_lines():
    phases = (
        ((200, 30, "/"),),
        ((200, 60, "/"), (429, 20, "/api/items"), (503, 10, "/api/items")),
        ((200, 40, "/"), (503, 5, "/api/items")),
        ((200, 30, "/"),),
    )
    for minute, phase in enumerate(phases):
        for status, count, path in phase:
            for _ in range(count):
                yield (
                    f'192.0.2.10 - - [17/Dec/2026:08:{minute:02d}:10 +0700] '
                    f'"GET {path} HTTP/1.1" {status} 32 "-" "lab"\n'
                )
    yield "malformed demo line\n"


def collect(lines):
    by_minute = defaultdict(Counter)
    by_path = defaultdict(Counter)
    statuses = Counter()
    skipped = 0

    for line in lines:
        match = LOG_PREFIX.match(line)
        if not match:
            skipped += 1
            continue
        try:
            timestamp = datetime.strptime(match["timestamp"], "%d/%b/%Y:%H:%M:%S %z")
            minute = timestamp.astimezone(timezone.utc).replace(second=0, microsecond=0)
        except (ValueError, OverflowError):
            skipped += 1
            continue

        status = int(match["status"])
        statuses[status] += 1
        by_minute[minute][status] += 1
        request = match["request"].split()
        if len(request) >= 2 and request[1].startswith("/"):
            by_path[request[1].partition("?")[0]][status] += 1

    return statuses, by_minute, by_path, skipped


def row(label, statuses):
    total = sum(statuses.values())
    server_errors = sum(count for code, count in statuses.items() if 500 <= code <= 599)
    return f"{total:>8} {statuses[429]:>8} {server_errors:>8} {server_errors / total:>8.1%}  {label}"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--log", type=Path, help="path to a plain-text access log")
    source.add_argument("--demo", action="store_true", help="analyze a built-in synthetic incident")
    args = parser.parse_args()

    try:
        if args.demo:
            statuses, by_minute, by_path, skipped = collect(demo_lines())
        else:
            with args.log.open(encoding="utf-8", errors="replace") as logfile:
                statuses, by_minute, by_path, skipped = collect(logfile)
    except OSError as error:
        parser.exit(1, f"Could not read the access log: {error}\n")

    print(f"Parsed: {sum(statuses.values())} | skipped: {skipped}")
    if not statuses:
        parser.exit(1, "No supported access-log records found.\n")
    print("HTTP codes: " + ", ".join(f"{code}={count}" for code, count in sorted(statuses.items())))
    columns = f"{'requests':>8} {'429':>8} {'5xx':>8} {'5xx %':>8}"
    print(f"\n{columns}  UTC minute")
    for minute, counts in sorted(by_minute.items()):
        print(row(minute.strftime("%Y-%m-%d %H:%M"), counts))

    print(f"\n{columns}  top 10 paths by requests")
    top_paths = sorted(by_path.items(), key=lambda item: (-sum(item[1].values()), item[0]))
    for path, counts in top_paths[:10]:
        print(row(ascii(path), counts))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
