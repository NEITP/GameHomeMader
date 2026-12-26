# Kịch bản triển khai & bảo vệ đồ án · Games Traders

Tài liệu hướng dẫn khởi chạy nhanh, demo tính năng thương mại điện tử desktop và kịch bản kiểm chứng bảo mật trong **10–12 phút**.

## 1. Khởi chạy nhanh

### Chế độ SQLite cục bộ (mặc định, không cần cấu hình DB)
```powershell
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements-dev.txt

# Tùy chọn: seed thêm 10 game mở rộng (tổng 15 game nhiều thể loại)
.\.venv\Scripts\python.exe -m server.seed --extended

# Terminal 1: Flask REST API (http://127.0.0.1:5000)
.\.venv\Scripts\python.exe -m server.app

# Terminal 2: PySide6 Desktop Client
.\.venv\Scripts\python.exe -m client.main
```
Tài khoản demo có sẵn: `nguyenvanan@example.com` / `123456` (sẵn nút **Fill Demo** trên màn hình đăng nhập). Mã giảm giá demo: `WELCOME10` (10%), `GAMER100K` (100.000₫ đơn từ 500.000₫), `VIP20` (20% đơn từ 1.500.000₫), `EXPIRED50` (đã hết hạn để demo từ chối).

### Chế độ Docker Compose (PostgreSQL 16 + API không đặc quyền)
```powershell
docker compose up --build
```
API chạy trong container user `gamestraders` (không cài `PySide6`), gắn `HEALTHCHECK /api/health`.

## 2. Kịch bản trình diễn bảo vệ (10–12 phút)

1. **Giới thiệu kiến trúc & ERD (2 phút):**
   - Mở [`docs/architecture.md`](architecture.md) trình bày kiến trúc 2 tầng (PySide6 Desktop + Flask Blueprints + SQLite/PostgreSQL), ERD 9 bảng và luồng atomic checkout có mã giảm giá.
2. **Duyệt Store, Sắp xếp & Wishlist (2 phút):**
   - Đăng nhập bằng tài khoản demo → thử **Search**, lọc **Genre**, sắp xếp **Price: Low to High / Top Rated** → mở **Game Detail** xem đánh giá cộng đồng (`★ 5.0`) → bấm **Save to Wishlist** và chuyển sang tab **Wishlist** bấm **Move to Cart**.
3. **Giỏ hàng, Mã giảm giá & Thanh toán nguyên tử (2 phút):**
   - Ở tab **Cart**, thử nhập `EXPIRED50` (bị từ chối) → nhập `WELCOME10` (hiển thị giảm giá trực tiếp) → bấm **Complete Checkout** → kiểm tra game tự động xuất hiện ở **Library** và tự động gỡ khỏi **Wishlist**.
4. **Đánh giá chính chủ, Lịch sử đơn & Hóa đơn (2 phút):**
   - Mở game vừa mua → gửi đánh giá `5★` → mở tab **Orders** → bấm **Receipt** để xem hóa đơn Markdown (có nút Copy Markdown).
   - Mở tab **Profile** xem thống kê thực tế (**Total Spent**, **Wishlist**, **Top Genre**), thử đổi giao diện **Light Theme / Dark Theme**.
5. **Demo bảo mật trực tiếp (2 phút):**
   - **Chống SQL Injection:** `GET /api/games?q=' OR 1=1 --` → trả `[]`.
   - **Thu hồi token khi Logout:** `POST /api/auth/logout` rồi gọi lại `/api/auth/me` với token cũ → `401`.
   - **Xoay token khi đổi mật khẩu:** `PUT /api/users/me` đổi password → token cũ lập tức bị `401`, client tự nhận token mới và tiếp tục chạy mượt.
   - **Rate limiting chống brute-force:** gửi sai mật khẩu liên tiếp vượt ngưỡng → `429` kèm header `Retry-After`.
   - **Swagger / OpenAPI 3.1:** mở `http://127.0.0.1:5000/api/docs` (xuất từ [`docs/openapi.json`](openapi.json)).
6. **Kiểm chứng chất lượng & hiệu năng (1 phút):**
   - Mở [`docs/performance-benchmark.md`](performance-benchmark.md): kết quả API p50/p95/p99, tải đồng thời **k6 20 VUs**, và CI xanh gồm Ruff + Pytest (bao gồm live full-stack E2E) + Docker build.

## 3. Câu hỏi phản biện thường gặp

- **Vì sao `/api/auth/login` có độ trễ p50 ~141 ms trong khi `/api/games` chỉ ~1,8 ms?**
  Do hàm băm mật khẩu `scrypt` của Werkzeug cố tình tốn CPU để chống dò mật khẩu ngoại tuyến; kết hợp `AuthRateLimiter` giúp giảm thiểu tấn công brute-force.
- **Nếu hai request thanh toán dùng chung 1 mã giảm giá cùng lúc thì sao?**
  Toàn bộ bước kiểm tra mã, phân bổ giảm giá theo từng game, ghi `coupon_redemptions` (`UNIQUE(coupon_id, user_id)`), tăng `used_count`, tạo `payments` và chuyển `transactions.status` sang `completed` chạy **trong cùng 1 transaction cơ sở dữ liệu** (kèm `FOR UPDATE` trên PostgreSQL).
- **Làm sao đảm bảo người chưa mua game không thể spam đánh giá giả?**
  Endpoint `POST /api/games/<id>/reviews` kiểm tra `transactions` có bản ghi `status = 'completed'` của đúng `user_id` đó; nếu chưa mua sẽ trả `403`.
