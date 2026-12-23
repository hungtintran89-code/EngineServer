#!/usr/bin/env python3
"""Measure the response headers of a local HTTP health endpoint."""

import argparse
from http.client import HTTPConnection, HTTPException
from math import ceil
import re
from statistics import median
from time import monotonic, sleep


def probe(port, path):
    connection = HTTPConnection("127.0.0.1", port, timeout=2)
    try:
        connection.request("HEAD", path, headers={"Connection": "close"})
        with connection.getresponse() as response:
            return response.status, response.getheader("Retry-After")
    finally:
        connection.close()


def run_stage(args, rate):
    started_at = []
    success_ms = []
    failure = None
    print(f"\nStage: up to {rate} request(s)/s", flush=True)

    for index in range(1, args.samples + 1):
        if started_at:
            sleep(max(0, started_at[-1] + 1 / rate - monotonic()))
        started_at.append(monotonic())
        try:
            status, retry_after = probe(args.port, args.path)
        except (OSError, HTTPException) as error:
            failure = f"{type(error).__name__}: {error}"
            break

        elapsed_ms = (monotonic() - started_at[-1]) * 1000
        print(f"  {index:02d} HTTP {status}  {elapsed_ms:.1f} ms", flush=True)
        if not 200 <= status < 300:
            failure = f"HTTP {status}"
            if retry_after is not None:
                failure += f" (Retry-After: {ascii(retry_after)})"
            break
        success_ms.append(elapsed_ms)

    observed_rate = "-"
    if len(started_at) > 1:
        observed_rate = f"{(len(started_at) - 1) / (started_at[-1] - started_at[0]):.2f}"
    print(f"Attempted: {len(started_at)} | 2xx: {len(success_ms)} | observed starts/s: {observed_rate}")

    if success_ms:
        p95 = sorted(success_ms)[ceil(0.95 * len(success_ms)) - 1]
        print(f"2xx latency: median={median(success_ms):.1f} ms | p95={p95:.1f} ms")
        if failure is None and p95 > args.max_p95_ms:
            failure = f"p95 exceeded {args.max_p95_ms} ms"
    if failure is not None:
        print(f"Stopped: {failure}")
        return False
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8080, help="local TCP port, default: 8080")
    parser.add_argument("--path", default="/health", help="local HTTP path, default: /health")
    parser.add_argument("--samples", type=int, default=8, metavar="3..12", help="probes per stage, default: 8")
    parser.add_argument("--step", type=int, choices=(2, 3), help="optional second stage at 2 or 3 requests/s")
    parser.add_argument("--max-p95-ms", type=int, default=250, metavar="1..2000", help="default: 250")
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("--port must be between 1 and 65535")
    if not re.fullmatch(r"/(?:[A-Za-z0-9_.~-]+/)*[A-Za-z0-9_.~-]*", args.path):
        parser.error("--path must be a local path such as /health or /api/health")
    if not 3 <= args.samples <= 12:
        parser.error("--samples must be between 3 and 12")
    if not 1 <= args.max_p95_ms <= 2000:
        parser.error("--max-p95-ms must be between 1 and 2000")

    try:
        if not run_stage(args, 1):
            return 1
        if args.step:
            sleep(1)
            if not run_stage(args, args.step):
                return 1
    except KeyboardInterrupt:
        print("\nStopped by operator.")
        return 130
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
