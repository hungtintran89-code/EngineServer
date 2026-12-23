# Kỹ thuật mô phỏng sự cố

Máy chủ dùng `ThreadingHTTPServer` trong thư viện chuẩn Python để xử lý song song. Handler chèn một khoảng đợi cố định ở `/slow` và trả trực tiếp mã lỗi ở `/rate-limited`, `/unavailable`. Đây là cách tạo triệu chứng lặp lại trong bài diễn tập. [Tài liệu Python về `http.server`](https://docs.python.org/3/library/http.server.html)

`/limited` dùng deque timestamp monotonic, loại mốc cũ hơn một giây và chỉ thêm mốc khi chấp nhận request. Lock bảo vệ cửa sổ trước các handler song song. Đây là limiter chung cho toàn bộ client lab, không phải limiter phân tán.

`/recovering` so thời gian từ lúc server khởi động với `--outage-after` và `--outage-for`. Không tự restart, không sửa dữ liệu: chỉ đổi response trong khoảng mô phỏng. Server vẫn chỉ bind `127.0.0.1`; dùng làm lab, không thay máy chủ production.

- **`200` chậm.** Trên dịch vụ thật, biểu đồ tỷ lệ lỗi có thể vẫn bình thường trong khi người dùng chờ lâu. So sánh độ trễ ở cổng vào với thời gian xử lý upstream và mức sử dụng các tài nguyên liên quan. [Google SRE về bốn tín hiệu giám sát](https://sre.google/sre-book/monitoring-distributed-systems/#the-four-golden-signals)
- **`429 Too Many Requests`.** Trên dịch vụ thật, mã này phản ánh việc giới hạn số request. `Retry-After: 5` minh họa thời gian chờ 5 giây trước khi gửi lại. Lab trả `429` cố định để bạn quan sát phản hồi. [MDN về HTTP 429](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status/429)
- **`503 Service Unavailable`.** Mã này phản ánh tình trạng tạm thời như bảo trì hoặc quá tải. Lab dùng `Retry-After: 10` để minh họa tín hiệu thời gian chờ. Khi gặp `503` trên hệ thống thật, xem phạm vi bị ảnh hưởng, kiểm tra upstream và so mốc bắt đầu lỗi với lịch triển khai. [MDN về HTTP 503](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status/503)

Khi thiết kế cảnh báo, hãy theo dõi triệu chứng có ảnh hưởng tới người dùng, chẳng hạn p95 tăng hoặc lỗi phản hồi tăng kéo dài. Dùng log và các chỉ số tài nguyên để điều tra nguyên nhân sau khi phát hiện triệu chứng. [Prometheus về thực hành cảnh báo](https://prometheus.io/docs/practices/alerting/)
