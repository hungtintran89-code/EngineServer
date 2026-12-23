# HTTP load: đo phản hồi khi tăng lưu lượng

Gửi GET/HEAD tới một URL HTTP/HTTPS theo nhịp định trước, với số request đồng thời hữu hạn. Dùng để tìm mức tải đáp ứng mục tiêu độ trễ và so sánh sau khi chỉnh cache, worker hoặc database pool.

| Profile | Lịch tải | Mục đích |
| --- | --- | --- |
| `constant` | Giữ `--rps` | Đo mốc ổn định |
| `ramp` | Bốn nấc 25%, 50%, 75%, 100% RPS, mỗi nấc 1/4 thời lượng | Tìm điểm p95/lỗi bắt đầu tăng |
| `spike` | 20% tải trong 40% thời gian → tải đỉnh trong 20% → 20% tải trong 40% | Quan sát đột biến rồi hạ tải |
| `soak` | Tải cố định, chọn thời lượng dài hơn | Theo dõi xu hướng qua thời gian |

`--rps` là đỉnh của ramp/spike. Soak dùng cùng scheduler với constant; cần theo dõi tài nguyên server để điều tra rò rỉ bộ nhớ.

- [Cách dùng và tham số](CACH-DUNG.md)
- [Kỹ thuật và diễn giải kết quả](KY-THUAT.md)
- [Mục lục chung](../README.md)
