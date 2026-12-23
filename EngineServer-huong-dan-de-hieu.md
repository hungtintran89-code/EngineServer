# EngineServer – bản học dễ hiểu

Tài liệu này trả lời bốn câu hỏi cho mỗi bài: vấn đề là gì, file nào xử lý, dữ liệu đi như thế nào, và kiểm tra kết quả ra sao.

## Bức tranh lớn

1. SSH: đăng nhập Debian an toàn.
2. Hardening: bảo vệ user, firewall và SSH.
3. Stats: đo CPU, RAM, ổ đĩa và tiến trình.
4. Log: đọc request từ Nginx.
5. Nginx: phục vụ HTML và chuyển tiếp API.
6. Systemd: chạy Python như dịch vụ nền.
7. Dockerfile: đóng gói một app.
8. Compose: ghép app, PostgreSQL và Redis.
9. CI/CD: GitHub tự build và deploy.
10. Backup: sao lưu và khôi phục database.
11. Monitoring: Prometheus, Grafana và cảnh báo.
12. Blue-Green: đổi phiên bản không gián đoạn.

## Cú pháp cần nhận ra

### Bash

- Dấu # là chú thích.
- sudo chạy với quyền quản trị.
- $VAR hoặc biến trong ngoặc nhọn lấy giá trị biến.
- \${VAR:-value} dùng value nếu biến chưa có.
- $(command) chạy command và lấy kết quả.
- Dấu | đưa kết quả lệnh trái vào lệnh phải.
- && chỉ chạy lệnh sau nếu lệnh trước thành công.
- > ghi đè; >> ghi nối thêm.
- if ... then ... else ... fi là điều kiện.
- for ... do ... done là vòng lặp.
- [[ ... ]] là kiểm tra điều kiện.

### Docker và Compose

Dockerfile: FROM chọn image nền, RUN chạy lúc build, COPY chép file, ENV đặt biến, WORKDIR chọn thư mục, USER chọn user chạy app, EXPOSE mô tả cổng, CMD là lệnh khởi động.

Compose: services là các container, ports ánh xạ cổng, environment là biến môi trường, volumes giữ dữ liệu, depends_on mô tả phụ thuộc, healthcheck kiểm tra service đã khỏe.

---

## Bài 01 – SSH key

Không có file riêng. Windows giữ private key; Debian giữ public key trong authorized_keys. Kết quả cần đạt là SSH vào được mà không dùng mật khẩu. Đây là nền tảng để sau này tắt đăng nhập mật khẩu.

---

## Bài 02 – Bảo vệ Debian

File: 02-debian-hardening/setup-debian.sh.

Vấn đề: server mới cài có thể chưa cập nhật, chưa có firewall và cho phép cách đăng nhập yếu.

Script:

1. apt-get update cập nhật danh sách phần mềm.
2. apt-get upgrade -y cập nhật hệ thống.
3. Cài sudo, ufw, fail2ban, công cụ mạng và công cụ theo dõi.
4. Kiểm tra hoặc tạo user devops, thêm vào nhóm sudo.
5. Chuẩn bị thư mục SSH và quyền file key.
6. UFW chặn kết nối vào mặc định, mở 22, 80, 443.
7. Tạo cấu hình SSH: cấm root, dùng public key, giới hạn số lần thử.
8. sshd -t kiểm tra cú pháp.

Kết quả cần thấy:

    Status: active
    Default: deny (incoming), allow (outgoing)
    22/tcp  ALLOW IN
    80/tcp  ALLOW IN
    443/tcp ALLOW IN

Cổng 2222 chỉ tồn tại ở Windows/VirtualBox; bên Debian vẫn là cổng 22.

---

## Bài 03 – Biết server khỏe hay quá tải

File: 03-server-stats/server-stats.sh.

Script đọc:

- /etc/os-release: tên Debian.
- uname -r: kernel.
- uptime và /proc/loadavg: thời gian chạy và tải.
- /proc/stat: CPU; đọc hai lần cách nhau 0,5 giây.
- free -m: RAM.
- df -h: dung lượng đĩa.
- ps, sort, head: tiến trình dùng CPU/RAM nhiều nhất.
- journalctl: đăng nhập SSH thất bại.

Mục tiêu là có số đo trước khi cài thêm dịch vụ.

---

## Bài 04 – Đọc access log

Files: analyse-logs.sh, sample-access.log.

Vấn đề: log là dữ liệu thô, khó đọc bằng mắt.

Script dùng:

- wc -l: đếm request.
- awk: lấy cột IP, URL, status code, user-agent.
- sort | uniq -c | sort -nr: gom nhóm, đếm, sắp xếp giảm dần.
- head: lấy 5 dòng đầu.

Kết quả: biết IP nào gọi nhiều, URL nào được gọi nhiều và status code nào xuất hiện nhiều.

---

## Bài 05 – Nginx và website tĩnh

Files: site/index.html, nginx-static-proxy.conf.

HTML là trang người dùng nhìn thấy. Nginx:

