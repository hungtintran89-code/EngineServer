# Lộ trình 12 Project DevOps Cốt Lõi trên Debian VM

Thư mục này chứa toàn bộ mã nguồn Python, Bash script, cấu hình Nginx, Systemd, Dockerfile, Docker Compose, GitHub Actions, Backup/Restore, Prometheus/Grafana và Blue-Green Deployment tương ứng với 12 bài thực hành.

## Chuẩn bị Máy ảo Debian (Debian 12 Bookworm)
- **RAM khuyến nghị**: 2 GB (tối thiểu 1.5 GB để chạy mượt Docker Compose + Prometheus/Grafana ở Bài 11).
- **Ổ cứng**: 20–25 GB.
- **Mạng (Network)**:
  - Khuyến nghị chọn **Bridged Adapter** để VM có IP riêng trong mạng LAN (ví dụ `192.168.1.50`), SSH và mở web từ máy Windows rất dễ.
  - Nếu dùng **NAT**, hãy cấu hình Port Forwarding: Host `2222 -> Guest 22` (SSH), `8080 -> 80` (Nginx), `3000 -> 3000` (Grafana), `9090 -> 9090` (Prometheus).
- **Lưu ý quan trọng khi cài Debian minimal**:
  - Khi cài đặt, có bước chọn `Software selection`: **bỏ Desktop Environment** (nhẹ máy), **bật `SSH server`** và **`standard system utilities`**.
  - Nếu đặt mật khẩu `root` lúc cài, Debian sẽ **không tự cài `sudo`** cho user thường. Hãy chạy phần cài `sudo` bằng `su -` ở Bài 02.

## Lưu ý khi copy file từ Windows sang Debian
Các file `.sh` nếu được chỉnh sửa trên Windows có thể bị dính ký tự xuống dòng CRLF (`\r\n`). Sau khi copy lên Debian, hãy chạy:
```bash
find . -type f -name "*.sh" -exec sed -i 's/\r$//' {} + -exec chmod +x {} +
```

## Danh sách thư mục theo 12 bài
1. **Bài 01**: SSH Key + cấu hình `sshd` (làm trực tiếp trên Windows + VM).
2. `02-debian-hardening/`: Script thiết lập user `sudo`, UFW, Fail2ban, SSH hardening.
3. `03-server-stats/`: `server-stats.sh` kiểm tra CPU, RAM, Disk, Top tiến trình.
4. `04-nginx-log-analyser/`: `analyse-logs.sh` + `sample-access.log`.
5. `05-static-site-nginx/`: Trang HTML tĩnh + cấu hình Nginx static & reverse proxy.
6. `06-systemd-service/`: `dummy_worker.py` + `dummy-worker.service` chạy nền & auto-restart.
7. `07-basic-dockerfile/`: Python Flask app + Multi-stage `Dockerfile` (non-root, slim).
8. `08-multi-container/`: Python Flask + PostgreSQL + Redis qua `docker-compose.yml`.
9. `09-ci-cd-github-actions/`: Workflow `deploy.yml` push GHCR & SSH deploy.
10. `10-automated-db-backup/`: `backup-postgres.sh`, `restore-postgres.sh`, `crontab.example`.
11. `11-prometheus-grafana/`: Prometheus + Node Exporter + Grafana + Alert rules + App `/metrics`.
12. `12-blue-green-deployment/`: Nginx + Blue/Green containers + `deploy-blue-green.sh` + `rollback.sh`.
