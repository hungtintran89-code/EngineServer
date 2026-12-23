# Phân tích access log Nginx

`run.py` đọc access log Nginx dạng văn bản kiểu common hoặc combined. Báo cáo có tổng số theo mã HTTP, lưu lượng theo phút UTC, số phản hồi `429`, số và tỷ lệ `5xx`, và 10 đường dẫn có nhiều request nhất.

Chế độ `--demo` cung cấp bốn phút dữ liệu giả lập để bạn luyện nhận biết mốc bình thường, thời điểm lưu lượng và lỗi cùng tăng, rồi giai đoạn phục hồi. Chế độ `--log` dùng bản sao log từ server của bạn hoặc file mẫu có sẵn trong repo.

- [Cách chạy và phân tích kết quả](CACH-DUNG.md)
- [Định dạng log và tài liệu tham khảo](KY-THUAT.md)
