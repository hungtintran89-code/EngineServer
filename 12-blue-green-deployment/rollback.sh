#!/usr/bin/env bash
# ==============================================================================
# Bài 12: Rollback tức thì về môi trường trước đó (Blue <-> Green)
# ==============================================================================
set -euo pipefail

UPSTREAM_FILE="$(dirname "$0")/nginx/upstream.conf"

if grep -q "app-blue" "${UPSTREAM_FILE}"; then
  CURRENT="blue"
  PREVIOUS="green"
else
  CURRENT="green"
  PREVIOUS="blue"
fi

echo "=== Kiểm tra container dự phòng app-${PREVIOUS} có đang chạy không ==="
if ! docker ps --format '{{.Names}}' | grep -qx "bg-app-${PREVIOUS}"; then
  echo "[ERROR] Container bg-app-${PREVIOUS} không chạy nên không thể rollback tức thì!" >&2
  exit 1
fi

echo "=== Chuyển Nginx từ ${CURRENT^^} -> ${PREVIOUS^^} ==="
cat <<EOF > "${UPSTREAM_FILE}"
upstream active_backend {
    server app-${PREVIOUS}:5000;
}
EOF

docker compose exec -T nginx-proxy nginx -t
docker compose exec -T nginx-proxy nginx -s reload

echo "[OK] Đã rollback về ${PREVIOUS^^}!"
curl -s http://127.0.0.1:8080/
echo ""
