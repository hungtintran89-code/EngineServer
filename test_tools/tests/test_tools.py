"""Integration tests use only ephemeral local HTTP servers and temporary reports."""

from datetime import datetime, timezone
from contextlib import contextmanager
from email.utils import format_datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import importlib.util
import json
from pathlib import Path
import socket
import subprocess
import sys
import shutil
import threading
import time
import unittest
import uuid


ROOT = Path(__file__).resolve().parents[1]
TEST_TEMP = ROOT / "results" / "_tests"
assert TEST_TEMP.resolve().is_relative_to(ROOT)
TEST_TEMP.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(ROOT))
from _shared import Client, Target, percentile, retry_after_seconds
import ssl


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def handle(self):
        try:
            super().handle()
        except ConnectionResetError:
            pass

    def do_HEAD(self):
        self.do_GET(head=True)

    def do_GET(self, head=False):
        with self.server.lock:
            self.server.calls.append((self.path, time.monotonic()))
            count = sum(path == self.path for path, _ in self.server.calls)
        code, body, retry = 200, b"ok", None
        if self.path == "/error":
            code = 503
        elif self.path == "/slow":
            time.sleep(.12)
        elif self.path == "/large":
            body = b"a" * 70_000
        elif self.path == "/redirect":
            code = 302
        elif self.path == "/limited" and count == 3:
            code, retry = 429, "0"
        elif self.path == "/defer":
            code, retry = 429, "600"
        elif self.path == "/recovering" and count in (2, 3):
            code = 503
        self.send_response(code)
        self.send_header("Content-Length", str(len(body)))
        if retry is not None:
            self.send_header("Retry-After", retry)
        if code == 302:
            self.send_header("Location", "/must-not-follow")
        self.end_headers()
        if not head:
            try:
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                pass


class LocalServer:
    def __enter__(self):
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.server.daemon_threads = True
        self.server.calls = []
        self.server.lock = threading.Lock()
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        return self

    def __exit__(self, *args):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=3)


@contextmanager
def test_directory():
    # Inherit workspace ACLs: Python 3.13 mkdtemp(mode=0700) excludes sandbox identities on Windows.
    directory = TEST_TEMP / uuid.uuid4().hex
    directory.mkdir()
    try:
        yield directory
    finally:
        resolved = directory.resolve()
        if not resolved.is_relative_to(TEST_TEMP.resolve()):
            raise ValueError("temporary directory escaped the test workspace")
        shutil.rmtree(resolved)


def run_tool(tool, url, *options):
    with test_directory() as directory:
        output = Path(directory) / "report"
        result = subprocess.run(
            [sys.executable, str(ROOT / "run.py"), tool, "--url", url,
             "--output", str(output), *options],
            capture_output=True, text=True, timeout=20,
        )
        if not (output / "summary.json").exists():
            raise AssertionError(f"Report absent; exit={result.returncode}\n{result.stdout}\n{result.stderr}")
        report = json.loads((output / "summary.json").read_text(encoding="utf-8"))
        csv_data = (output / "samples.csv").read_text(encoding="utf-8")
        return result, report, csv_data


