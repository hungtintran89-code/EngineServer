#!/usr/bin/env bash
# ==============================================================================
# Server Health & Incident Triage Script (Debian 12/13)
# Dùng để kiểm tra thủ công toàn diện trạng thái server khi SSH vào máy:
#   1. Tài nguyên phần cứng (CPU/iowait, Load/Core, RAM/Swap, Disk & Inode)
#   2. Top tiến trình CPU & RAM (lọc bỏ chính lệnh ps)
#   3. Dịch vụ systemd, Docker containers (nếu có) & các cổng TCP đang LISTEN
#   4. Phân tích nhanh HTTP log (2xx/4xx/5xx), OOM Killer & Failed SSH logins
#
# Cách dùng:
#   ./tools/server-health.sh                             # Tự dò access log
#   ./tools/server-health.sh /var/log/nginx/access.log   # Chỉ định file log
#   CPU_WARN=60 MEM_WARN=70 ./tools/server-health.sh     # Tùy chỉnh ngưỡng
#
# Exit code chuẩn monitoring: 0 = OK | 1 = WARN | 2 = CRIT
# ==============================================================================
set -euo pipefail
export LC_ALL=C

# --- Ngưỡng cảnh báo (có thể ghi đè qua biến môi trường) ---
CPU_WARN="${CPU_WARN:-75}"
CPU_CRIT="${CPU_CRIT:-90}"
MEM_WARN="${MEM_WARN:-80}"
MEM_CRIT="${MEM_CRIT:-90}"
DISK_WARN="${DISK_WARN:-80}"
DISK_CRIT="${DISK_CRIT:-90}"
INODE_WARN="${INODE_WARN:-80}"
INODE_CRIT="${INODE_CRIT:-90}"
HTTP_5XX_WARN="${HTTP_5XX_WARN:-1}"
HTTP_5XX_CRIT="${HTTP_5XX_CRIT:-10}"

LOG_FILE="${1:-}"
OVERALL_STATUS=0   # 0=OK, 1=WARN, 2=CRIT
ISSUES=()

# --- Màu ANSI (tự tắt khi pipe/redirect ra file) ---
if [[ -t 1 ]]; then
  C_RESET="\033[0m"
  C_BOLD="\033[1m"
  C_DIM="\033[2m"
  C_GREEN="\033[32m"
  C_YELLOW="\033[33m"
  C_RED="\033[31m"
  C_CYAN="\033[36m"
else
  C_RESET="" C_BOLD="" C_DIM="" C_GREEN="" C_YELLOW="" C_RED="" C_CYAN=""
fi

bump_status() {
  local level="$1" msg="$2"
  ISSUES+=("${msg}")
  if (( level > OVERALL_STATUS )); then
    OVERALL_STATUS="${level}"
  fi
}

badge() {
  case "$1" in
    0) printf "${C_GREEN}[ OK ]${C_RESET}" ;;
    1) printf "${C_YELLOW}[WARN]${C_RESET}" ;;
    2) printf "${C_RED}[CRIT]${C_RESET}" ;;
    *) printf "${C_DIM}[INFO]${C_RESET}" ;;
  esac
}

section() {
  printf "\n${C_CYAN}${C_BOLD}▶ %s${C_RESET}\n" "$1"
  printf "${C_DIM}%s${C_RESET}\n" "------------------------------------------------------------------------"
}

check_threshold() {
  awk -v v="$1" -v w="$2" -v c="$3" 'BEGIN {
    if (v + 0 >= c + 0) print 2;
    else if (v + 0 >= w + 0) print 1;
    else print 0;
  }'
}

# ==============================================================================
# HEADER
# ==============================================================================
HOST_NAME="$(hostname)"
NOW_STR="$(date '+%Y-%m-%d %H:%M:%S %Z')"
IP_LIST="$(hostname -I 2>/dev/null | xargs || echo 'N/A')"
OS_NAME="Linux"
[[ -f /etc/os-release ]] && OS_NAME="$(. /etc/os-release && echo "${PRETTY_NAME:-Linux}")"

