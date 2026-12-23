#!/usr/bin/env python3
"""Serve fixed HTTP incident scenarios on the IPv4 loopback interface."""

import argparse
from collections import deque
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import threading
from time import monotonic, sleep


class LabServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address, outage_after=5.0, outage_for=5.0):
        super().__init__(address, LabHandler)
        self.rate_lock = threading.Lock()
        self.arrivals = deque()
        self.started = monotonic()
        self.outage_after = outage_after
        self.outage_for = outage_for


class LabHandler(BaseHTTPRequestHandler):
    def do_HEAD(self):
        self.respond(include_body=False)

    def do_GET(self):
        self.respond(include_body=True)

    def respond(self, include_body):
        status = HTTPStatus.OK
        retry_after = None
        match self.path:
            case "/health":
                message = "Healthy"
            case "/slow":
                sleep(0.35)
                message = "Healthy after a simulated 350 ms delay"
            case "/rate-limited":
                status = HTTPStatus.TOO_MANY_REQUESTS
                retry_after = "5"
                message = "Simulated client rate limit"
            case "/limited":
                with self.server.rate_lock:
                    now = monotonic()
                    while self.server.arrivals and self.server.arrivals[0] <= now - 1:
                        self.server.arrivals.popleft()
                    if len(self.server.arrivals) >= 5:
                        status = HTTPStatus.TOO_MANY_REQUESTS
                        retry_after = "1"
                    else:
                        self.server.arrivals.append(now)
                message = "Sliding window lab: at most 5 accepted requests per second"
            case "/recovering":
                elapsed = monotonic() - self.server.started
                if self.server.outage_after <= elapsed < self.server.outage_after + self.server.outage_for:
                    status = HTTPStatus.SERVICE_UNAVAILABLE
                    retry_after = "1"
                message = "Timed outage lab"
            case "/unavailable":
                status = HTTPStatus.SERVICE_UNAVAILABLE
                retry_after = "10"
                message = "Simulated temporary service outage"
            case _:
                status = HTTPStatus.NOT_FOUND
                message = "Unknown lab route"

        body = (message + "\n").encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        if retry_after is not None:
            self.send_header("Retry-After", retry_after)
        self.end_headers()
        if include_body:
            try:
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                pass


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8080, help="local TCP port, default: 8080")
    parser.add_argument("--outage-after", type=float, default=5.0,
                        help="/recovering becomes unhealthy this many seconds after startup")
    parser.add_argument("--outage-for", type=float, default=5.0,
                        help="duration of the /recovering outage in seconds")
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("--port must be between 1 and 65535")
    if not 0 <= args.outage_after <= 3600 or not 0 <= args.outage_for <= 3600:
        parser.error("outage timing must be between 0 and 3600 seconds")
    try:
        with LabServer(("127.0.0.1", args.port), args.outage_after, args.outage_for) as server:
            print(f"Listening on http://127.0.0.1:{args.port}/health (Ctrl+C to stop)", flush=True)
            server.serve_forever()
    except KeyboardInterrupt:
        print("\nLab stopped.")
    except OSError as error:
        parser.exit(1, f"Could not start the lab: {error}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
