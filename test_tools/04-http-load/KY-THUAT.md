# Cơ chế gửi và thống kê

Scheduler dùng monotonic, phát một request mỗi `1/RPS` giây, không đợi request trước hoàn thành cho đến giới hạn concurrency. Đây là mô hình arrival rate có giới hạn tài nguyên. Vòng lặp gửi rồi chờ có thể tự giảm tải khi server chậm, liên quan coordinated omission được giải thích trong [k6 open/closed models](https://grafana.com/docs/k6/latest/using-k6/scenarios/concepts/open-vs-closed/).

Worker bận hết thì nhịp bị bỏ, tăng `dropped_busy`. Scheduler trễ nhịp tăng `dropped_scheduler`; không gửi bù dồn dập. Không có hàng chờ vô hạn. Hai số này cho biết client chưa tạo đủ workload, khác lỗi server. Ước lượng concurrency ban đầu: `RPS × latency_giây`, rồi đối chiếu thực tế.

Mỗi worker dùng kết nối HTTP/1.1 riêng, tái sử dụng nếu server hỗ trợ keep-alive và đã đọc hết response. Đóng khi lỗi hoặc body vượt 64 KiB. Lab HTTP/1.0 thường mở kết nối mới; xem [Python HTTPConnection](https://docs.python.org/3.10/library/http.client.html#httpconnection-objects).

| Trường | Diễn giải |
| --- | --- |
| `summary.requests` | Số hoàn tất, kể cả lỗi transport |
| `completed_rps` | Số hoàn tất chia thời gian quan sát, có cả drain |
| `latency_ms.p50/p95/p99` | Nearest-rank percentile trên mọi mẫu, gồm lỗi |
| `success_p95_ms` | p95 chỉ trên 2xx không lỗi transport |
| `failure_rate` | Transport lỗi hoặc HTTP không 2xx chia tổng; mỗi request tính một lần |
| `http_429`, `http_5xx` | Đếm HTTP code, tách khỏi lỗi kết nối/đọc |
| `body_capped_responses` | Đã ngắt đọc body; latency không phải thời gian tải toàn bộ |
| `phases` | Thống kê riêng; RPS phase tính từ lần gửi đầu đến lần hoàn tất cuối của phase |
| `workload.stages` | Lịch cấu hình để đối chiếu mẫu thực tế |

CSV: `started_s` là thời điểm bắt đầu tương đối với `started_utc`; cộng latency/1000 để có thời điểm hoàn tất. `status=0` là chưa nhận HTTP code. Có thể có cả status và error nếu lỗi khi đọc body. Byte chỉ tính phần body đã đọc, không gồm TLS/header.

Ngưỡng cuối bài quyết định PASS/FAIL; circuit breaker hủy sớm để giới hạn tác động. Đối chiếu khái niệm trong [k6 thresholds](https://grafana.com/docs/k6/latest/using-k6/thresholds/). Request đang chạy được đợi hoàn tất sau khi ngừng lịch, tương ứng ý tưởng [graceful stop](https://grafana.com/docs/k6/latest/using-k6/scenarios/concepts/graceful-stop/).

Ít mẫu làm p99 thiếu ổn định. Không cộng hoặc lấy trung bình p95 từ nhiều lần chạy; cần phân bố hoặc mẫu thô để tính lại. Xem [Prometheus về histograms và summaries](https://prometheus.io/docs/practices/histograms/).
