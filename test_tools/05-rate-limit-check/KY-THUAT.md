# Kỹ thuật kiểm tra limiter

`429 Too Many Requests` báo áp dụng giới hạn request và có thể kèm Retry-After theo [RFC 6585, mục 4](https://www.rfc-editor.org/rfc/rfc6585.html#section-4). Một response 429 không chứng minh backend vẫn khỏe; cần watcher và metrics.

Retry-After nhận số giây nguyên không âm hoặc HTTP-date. Parser hỗ trợ hai dạng, quy về giây, bỏ qua giá trị không hợp lệ. HTTP-date phụ thuộc đồng hồ client; ngày đã qua được tính thành 0. Xem [RFC 9110](https://www.rfc-editor.org/rfc/rfc9110.html#name-retry-after).

Luồng xử lý: tăng từng nấc → thấy 429 → dừng lịch → đợi request đang chạy → nghỉ đủ → một probe → lưu kết quả. Quá ngân sách chờ hoặc request thì ghi chưa kiểm tra hồi phục. Hết lịch không có 429 thì ghi chưa quan sát giới hạn.

Burst allowance và thời lượng nấc ảnh hưởng lúc bắt đầu bị giới hạn. [Nginx limit_req](https://nginx.org/en/docs/http/ngx_http_limit_req_module.html) dùng leaky bucket, hỗ trợ burst và trì hoãn; không đồng nhất với cửa sổ trượt trong lab. Mặc định Nginx từ chối limit_req bằng 503; cấu hình mẫu đặt `limit_req_status 429` để bài kiểm tra phân biệt rõ hơn với sự cố upstream.

Một IP duy nhất chỉ kiểm tra được chính sách ứng với IP đó. Một probe hồi phục 2xx chỉ xác nhận được request ấy, chưa chứng minh chịu được tải đỉnh lâu dài. Nếu server dùng 503 cho rate limit theo thiết kế, phải đọc cấu hình/log trước khi kết luận.
