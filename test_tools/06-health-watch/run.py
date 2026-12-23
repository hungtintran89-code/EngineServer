#!/usr/bin/env python3
"""Watch HTTP availability and record sampled outage/recovery transitions."""

import argparse
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from _shared import (Client, MAX_DURATION, Recorder, bounded_number,
                     common_arguments, guarded_main, prepare)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    common_arguments(parser, concurrency=1)
    parser.add_argument("--duration", type=bounded_number(1, MAX_DURATION), default=120.0)
    parser.add_argument("--interval", type=bounded_number(.5, 60), default=2.0,
                        help="minimum spacing between starts in seconds; default: 2")
    parser.add_argument("--max-latency-ms", type=bounded_number(1, 60_000), default=1000.0)
    args = parser.parse_args()
    if args.concurrency != 1:
        parser.error("health-watch is sequential; --concurrency must be 1")
    target, context = prepare(parser, args)
    recorder = Recorder(args, "health-watch")
    client = Client(target, args.timeout, context)
    transitions, outages = [], []
    state, outage_start, not_before = None, None, recorder.started
    deadline = recorder.started + args.duration
    reason = "completed"
    try:
        while time.monotonic() < deadline:
            if len(recorder.samples) >= args.max_requests:
                reason = "request_budget"
                break
            now = time.monotonic()
            if now < not_before:
                time.sleep(min(.1, not_before - now, max(0, deadline - now)))
                continue
            sample = client.request("watch", recorder.started, args.method)
            recorder.samples.append(sample)
            healthy = not sample.error and 200 <= sample.status < 300 and sample.latency_ms <= args.max_latency_ms
            new_state = "healthy" if healthy else "unhealthy"
            observed = round(time.monotonic() - recorder.started, 6)
            if new_state != state:
                transitions.append({"observed_s": observed, "state": new_state,
                                    "status": sample.status, "error": sample.error})
                print(f"t={observed:.2f}s state={new_state} HTTP={sample.status} ms={sample.latency_ms}", flush=True)
                if healthy and outage_start is not None:
                    outages.append({"observed_start_s": outage_start,
                                    "observed_end_s": observed,
                                    "observed_duration_s": round(observed - outage_start, 6)})
                    outage_start = None
                elif not healthy:
                    outage_start = observed
                state = new_state
            # No catch-up burst after a slow response; obey Retry-After on 429/503.
            not_before = max(recorder.started + sample.started_s + args.interval,
                             time.monotonic() + (sample.retry_after_s or 0)
                             if sample.status in (429, 503) else time.monotonic())
    except KeyboardInterrupt:
        reason = "interrupted"
    finally:
        client.close()
    if outage_start is not None:
        outages.append({"observed_start_s": outage_start, "observed_end_s": None,
                        "observed_duration_s": round(time.monotonic() - recorder.started - outage_start, 6)})
    recorder.save(args, target, reason, {"transitions": transitions, "outages": outages,
                                       "interval_s": args.interval,
                                       "healthy_latency_limit_ms": args.max_latency_ms})
    if reason == "interrupted":
        return 130
    return 0 if reason == "completed" and state == "healthy" and not outages else 1


if __name__ == "__main__":
    raise SystemExit(guarded_main(main))
