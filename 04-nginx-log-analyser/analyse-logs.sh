#!/usr/bin/env bash
# ==============================================================================
# Bài 04: Nginx Access Log Analyser
# Cách dùng: ./analyse-logs.sh [đường_dẫn_file_log]
# Mặc định đọc ./sample-access.log nếu không truyền tham số.
# ==============================================================================
set -euo pipefail

LOG_FILE="${1:-$(dirname "$0")/sample-access.log}"

if [[ ! -f "${LOG_FILE}" ]]; then
  echo "[ERROR] Không tìm thấy file log: ${LOG_FILE}" >&2
  exit 1
fi

echo "=================================================="
echo "Phân tích file: ${LOG_FILE}"
echo "Tổng số request: $(wc -l < "${LOG_FILE}")"
echo "=================================================="

echo -e "\nTop 5 IP addresses with the most requests:"
awk '{print $1}' "${LOG_FILE}" | sort | uniq -c | sort -nr | head -n 5 | awk '{printf "  %s - %s requests\n", $2, $1}'

echo -e "\nTop 5 most requested paths:"
awk -F'"' '{print $2}' "${LOG_FILE}" | awk '{print $2}' | sort | uniq -c | sort -nr | head -n 5 | awk '{printf "  %s - %s requests\n", $2, $1}'

echo -e "\nTop 5 response status codes:"
awk -F'"' '{print $3}' "${LOG_FILE}" | awk '{print $1}' | sort | uniq -c | sort -nr | head -n 5 | awk '{printf "  %s - %s requests\n", $2, $1}'

echo -e "\nTop 5 user agents:"
awk -F'"' '{print $6}' "${LOG_FILE}" | sort | uniq -c | sort -nr | head -n 5 | awk '{count=$1; $1=""; sub(/^ /, ""); printf "  %s - %s requests\n", $0, count}'
