# Bài diễn tập: từ lưu lượng tăng đến xác nhận hồi phục

## 1. Ghi mốc bình thường

Chạy HTTP load ở RPS thấp trong 30–60 giây. Ghi UTC, URL/path, profile, concurrency, cấu hình server và vị trí client. Ghi p95, tỷ lệ lỗi, request thực tế và dropped slots. Đối chiếu CPU, RAM, DB pool, network và proxy log.

Repo đã có [Bài 11 Prometheus/Grafana](../11-prometheus-grafana/) và [Bài 04 Nginx log](../04-nginx-log-analyser/). Lưu báo cáo thành thư mục khác nhau cho mỗi lần chạy.

## 2. Tăng dần rồi hạ tải

```powershell
python test_tools/run.py http-load --url http://127.0.0.1:8080/health --profile ramp --rps 20 --duration 60
python test_tools/run.py http-load --url http://127.0.0.1:8080/health --profile spike --rps 20 --duration 60
```

Chạy watcher cùng lúc ở terminal khác. Nếu breaker hoặc 429 dừng lịch, xem `stop_reason` trước khi diễn giải phase còn thiếu. Dừng vì thiếu worker client không đồng nghĩa backend quá tải.

## 3. Luyện nhận biết limiter

```powershell
python test_tools/run.py rate-limit --url http://127.0.0.1:8080/limited --rates 1,3,8 --stage-seconds 4 --cooldown 2
```

Ghi nấc bắt đầu có 429, Retry-After, lượng 2xx backend và kết quả probe sau nghỉ. Điều chỉnh một yếu tố mỗi lần: rate, burst hoặc concurrency. Lab dùng cửa sổ trượt; Nginx có cơ chế khác theo [limit_req](https://nginx.org/en/docs/http/ngx_http_limit_req_module.html).

## 4. Thử phòng vệ ở Nginx lab

File [nginx-lab.conf.example](examples/nginx-lab.conf.example) là cấu hình độc lập cho Linux: lắng nghe loopback `8088`, proxy đến lab `8080`. Không tự chép vào cấu hình đang phục vụ website.

Từ `EngineServer` trên Debian, sau khi cài Nginx và khởi động Python lab:

```bash
nginx -t -c "$PWD/test_tools/examples/nginx-lab.conf.example"
nginx -c "$PWD/test_tools/examples/nginx-lab.conf.example" -g 'daemon off;'
```

Giữ Nginx foreground. Nếu bản cài không cho chạy dưới user thường, dùng tài khoản có quyền phù hợp và kiểm tra đường dẫn log trong lỗi khởi động. Ctrl+C dừng phiên lab này. Cấu hình dùng file PID/log riêng dưới `/tmp`, không reload dịch vụ Nginx hiện có.

Terminal khác:

```bash
python3 test_tools/run.py rate-limit --url http://127.0.0.1:8088/health --rates 2,5,10 --stage-seconds 5 --cooldown 3
python3 test_tools/run.py log-review --log /tmp/engineserver-loadlab.access.log
```

Mẫu đặt limiter theo IP 5r/s, burst 5 và status 429; header Retry-After 2 giây là chính sách lab. `limit_conn 10` giới hạn đồng thời theo IP. Nginx chỉ đếm sau khi đọc xong header và có request đang xử lý, không phải mọi socket TCP đang mở; HTTP/2/3 có quy tắc đếm theo request. Xem [limit_conn](https://nginx.org/en/docs/http/ngx_http_limit_conn_module.html).

`/edge-health` chỉ kiểm tra Nginx còn trả lời; `/health` đi qua upstream. Theo dõi cả hai sẽ giúp tách proxy sống khỏi ứng dụng khỏe. Nếu đứng sau CDN/proxy, khóa theo remote address cần cấu hình real IP từ nguồn tin cậy; không tin header IP tùy ý.

## 5. Đọc triệu chứng để xử lý

| Quan sát | Kiểm tra tiếp | Điều chỉnh để thử lại |
| --- | --- | --- |
| Nhiều 429, backend còn khỏe | Rate/burst, phạm vi key, lưu lượng 2xx | So chính sách với nhu cầu người dùng; đo lại sau cooldown |
| p95 tăng, CPU tăng | Endpoint tốn CPU, worker, cache hit rate | Tối ưu xử lý/cache, điều chỉnh capacity rồi lặp cùng workload |
| p95 tăng, CPU thấp, DB pool đầy | DB wait, slow query, số kết nối upstream | Tối ưu query/index/pool, đặt timeout và giới hạn đồng thời |
| Nhiều 502/503/504 | Proxy error log, upstream health, restart/deploy | Khôi phục upstream hoặc rollback thay đổi gây lỗi |
| RAM/kết nối tăng qua nhiều lần | Pool, giữ session, cache không giới hạn | Sửa vòng đời tài nguyên, thử soak và quan sát xu hướng |
| dropped_busy/scheduler tăng | CPU client, concurrency, network client | Điều chỉnh mức tải/worker, xác nhận client theo kịp |
| Đường truyền vào đầy | Metrics tại edge/nhà cung cấp | Dùng biện pháp lọc/điều phối upstream theo kế hoạch ứng phó |

Các hướng phân lớp và giảm tải dựa trên [OWASP](https://cheatsheetseries.owasp.org/cheatsheets/Denial_of_Service_Cheat_Sheet.html); chọn điều chỉnh theo số liệu thực tế, không suy nguyên nhân chỉ từ một mã HTTP.

## 6. Prometheus với metric có sẵn trong Bài 11

Ứng dụng Bài 11 chỉ có `/` và `/simulate-error` cho HTTP đo; dùng URL `/` thay `/health`. Các query sau khớp tên label trong `metrics_app.py`:

```promql
sum(rate(app_http_requests_total[1m]))
```

```promql
sum(rate(app_http_requests_total{http_status=~"5.."}[1m]))
/
clamp_min(sum(rate(app_http_requests_total[1m])), 0.001)
```

```promql
histogram_quantile(0.95,
  sum by (le) (rate(app_http_request_duration_seconds_bucket[1m]))
)
```

Query thứ hai là **tỷ lệ** 5xx; rule `HighHttp5xxErrorRate` cũ trong repo đo **số** 5xx/giây. Độ trễ app khác độ trễ client do client còn chịu network/TLS/proxy/đọc body. Histogram dùng dữ liệu bucket để ước lượng quantile, theo [Prometheus](https://prometheus.io/docs/practices/histograms/).

## 7. Xác nhận và ghi kết quả

Sau khi hạ tải, chạy lại đúng baseline; kiểm tra watcher đã healthy và p95/error/tài nguyên trở về mức ban đầu. Ghi điều kiện thử, thay đổi, bằng chứng trước/sau, phần chưa kiểm tra và việc cần làm tiếp. Bài đã có outage vẫn FAIL theo cửa sổ quan sát dù cuối bài hồi phục.
