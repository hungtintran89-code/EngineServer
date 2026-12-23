# Đo mốc HTTP cục bộ

`run.py` gửi từng request `HEAD` tới một endpoint HTTP trên `127.0.0.1`. Bước đầu chạy ở tối đa 1 request/giây. Bạn có thể thêm bước thứ hai ở 2 hoặc 3 request/giây để so sánh kết quả cùng đường dẫn.

Công cụ ghi mã HTTP và thời gian đến khi nhận xong header. Mỗi bước có số lần thử, số phản hồi `2xx`, nhịp bắt đầu request quan sát được, median và p95 cho các phản hồi `2xx`. Công cụ dừng khi có lỗi giao tiếp HTTP, mã ngoài `2xx` hoặc p95 vượt ngưỡng cuối bước.

- [Cách dùng và đọc kết quả](CACH-DUNG.md)
- [Kỹ thuật và tài liệu tham khảo](KY-THUAT.md)
