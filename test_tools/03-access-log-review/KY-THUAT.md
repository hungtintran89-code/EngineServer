# Kỹ thuật phân tích access log

## Định dạng và cách tổng hợp

Công cụ đọc phần đầu của mỗi dòng theo thứ tự địa chỉ, hai trường định danh, thời điểm kèm múi giờ, request đặt trong dấu ngoặc kép, mã HTTP và số byte. Định dạng combined còn có referer và user agent ở cuối dòng, sau trường số byte. Phần mềm dùng các trường thời điểm, request và mã HTTP để tổng hợp. [Tài liệu Nginx về `log_format` và định dạng `combined`](https://nginx.org/en/docs/http/ngx_http_log_module.html)

Giờ trên mỗi dòng được đổi sang UTC rồi làm tròn xuống đến phút. Bảng chỉ hiện các phút có bản ghi. Số request ở phút đầu và cuối có thể chỉ phản ánh một phần phút nếu file log bắt đầu hoặc kết thúc giữa phút. Tỷ lệ `5xx` bằng số phản hồi `500–599` chia cho tổng số phản hồi trong từng hàng. Báo cáo đường dẫn bỏ query string để gộp các biến thể của cùng một URL. Dòng có mã và mốc thời gian hợp lệ vẫn được tính theo phút khi request thiếu đường dẫn dạng `/...`.

## Diễn giải khi có sự cố

Một đợt lưu lượng hợp lệ, ứng dụng quá tải hoặc thay đổi cấu hình đều có thể làm số `429` hay `5xx` tăng. Muốn xác định nguyên nhân, đối chiếu cửa sổ thời gian với băng thông, CPU, bộ nhớ, log ứng dụng và thông tin tại CDN hoặc nhà cung cấp mạng. Nếu bộ đếm báo phục hồi, kiểm tra thêm độ trễ và khả năng truy cập từ góc nhìn người dùng. [Google SRE về giám sát](https://sre.google/sre-book/monitoring-distributed-systems/#the-four-golden-signals) · [Hướng dẫn ứng phó DDoS của CISA, FBI và MS-ISAC](https://www.cisa.gov/sites/default/files/publications/understanding-and-responding-to-ddos-attacks_508c.pdf#page=7)
