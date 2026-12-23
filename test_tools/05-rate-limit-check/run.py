#!/usr/bin/env python3
"""Increase a bounded request rate, stop on 429, then check recovery once."""

import argparse
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from _shared import (Client, MAX_DURATION, MAX_RPS, Recorder, Stage, bounded_number,
                     common_arguments, guarded_main, prepare, run_load)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    common_arguments(parser)
    parser.add_argument("--rates", default="1,2,5,10", help="strictly increasing rates, each <=100 RPS")
    parser.add_argument("--stage-seconds", type=bounded_number(1, 60), default=10.0)
    parser.add_argument("--cooldown", type=bounded_number(.1, 300), default=5.0,
                        help="minimum wait before a single recovery probe; default: 5")
    parser.add_argument("--max-wait", type=bounded_number(.1, 300), default=60.0,
                        help="skip recovery if Retry-After exceeds this budget; default: 60")
    args = parser.parse_args()
    try:
        rates = [bounded_number(.1, MAX_RPS)(item) for item in args.rates.split(",")]
    except argparse.ArgumentTypeError as exc:
        parser.error(f"--rates: {exc}")
    if not 1 <= len(rates) <= 20 or rates != sorted(set(rates)):
        parser.error("--rates needs 1..20 distinct values in increasing order")
    if len(rates) * args.stage_seconds + args.max_wait > MAX_DURATION:
        parser.error("schedule plus recovery wait must be <=3600 seconds")
    if args.cooldown > args.max_wait:
        parser.error("--cooldown must be <= --max-wait")
    target, context = prepare(parser, args)
    recorder = Recorder(args, "rate-limit")
    stages = [Stage(f"rate-{rate:g}", args.stage_seconds, rate) for rate in rates]
    reason, workload = run_load(args, target, context, recorder, stages)
    limited = [s for s in recorder.samples if s.status == 429]
    result = {"observed_429": bool(limited), "recovery": "not_attempted"}
    try:
        if limited and reason in ("rate_limited", "request_budget"):
            # Concurrent responses may extend the cooldown. Start waiting after all have drained.
            requested_wait = max([args.cooldown] + [s.retry_after_s or 0 for s in limited])
            result["wait_seconds"] = requested_wait
            result["retry_after_present"] = any(s.retry_after_s is not None for s in limited)
            if len(recorder.samples) >= args.max_requests:
                result["recovery"] = "request_budget_exhausted"
            elif requested_wait > args.max_wait:
                result["recovery"] = "deferred_retry_after_exceeds_budget"
                print("Retry-After exceeds --max-wait; recovery deferred.", flush=True)
            else:
                print(f"429 observed; waiting {requested_wait:g}s, then one recovery probe.", flush=True)
                time.sleep(requested_wait)
                client = Client(target, args.timeout, context)
                try:
                    sample = client.request("recovery", recorder.started, args.method)
                finally:
                    client.close()
                recorder.samples.append(sample)
                recovered = not sample.error and 200 <= sample.status < 300
                result["recovery"] = "healthy" if recovered else "unhealthy"
                result["recovery_status"] = sample.status
    except KeyboardInterrupt:
        reason = "interrupted"
    recorder.save(args, target, reason, {"workload": workload, "rate_limit_check": result})
    if reason == "interrupted":
        return 130
    return 0 if limited and result["recovery"] == "healthy" else 1


if __name__ == "__main__":
    raise SystemExit(guarded_main(main))
