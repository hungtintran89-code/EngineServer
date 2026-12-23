# Cách dùng công cụ phân tích access log

Chạy từ thư mục `EngineServer`.

```powershell
python test_tools/03-access-log-review/run.py --demo
python test_tools/03-access-log-review/run.py --log 04-nginx-log-analyser/sample-access.log
```

Với log thật, truyền đường dẫn tới bản sao văn bản của access log. Nếu file nguồn có đuôi `.gz`, giải nén bản sao trước khi phân tích.

```powershell
python test_tools/03-access-log-review/run.py --log "C:/logs/nginx-access.log"
```

## Đọc kết quả bài mẫu

| Phút UTC | Request | `429` | `5xx` | Cách đọc |
| --- | ---: | ---: | ---: | --- |
| `01:00` | 30 | 0 | 0 | Mốc ban đầu. |
| `01:01` | 90 | 20 | 10 | Lưu lượng gấp ba. Có `429` và khoảng 11,1% phản hồi `5xx`. |
| `01:02` | 45 | 0 | 5 | Lưu lượng giảm, lỗi `5xx` vẫn còn. |
| `01:03` | 30 | 0 | 0 | Về mốc ban đầu. |

Bảng đường dẫn cho thấy các lỗi mẫu tập trung ở `/api/items`. `Parsed: 195 | skipped: 1` nghĩa là công cụ đọc được 195 dòng và bỏ qua một dòng lỗi được cài sẵn để luyện kiểm tra chất lượng dữ liệu đầu vào.

Với log thật, ghi lại phút có thay đổi và đối chiếu cùng thời điểm trên log ứng dụng, dashboard hoặc log của reverse proxy. `Parsed` bằng 0 sẽ trả mã thoát `1`. Nếu `skipped` cao, kiểm tra xem `log_format` có khác kiểu common/combined hay đầu vào có chứa log từ nguồn khác hay không.
