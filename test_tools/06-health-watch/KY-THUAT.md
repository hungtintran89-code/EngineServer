# Kỹ thuật lấy mẫu sức khỏe

Watcher đo hành vi bên ngoài bằng request thật, phân loại theo status, transport và latency. Dùng cùng traffic và saturation để điều tra đủ bốn tín hiệu trong [Google SRE](https://sre.google/sre-book/monitoring-distributed-systems/#the-four-golden-signals).

Lần tiếp theo bắt đầu sau thời điểm lớn nhất giữa: bắt đầu trước + interval, lần trước hoàn tất, và hết Retry-After nếu có trên 429/503. Không gửi bù khi chậm; RPS thực tế có thể thấp hơn `1/interval`.

Outage mở khi mẫu unhealthy đầu tiên hoàn tất, đóng khi mẫu healthy tiếp theo hoàn tất. Sự cố có thể bắt đầu/kết thúc giữa hai mẫu, hoặc bị bỏ lỡ nếu quá ngắn. Sai số phụ thuộc interval, latency và thời gian nghỉ theo header. Đây là khoảng quan sát, không phải SLA tháng hay RTO chính xác.

UTC giúp đối chiếu log; monotonic dùng đo khoảng thời gian để tránh sai số khi đồng hồ hệ thống thay đổi. Đồng bộ giờ client/server khi so sánh dữ liệu.

Client bão hòa CPU/network cũng làm watcher chậm nếu chạy chung máy. Watcher đi thẳng backend còn tải đi qua CDN sẽ phản ánh hai đường đi khác nhau; ghi rõ URL và đường đi trước khi kết luận.
