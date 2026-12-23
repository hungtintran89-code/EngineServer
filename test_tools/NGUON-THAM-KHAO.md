# Nguồn tham khảo và phân tích thiết kế

Đối chiếu tài liệu chính thức ngày **19/12/2026**. Nội dung được tổng hợp để giải thích bài thực hành; mã Python trong thư mục là triển khai riêng, không phải k6/Locust được đóng gói lại.

| Nguồn | Điểm dùng trong bộ này |
| --- | --- |
| [OWASP: Denial of Service Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Denial_of_Service_Cheat_Sheet.html) | Phân biệt tầng ứng dụng, phiên/giao thức và mạng; lập kế hoạch quan sát và giảm tải. |
| [Grafana k6: Open and closed models](https://grafana.com/docs/k6/latest/using-k6/scenarios/concepts/open-vs-closed/) | Chọn nhịp arrival rate để server chậm không tự làm vòng lặp gửi chậm theo. |
| [Grafana k6: Scenarios](https://grafana.com/docs/k6/latest/using-k6/scenarios/) | Tách các giai đoạn tải, thời lượng và loại lịch chạy. |
| [Grafana k6: Thresholds](https://grafana.com/docs/k6/latest/using-k6/thresholds/) | Đặt tiêu chí latency/error rate và mã thoát phục vụ tự động hóa. |
| [Grafana k6: Graceful stop](https://grafana.com/docs/k6/latest/using-k6/scenarios/concepts/graceful-stop/) | Dừng lịch và xử lý request còn chạy trước khi chốt số liệu. |
| [Locust: Writing a locustfile](https://docs.locust.io/en/stable/writing-a-locustfile.html) | Tham khảo virtual user và thời gian nghỉ khi cân nhắc mô hình người dùng. |
| [Nginx: limit_req](https://nginx.org/en/docs/http/ngx_http_limit_req_module.html) | Leaky bucket, burst, nodelay và mã từ chối tùy chỉnh. |
| [Nginx: limit_conn](https://nginx.org/en/docs/http/ngx_http_limit_conn_module.html) | Giới hạn request đang xử lý theo key và cách hiểu đếm kết nối. |
| [RFC 6585: 429 Too Many Requests](https://www.rfc-editor.org/rfc/rfc6585.html#section-4) | Ý nghĩa 429 trong tool kiểm tra limiter. |
| [RFC 9110: Retry-After](https://www.rfc-editor.org/rfc/rfc9110.html#name-retry-after) | Hai dạng delay-seconds/HTTP-date và xử lý thời gian nghỉ. |
| [Prometheus: Histograms and summaries](https://prometheus.io/docs/practices/histograms/) | Phân bố latency, percentile và hạn chế tổng hợp quantile. |
| [Google SRE: Monitoring distributed systems](https://sre.google/sre-book/monitoring-distributed-systems/) | Liên hệ latency, traffic, errors, saturation với số liệu client/server. |
| [Python 3.10: http.client](https://docs.python.org/3.10/library/http.client.html) | GET/HEAD, HTTPS xác thực, đọc response trước khi tái dùng kết nối, timeout socket. |

## Vì sao chọn các công cụ này

**Một endpoint, nhịp có kiểm soát.** Dễ lặp lại bài test và so sánh trước/sau. Bộ nhỏ dùng chuẩn Python để Windows/Linux chạy ngay. Chưa có mô hình đăng nhập, cookie, JavaScript hoặc chuỗi hành vi người dùng; đó là phạm vi khác với phép đo RPS endpoint. Locust cung cấp cách mô tả các user/task có thời gian nghỉ khi cần mở rộng sang hành trình người dùng.

**Tách 429 khỏi 5xx.** 429 là tín hiệu limiter được kỳ vọng trong bài `rate-limit`; HTTP load vẫn tính nó vào tỷ lệ thất bại vì request chưa được phục vụ 2xx. 5xx cần đối chiếu vị trí phát sinh và cấu hình: proxy có thể dùng 503 để từ chối tải có chủ đích.

**Đo cả hạn chế của máy phát tải.** Concurrency hữu hạn và dropped slots phải hiển thị trong báo cáo. RPS cấu hình không tự trở thành RPS server nhận được. p95 đẹp trong một bài bỏ nhiều nhịp chưa chứng minh server đạt mức tải đặt ra.

**Có lab lặp lại được.** Endpoint cố định giúp kiểm tra triệu chứng; limiter trượt và outage theo thời gian giúp kiểm tra luồng dừng/chờ/hồi phục. Lab không tái tạo CPU, DB hoặc đường truyền bão hòa.

## Những kết luận không rút ra từ bộ này

- Nhiều request từ một IP chưa đánh giá được chính sách toàn cục hoặc lưu lượng phân tán.
- Chạy vài chục giây không chứng minh ổn định nhiều giờ; cần chọn thời lượng và thu tài nguyên phía server.
- Một p95 tổng không cho biết phase nào chậm; xem `phases` và CSV.
- Không thể suy ra dung lượng đường truyền bằng byte body đã đọc; số này không bao gồm overhead và có giới hạn đọc.

Tài liệu cũ của `01`–`03` giữ các nguồn liên quan riêng. Khi triển khai phòng vệ trên hệ thống thật, đối chiếu phiên bản phần mềm và đường đi CDN/proxy thực tế.
