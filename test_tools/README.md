# Bộ công cụ diễn tập tải và ứng phó server

Python **3.10+**, Windows hoặc Debian/Linux, **không cần thư viện ngoài**. Các lệnh dưới chạy từ `EngineServer`; trên Debian thay `python` bằng `python3`.

Bộ này đo tải HTTP/HTTPS từ **một máy**: lấy baseline, tăng lưu lượng, kiểm tra giới hạn và xác nhận hồi phục. Kết quả đánh giá phản ứng ở tầng HTTP; không suy ra năng lực chịu DDoS phân tán hay bão hòa đường truyền. Các lớp này có cơ chế khác nhau theo [OWASP DoS Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Denial_of_Service_Cheat_Sheet.html).

## Danh sách toàn bộ công cụ

| Lệnh chung | Thư mục | Công dụng | Tài liệu |
| --- | --- | --- | --- |
| `baseline` | `01-http-baseline` | HEAD loopback, 1–3 request/giây; bài làm quen. | [Tổng quan](01-http-baseline/README.md) · [Cách dùng](01-http-baseline/CACH-DUNG.md) · [Kỹ thuật](01-http-baseline/KY-THUAT.md) |
| `lab` | `02-http-incident-lab` | Server cục bộ: chậm, 429, 503, limiter và hồi phục. | [Tổng quan](02-http-incident-lab/README.md) · [Cách dùng](02-http-incident-lab/CACH-DUNG.md) · [Kỹ thuật](02-http-incident-lab/KY-THUAT.md) |
| `log-review` | `03-access-log-review` | Nhóm access log Nginx theo phút UTC và đường dẫn. | [Tổng quan](03-access-log-review/README.md) · [Cách dùng](03-access-log-review/CACH-DUNG.md) · [Kỹ thuật](03-access-log-review/KY-THUAT.md) |
| `http-load` | `04-http-load` | Tải cố định/tăng dần/đột biến/chạy dài; p50/p95/p99 và PASS/FAIL. | [Tổng quan](04-http-load/README.md) · [Cách dùng](04-http-load/CACH-DUNG.md) · [Kỹ thuật](04-http-load/KY-THUAT.md) |
| `rate-limit` | `05-rate-limit-check` | Tăng RPS từng nấc, dừng ở 429, chờ Retry-After rồi thử hồi phục. | [Tổng quan](05-rate-limit-check/README.md) · [Cách dùng](05-rate-limit-check/CACH-DUNG.md) · [Kỹ thuật](05-rate-limit-check/KY-THUAT.md) |
| `health-watch` | `06-health-watch` | Ghi chuyển trạng thái và khoảng gián đoạn khi chạy thử tải. | [Tổng quan](06-health-watch/README.md) · [Cách dùng](06-health-watch/CACH-DUNG.md) · [Kỹ thuật](06-health-watch/KY-THUAT.md) |

`01`–`03` đã có sẵn; đợt này bổ sung `04`–`06`, launcher chung và mở rộng lab.

## Chạy ngay

Terminal thứ nhất, giữ server mở:

```powershell
python test_tools/run.py lab
```

Terminal thứ hai, chạy lần lượt:

```powershell
python test_tools/run.py list
python test_tools/run.py http-load --url http://127.0.0.1:8080/health --rps 5 --duration 10
python test_tools/run.py http-load --url http://127.0.0.1:8080/health --profile ramp --rps 20 --duration 20
python test_tools/run.py http-load --url http://127.0.0.1:8080/health --profile spike --rps 20 --duration 20
python test_tools/run.py rate-limit --url http://127.0.0.1:8080/limited --rates 1,3,8 --stage-seconds 4 --cooldown 2
python test_tools/run.py log-review --demo
```

Mỗi tool vẫn có file chạy riêng:

```powershell
python test_tools/04-http-load/run.py --url http://127.0.0.1:8080/health --duration 10
```

Giữ cấu trúc `test_tools` khi sao chép vì `04`–`06` dùng `_shared.py`.

## Chạy với server của bạn

Thay URL bằng endpoint thật, gồm cả đường dẫn. Ví dụ server trong LAN:

```powershell
python test_tools/run.py http-load --url http://192.168.1.50/ --rps 2 --duration 30
python test_tools/run.py http-load --url http://192.168.1.50/ --profile ramp --rps 10 --duration 60
python test_tools/run.py health-watch --url http://192.168.1.50/health --duration 120
```

