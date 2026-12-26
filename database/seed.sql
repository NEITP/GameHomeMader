-- Idempotent PostgreSQL seed data for Games Traders.
-- Password hashes were generated with werkzeug.security.generate_password_hash().
-- Demo accounts:
--   nguyenvanan@example.com / 123456
--   tranthibb@example.com   / 789012
--   lequangc@example.com    / 345678
--   dothdd@example.com      / 901234
--   hoangvanee@example.com  / 567890

INSERT INTO users (id, name, email, password)
VALUES
    (1, 'Nguyễn Văn A', 'nguyenvanan@example.com', 'scrypt:32768:8:1$FMMi1rDrqinKyK1m$96068106b64b3a9c1b79b0c7bb33ef80f11ca246ab27f1675bfb55aa6537752f0185b64b08f22b29e170c274021bd24bba060d6d8bdfdfd9ef4cd25341abb9d7'),
    (2, 'Trần Thị B', 'tranthibb@example.com', 'scrypt:32768:8:1$8GXvMEddZMevdA71$13f4bd7264dff7eaa4047909047b7ee75b82fb23ac7c271186c6157c4ea2df86f28ce5b390d073bcf7bda2b1e8ac1d5190c395581e38ff4aeb725f9291ea61cd'),
    (3, 'Lê Quang C', 'lequangc@example.com', 'scrypt:32768:8:1$0UnABIhv3JII37We$3c1114902282e95169bdb545bab3cc0220c0807d5780f7af2f52127bd6e1520fea073caad32c9afc70c1cd5020eac56f53fdf7c711ba4eef7585f825df624aac'),
    (4, 'Đỗ Thị D', 'dothdd@example.com', 'scrypt:32768:8:1$2IIrd2o80HGiIBZR$d2d337dcc8568251069e1fd2c7848b947445a258d3661b22e4232976052aeb3f312f1278f215f33377e9eb8af0fd78f97b7fc7468e3083f6f6b9a0d6496367df'),
    (5, 'Hoàng Văn E', 'hoangvanee@example.com', 'scrypt:32768:8:1$Igu2F8wNLvYZdmaX$bd5303b87e506ea169e711fbd36dff985d84a3b0bb5189843efc3b7ad03c3815c7f57052655c1b9633bb7a3bf08f7c8078142bc5a17e846cb4dc9592d72bdd84')
ON CONFLICT (id) DO NOTHING;

INSERT INTO games (id, name, genre, description, price, demo_file, images, videos)
VALUES
    (1, 'GTA 5', 'Action', 'Một trong những tựa game hành động bom tấn.', 1290000, 'gta5_demo.zip', 'https://wallpaperfx.com/view_image/new-grand-theft-auto-v-1920x1080-wallpaper-13675.jpg', 'https://www.youtube.com/watch?v=QkkoHAzjnUs'),
    (2, 'Cyberpunk 2077', 'Action RPG', 'Trò chơi hành động nhập vai nổi bật với bối cảnh Cyberpunk, mang đến trải nghiệm độc đáo trong thế giới công nghệ cao và tương lai đen tối.', 1090000, 'cyberpunk2077_demo.zip', 'https://gamingnerd.net/wp-content/uploads/2023/09/th-99200-36698.jpg', 'https://www.youtube.com/watch?v=Ugb80d5lxEM'),
    (3, 'God of War Ragnarok', 'Action', 'Kết thúc câu chuyện của Kratos và Atreus', 990000, 'gowr_demo.zip', 'https://wallpapers.com/images/featured/god-of-war-83rush6v76r4v0ul.jpg', 'https://youtu.be/hfJ4Km46A-0?si=n3FBtOsd-0dmA3r9'),
    (4, 'Elden Ring', 'Action RPG', 'Tựa game nhập vai hành động bom tấn của FromSoftware', 1190000, 'eldenring_demo.zip', 'https://wallpapercave.com/wp/wp4674107.jpg', 'https://youtu.be/E3Huy2cdih0?si=PVxq268m7qVMZq-K'),
    (5, 'Among Us', 'Social Deduction', 'Among Us là một trò chơi nhiệm vụ đa người chơi nổi tiếng, nơi người chơi phải tìm ra kẻ giết người hoặc hoàn thành nhiệm vụ trước khi bị loại khỏi game.', 1390000, 'amongus_demo.zip', 'https://wallpapers.com/images/hd/among-us-space-background-l9i6kd6ax4uj7o0v.jpg', 'https://youtu.be/9pyYq9lpjls?si=4fdfLjvnpu3IvEvW')
