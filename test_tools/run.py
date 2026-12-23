#!/usr/bin/env python3
"""Single entry point for the server testing toolkit (Python 3.10+)."""

from pathlib import Path
import runpy
import sys


TOOLS = {
    "baseline": "01-http-baseline",
    "lab": "02-http-incident-lab",
    "log-review": "03-access-log-review",
    "http-load": "04-http-load",
    "rate-limit": "05-rate-limit-check",
    "health-watch": "06-health-watch",
}


def main():
    if len(sys.argv) < 2 or sys.argv[1] in ("--help", "-h", "list"):
        print("Usage: python test_tools/run.py <tool> [options]\n")
        for name, directory in TOOLS.items():
            print(f"  {name:14} {directory}/run.py")
        print("\nEach tool: python test_tools/run.py <tool> --help")
        return 0
    name = sys.argv[1]
    if name not in TOOLS:
        print(f"Unknown tool: {name}. Use 'list'.", file=sys.stderr)
        return 2
    script = Path(__file__).resolve().parent / TOOLS[name] / "run.py"
    sys.argv = [str(script), *sys.argv[2:]]
    runpy.run_path(str(script), run_name="__main__")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
