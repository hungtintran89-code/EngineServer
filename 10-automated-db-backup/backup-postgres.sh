#!/usr/bin/env bash
# ==============================================================================
# Bài 10: Automated PostgreSQL Backup Script (tương thích container ở Bài 08)
# Chức năng:
#   - Dump database từ container Postgres (hoặc sửa lại dùng pg_dump trực tiếp)
#   - Nén gzip kèm timestamp
#   - Kiểm tra file backup hợp lệ (không rỗng)
#   - Xóa bản backup cũ hơn RETENTION_DAYS ngày
# ==============================================================================
set -euo pipefail

CONTAINER_NAME="${CONTAINER_NAME:-lab-postgres}"
DB_NAME="${DB_NAME:-appdb}"
DB_USER="${DB_USER:-appuser}"
BACKUP_DIR="${BACKUP_DIR:-/var/backups/postgres}"
RETENTION_DAYS="${RETENTION_DAYS:-7}"

TIMESTAMP="$(date '+%Y%m%d_%H%M%S')"
BACKUP_FILE="${BACKUP_DIR}/${DB_NAME}_${TIMESTAMP}.sql.gz"
TMP_FILE="${BACKUP_FILE}.tmp"

mkdir -p "${BACKUP_DIR}"

echo "[$(date -Is)] Bắt đầu backup database '${DB_NAME}' từ container '${CONTAINER_NAME}'..."

if ! docker ps --format '{{.Names}}' | grep -qx "${CONTAINER_NAME}"; then
  echo "[ERROR] Container '${CONTAINER_NAME}' không đang chạy!" >&2
  exit 1
fi

# Dump và nén atomic qua file .tmp để tránh file hỏng nếu bị ngắt giữa chừng
docker exec "${CONTAINER_NAME}" pg_dump -U "${DB_USER}" -d "${DB_NAME}" --clean --if-exists | gzip > "${TMP_FILE}"

# Kiểm tra file nén hợp lệ và không rỗng
if [[ ! -s "${TMP_FILE}" ]] || ! gzip -t "${TMP_FILE}"; then
  rm -f "${TMP_FILE}"
  echo "[ERROR] File backup bị rỗng hoặc lỗi gzip!" >&2
  exit 1
fi

mv "${TMP_FILE}" "${BACKUP_FILE}"
chmod 600 "${BACKUP_FILE}"
echo "[$(date -Is)] Backup thành công: ${BACKUP_FILE} ($(du -h "${BACKUP_FILE}" | cut -f1))"

# Dọn dẹp các bản backup cũ hơn RETENTION_DAYS ngày
DELETED=$(find "${BACKUP_DIR}" -type f -name "${DB_NAME}_*.sql.gz" -mtime +"${RETENTION_DAYS}" -print -delete | wc -l)
echo "[$(date -Is)] Đã dọn ${DELETED} file backup cũ hơn ${RETENTION_DAYS} ngày."
