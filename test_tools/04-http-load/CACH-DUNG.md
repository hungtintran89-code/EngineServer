# Cách chạy HTTP load

Từ `EngineServer`, mở lab bằng `python test_tools/run.py lab` trong terminal khác, rồi chọn một lệnh:

```powershell
python test_tools/run.py http-load --url http://127.0.0.1:8080/health --rps 5 --duration 30
python test_tools/run.py http-load --url http://127.0.0.1:8080/health --profile ramp --rps 20 --duration 60
python test_tools/run.py http-load --url http://127.0.0.1:8080/health --profile spike --rps 20 --duration 60
python test_tools/run.py http-load --url http://127.0.0.1:8080/health --profile soak --rps 5 --duration 600
```

Lệnh sau dự kiến exit `1`: `/slow` phản hồi khoảng 350 ms, vượt tiêu chí 250 ms.

```powershell
python test_tools/run.py http-load --url http://127.0.0.1:8080/slow --rps 5 --duration 10 --max-p95-ms 250
```

| Tham số | Ý nghĩa / mặc định |
| --- | --- |
| `--url` | Bắt buộc: scheme, hostname/IP, port nếu cần, path |
| `--profile` | `constant`, `ramp`, `spike`, `soak`; mặc định constant |
| `--rps` | 0,1–100; mặc định 5 |
| `--duration` | 1–3.600 giây cho toàn bộ lịch; mặc định 30 |
| `--concurrency` | 1–32; mặc định 4 |
| `--max-requests` | 1–100.000; mặc định 10.000 |
| `--method` | GET mặc định hoặc HEAD chỉ đo header |
| `--timeout` | 0,1–15 giây cho thao tác socket; mặc định 3 |
| `--ca-file` | PEM CA bundle cho HTTPS có CA riêng |
| `--max-p95-ms` | Tiêu chí p95 cuối bài ≤giá trị này; mặc định 500 ms |
| `--max-error-rate` | Tỷ lệ lỗi cuối bài ≤giá trị này; mặc định 0,01 tức 1% |
| `--abort-error-rate` | Dừng khi transport/5xx trong 20 mẫu gần nhất ≥giá trị này; mặc định 0,5 |
| `--abort-p95-ms` | Dừng khi p95 trong 20 mẫu gần nhất >giá trị này; mặc định 2.000 ms |
| `--output` | Thư mục mới lưu JSON/CSV; mặc định tự đặt tên dưới results |

File chạy riêng và nơi lưu tùy chọn:

```powershell
python test_tools/04-http-load/run.py --url http://127.0.0.1:8080/health --duration 10 --output test_tools/results/my-first-run
```

Thư mục đích phải chưa tồn tại. Giữ nguyên cây `test_tools` vì tool dùng `_shared.py`. Trên Linux thay `python` bằng `python3`.

`summary.json/checks` phải đạt toàn bộ: hoàn thành lịch, có mẫu, p95, tỷ lệ lỗi và không bỏ nhịp phát tải. Exit `0` là đạt; `1` là chưa đạt, gồm hết ngân sách/429/circuit breaker; `2` là lỗi cấu hình; `130` là Ctrl+C.

HTTPS kiểm tra chứng chỉ và hostname. Tool không theo redirect; truyền URL cuối cùng. 3xx/4xx/5xx tính là thất bại trong tiêu chí cuối bài. HTTP/1.1 không chạy JavaScript hay tải ảnh/CSS của trang. Với các nấc rất ngắn hoặc RPS nhỏ, có thể chưa đủ một khoảng gửi để tạo mẫu trong từng nấc.
