#!/usr/bin/env bash
# ==============================================================================
# Bài 10 (Bắt buộc): Kiểm thử Restore PostgreSQL ra database test riêng
# Cách dùng: ./restore-postgres.sh /var/backups/postgres/appdb_20261217_020000.sql.gz
# ==============================================================================
set -euo pipefail

BACKUP_FILE="${1:-}"
CONTAINER_NAME="${CONTAINER_NAME:-lab-postgres}"
DB_USER="${DB_USER:-appuser}"
TEST_DB="${TEST_DB:-appdb_restore_test}"

if [[ -z "${BACKUP_FILE}" || ! -f "${BACKUP_FILE}" ]]; then
  echo "Cách dùng: $0 <đường_dẫn_file_backup.sql.gz>" >&2
  exit 1
fi

echo "=== 1. Tạo lại database trống '${TEST_DB}' để kiểm chứng restore ==="
docker exec "${CONTAINER_NAME}" psql -U "${DB_USER}" -d postgres -c "DROP DATABASE IF EXISTS ${TEST_DB};"
docker exec "${CONTAINER_NAME}" psql -U "${DB_USER}" -d postgres -c "CREATE DATABASE ${TEST_DB};"

echo "=== 2. Đang restore từ ${BACKUP_FILE} vào '${TEST_DB}' ==="
gunzip -c "${BACKUP_FILE}" | docker exec -i "${CONTAINER_NAME}" psql -v ON_ERROR_STOP=1 -U "${DB_USER}" -d "${TEST_DB}"

echo "=== 3. Kiểm tra dữ liệu đã khôi phục ==="
docker exec "${CONTAINER_NAME}" psql -U "${DB_USER}" -d "${TEST_DB}" -c "\dt" -c "SELECT COUNT(*) AS restored_visits FROM visits;"

echo "[OK] Restore kiểm chứng thành công trên '${TEST_DB}'!"
