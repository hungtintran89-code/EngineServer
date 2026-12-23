"""
Bài 12: Blue-Green Deployment App
Trả về APP_COLOR (blue/green) và APP_VERSION để kiểm chứng chuyển luồng zero-downtime.
"""

import os
import socket
from flask import Flask, jsonify

app = Flask(__name__)

APP_COLOR = os.environ.get("APP_COLOR", "blue")
APP_VERSION = os.environ.get("APP_VERSION", "v1.0.0")


@app.get("/")
def index():
    return jsonify(
        {
            "color": APP_COLOR,
            "version": APP_VERSION,
            "container": socket.gethostname(),
        }
    )


@app.get("/health")
def health():
    return jsonify({"status": "healthy", "color": APP_COLOR, "version": APP_VERSION}), 200


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
