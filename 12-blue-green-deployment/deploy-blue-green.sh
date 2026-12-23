#!/usr/bin/env bash
# ==============================================================================
# Bài 12: Script Deploy Blue-Green Zero-Downtime
# Cách dùng: ./deploy-blue-green.sh [version_mới]
# Ví dụ    : ./deploy-blue-green.sh v2.0.0
# ==============================================================================
set -euo pipefail

NEW_VERSION="${1:-v2.0.0}"
UPSTREAM_FILE="$(dirname "$0")/nginx/upstream.conf"

if grep -q "app-blue" "${UPSTREAM_FILE}"; then
  CURRENT="blue"
  TARGET="green"
  export GREEN_VERSION="${NEW_VERSION}"
else
  CURRENT="green"
  TARGET="blue"
  export BLUE_VERSION="${NEW_VERSION}"
fi

echo "=== [1/4] Đang chạy: ${CURRENT^^} -> Triển khai bản mới (${NEW_VERSION}) lên: ${TARGET^^} ==="
docker compose --profile green up -d --build --force-recreate "app-${TARGET}"

echo "=== [2/4] Chờ healthcheck của app-${TARGET} pass... ==="
MAX_RETRIES=20
READY=0
for i in $(seq 1 "${MAX_RETRIES}"); do
  if docker compose --profile green exec -T "app-${TARGET}" python -c \
    "import urllib.request; urllib.request.urlopen('http://127.0.0.1:5000/health', timeout=2)" &>/dev/null; then
    READY=1
    break
  fi
  echo "  Đang đợi app-${TARGET} sẵn sàng (${i}/${MAX_RETRIES})..."
  sleep 1
done

if [[ "${READY}" -ne 1 ]]; then
  echo "[ERROR] app-${TARGET} không vượt qua healthcheck! Giữ nguyên traffic ở ${CURRENT^^}." >&2
  exit 1
fi
echo "[OK] app-${TARGET} đã khỏe mạnh (healthy)!"

echo "=== [3/4] Chuyển Nginx upstream sang app-${TARGET} và reload không rớt kết nối ==="
cat <<EOF > "${UPSTREAM_FILE}"
upstream active_backend {
    server app-${TARGET}:5000;
}
EOF

docker compose exec -T nginx-proxy nginx -t
docker compose exec -T nginx-proxy nginx -s reload

echo "=== [4/4] Hoàn tất! Kiểm tra phản hồi thực tế qua Nginx (port 8080) ==="
curl -s http://127.0.0.1:8080/
echo ""
echo "[MẸO] Container app-${CURRENT} vẫn được giữ ở chế độ standby để rollback tức thì bằng ./rollback.sh"
