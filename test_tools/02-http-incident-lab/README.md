# Máy chủ mô phỏng sự cố HTTP

`run.py` mở một máy chủ HTTP nhỏ trên `127.0.0.1`. Mỗi đường dẫn trả một triệu chứng định sẵn để bạn luyện quan sát. Các kịch bản chạy ngay cả khi chỉ gửi một request.

| Đường dẫn | Triệu chứng |
| --- | --- |
| `/health` | HTTP `200`. Dùng để lấy mốc bình thường. |
| `/slow` | HTTP `200` sau khoảng 350 ms mô phỏng xử lý chậm. |
| `/rate-limited` | HTTP `429`, `Retry-After: 5`. |
| `/unavailable` | HTTP `503`, `Retry-After: 10`. |
| `/limited` | Cửa sổ trượt 1 giây: chấp nhận 5 request, sau đó 429 và `Retry-After: 1`; tự nhận lại sau nghỉ. |
| `/recovering` | 503 trong khoảng mặc định giây 5–10 tính từ lúc server mở; ngoài khoảng đó 200. |

Máy chủ dùng các luồng để xử lý song song. Hai endpoint mới phục vụ bài `rate-limit` và `health-watch`; các endpoint cũ giữ triệu chứng cố định.

- [Cách chạy và bài thực hành](CACH-DUNG.md)
- [Kỹ thuật và tài liệu tham khảo](KY-THUAT.md)
