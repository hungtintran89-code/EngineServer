# Cách chạy

Mở lab trong terminal riêng bằng `python test_tools/run.py lab`, rồi:

```powershell
python test_tools/run.py rate-limit --url http://127.0.0.1:8080/limited --rates 1,3,8 --stage-seconds 4 --cooldown 2
```

`/limited` chấp nhận tối đa 5 request trong một cửa sổ trượt một giây. Dự kiến thấy 429 ở nấc cao, nghỉ ít nhất 2 giây rồi probe trả 200; exit `0`. `/rate-limited` luôn trả 429 nên kiểm tra hồi phục ở endpoint đó trả exit `1`.

| Tham số riêng | Mặc định / ý nghĩa |
| --- | --- |
| `--rates` | `1,2,5,10`; 1–20 số khác nhau tăng dần; mỗi số 0,1–100 RPS |
| `--stage-seconds` | 10 giây mỗi nấc; cho phép 1–60 |
| `--cooldown` | Nghỉ tối thiểu 5 giây; cho phép 0,1–300 |
| `--max-wait` | Ngân sách chờ 60 giây; cho phép 0,1–300 và phải ≥cooldown |

Tham số chung `--url`, `--method`, `--concurrency`, `--timeout`, `--max-requests`, `--ca-file`, `--output`, `--abort-error-rate`, `--abort-p95-ms` giống [HTTP load](../04-http-load/CACH-DUNG.md). Tổng lịch cộng ngân sách chờ ≤3.600 giây. Circuit breaker vẫn dừng khi nhiều lỗi/5xx hoặc độ trễ cao.

File chạy riêng:

```powershell
python test_tools/05-rate-limit-check/run.py --url http://127.0.0.1:8080/limited --rates 2,8 --stage-seconds 3
```

Giữ nguyên cây thư mục vì tool dùng `_shared.py`; Linux dùng `python3`.

Đọc `summary.json/rate_limit_check`:

- `observed_429`: có nhận 429 không.
- `wait_seconds`: lớn nhất giữa cooldown và Retry-After đọc được từ các phản hồi 429.
- `retry_after_present`: có ít nhất một header hợp lệ; thiếu header thì nghỉ theo cooldown.
- `recovery`: `healthy`, `unhealthy`, `not_attempted`, `request_budget_exhausted` hoặc `deferred_retry_after_exceeds_budget`.

Retry-After vượt max-wait thì lưu kết quả và hoãn probe, không rút ngắn thời gian nghỉ. Probe cũng tính vào max-requests. Request đã gửi trước khi quan sát 429 vẫn có thể hoàn tất, tối đa số đang chạy theo concurrency.

Exit `0` khi đã nhận 429 và probe hồi phục 2xx không lỗi transport; `1` khi chưa xác nhận đủ, `2` khi cấu hình/file lỗi, `130` khi Ctrl+C. Nếu circuit breaker dừng bài, xử lý vấn đề trước khi tiếp tục kiểm tra limiter.
