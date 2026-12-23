# Kỹ thuật và cách diễn giải kết quả

## Tăng nhịp theo bậc

Chương trình xử lý mỗi lần một request. Lần bắt đầu tiếp theo cách lần trước ít nhất `1 / nhịp` giây. Nếu phản hồi chậm, nhịp quan sát được có thể thấp hơn mức chọn. Mỗi bước có tối đa 12 mẫu, tối đa 24 mẫu cho cả lần chạy. Mỗi lần thử dùng một kết nối mới và timeout socket 2 giây. `HEAD` cho phép đo header đáp ứng với lượng dữ liệu nhỏ. [RFC 9110 về phương thức `HEAD`](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.3.2)

## Ngưỡng độ trễ

Thời gian gồm thiết lập kết nối TCP cục bộ, gửi request và nhận header. p95 được tính bằng cách sắp xếp mẫu `2xx` và lấy phần tử ở vị trí `ceil(0.95 × số mẫu)`, đếm từ 1. Với 3–12 mẫu, vị trí này luôn là mẫu chậm nhất. Dùng số đo để so sánh nhanh giữa các lần chạy tương đương. Để đánh giá mục tiêu độ trễ của người dùng, xem thêm histogram của endpoint thực tế và lưu lượng đại diện. [Grafana k6 về ngưỡng kiểm thử](https://grafana.com/docs/k6/latest/using-k6/thresholds/) · [Google SRE về độ trễ và lỗi](https://sre.google/sre-book/monitoring-distributed-systems/#the-four-golden-signals)

## Điều kiện dừng

Chương trình dừng ngay khi gặp mã ngoài `2xx` hoặc lỗi kết nối, rồi in `Retry-After` nếu server gửi header này. Cuối mỗi bước, chương trình kiểm tra p95 trước khi bắt đầu bước tiếp theo. Trên hệ thống bạn quản lý, đối chiếu kết quả với access log và dashboard để xác định thời điểm lỗi xuất hiện. [MDN về `Retry-After`](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Retry-After)
