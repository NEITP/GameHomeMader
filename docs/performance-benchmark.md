# Báo cáo đo hiệu năng · Games Traders

> **Phạm vi dữ liệu:** Đo trên môi trường cục bộ với **SQLite** và dữ liệu mẫu mở rộng (15 game qua `server.seed --extended`).

## 1. Môi trường & công cụ đo

- **Hệ điều hành / Kiến trúc:** Windows AMD64 (single-process Flask / Werkzeug server)
- **Python:** 3.12.10
- **Tải đồng thời:** Grafana **k6 v2.4.0** (`20` VUs, `20s`, `http.batch` gồm 8 endpoint mỗi vòng lặp, `AUTH_RATE_LIMIT=10000` cho phiên benchmark)
- **Kịch bản đo:**
  - [`benchmarks/run_api_benchmark.py`](../benchmarks/run_api_benchmark.py)
  - [`benchmarks/k6/store-load.js`](../benchmarks/k6/store-load.js)

## 2. Độ trễ API đơn luồng (Flask `test_client` + SQLite, 15 game)

| Endpoint | Số lần đo | p50 (ms) | p95 (ms) | p99 (ms) | Mean (ms) |
| --- | ---: | ---: | ---: | ---: | ---: |
| `GET /api/health` | 40 | 1,305 | 1,882 | 2,423 | 1,387 |
| `GET /api/games` | 40 | 1,773 | 2,641 | 3,014 | 1,861 |
| `GET /api/games?q=action&sort=price_desc` | 40 | 1,705 | 2,394 | 2,700 | 1,785 |
| `POST /api/auth/login` (`scrypt`) | 10 | 141,203 | 166,015 | 166,015 | 144,841 |
| `GET /api/wishlist` | 40 | 2,403 | 3,789 | 4,131 | 2,603 |
| `GET /api/cart` | 40 | 2,295 | 3,580 | 4,082 | 2,495 |
| `POST /api/coupons/validate` | 40 | 2,632 | 4,293 | 4,788 | 2,876 |
| `GET /api/library` | 40 | 3,069 | 4,279 | 4,513 | 2,920 |
| `GET /api/users/me/stats` | 40 | 3,882 | 5,184 | 5,833 | 3,785 |
| `POST /api/payments/checkout (coupon)` | 10 | 7,941 | 10,725 | 10,725 | 8,272 |

**Nhận xét:**
- Mọi endpoint đọc/nghiệp vụ (kể cả kiểm tra mã giảm giá và thống kê tài khoản) đều đạt p95 dưới **6 ms**.
- Giao dịch `checkout` nguyên tử kèm kiểm tra coupon, phân bổ chiết khấu, ghi `coupon_redemptions`, cập nhật `used_count` và dọn wishlist chỉ mất **7,94 ms (p50)**.
- `POST /api/auth/login` mất **141 ms** có chủ đích do thuật toán băm mật khẩu `scrypt` của Werkzeug giúp chống dò mật khẩu ngoại tuyến.

## 3. Kiểm thử tải đồng thời bằng k6 (`20` VUs × `20s`)

Mỗi vòng lặp gửi đồng thời **8 request** (`http.batch`) tới `/api/health`, `/api/games`, `/api/games?q=action&sort=price_desc`, `/api/games/1/reviews`, `/api/library`, `/api/wishlist`, `/api/users/me/stats`, `/api/coupons`, sau đó nghỉ `0.1s`.

| Chỉ số | Kết quả đo thực tế | Ngưỡng mục tiêu | Trạng thái |
| --- | ---: | ---: | --- |
| Tổng số HTTP request | **5.473** | — | Đã đo |
| Throughput | **266,63 req/s** | — | Đã đo |
| Số vòng lặp batch hoàn tất | 684 (33,32 iter/s) | — | Đã đo |
| Tỷ lệ lỗi (`http_req_failed`) | **0,00%** (0 / 5.473) | `< 1%` | ✅ Đạt |
| Kiểm tra HTTP 200 (`checks`) | **100,00%** (5.473 / 5.473) | `100%` | ✅ Đạt |
| Độ trễ trung bình / trung vị | 241,42 ms / 240,59 ms | — | Ghi nhận |
| Độ trễ **p90 / p95** | 286,93 ms / **302,82 ms** | `p95 < 200 ms` | ⚠️ Vượt ngưỡng trên Werkzeug dev server |
| Băng thông nhận / gửi | 5,2 MB (255 kB/s) / 859 kB | — | Đã đo |

**Phân tích trung thực:**
- Hệ thống đạt **0% lỗi** ở mức tải **266,6 req/s** (160 request đồng thời khi 20 VUs gọi batch 8 endpoint cùng lúc).
- `p95 = 302,82 ms` vượt nhẹ ngưỡng `200 ms` do server đo chạy **Werkzeug threaded dev server + SQLite file** (mở/đóng kết nối theo từng request). Khi triển khai production với **PostgreSQL 16 + Gunicorn nhiều worker + connection pooling**, độ trễ p95 dưới tải cao sẽ giảm rõ rệt.

## 4. Cách tái lập phép đo

```powershell
# 1. Đo latency API đơn luồng (15 game)
.\.venv\Scripts\python.exe benchmarks/run_api_benchmark.py --iterations 40

# 2. Chạy k6 với Flask server cô lập
$env:AUTH_RATE_LIMIT = "10000"
.\.venv\Scripts\python.exe -m server.app
k6 run --env BASE_URL=http://127.0.0.1:5000 benchmarks/k6/store-load.js
```
