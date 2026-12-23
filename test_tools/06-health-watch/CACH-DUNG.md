# Cách dùng watcher

Mở lab và watcher ở hai terminal khác nhau:

```powershell
python test_tools/run.py lab
```

```powershell
python test_tools/run.py health-watch --url http://127.0.0.1:8080/health --duration 120 --interval 2
```

Terminal thứ ba chạy HTTP load. Watcher in mỗi lần chuyển trạng thái rồi lưu JSON/CSV khi kết thúc.

Để tập phát hiện rồi xác nhận hồi phục, khởi động lại lab và bắt đầu watcher trong vòng 10 giây:

```powershell
python test_tools/run.py lab --outage-after 10 --outage-for 5
```

```powershell
python test_tools/06-health-watch/run.py --url http://127.0.0.1:8080/recovering --duration 25 --interval 1
```

Endpoint trả 503 từ giây 10 đến trước giây 15 tính từ lúc server khởi động. Dự kiến healthy → unhealthy → healthy. Exit vẫn `1` vì đã có gián đoạn trong cửa sổ đo.

| Tham số riêng | Ý nghĩa |
| --- | --- |
| `--duration` | 1–3.600 giây; mặc định 120 |
| `--interval` | Khoảng cách tối thiểu giữa hai lần bắt đầu, 0,5–60 giây; mặc định 2 |
| `--max-latency-ms` | Mẫu chậm hơn ngưỡng tính unhealthy; mặc định 1.000 ms |

Tham số chung: `--url`, `--method GET/HEAD`, `--timeout`, `--ca-file`, `--output`, `--max-requests`. Concurrency phải là 1. Hai tùy chọn `--abort-*` có trong parser chung nhưng không áp dụng: watcher tiếp tục quan sát. Giữ cấu trúc thư mục khi sao chép để tìm được `_shared.py`; Linux dùng `python3`.

Đọc `transitions` và `outages` trong JSON. `observed_end_s=null` là chưa thấy hồi phục lúc kết thúc. Mẫu HTTP 200 quá chậm có thể tạo outage nhưng không tăng `summary.failure_rate`, vì trường đó chỉ đếm HTTP/transport.

Exit `0` khi hoàn thành lịch và tất cả mẫu healthy; `1` khi có mẫu unhealthy hoặc hết ngân sách; `2` khi cấu hình/file lỗi; `130` khi Ctrl+C. Watcher chờ Retry-After hợp lệ trên 429/503. Nếu phải chờ lâu hơn thời gian còn lại, bài kết thúc mà không probe lại sớm.
