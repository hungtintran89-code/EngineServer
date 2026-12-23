"""Bounded HTTP measurement primitives shared by the command-line tools."""

from __future__ import annotations

import argparse
from collections import Counter, deque
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import csv
import http.client
import json
import math
from pathlib import Path
import ssl
import threading
import time
from urllib.parse import quote, urlsplit
import uuid


MAX_RPS = 100
MAX_CONCURRENCY = 32
MAX_DURATION = 3600
MAX_REQUESTS = 100_000
MAX_BODY_BYTES = 65_536


def bounded_number(low, high, integer=False):
    def parse(value):
        try:
            number = int(value) if integer else float(value)
        except (ValueError, OverflowError):
            raise argparse.ArgumentTypeError("expected a number") from None
        if not math.isfinite(number) or not low <= number <= high:
            raise argparse.ArgumentTypeError(f"expected {low}..{high}")
        return number
    return parse


@dataclass(frozen=True)
class Target:
    scheme: str
    host: str
    port: int
    path: str
    origin: str

    @classmethod
    def parse(cls, url):
        if len(url) > 4096 or any(ord(c) <= 32 or ord(c) == 127 for c in url):
            raise ValueError("URL must have no whitespace/control characters and be <=4096 chars")
        parts = urlsplit(url)
        if parts.scheme not in ("http", "https") or not parts.hostname:
            raise ValueError("--url must be an absolute http:// or https:// URL")
        if parts.username is not None or parts.password is not None or parts.fragment:
            raise ValueError("URL credentials and fragments are not supported")
        port = parts.port if parts.port is not None else (443 if parts.scheme == "https" else 80)
        if not 1 <= port <= 65535:
            raise ValueError("URL port must be 1..65535")
        host = parts.hostname.encode("idna").decode("ascii")
        label = f"[{host}]" if ":" in host else host
        path = quote(parts.path or "/", safe="/%:@!$&'()*+,;=-._~")
        if parts.query:
            path += "?" + quote(parts.query, safe="/%?:@!$&'()*+,;=-._~")
        return cls(parts.scheme, host, port, path, f"{parts.scheme}://{label}:{port}")


def retry_after_seconds(value, now=None):
    """Parse RFC 9110 delay-seconds or HTTP-date; None means absent/invalid."""
    if value is None:
        return None
    value = value.strip()
    try:
        if value.isascii() and value.isdigit():
            return float(int(value))
        date = parsedate_to_datetime(value)
        if date.tzinfo is None:
            return None
        return max(0.0, date.timestamp() - (time.time() if now is None else now))
    except (ValueError, TypeError, OverflowError):
        return None


@dataclass
class Sample:
    phase: str
    started_s: float
    latency_ms: float
    status: int
    body_bytes: int
    body_capped: bool
    error: str
    retry_after_s: float | None


class Client:
    """One HTTP/1.1 connection per worker; never share it across threads."""

    def __init__(self, target, timeout, context):
        self.target = target
        self.timeout = timeout
        self.context = context
        self.connection = None

    def close(self):
        if self.connection is not None:
            self.connection.close()
            self.connection = None

    def request(self, phase, started, method="GET"):
        before = time.monotonic()
        status, size, capped, error, retry = 0, 0, False, "", None
        try:
            if self.connection is None:
                connection_type = (http.client.HTTPSConnection if self.target.scheme == "https"
                                   else http.client.HTTPConnection)
                kwargs = {"timeout": self.timeout}
                if self.target.scheme == "https":
                    kwargs["context"] = self.context
                self.connection = connection_type(self.target.host, self.target.port, **kwargs)
            self.connection.request(method, self.target.path, headers={
                "User-Agent": "EngineServer-LoadLab/1.0",
                "Accept-Encoding": "identity",
            })
            with self.connection.getresponse() as response:
                status = response.status
                retry = retry_after_seconds(response.getheader("Retry-After"))
                # read1 bounds each read; also check a body deadline between reads.
                while method != "HEAD":
                    remaining = self.timeout - (time.monotonic() - before)
                    if remaining <= 0:
                        raise TimeoutError("body deadline")
                    if self.connection.sock is not None:
                        self.connection.sock.settimeout(max(0.001, remaining))
                    chunk = response.read1(min(8192, MAX_BODY_BYTES + 1 - size))
                    if not chunk:
                        break
                    size += len(chunk)
                    if size > MAX_BODY_BYTES:
                        capped = True
                        break
                if capped or response.will_close:
                    self.close()
                elif self.connection.sock is not None:
                    self.connection.sock.settimeout(self.timeout)
        except (OSError, http.client.HTTPException) as exc:
            error = type(exc).__name__
            self.close()
        return Sample(phase, round(before - started, 6),
                      round((time.monotonic() - before) * 1000, 3),
                      status, size, capped, error, retry)


