#!/usr/bin/env bash
# ==============================================================================
# Bài 03: Server Performance Stats (Debian / Linux)
# Thống kê nhanh CPU, RAM, Disk, Top 5 tiến trình ăn CPU/RAM & thông tin hệ thống.
# ==============================================================================
set -euo pipefail

echo "============================================================"
echo "          SERVER PERFORMANCE STATS ($(hostname))"
echo "          Thời điểm: $(date '+%Y-%m-%d %H:%M:%S %Z')"
echo "============================================================"

# 1. Thông tin hệ điều hành & Uptime
echo -e "\n--- [1] Hệ thống & Uptime ---"
if [[ -f /etc/os-release ]]; then
  . /etc/os-release
  echo "OS      : ${PRETTY_NAME:-Unknown}"
fi
echo "Kernel  : $(uname -r)"
echo "Uptime  : $(uptime -p)"
echo "Load Avg: $(awk '{print $1, $2, $3}' /proc/loadavg)"

# 2. CPU Usage (tính từ /proc/stat qua 2 lần đọc cách nhau 0.5s để chính xác trên mọi locale)
echo -e "\n--- [2] CPU Usage ---"
read -r _ user1 nice1 sys1 idle1 iowait1 irq1 softirq1 steal1 _ < /proc/stat
total1=$((user1 + nice1 + sys1 + idle1 + iowait1 + irq1 + softirq1 + steal1))
idle_all1=$((idle1 + iowait1))
sleep 0.5
read -r _ user2 nice2 sys2 idle2 iowait2 irq2 softirq2 steal2 _ < /proc/stat
total2=$((user2 + nice2 + sys2 + idle2 + iowait2 + irq2 + softirq2 + steal2))
idle_all2=$((idle2 + iowait2))

diff_total=$((total2 - total1))
diff_idle=$((idle_all2 - idle_all1))
cpu_usage=$(awk -v dt="$diff_total" -v di="$diff_idle" 'BEGIN { if (dt > 0) printf "%.2f", (dt - di) * 100 / dt; else print "0.00" }')
echo "CPU Cores: $(nproc) | Total Usage: ${cpu_usage}%"

# 3. Memory Usage (đọc từ free -m)
echo -e "\n--- [3] Memory Usage ---"
free -m | awk '
NR==2 {
  total=$2; used=$3; free=$4; avail=$7;
  pct = (total > 0) ? (used * 100 / total) : 0;
  printf "Total: %d MB | Used: %d MB (%.2f%%) | Free: %d MB | Available: %d MB\n", total, used, pct, free, avail
}'

# 4. Disk Usage (loại bỏ tmpfs/devtmpfs/squashfs)
echo -e "\n--- [4] Disk Usage ---"
df -h --total -x tmpfs -x devtmpfs -x squashfs | awk '
NR==1 || $1=="total" || $6=="/" { print }'

# 5. Top 5 tiến trình ngốn CPU nhất
echo -e "\n--- [5] Top 5 Processes by CPU ---"
ps -eo pid,user,%cpu,%mem,comm --sort=-%cpu | head -n 6

# 6. Top 5 tiến trình ngốn RAM nhất
echo -e "\n--- [6] Top 5 Processes by Memory ---"
ps -eo pid,user,%mem,%cpu,comm --sort=-%mem | head -n 6

# 7. Đăng nhập thất bại gần đây (nếu có quyền đọc auth.log hoặc journalctl)
echo -e "\n--- [7] Failed SSH Logins (24h gần nhất) ---"
if command -v journalctl &>/dev/null; then
  failed_count=$(journalctl -u ssh --since "24 hours ago" 2>/dev/null | grep -cE "Failed password|Invalid user" || true)
  echo "Số lần đăng nhập SSH thất bại (24h): ${failed_count}"
fi
echo "============================================================"
