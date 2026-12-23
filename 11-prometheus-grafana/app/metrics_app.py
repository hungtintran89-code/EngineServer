"""
Bài 11: Ứng dụng Python Flask tích hợp Prometheus Metrics (/metrics).
"""

import os
import random
import time
from flask import Flask, Response, jsonify, request
from prometheus_client import Counter, Histogram, generate_latest, CONTENT_TYPE_LATEST

app = Flask(__name__)

REQUEST_COUNT = Counter(
    "app_http_requests_total",
    "Total HTTP requests processed",
    ["method", "endpoint", "http_status"],
)
REQUEST_LATENCY = Histogram(
    "app_http_request_duration_seconds",
    "HTTP request latency in seconds",
    ["endpoint"],
)


@app.before_request
def start_timer():
    request._start_time = time.perf_counter()


@app.after_request
def record_metrics(response):
    if request.path != "/metrics":
        elapsed = time.perf_counter() - getattr(request, "_start_time", time.perf_counter())
        REQUEST_COUNT.labels(request.method, request.path, str(response.status_code)).inc()
        REQUEST_LATENCY.labels(request.path).observe(elapsed)
    return response


@app.get("/")
def index():
    # Giả lập độ trễ nhỏ để biểu đồ Histogram trên Grafana sinh động
    time.sleep(random.uniform(0.01, 0.12))
    return jsonify({"service": "monitored-app", "status": "ok"})


@app.get("/simulate-error")
def simulate_error():
    """Endpoint test kích hoạt rule cảnh báo lỗi 5xx trên Prometheus."""
    return jsonify({"error": "simulated internal server error"}), 500


@app.get("/metrics")
def metrics():
    return Response(generate_latest(), mimetype=CONTENT_TYPE_LATEST)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "5000")))
