#!/usr/bin/env python3
"""
Bài 06: Dummy Systemd Service
Chạy như một daemon nền đơn giản: vừa phục vụ HTTP nhẹ trên cổng 8000
(để test luôn Reverse Proxy ở Bài 05), vừa ghi heartbeat log ra stdout
để theo dõi qua journalctl.
"""

from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
import signal
import sys
import threading
import time
from datetime import datetime, timezone

PORT = int(os.environ.get("PORT", "8000"))
HEARTBEAT_SECONDS = int(os.environ.get("HEARTBEAT_SECONDS", "10"))
_running = True


class StatusHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        if self.path in ("/", "/health", "/api/v1/health"):
            payload = {
                "status": "ok",
                "service": "dummy-worker",
                "pid": os.getpid(),
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
            body = json.dumps(payload).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        if self.path in ("/crash", "/api/v1/crash"):
            # Endpoint cố tình gây crash để test cơ chế Restart=always của systemd
            print("[ERROR] Nhận lệnh /crash -> thoát tiến trình với exit code 1!", flush=True)
            os._exit(1)

        self.send_response(404)
        self.end_headers()

    def log_message(self, format: str, *args) -> None:
        print(f"[HTTP] {self.address_string()} - {format % args}", flush=True)


def heartbeat_loop() -> None:
    while _running:
        now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        print(f"[HEARTBEAT] dummy-worker sống khỏe tại {now} (PID={os.getpid()})", flush=True)
        time.sleep(HEARTBEAT_SECONDS)


def handle_sigterm(signum, frame) -> None:
    global _running
    print(f"[INFO] Nhận tín hiệu {signum}, đang tắt service êm ái...", flush=True)
    _running = False
    sys.exit(0)


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, handle_sigterm)
    signal.signal(signal.SIGINT, handle_sigterm)

    worker = threading.Thread(target=heartbeat_loop, daemon=True)
    worker.start()

    server = HTTPServer(("127.0.0.1", PORT), StatusHandler)
    print(f"[INFO] dummy-worker đang lắng nghe tại http://127.0.0.1:{PORT}", flush=True)
    server.serve_forever()
