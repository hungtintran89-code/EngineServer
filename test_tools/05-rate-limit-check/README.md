# Kiểm tra giới hạn tốc độ và hồi phục

Tool tăng RPS từng nấc, dừng khi quan sát `429`, đợi thời gian nghỉ rồi gửi một probe hồi phục. Kết quả mong đợi: server có giới hạn và phục vụ lại được sau thời gian nghỉ.

Chưa thấy 429 chỉ có nghĩa chưa quan sát được giới hạn với workload này; ngưỡng có thể cao hơn, theo tài khoản hoặc cửa sổ dài hơn.

- [Cách dùng và kết quả](CACH-DUNG.md)
- [Kỹ thuật 429/Retry-After](KY-THUAT.md)
- [Mục lục chung](../README.md)
