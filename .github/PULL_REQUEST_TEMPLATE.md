## Mô tả thay đổi
<!-- Tóm tắt ngắn gọn thay đổi và lý do thực hiện -->

## Loại thay đổi (Conventional Commits / SemVer)
- [ ] `fix:` sửa lỗi tương thích ngược (PATCH)
- [ ] `feat:` tính năng mới tương thích ngược (MINOR)
- [ ] `feat!:` / `BREAKING CHANGE:` thay đổi phá vỡ tương thích ngược (MAJOR)
- [ ] `ci:` / `docs:` / `refactor:` / `test:` / `chore:`

## Bằng chứng kiểm thử
- [ ] Đã chạy `ruff check server client tests`
- [ ] Đã chạy `QT_QPA_PLATFORM=offscreen python -m pytest -v`
- [ ] Đã đồng bộ `docs/openapi.json` nếu sửa API routes

## Kiểm tra Bảo mật (DevSecOps)
- [ ] Không chứa secrets, token, mật khẩu thật hay đường dẫn cá nhân
- [ ] Giữ nguyên parameterized SQL, RBAC & security headers

## Kế hoạch Rollback
<!-- Mô tả cách hoàn nguyên nhanh nếu phát sinh sự cố -->