printf "${C_BOLD}========================================================================${C_RESET}\n"
printf "${C_BOLD}  SERVER HEALTH & TRIAGE REPORT  |  %s${C_RESET}\n" "${HOST_NAME}"
printf "  Time : %s  |  IP: %s\n" "${NOW_STR}" "${IP_LIST}"
printf "  OS   : %s  |  Kernel: %s\n" "${OS_NAME}" "$(uname -r)"
printf "  Up   : %s\n" "$(uptime -p 2>/dev/null || uptime)"
printf "${C_BOLD}========================================================================${C_RESET}\n"

# ==============================================================================
# 1. TÀI NGUYÊN PHẦN CỨNG (CPU, LOAD, RAM, SWAP, DISK, INODES)
# ==============================================================================
section "1. TÀI NGUYÊN PHẦN CỨNG (HARDWARE HEALTH)"

CPU_CORES="$(nproc)"
read -r _ u1 n1 s1 i1 w1 irq1 sirq1 st1 _ < /proc/stat
t1=$((u1 + n1 + s1 + i1 + w1 + irq1 + sirq1 + st1))
sleep 0.5
read -r _ u2 n2 s2 i2 w2 irq2 sirq2 st2 _ < /proc/stat
t2=$((u2 + n2 + s2 + i2 + w2 + irq2 + sirq2 + st2))

dt=$((t2 - t1))
read -r cpu_total cpu_user cpu_sys cpu_iowait <<< "$(
  awk -v dt="$dt" \
      -v du="$((u2-u1 + n2-n1))" \
      -v ds="$((s2-s1 + irq2-irq1 + sirq2-sirq1))" \
      -v dw="$((w2-w1))" \
      -v di="$((i2-i1 + w2-w1))" 'BEGIN {
    if (dt <= 0) { print "0.0 0.0 0.0 0.0"; exit }
    printf "%.1f %.1f %.1f %.1f\n", (dt-di)*100/dt, du*100/dt, ds*100/dt, dw*100/dt
  }'
)"
cpu_lvl="$(check_threshold "${cpu_total}" "${CPU_WARN}" "${CPU_CRIT}")"
(( cpu_lvl > 0 )) && bump_status "${cpu_lvl}" "CPU cao: ${cpu_total}% (iowait ${cpu_iowait}%)"
printf "  %b CPU (%s cores) : %5s%%  (user: %s%%, sys: %s%%, iowait: %s%%)\n" \
  "$(badge "${cpu_lvl}")" "${CPU_CORES}" "${cpu_total}" "${cpu_user}" "${cpu_sys}" "${cpu_iowait}"

read -r load1 load5 load15 _ < /proc/loadavg
load_ratio="$(awk -v l="$load1" -v c="$CPU_CORES" 'BEGIN { printf "%.2f", (c>0 ? l/c : 0) }')"
load_lvl="$(check_threshold "${load_ratio}" "0.80" "1.50")"
(( load_lvl > 0 )) && bump_status "${load_lvl}" "Load Avg 1m cao: ${load1} trên ${CPU_CORES} cores (ratio ${load_ratio})"
printf "  %b Load Average   : %s, %s, %s  (1m/core = %s)\n" \
  "$(badge "${load_lvl}")" "${load1}" "${load5}" "${load15}" "${load_ratio}"