Chạy watcher ở terminal riêng trước khi tạo tải. Chọn endpoint đọc dữ liệu, phản hồi nhỏ, không tạo đơn hàng hay gửi thông báo. Nếu client chạy cùng server, CPU/RAM client sẽ lẫn vào số liệu máy chủ.

## Giới hạn và cơ chế dừng của 04–06

| Thiết lập | Mặc định / giới hạn |
| --- | --- |
| RPS tạo tải | 5; tối đa 100 trên mỗi tiến trình; ramp/spike coi RPS là đỉnh |
| Đồng thời | 4, tối đa 32; watcher luôn 1 |
| Tổng request | 10.000, tối đa 100.000; gồm probe hồi phục |
| Lịch tải | 30 giây, tối đa 3.600 giây |
| Timeout socket | 3 giây, cho phép 0,1–15 giây |
| Body | Đọc tối đa 65.537 byte để phát hiện vượt 64 KiB rồi đóng kết nối |
| Dừng tải sớm | Gặp 429; hoặc sau ít nhất 20 mẫu có transport/5xx ≥50% hay p95 >2.000 ms trong 20 mẫu gần nhất |

`Ctrl+C` dừng lịch gửi, đợi request đang chạy rồi lưu báo cáo. Thời gian thực có thể dài hơn lịch do còn request đang xử lý. Timeout socket không phải deadline tuyệt đối cho DNS và toàn bộ header. Watcher tiếp tục quan sát theo thời lượng, không áp dụng circuit breaker phát tải.

## Báo cáo và mã thoát

`04`–`06` tạo thư mục mới trong `test_tools/results/`, chứa `summary.json` và `samples.csv`. `--output DUONG_DAN_MOI` đổi nơi lưu; từ chối thư mục đã tồn tại. Báo cáo loại query string khỏi URL, không lưu body. CSV lưu thời điểm tương đối, HTTP code, latency, byte đã đọc và loại lỗi.

| Mã | Ý nghĩa |
| --- | --- |
| 0 | Đạt tiêu chí của tool |
| 1 | Vượt ngưỡng, có gián đoạn hoặc chưa xác nhận được giới hạn và hồi phục |
| 2 | Tham số/cấu hình/file đầu ra lỗi |
| 130 | Ctrl+C |

`http-load` yêu cầu không bỏ nhịp phát tải để PASS. `rate-limit` cần thấy 429 rồi probe hồi phục 2xx. `health-watch` cần tất cả mẫu healthy trong cả bài.

## Đọc tiếp và kiểm chứng

- [Quy trình diễn tập và ứng phó](DIEN-TAP-VA-UNG-PHO.md)
- [Nguồn tham khảo và phân tích lựa chọn kỹ thuật](NGUON-THAM-KHAO.md)
- [Cấu hình Nginx lab mẫu](examples/nginx-lab.conf.example)
- [Bài 11 Prometheus/Grafana](../11-prometheus-grafana/), [Bài 04 log Nginx](../04-nginx-log-analyser/)
- Kiểm thử tự động, chỉ gọi server loopback do test tạo:

```powershell
python -m unittest discover -s test_tools/tests -v
```

Cấu hình Nginx mẫu cần kiểm tra bằng `nginx -t` trên Linux. Script Python không tự sửa hay triển khai cấu hình server.

### Kết quả kiểm chứng ngày 19/12/2026

- Windows, Python 3.13.7: **19/19 bài unittest đạt**; kiểm tra bốn profile, pacing, giới hạn worker/request, circuit breaker, 429/Retry-After, hồi phục, redirect, body cap và file đầu ra.
- Chín file Python qua kiểm tra cú pháp theo Python 3.10; đây là kiểm tra cú pháp, không thay thế chạy trên interpreter 3.10 thật.
- Liên kết file nội bộ trong 21 tài liệu Markdown hợp lệ; công cụ log cũ chạy được với dữ liệu demo.
- Chưa chạy runtime trên Debian, HTTPS với CA riêng, hoặc `nginx -t`: môi trường kiểm thử hiện tại không có Nginx. Chỉ gửi request tới server loopback do bài test tạo; chưa gửi tải tới server thật của bạn.
