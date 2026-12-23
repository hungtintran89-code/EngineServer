"""
Bài 08: Multi-Container Application (Flask + PostgreSQL + Redis).
- Redis: đếm lượt truy cập nhanh (cache/counter).
- PostgreSQL: lưu lịch sử ghi nhận request bền vững qua Docker Volume.
"""

import os
from flask import Flask, jsonify, request
import psycopg
import redis

app = Flask(__name__)

DATABASE_URL = os.environ["DATABASE_URL"]
REDIS_HOST = os.environ.get("REDIS_HOST", "redis")
REDIS_PORT = int(os.environ.get("REDIS_PORT", "6379"))

redis_client = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, decode_responses=True)


def init_db() -> None:
    """Tạo bảng mẫu nếu chưa tồn tại."""
    with psycopg.connect(DATABASE_URL) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS visits (
                    id SERIAL PRIMARY KEY,
                    visitor_ip VARCHAR(64) NOT NULL,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                );
                """
            )
            conn.commit()


@app.get("/")
def index():
    init_db()
    cache_hits = redis_client.incr("page_hits")
    client_ip = request.headers.get("X-Real-IP", request.remote_addr or "unknown")

    with psycopg.connect(DATABASE_URL) as conn:
        with conn.cursor() as cur:
            cur.execute("INSERT INTO visits (visitor_ip) VALUES (%s);", (client_ip,))
            cur.execute("SELECT COUNT(*) FROM visits;")
            total_db_visits = cur.fetchone()[0]
            conn.commit()

    return jsonify(
        {
            "status": "ok",
            "redis_hits": cache_hits,
            "postgres_total_visits": total_db_visits,
            "your_ip": client_ip,
        }
    )


@app.get("/health")
def health():
    try:
        redis_ok = redis_client.ping()
        with psycopg.connect(DATABASE_URL, connect_timeout=2) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1;")
        return jsonify({"status": "healthy", "redis": redis_ok, "postgres": True}), 200
    except Exception as exc:
        return jsonify({"status": "unhealthy", "error": str(exc)}), 503


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
