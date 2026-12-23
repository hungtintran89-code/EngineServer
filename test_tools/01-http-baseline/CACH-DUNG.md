# Cách dùng công cụ đo HTTP

Chạy các lệnh từ thư mục `EngineServer`. Mặc định, chương trình dùng cổng `8080` và đường dẫn `/health`. Bạn có thể dùng [máy chủ lab](../02-http-incident-lab/CACH-DUNG.md) để thử ngay.

```powershell
python test_tools/01-http-baseline/run.py
python test_tools/01-http-baseline/run.py --step 3 --samples 10
python test_tools/01-http-baseline/run.py --port 5000 --path / --max-p95-ms 300
```

Lệnh cuối phù hợp với ứng dụng Bài 11 nếu cổng `5000` của ứng dụng có thể truy cập từ loopback trên máy chạy lệnh. Trên server Debian staging, chạy lệnh tại máy có dịch vụ và dùng `python3`.

| Tham số | Ý nghĩa |
| --- | --- |
| `--port` | Cổng HTTP trên `127.0.0.1`, mặc định `8080`. |
| `--path` | Đường dẫn hỗ trợ `HEAD`, ví dụ `/health` hoặc `/api/health`. |
| `--samples` | Từ 3 đến 12 lần thử mỗi bước, mặc định 8. |
| `--step` | Thêm bước ở 2 hoặc 3 request/giây sau khi bước đầu đạt ngưỡng. |
| `--max-p95-ms` | Ngưỡng p95 của phản hồi `2xx`, mặc định 250 ms. |

`Attempted` gồm cả lần thử gặp lỗi kết nối. `observed starts/s` lấy số khoảng giữa các lần bắt đầu chia cho thời gian từ lần đầu đến lần cuối. Cột này hiện `-` khi mới thử một lần. So sánh p95 và số phản hồi `2xx` giữa hai bước. Nếu thấy `405`, hãy chọn endpoint hỗ trợ `HEAD`. Nếu thấy `429` hoặc `503`, lưu mã HTTP và `Retry-After` nếu có rồi đối chiếu với log hoặc cấu hình dịch vụ.

Mã thoát `0` nghĩa là các bước đã đạt, `1` là gặp lỗi hoặc vượt ngưỡng, `2` là tham số sai, `130` là dừng bằng `Ctrl+C`. Sau khi chạy, xem mã bằng `$LASTEXITCODE` trong PowerShell hoặc `echo $?` trong Bash.
