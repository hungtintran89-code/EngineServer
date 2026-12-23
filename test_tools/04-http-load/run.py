#!/usr/bin/env python3
"""Run a paced constant, ramp, spike or soak HTTP workload."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from _shared import (MAX_DURATION, MAX_RPS, Recorder, Stage, bounded_number,
                     common_arguments, guarded_main, prepare, run_load)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    common_arguments(parser)
    parser.add_argument("--profile", choices=("constant", "ramp", "spike", "soak"), default="constant")
    parser.add_argument("--rps", type=bounded_number(.1, MAX_RPS), default=5.0,
                        help="constant rate, or peak rate for ramp/spike; default: 5")
    parser.add_argument("--duration", type=bounded_number(1, MAX_DURATION), default=30.0,
                        help="total schedule duration in seconds; default: 30")
    parser.add_argument("--max-p95-ms", type=bounded_number(1, 60_000), default=500.0)
    parser.add_argument("--max-error-rate", type=bounded_number(0, 1), default=.01)
    args = parser.parse_args()
    target, context = prepare(parser, args)
    if args.profile == "ramp":
        stages = [Stage(f"ramp-{index}", args.duration / 4, args.rps * index / 4)
                  for index in range(1, 5)]
    elif args.profile == "spike":
        stages = [Stage("baseline", args.duration * .4, args.rps / 5),
                  Stage("spike", args.duration * .2, args.rps),
                  Stage("recovery", args.duration * .4, args.rps / 5)]
    else:
        stages = [Stage(args.profile, args.duration, args.rps)]
    recorder = Recorder(args, "http-load")
    reason, details = run_load(args, target, context, recorder, stages)
    report = recorder.save(args, target, reason, {"workload": details})
    summary = report["summary"]
    checks = {
        "schedule_completed": reason == "completed",
        "has_samples": summary["requests"] > 0,
        "p95": (summary["latency_ms"]["p95"] is not None and
                summary["latency_ms"]["p95"] <= args.max_p95_ms),
        "failure_rate": (summary["failure_rate"] is not None and
                         summary["failure_rate"] <= args.max_error_rate),
        "generator_kept_up": details["dropped_busy"] == 0 and details["dropped_scheduler"] == 0,
    }
    # Persist criteria alongside measurements, including failures caused by the generator.
    import json
    report["checks"] = checks
    report["thresholds"] = {"max_p95_ms": args.max_p95_ms, "max_error_rate": args.max_error_rate}
    (recorder.output / "summary.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print("checks: " + ", ".join(f"{key}={'PASS' if value else 'FAIL'}" for key, value in checks.items()))
    return 130 if reason == "interrupted" else (0 if all(checks.values()) else 1)


if __name__ == "__main__":
    raise SystemExit(guarded_main(main))