class ParsingTests(unittest.TestCase):
    def test_url_validation_and_redaction_inputs(self):
        for url in ("ftp://localhost/", "http://user:pass@localhost/", "http://localhost/#x",
                    "http://localhost:0/", "http://localhost/a\nb", "http://localhost:99999/"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                Target.parse(url)
        self.assertEqual(Target.parse("https://[::1]:8443/health?x=2").port, 8443)
        self.assertEqual(Target.parse("http://localhost/đo").path, "/%C4%91o")

    def test_retry_after_both_formats(self):
        now = 1_800_000_000
        future = format_datetime(datetime.fromtimestamp(now + 10, timezone.utc), usegmt=True)
        self.assertEqual(retry_after_seconds("5", now), 5)
        self.assertEqual(retry_after_seconds(future, now), 10)
        self.assertIsNone(retry_after_seconds("NaN", now))
        self.assertIsNone(retry_after_seconds("-1", now))
        self.assertEqual(percentile([4, 1, 3, 2], .95), 4)


class IntegrationTests(unittest.TestCase):
    def test_constant_load_paced_with_reports(self):
        with LocalServer() as server:
            result, report, csv_data = run_tool("http-load", server.url + "/ok?secret=abc",
                                                "--rps", "8", "--duration", "1")
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(report["summary"]["requests"], 8)
            self.assertTrue(all(report["checks"].values()))
            self.assertNotIn("secret", json.dumps(report) + csv_data)
            calls = [when for _, when in server.server.calls]
            self.assertGreaterEqual(min(b - a for a, b in zip(calls, calls[1:])), .08)

    def test_all_profile_schedules(self):
        with LocalServer() as server:
            for profile, count in (("ramp", 4), ("spike", 3), ("soak", 1)):
                with self.subTest(profile=profile):
                    result, report, _ = run_tool("http-load", server.url + "/ok", "--rps", "8",
                                                 "--duration", "1", "--profile", profile)
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                    self.assertEqual(len(report["workload"]["stages"]), count)

    def test_generator_saturation_is_visible(self):
        with LocalServer() as server:
            result, report, _ = run_tool("http-load", server.url + "/slow", "--rps", "30",
                                         "--duration", "1", "--concurrency", "1")
            self.assertEqual(result.returncode, 1)
            self.assertGreater(report["workload"]["dropped_busy"], 0)
            self.assertFalse(report["checks"]["generator_kept_up"])
            self.assertEqual(report["summary"]["transport_errors"], 0)

    def test_server_error_circuit_stops_early(self):
        with LocalServer() as server:
            result, report, _ = run_tool("http-load", server.url + "/error", "--rps", "30",
                                         "--duration", "3")
            self.assertEqual(result.returncode, 1)
            self.assertEqual(report["stop_reason"], "circuit_error_rate")
            self.assertLess(report["summary"]["requests"], 40)

    def test_latency_circuit(self):
        with LocalServer() as server:
            result, report, _ = run_tool("http-load", server.url + "/slow", "--rps", "25",
                                         "--duration", "3", "--concurrency", "8", "--abort-p95-ms", "50")
            self.assertEqual(result.returncode, 1)
            self.assertEqual(report["stop_reason"], "circuit_latency")

    def test_rate_limit_and_recovery(self):
        with LocalServer() as server:
            result, report, _ = run_tool("rate-limit", server.url + "/limited", "--rates", "10",
                                         "--stage-seconds", "2", "--cooldown", ".1", "--max-wait", "1")
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(report["rate_limit_check"]["recovery"], "healthy")
            self.assertEqual(report["summary"]["requests"], 4)

    def test_retry_after_budget_does_not_retry_early(self):
        with LocalServer() as server:
            result, report, _ = run_tool("rate-limit", server.url + "/defer", "--rates", "10",
                                         "--stage-seconds", "1", "--cooldown", ".1", "--max-wait", "1")
            self.assertEqual(result.returncode, 1)
            self.assertEqual(report["rate_limit_check"]["recovery"], "deferred_retry_after_exceeds_budget")
            self.assertEqual(len(server.server.calls), 1)

    def test_no_429_is_inconclusive(self):
        with LocalServer() as server:
            result, report, _ = run_tool("rate-limit", server.url + "/ok", "--rates", "1",
                                         "--stage-seconds", "1")
            self.assertEqual(result.returncode, 1)
            self.assertFalse(report["rate_limit_check"]["observed_429"])

    def test_health_transitions_and_open_outage(self):
        with LocalServer() as server:
            result, report, _ = run_tool("health-watch", server.url + "/recovering",
                                         "--duration", "2.1", "--interval", ".5")
            self.assertEqual(result.returncode, 1)
            self.assertEqual([s["state"] for s in report["transitions"]],
                             ["healthy", "unhealthy", "healthy"])
            self.assertEqual(len(report["outages"]), 1)
            self.assertIsNotNone(report["outages"][0]["observed_end_s"])

    def test_healthy_watch_and_head(self):
        with LocalServer() as server:
            result, report, _ = run_tool("health-watch", server.url + "/ok", "--method", "HEAD",
                                         "--duration", "1", "--interval", ".5")
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(report["summary"]["body_bytes_read"], 0)

    def test_redirect_is_not_followed(self):
        with LocalServer() as server:
            result, report, _ = run_tool("http-load", server.url + "/redirect", "--rps", "1",
                                         "--duration", "1")
            self.assertEqual(result.returncode, 1)
            self.assertEqual(report["summary"]["status_counts"], {"302": 1})
            self.assertEqual([path for path, _ in server.server.calls], ["/redirect"])

    def test_request_budget_includes_recovery(self):
        with LocalServer() as server:
            result, report, _ = run_tool("rate-limit", server.url + "/limited", "--rates", "10",
                                         "--stage-seconds", "1", "--max-requests", "3", "--cooldown", ".1")
            self.assertEqual(result.returncode, 1)
            self.assertEqual(report["summary"]["requests"], 3)
            self.assertEqual(report["rate_limit_check"]["recovery"], "request_budget_exhausted")

    def test_connection_failure_is_reported(self):
        with socket.socket() as reserved:
            reserved.bind(("127.0.0.1", 0))
            port = reserved.getsockname()[1]
            result, report, _ = run_tool("http-load", f"http://127.0.0.1:{port}/", "--rps", "1",
                                         "--duration", "1", "--timeout", ".1")
        self.assertEqual(result.returncode, 1)
        self.assertGreater(report["summary"]["transport_errors"], 0)

    def test_body_cap_and_connection_reuse(self):
        with LocalServer() as server:
            client = Client(Target.parse(server.url + "/large"), 1, ssl.create_default_context())
            try:
                first = client.request("test", time.monotonic())
                second = client.request("test", time.monotonic())
                self.assertTrue(first.body_capped and second.body_capped)
                self.assertFalse(first.error or second.error)
                self.assertLessEqual(first.body_bytes, 65_537)
            finally:
                client.close()

    def test_existing_output_is_not_overwritten(self):
        with test_directory() as directory:
            result = subprocess.run([sys.executable, str(ROOT / "run.py"), "http-load",
                                     "--url", "http://127.0.0.1/", "--output", str(directory)],
                                    capture_output=True, text=True, timeout=10)
            self.assertEqual(result.returncode, 2)
            self.assertFalse((Path(directory) / "summary.json").exists())

    def test_invalid_arguments_make_no_requests(self):
        with LocalServer() as server:
            for options in (("http-load", "--rps", "101"), ("http-load", "--rps", "nan"),
                            ("rate-limit", "--rates", "5,1"), ("health-watch", "--concurrency", "2")):
                with self.subTest(options=options):
                    result = subprocess.run([sys.executable, str(ROOT / "run.py"), options[0],
                                             "--url", server.url, *options[1:]],
                                            capture_output=True, text=True, timeout=10)
                    self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
            self.assertEqual(server.server.calls, [])

    def test_existing_lab_dynamic_routes(self):
        spec = importlib.util.spec_from_file_location("incident_lab", ROOT / "02-http-incident-lab" / "run.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        with module.LabServer(("127.0.0.1", 0), 0, .2) as server:
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            client = Client(Target.parse(f"http://127.0.0.1:{server.server_port}/limited"),
                            1, ssl.create_default_context())
            try:
                samples = [client.request("lab", time.monotonic()) for _ in range(6)]
                self.assertEqual([s.status for s in samples], [200] * 5 + [429])
                time.sleep(1.05)
                self.assertEqual(client.request("lab", time.monotonic()).status, 200)
            finally:
                client.close()
                server.shutdown()
                thread.join(timeout=3)


if __name__ == "__main__":
    unittest.main(verbosity=2)