read -r mem_total mem_used mem_avail mem_pct <<< "$(
  free -m | awk 'NR==2 {
    pct = ($2 > 0) ? (($2 - $7) * 100 / $2) : 0;
    printf "%d %d %d %.1f\n", $2, ($2 - $7), $7, pct
  }'
)"
mem_lvl="$(check_threshold "${mem_pct}" "${MEM_WARN}" "${MEM_CRIT}")"
(( mem_lvl > 0 )) && bump_status "${mem_lvl}" "RAM dùng cao: ${mem_pct}% (${mem_used}/${mem_total} MB)"
printf "  %b Memory (RAM)   : %5s%%  (Used: %d MB / Total: %d MB | Avail: %d MB)\n" \
  "$(badge "${mem_lvl}")" "${mem_pct}" "${mem_used}" "${mem_total}" "${mem_avail}"

read -r swap_total swap_used <<< "$(
  free -m | awk '/^Swap:/ {print $2, $3; found=1} END {if (!found) print "0 0"}'
)"
if (( swap_total > 0 )); then
  swap_pct="$(awk -v u="$swap_used" -v t="$swap_total" 'BEGIN { printf "%.1f", u*100/t }')"
  swap_lvl="$(check_threshold "${swap_pct}" "50" "80")"
  (( swap_lvl > 0 )) && bump_status "${swap_lvl}" "Swap dùng nhiều: ${swap_used}/${swap_total} MB (${swap_pct}%)"
  printf "  %b Swap           : %5s%%  (Used: %d MB / Total: %d MB)\n" \
    "$(badge "${swap_lvl}")" "${swap_pct}" "${swap_used}" "${swap_total}"
else
  printf "  %b Swap           : Disabled (0 MB)\n" "$(badge 0)"
fi

read -r disk_used disk_size disk_avail disk_pct <<< "$(
  df -h / | awk 'NR==2 { gsub(/%/,"",$5); print $3, $2, $4, $5 }'
)"
disk_lvl="$(check_threshold "${disk_pct}" "${DISK_WARN}" "${DISK_CRIT}")"
(( disk_lvl > 0 )) && bump_status "${disk_lvl}" "Ổ đĩa / đầy ${disk_pct}% (còn ${disk_avail})"
printf "  %b Disk (/)       : %5s%%  (Used: %s / %s | Avail: %s)\n" \
  "$(badge "${disk_lvl}")" "${disk_pct}" "${disk_used}" "${disk_size}" "${disk_avail}"

read -r inode_used inode_total inode_pct <<< "$(
  df -i / | awk 'NR==2 { gsub(/%/,"",$5); print $3, $2, $5 }'
)"
inode_lvl="$(check_threshold "${inode_pct}" "${INODE_WARN}" "${INODE_CRIT}")"
(( inode_lvl > 0 )) && bump_status "${inode_lvl}" "Inode / dùng ${inode_pct}% (nguy cơ lỗi ghi file/500)"
printf "  %b Inodes (/)     : %5s%%  (%s / %s)\n" \
  "$(badge "${inode_lvl}")" "${inode_pct}" "${inode_used}" "${inode_total}"

# ==============================================================================
# 2. TOP TIẾN TRÌNH (LỌC BỎ CHÍNH LỆNH ps)
# ==============================================================================
section "2. TOP TIẾN TRÌNH TIÊU TỐN TÀI NGUYÊN"

printf "  ${C_BOLD}[Top 5 CPU]${C_RESET}\n"
ps -eo pid,user,%cpu,%mem,etime,comm --sort=-%cpu | awk 'NR==1 || $6 != "ps"' | head -n 6 | sed 's/^/  /'

printf "\n  ${C_BOLD}[Top 5 Memory]${C_RESET}\n"
ps -eo pid,user,%mem,%cpu,rss,comm --sort=-%mem | head -n 6 | sed 's/^/  /'

# ==============================================================================
# 3. DỊCH VỤ (SYSTEMD), DOCKER & CỔNG ĐANG LẮNG NGHE (TRIAGE 502)
# ==============================================================================
section "3. DỊCH VỤ HỆ THỐNG, DOCKER & CỔNG LẮNG NGHE"