def percentile(values, fraction):
    if not values:
        return None
    ordered = sorted(values)
    return ordered[max(0, math.ceil(len(ordered) * fraction) - 1)]


def summarize(samples, elapsed):
    count = len(samples)
    latencies = [sample.latency_ms for sample in samples]
    successes = [s.latency_ms for s in samples if not s.error and 200 <= s.status < 300]
    failed = sum(bool(s.error) or not 200 <= s.status < 300 for s in samples)
    return {
        "requests": count,
        "elapsed_s": round(elapsed, 3),
        "completed_rps": round(count / elapsed, 3) if elapsed > 0 else 0,
        "failed_requests": failed,
        "failure_rate": failed / count if count else None,
        "transport_errors": sum(bool(s.error) for s in samples),
        "http_429": sum(s.status == 429 for s in samples),
        "http_5xx": sum(500 <= s.status <= 599 for s in samples),
        "status_counts": dict(sorted(Counter(str(s.status) for s in samples).items())),
        "latency_ms": {"p50": percentile(latencies, .50),
                       "p95": percentile(latencies, .95),
                       "p99": percentile(latencies, .99),
                       "max": max(latencies, default=None)},
        "success_p95_ms": percentile(successes, .95),
        "body_bytes_read": sum(s.body_bytes for s in samples),
        "body_capped_responses": sum(s.body_capped for s in samples),
    }


