# Cách chạy máy chủ mô phỏng

Từ thư mục `EngineServer`, chạy máy chủ trong một cửa sổ terminal.

```powershell
python test_tools/02-http-incident-lab/run.py
```

Mở cửa sổ thứ hai và truy cập các đường dẫn. Dùng `curl` thay cho `curl.exe` trên Debian.

```powershell
curl.exe -i http://127.0.0.1:8080/health
curl.exe -I http://127.0.0.1:8080/rate-limited
curl.exe -I http://127.0.0.1:8080/unavailable
python test_tools/01-http-baseline/run.py --path /slow --samples 3
```

Nếu cổng `8080` đang được dùng, chạy máy chủ với `--port 8081` và sửa cổng trong mọi lệnh phía client. Dừng máy chủ bằng `Ctrl+C` trong cửa sổ thứ nhất.

## Bài thực hành

1. Ghi lại mã HTTP, đường dẫn và thời điểm quan sát. Xem log ở terminal máy chủ để đối chiếu từng request.
2. Kiểm tra `/slow` để thấy HTTP vẫn là `200` trong khi độ trễ vượt ngưỡng `250` ms mặc định của công cụ đo.
3. Kiểm tra `/rate-limited` và `/unavailable`. Ghi lại `Retry-After` và giải thích bạn cần kiểm tra cấu hình giới hạn ở đâu, hoặc kiểm tra upstream, triển khai và tài nguyên ở đâu khi triệu chứng xảy ra trên hệ thống thật.
4. Chuyển về `/health` và đo lại để luyện bước xác nhận sau xử lý. Trong lab, mỗi đường dẫn luôn giữ phản hồi đã định sẵn.

## Hai bài động bổ sung

Limiter thật theo cửa sổ trượt:

```powershell
python test_tools/run.py rate-limit --url http://127.0.0.1:8080/limited --rates 1,3,8 --stage-seconds 4 --cooldown 2
```

Để quan sát sự cố rồi hồi phục, dừng lab cũ, khởi động lại:

```powershell
python test_tools/run.py lab --outage-after 10 --outage-for 5
```

Trong vòng 10 giây, chạy terminal khác:

```powershell
python test_tools/run.py health-watch --url http://127.0.0.1:8080/recovering --duration 25 --interval 1
```

Thời điểm outage tính từ khi lab khởi động. Hai cờ thời gian nhận 0–3.600 giây; đặt `--outage-for 0` để không có khoảng outage. Các endpoint động này khác các triệu chứng cố định ở phần trước.
