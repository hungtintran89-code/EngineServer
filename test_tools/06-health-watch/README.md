# Theo dõi sức khỏe khi thử tải

Watcher gửi request tuần tự, mặc định mỗi 2 giây, ghi chuyển healthy/unhealthy và khoảng gián đoạn quan sát được. Chạy ở terminal riêng trước bài tạo tải.

Healthy yêu cầu 2xx, không lỗi transport và latency không vượt ngưỡng. Chọn endpoint đại diện cho trải nghiệm cần bảo vệ; `/health` chỉ trả hằng số chưa phản ánh database hay API nghiệp vụ.

- [Cách chạy và bài hồi phục](CACH-DUNG.md)
- [Kỹ thuật và độ chính xác phép đo](KY-THUAT.md)
- [Mục lục chung](../README.md)