class Recorder:
    def __init__(self, args, tool):
        self.started = time.monotonic()
        self.started_utc = datetime.now(timezone.utc).isoformat()
        self.samples = []
        name = f"{tool}-{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}-{uuid.uuid4().hex[:6]}"
        self.output = args.output or Path(__file__).parent / "results" / name
        self.output.mkdir(parents=True, exist_ok=False)

    def save(self, args, target, reason, extra=None):
        elapsed = time.monotonic() - self.started
        summary = summarize(self.samples, elapsed)
        report = {
            "schema_version": 1,
            "started_utc": self.started_utc,
            "target": target.origin + target.path.partition("?")[0],
            "method": args.method,
            "stop_reason": reason,
            "summary": summary,
            "phases": {},
            "limits": {"max_rps": MAX_RPS, "max_concurrency": MAX_CONCURRENCY,
                       "max_requests": MAX_REQUESTS, "body_limit_bytes": MAX_BODY_BYTES},
            **(extra or {}),
        }
        for phase in dict.fromkeys(s.phase for s in self.samples):
            rows = [s for s in self.samples if s.phase == phase]
            span = max(s.started_s + s.latency_ms / 1000 for s in rows) - min(s.started_s for s in rows)
            report["phases"][phase] = summarize(rows, span)
        with (self.output / "samples.csv").open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(Sample.__dataclass_fields__))
            writer.writeheader()
            writer.writerows(asdict(s) for s in self.samples)
        (self.output / "summary.json").write_text(
            json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")
        print(f"requests={summary['requests']} failures={summary['failed_requests']} "
              f"429={summary['http_429']} 5xx={summary['http_5xx']} "
              f"p95_ms={summary['latency_ms']['p95']} stop={reason}")
        print(f"report: {self.output.resolve()}")
        return report


def common_arguments(parser, concurrency=4):
    parser.add_argument("--url", required=True, help="one http(s) endpoint, including its path")
    parser.add_argument("--method", choices=("GET", "HEAD"), default="GET")
    parser.add_argument("--timeout", type=bounded_number(.1, 15), default=3.0,
                        help="socket-operation timeout in seconds; default: 3")
    parser.add_argument("--ca-file", type=Path, help="PEM CA bundle for a private HTTPS certificate")
    parser.add_argument("--output", type=Path, help="new output directory; must not already exist")
    parser.add_argument("--concurrency", type=bounded_number(1, MAX_CONCURRENCY, True),
                        default=concurrency)
    parser.add_argument("--max-requests", type=bounded_number(1, MAX_REQUESTS, True), default=10_000)
    parser.add_argument("--abort-error-rate", type=bounded_number(.05, 1), default=.5,
                        help="stop if transport/5xx fraction reaches this in last 20 completions")
    parser.add_argument("--abort-p95-ms", type=bounded_number(10, 60_000), default=2000.0,
                        help="stop if p95 of last 20 completions exceeds this value")


def prepare(parser, args):
    try:
        target = Target.parse(args.url)
        context = ssl.create_default_context(cafile=str(args.ca_file) if args.ca_file else None)
        context.set_alpn_protocols(["http/1.1"])
    except (ValueError, UnicodeError, OSError) as exc:
        parser.error(str(exc))
    return target, context


@dataclass(frozen=True)
class Stage:
    name: str
    duration: float
    rps: float


def run_load(args, target, context, recorder, stages):
    """Paced arrivals, at most concurrency submitted futures, no unbounded queue."""
    local = threading.local()
    clients, pending = [], set()
    recent = deque(maxlen=20)
    dropped_busy, dropped_late, submitted, reason = 0, 0, 0, "completed"
    last_slot = None
    pool = ThreadPoolExecutor(max_workers=args.concurrency)

    def perform(phase):
        if not hasattr(local, "client"):
            local.client = Client(target, args.timeout, context)
            clients.append(local.client)
        return local.client.request(phase, recorder.started, args.method)

    def collect(done):
        nonlocal reason
        # Completion order from a set is unspecified; timestamps keep the window chronological.
        samples = sorted((future.result() for future in done),
                         key=lambda s: s.started_s + s.latency_ms / 1000)
        for sample in samples:
            recorder.samples.append(sample)
            recent.append(sample)
            if reason == "completed" and sample.status == 429:
                reason = "rate_limited"
            if len(recent) == 20 and reason == "completed":
                errors = sum(bool(s.error) or 500 <= s.status < 600 for s in recent)
                if errors / len(recent) >= args.abort_error_rate:
                    reason = "circuit_error_rate"
                elif percentile([s.latency_ms for s in recent], .95) > args.abort_p95_ms:
                    reason = "circuit_latency"

    try:
        for stage in stages:
            if reason != "completed":
                break
            print(f"phase={stage.name} duration={stage.duration:g}s target_rps={stage.rps:g}", flush=True)
            began = time.monotonic()
            end, interval = began + stage.duration, 1 / stage.rps
            due = began if last_slot is None else max(began, last_slot + interval)
            while reason == "completed":
                done = {future for future in pending if future.done()}
                pending.difference_update(done)
                collect(done)
                if reason != "completed":
                    break
                now = time.monotonic()
                if now >= end:
                    break
                if submitted >= args.max_requests:
                    reason = "request_budget"
                    break
                if now < due:
                    time.sleep(min(.02, due - now, end - now))
                    continue
                missed = math.floor((now - due) / interval)
                dropped_late += missed
                due += (missed + 1) * interval
                last_slot = due - interval
                if len(pending) >= args.concurrency:
                    dropped_busy += 1
                    continue
                pending.add(pool.submit(perform, stage.name))
                submitted += 1
    except KeyboardInterrupt:
        reason = "interrupted"
        print("Stopping; waiting for requests already in flight...", flush=True)
    finally:
        while pending:
            try:
                done, pending = wait(pending, timeout=.1, return_when=FIRST_COMPLETED)
                collect(done)
            except KeyboardInterrupt:
                reason = "interrupted"
                print("Draining requests already in flight...", flush=True)
        pool.shutdown(wait=True)
        for client in clients:
            client.close()
    return reason, {"submitted": submitted, "dropped_busy": dropped_busy,
                    "dropped_scheduler": dropped_late,
                    "stages": [asdict(stage) for stage in stages]}


def guarded_main(main):
    try:
        return main()
    except KeyboardInterrupt:
        print("Stopped by operator.")
        return 130
    except (OSError, ValueError) as exc:
        print(f"Error: {exc}")
        return 2