if command -v systemctl &>/dev/null; then
  failed_units="$(systemctl --failed --no-legend --plain 2>/dev/null || true)"
  if [[ -n "${failed_units}" ]]; then
    bump_status 2 "Có systemd service bị failed"
    printf "  %b Systemd Failed Units:\n" "$(badge 2)"
    echo "${failed_units}" | sed 's/^/      /'
  else
    printf "  %b Systemd Failed Units: 0\n" "$(badge 0)"
  fi

  printf "  ${C_BOLD}Dịch vụ chính:${C_RESET} "
  for svc in ssh nginx fail2ban docker dummy-worker; do
    if systemctl list-unit-files "${svc}.service" --no-legend 2>/dev/null | grep -q "${svc}"; then
      st="$(systemctl is-active "${svc}" 2>/dev/null || true)"
      if [[ "${st}" == "active" ]]; then
        printf "${C_GREEN}%s:active${C_RESET}  " "${svc}"
      else
        bump_status 1 "Service ${svc} đang ở trạng thái ${st}"
        printf "${C_RED}%s:%s${C_RESET}  " "${svc}" "${st}"
      fi
    else
      printf "${C_DIM}%s:không có${C_RESET}  " "${svc}"
    fi
  done
  printf "\n"
fi

if command -v docker &>/dev/null && docker info &>/dev/null; then
  unhealthy="$(docker ps -a --format '{{.Names}}\t{{.Status}}' | grep -iE 'unhealthy|restarting|exited' || true)"
  running_cnt="$(docker ps -q | wc -l | xargs)"
  if [[ -n "${unhealthy}" ]]; then
    bump_status 1 "Có Docker container không khỏe / đã dừng"
    printf "  %b Docker Containers (running: %s) — cảnh báo:\n" "$(badge 1)" "${running_cnt}"
    echo "${unhealthy}" | sed 's/^/      /'
  elif (( running_cnt == 0 )); then
    printf "  %b Docker Containers: Không có container nào đang chạy\n" "$(badge 3)"
  else
    printf "  %b Docker Containers: %s đang chạy ổn định\n" "$(badge 0)" "${running_cnt}"
  fi
else
  printf "  %b Docker Containers: Không có (chưa cài hoặc chưa bật Docker)\n" "$(badge 3)"
fi

if command -v ss &>/dev/null; then
  printf "\n  ${C_BOLD}[Các cổng TCP đang LISTEN (kiểm tra backend/upstream cho lỗi 502)]${C_RESET}\n"
  ss -tlnp 2>/dev/null | head -n 11 | sed 's/^/  /'
fi

# ==============================================================================
# 4. LOG HTTP (5xx/4xx), OOM KILLER & AN NINH SSH
# ==============================================================================
section "4. LOG ỨNG DỤNG (5xx/4xx), OOM KILLER & AN NINH SSH"

if [[ -z "${LOG_FILE}" ]]; then
  for candidate in \
    "/var/log/nginx/static-lab.access.log" \
    "/var/log/nginx/access.log"; do
    if [[ -r "${candidate}" && -s "${candidate}" ]]; then
      LOG_FILE="${candidate}"
      break
    fi
  done
fi