ON CONFLICT (id) DO NOTHING;

INSERT INTO transactions (id, user_id, game_id, price, status, created_at, updated_at)
VALUES
    (1, 1, 1, 1290000, 'completed', '2023-08-02 12:00:00', '2023-08-02 12:00:00'),
    (2, 2, 2, 1090000, 'completed', '2023-08-03 12:00:00', '2023-08-03 12:00:00'),
    (3, 3, 3, 990000, 'completed', '2023-08-04 12:00:00', '2023-08-04 12:00:00'),
    (4, 4, 4, 1190000, 'completed', '2023-08-05 12:00:00', '2023-08-05 12:00:00'),
    (5, 5, 5, 1390000, 'completed', '2023-08-06 12:00:00', '2023-08-06 12:00:00')
ON CONFLICT (id) DO NOTHING;

INSERT INTO payments (id, transaction_id, payment_method, amount, transaction_id_number)
VALUES
    (1, 1, 'Cash', 1290000, '00000000-0000-4000-8000-000000000001'),
    (2, 2, 'Credit Card', 1090000, '00000000-0000-4000-8000-000000000002'),
    (3, 3, 'Visa', 990000, '00000000-0000-4000-8000-000000000003'),
    (4, 4, 'PayPal', 1190000, '00000000-0000-4000-8000-000000000004'),
    (5, 5, 'Cash', 1390000, '00000000-0000-4000-8000-000000000005')
ON CONFLICT (id) DO NOTHING;

SELECT setval(pg_get_serial_sequence('users', 'id'), COALESCE((SELECT MAX(id) FROM users), 1), true);
SELECT setval(pg_get_serial_sequence('games', 'id'), COALESCE((SELECT MAX(id) FROM games), 1), true);
SELECT setval(pg_get_serial_sequence('transactions', 'id'), COALESCE((SELECT MAX(id) FROM transactions), 1), true);
SELECT setval(pg_get_serial_sequence('payments', 'id'), COALESCE((SELECT MAX(id) FROM payments), 1), true);

INSERT INTO coupons (code, discount_type, discount_value, min_order_amount, max_uses, used_count, expires_at, active)
VALUES
    ('WELCOME10', 'percent', 10, 0, 500, 0, '2099-12-31 23:59:59', 1),
    ('GAMER100K', 'fixed', 100000, 500000, 200, 0, '2099-12-31 23:59:59', 1),
    ('VIP20', 'percent', 20, 1500000, 100, 0, '2099-12-31 23:59:59', 1),
    ('EXPIRED50', 'percent', 50, 0, 100, 0, '2020-01-01 00:00:00', 1)
ON CONFLICT (code) DO NOTHING;

INSERT INTO reviews (user_id, game_id, rating, comment, created_at, updated_at)
VALUES
    (1, 1, 5, 'Kinh điển thế giới mở, chơi lại vẫn cực kỳ cuốn hút.', '2023-08-03 10:00:00', '2023-08-03 10:00:00'),
    (2, 2, 4, 'Đồ họa và cốt truyện Night City rất ấn tượng.', '2023-08-04 10:00:00', '2023-08-04 10:00:00'),
    (3, 3, 5, 'Hành động mãn nhãn, kết thúc cảm xúc cho Kratos và Atreus.', '2023-08-05 10:00:00', '2023-08-05 10:00:00')
ON CONFLICT (user_id, game_id) DO NOTHING;