- nghe cổng 80;
- lấy file từ /var/www/static-lab;
- ghi access/error log riêng;
- try_files tìm file, không có thì trả 404;
- location /api/ chuyển request đến Python ở 127.0.0.1:8000;
- proxy_set_header giữ thông tin host và IP gốc.

Kết quả: Nginx vừa phục vụ HTML vừa làm reverse proxy.

---

## Bài 06 – Chạy Python bằng systemd

Files: app/dummy_worker.py, dummy-worker.service.

Python app:

- / và /health trả JSON;
- /crash cố tình thoát để kiểm tra tự khởi động lại;
- heartbeat ghi log định kỳ;
- xử lý SIGTERM để tắt êm.

Service file nói cho systemd:

- chạy bằng user devops, không chạy root;
- chạy file Python ở cổng 8000;
- Restart=always: app chết thì chạy lại;
- RestartSec=3: đợi 3 giây;
- đưa log vào journald.

Lệnh cần hiểu: systemctl daemon-reload, enable --now, status, journalctl -u.

---

## Bài 07 – Đóng gói app bằng Docker

Files: app.py, requirements.txt, Dockerfile, .dockerignore.

App có /, /health, /info. Requirements chứa Flask và Gunicorn.

Dockerfile có hai stage: builder tạo wheel dependencies; runtime chỉ nhận dependencies cần chạy. Container chạy bằng user appuser, có HEALTHCHECK, và Gunicorn nghe cổng 5000. Multi-stage làm image cuối nhỏ hơn; non-root giảm rủi ro.

---

## Bài 08 – App + PostgreSQL + Redis

Files: .env.example, docker-compose.yml, app/app.py, Dockerfile và requirements.

Luồng dữ liệu:

    Browser → Flask
            → Redis: đếm nhanh page_hits
            → PostgreSQL: lưu visits bền vững

Trong Compose, app gọi database bằng tên service postgres, không phải localhost. Volume pgdata và redisdata giữ dữ liệu khi container bị tạo lại. Healthcheck giúp app chờ database và Redis sẵn sàng.

---

## Bài 09 – GitHub Actions CI/CD

Files: deploy.yml, docker-compose.prod.yml.

Pipeline:

1. Push nhánh main.
2. Checkout code.
3. Đăng nhập GHCR.
4. Build và push image.
5. SSH vào Debian.
6. docker compose pull.
7. docker compose up -d.
8. Gọi /health.

Secrets: SERVER_HOST, SERVER_USER, SERVER_SSH_KEY, SERVER_PORT.

Giới hạn: GitHub trên Internet không thể tự SSH vào VM NAT/localhost. Cần Tailscale, public port/DDNS hoặc self-hosted runner.

---

## Bài 10 – Backup và restore PostgreSQL

Files: backup-postgres.sh, restore-postgres.sh, crontab.example.

Backup:

1. kiểm tra container Postgres;
2. docker exec chạy pg_dump;
3. pipe qua gzip;
4. ghi file tạm .tmp;
5. gzip -t kiểm tra;
6. mv thành file chính chỉ khi hợp lệ;
7. chmod 600 bảo vệ file;
8. xóa file cũ hơn số ngày giữ lại.

Restore tạo database test riêng, giải nén vào đó và đếm bảng visits. Không restore đè database thật.

Crontab: 0 2 * * * lệnh_backup nghĩa là chạy lúc 02:00 mỗi ngày.

---

## Bài 11 – Prometheus và Grafana

Files: metrics_app.py, prometheus.yml, alert_rules.yml, Compose.

Luồng:

    App /metrics ─┐
    Node Exporter ├→ Prometheus → Grafana
                  └→ alert rules

App tạo Counter đếm request và Histogram đo độ trễ. /simulate-error trả 500 để thử cảnh báo.

Prometheus scrape mỗi 15 giây từ Prometheus, Node Exporter và app. Cảnh báo gồm target mất kết nối, nhiều lỗi 5xx và RAM trên 85%. Grafana dùng admin/admin chỉ cho lab, không dùng production.

---

## Bài 12 – Blue-Green Deployment

Files: app, Dockerfile, Compose, Nginx, upstream.conf, deploy-blue-green.sh, rollback.sh.

Ý tưởng:

    Blue đang phục vụ
    Green chạy bản mới để kiểm tra
    Healthcheck đạt → Nginx chuyển sang Green
    Green lỗi → Nginx chuyển lại Blue

Deploy script:

1. đọc màu hiện tại trong upstream;
2. chạy màu còn lại;
3. chờ healthcheck tối đa 20 lần;
4. ghi backend mới;
5. chạy nginx -t;
6. reload Nginx không dừng process.

Rollback kiểm tra container cũ còn chạy, đổi upstream về màu cũ, kiểm tra rồi reload.

---

## Cách học mỗi bài

Trước khi chạy, luôn trả lời:

1. Bất lợi hiện tại là gì?
2. Bước này cải thiện điều gì?
3. File nào chịu trách nhiệm?
4. Sau khi chạy kiểm tra ở đâu?

Bạn đã hoàn thành Bài 01–02. Bài kế tiếp là Bài 03: đo sức khỏe server trước khi cài Nginx.