if [[ -n "${LOG_FILE}" && -r "${LOG_FILE}" ]]; then
  total_req="$(wc -l < "${LOG_FILE}")"
  read -r c2xx c4xx c5xx <<< "$(
    awk -F'"' '{
      split($3, a, " "); code = a[1];
      if (code ~ /^2/) c2++;
      else if (code ~ /^4/) c4++;
      else if (code ~ /^5/) c5++;
    } END { printf "%d %d %d\n", c2+0, c4+0, c5+0 }' "${LOG_FILE}"
  )"
  http_lvl="$(check_threshold "${c5xx}" "${HTTP_5XX_WARN}" "${HTTP_5XX_CRIT}")"
  (( http_lvl > 0 )) && bump_status "${http_lvl}" "Phát hiện ${c5xx} lỗi HTTP 5xx trong ${LOG_FILE}"
  printf "  %b HTTP Log (%s)\n" "$(badge "${http_lvl}")" "${LOG_FILE}"
  printf "         Total: %s | 2xx: %s | 4xx: %s | 5xx: %s\n" "${total_req}" "${c2xx}" "${c4xx}" "${c5xx}"

  if (( c5xx > 0 )); then
    printf "         ${C_RED}Top URL gây lỗi 5xx:${C_RESET}\n"
    awk -F'"' '{
      split($3, s, " ");
      if (s[1] ~ /^5/) { split($2, r, " "); print s[1], r[2] }
    }' "${LOG_FILE}" | sort | uniq -c | sort -nr | head -n 3 | awk '{printf "           %s %s (%s lần)\n", $2, $3, $1}'
  else
    printf "         Top URL gây lỗi 5xx: Không có\n"
  fi

  printf "         Top 3 IP gọi nhiều nhất:\n"
  awk '{print $1}' "${LOG_FILE}" | sort | uniq -c | sort -nr | head -n 3 | awk '{printf "           %s (%s requests)\n", $2, $1}'
elif [[ -n "${LOG_FILE}" ]]; then
  printf "  %b HTTP Log: Không có (không tìm thấy hoặc không đọc được '%s')\n" "$(badge 3)" "${LOG_FILE}"
else
  printf "  %b HTTP Log: Không có (chưa cài Nginx hoặc chưa có access log thực tế)\n" "$(badge 3)"
fi

if command -v journalctl &>/dev/null; then
  oom_count="$(journalctl -k --since "24 hours ago" 2>/dev/null | grep -ciE "Out of memory|Killed process" || true)"
  oom_lvl=0
  (( oom_count > 0 )) && oom_lvl=2 && bump_status 2 "Phát hiện ${oom_count} sự kiện OOM Killer trong 24h (tiến trình bị giết gây 502)"
  printf "\n  %b Kernel OOM Events (24h) : %s\n" "$(badge "${oom_lvl}")" "${oom_count}"

  ssh_fail="$(journalctl -u ssh --since "24 hours ago" 2>/dev/null | grep -cE "Failed password|Invalid user" || true)"
  ssh_lvl="$(check_threshold "${ssh_fail}" "10" "50")"
  (( ssh_lvl > 0 )) && bump_status "${ssh_lvl}" "Nhiều lần đăng nhập SSH thất bại (24h): ${ssh_fail}"
  printf "  %b Failed SSH Logins (24h) : %s\n" "$(badge "${ssh_lvl}")" "${ssh_fail}"

  err_logs="$(journalctl -p err --since "1 hour ago" -n 5 --no-pager -q 2>/dev/null || true)"
  if [[ -n "${err_logs}" ]]; then
    printf "  ${C_YELLOW}Lỗi mức ERR gần nhất (1 giờ qua):${C_RESET}\n"
    echo "${err_logs}" | sed 's/^/    /'
  else
    printf "  %b Journal ERR Logs (1h)   : Không có\n" "$(badge 0)"
  fi
else
  printf "  %b Journalctl: Không có trên hệ thống này\n" "$(badge 3)"
fi

# ==============================================================================
# TỔNG KẾT
# ==============================================================================
printf "\n${C_BOLD}========================================================================${C_RESET}\n"
printf "  KẾT LUẬN TỔNG THỂ: %b" "$(badge "${OVERALL_STATUS}")"
if (( ${#ISSUES[@]} == 0 )); then
  printf "  Hệ thống đang khỏe mạnh, không có cảnh báo.\n"
else
  printf "  Phát hiện %d vấn đề cần chú ý:\n" "${#ISSUES[@]}"
  for item in "${ISSUES[@]}"; do
    printf "    - %s\n" "${item}"
  done
fi
printf "${C_BOLD}========================================================================${C_RESET}\n"

exit "${OVERALL_STATUS}"
