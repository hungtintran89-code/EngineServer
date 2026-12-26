"""
Bài 07: Ứng dụng Python Flask đơn giản để đóng gói bằng Multi-Stage Dockerfile.
"""

import os
import platform
import socket
from datetime import datetime, timezone
from flask import Flask, jsonify

app = Flask(__name__)
APP_VERSION = os.environ.get("APP_VERSION", "1.0.0")


@app.get("/")
def index():
    return jsonify(
        {
            "message": "Hello from Zero-Trust Tailscale SSH CI/CD v2!",
            "deployed_via": "GitHub Actions + Tailscale SSH",
            "version": APP_VERSION,
            "hostname": socket.gethostname(),
        }
    )


@app.get("/ping")
def ping():
    return jsonify({"pong": True, "version": APP_VERSION}), 200


@app.get("/health")
def health():
    return jsonify({"status": "healthy"}), 200


@app.get("/info")
def info():
    return jsonify(
        {
            "python_version": platform.python_version(),
            "platform": platform.platform(),
            "time_utc": datetime.now(timezone.utc).isoformat(),
        }
    )


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "5000")))
