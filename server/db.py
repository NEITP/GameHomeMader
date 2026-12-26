"""Database layer supporting SQLite and PostgreSQL with parameterized queries."""

from __future__ import annotations

import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator, Sequence

from werkzeug.security import generate_password_hash

try:
    import psycopg2
    from psycopg2.extras import RealDictCursor
except ImportError:  # pragma: no cover - psycopg2 is installed in runtime env
    psycopg2 = None  # type: ignore[assignment]
    RealDictCursor = None  # type: ignore[assignment]

PROJECT_ROOT = Path(__file__).resolve().parents[1]
POSTGRES_SCHEMA_PATH = PROJECT_ROOT / "database" / "schema.sql"

SQLITE_SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    password TEXT NOT NULL,
    token_version INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS revoked_tokens (
    token_hash TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL,
    revoked_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_revoked_tokens_user_id ON revoked_tokens (user_id);

CREATE TABLE IF NOT EXISTS games (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    genre TEXT NOT NULL,
    description TEXT NOT NULL,
    price INTEGER NOT NULL CHECK (price >= 0),
    demo_file TEXT NOT NULL,
    images TEXT NOT NULL,
    videos TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS transactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    game_id INTEGER NOT NULL,
    price INTEGER NOT NULL CHECK (price >= 0),
    status TEXT NOT NULL CHECK (status IN ('pending', 'completed', 'cancelled')),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (game_id) REFERENCES games(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS payments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    transaction_id INTEGER NOT NULL UNIQUE,
    payment_method TEXT NOT NULL,
    amount INTEGER NOT NULL CHECK (amount >= 0),
    discount_amount INTEGER NOT NULL DEFAULT 0 CHECK (discount_amount >= 0),
    coupon_code TEXT,
    transaction_id_number TEXT NOT NULL UNIQUE,
    FOREIGN KEY (transaction_id) REFERENCES transactions(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS wishlists (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    game_id INTEGER NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (user_id, game_id),
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (game_id) REFERENCES games(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS reviews (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    game_id INTEGER NOT NULL,
    rating INTEGER NOT NULL CHECK (rating >= 1 AND rating <= 5),
    comment TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (user_id, game_id),
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (game_id) REFERENCES games(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS coupons (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT NOT NULL UNIQUE,
    discount_type TEXT NOT NULL CHECK (discount_type IN ('percent', 'fixed')),
    discount_value INTEGER NOT NULL CHECK (discount_value > 0),
    min_order_amount INTEGER NOT NULL DEFAULT 0 CHECK (min_order_amount >= 0),
    max_uses INTEGER NOT NULL DEFAULT 100 CHECK (max_uses > 0),
    used_count INTEGER NOT NULL DEFAULT 0 CHECK (used_count >= 0),
    expires_at TEXT,
    active INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS coupon_redemptions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    coupon_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    discount_amount INTEGER NOT NULL DEFAULT 0 CHECK (discount_amount >= 0),
    redeemed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (coupon_id, user_id),
    FOREIGN KEY (coupon_id) REFERENCES coupons(id) ON DELETE CASCADE,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_games_genre ON games (genre);
CREATE INDEX IF NOT EXISTS idx_transactions_user_status ON transactions (user_id, status);
CREATE INDEX IF NOT EXISTS idx_transactions_game_id ON transactions (game_id);
CREATE INDEX IF NOT EXISTS idx_wishlists_user_id ON wishlists (user_id);
CREATE INDEX IF NOT EXISTS idx_reviews_game_id ON reviews (game_id);
CREATE UNIQUE INDEX IF NOT EXISTS idx_transactions_user_game_active
    ON transactions (user_id, game_id)
    WHERE status IN ('pending', 'completed');
"""

DEMO_USERS: list[tuple[str, str, str]] = [
    ("Nguyễn Văn A", "nguyenvanan@example.com", "123456"),
    ("Trần Thị B", "tranthibb@example.com", "789012"),
    ("Lê Quang C", "lequangc@example.com", "345678"),
    ("Đỗ Thị D", "dothdd@example.com", "901234"),
    ("Hoàng Văn E", "hoangvanee@example.com", "567890"),
]

DEMO_GAMES: list[tuple[str, str, str, int, str, str, str]] = [
    (
        "GTA 5",
        "Action",
        "Một trong những tựa game hành động bom tấn.",
        1290000,
        "gta5_demo.zip",
        "https://wallpaperfx.com/view_image/new-grand-theft-auto-v-1920x1080-wallpaper-13675.jpg",
        "https://www.youtube.com/watch?v=QkkoHAzjnUs",
    ),
    (
        "Cyberpunk 2077",
        "Action RPG",
        (
            "Trò chơi hành động nhập vai nổi bật với bối cảnh Cyberpunk, "
            "mang đến trải nghiệm độc đáo trong thế giới công nghệ cao và tương lai đen tối."
        ),
        1090000,
        "cyberpunk2077_demo.zip",
        "https://gamingnerd.net/wp-content/uploads/2023/09/th-99200-36698.jpg",
        "https://www.youtube.com/watch?v=Ugb80d5lxEM",
    ),
    (
        "God of War Ragnarok",
        "Action",
        "Kết thúc câu chuyện của Kratos và Atreus",
        990000,
        "gowr_demo.zip",
        "https://wallpapers.com/images/featured/god-of-war-83rush6v76r4v0ul.jpg",
        "https://youtu.be/hfJ4Km46A-0?si=n3FBtOsd-0dmA3r9",
    ),
    (
        "Elden Ring",
        "Action RPG",
        "Tựa game nhập vai hành động bom tấn của FromSoftware",
        1190000,
        "eldenring_demo.zip",
        "https://wallpapercave.com/wp/wp4674107.jpg",
        "https://youtu.be/E3Huy2cdih0?si=PVxq268m7qVMZq-K",
    ),
    (
        "Among Us",
        "Social Deduction",
        (
            "Among Us là một trò chơi nhiệm vụ đa người chơi nổi tiếng, "
            "nơi người chơi phải tìm ra kẻ giết người hoặc hoàn thành nhiệm vụ "
            "trước khi bị loại khỏi game."
        ),
        1390000,
        "amongus_demo.zip",
        "https://wallpapers.com/images/hd/among-us-space-background-l9i6kd6ax4uj7o0v.jpg",
        "https://youtu.be/9pyYq9lpjls?si=4fdfLjvnpu3IvEvW",
    ),
]

# (user_idx, game_idx, timestamp, payment_method, transaction_id_number)
DEMO_ORDERS: list[tuple[int, int, str, str, str]] = [
    (0, 0, "2023-08-02 12:00:00", "Cash", "00000000-0000-4000-8000-000000000001"),
    (1, 1, "2023-08-03 12:00:00", "Credit Card", "00000000-0000-4000-8000-000000000002"),
    (2, 2, "2023-08-04 12:00:00", "Visa", "00000000-0000-4000-8000-000000000003"),
    (3, 3, "2023-08-05 12:00:00", "PayPal", "00000000-0000-4000-8000-000000000004"),
    (4, 4, "2023-08-06 12:00:00", "Cash", "00000000-0000-4000-8000-000000000005"),
]

# (code, discount_type, discount_value, min_order_amount, max_uses, expires_at, active)
DEMO_COUPONS: list[tuple[str, str, int, int, int, str, int]] = [
    ("WELCOME10", "percent", 10, 0, 500, "2099-12-31 23:59:59", 1),
    ("GAMER100K", "fixed", 100000, 500000, 200, "2099-12-31 23:59:59", 1),
    ("VIP20", "percent", 20, 1500000, 100, "2099-12-31 23:59:59", 1),
    ("EXPIRED50", "percent", 50, 0, 100, "2020-01-01 00:00:00", 1),
]

# (user_idx, game_idx, rating, comment, timestamp)
DEMO_REVIEWS: list[tuple[int, int, int, str, str]] = [
    (0, 0, 5, "Kinh điển thế giới mở, chơi lại vẫn cực kỳ cuốn hút.", "2023-08-03 10:00:00"),
    (1, 1, 4, "Đồ họa và cốt truyện Night City rất ấn tượng.", "2023-08-04 10:00:00"),
    (
        2,
        2,
        5,
        "Hành động mãn nhãn, kết thúc cảm xúc cho Kratos và Atreus.",
        "2023-08-05 10:00:00",
    ),
]

EXTENDED_GAMES: list[tuple[str, str, str, int, str, str, str]] = [
    (
        "Hollow Knight",
        "Indie",
        "Khám phá vương quốc côn trùng Hallownest theo phong cách Metroidvania.",
        180000,
        "hollowknight_demo.zip",
        "",
        "https://www.youtube.com/watch?v=UAO2urG23S4",
    ),
    (
        "Hades",
        "Indie",
        "Game roguelike hành động nhịp độ cao trong thế giới thần thoại Hy Lạp.",
        260000,
        "hades_demo.zip",
        "",
        "https://www.youtube.com/watch?v=91t0ha9x0AE",
    ),
    (
        "Stardew Valley",
        "Indie",
        "Xây dựng nông trại, kết bạn và khám phá hang động thư giãn.",
        165000,
        "stardew_demo.zip",
        "",
        "https://www.youtube.com/watch?v=ot7uXNQskhs",
    ),
    (
        "Baldur's Gate 3",
        "Action RPG",
        "Siêu phẩm nhập vai chiến thuật theo lượt trong thế giới Forgotten Realms.",
        990000,
        "bg3_demo.zip",
        "",
        "https://www.youtube.com/watch?v=1T22wNvoNiU",
    ),
    (
        "The Witcher 3",
        "Action RPG",
        "Cuộc hành trình săn quái vật sử thi của Geralt xứ Rivia.",
        690000,
        "witcher3_demo.zip",
        "",
        "https://www.youtube.com/watch?v=c0i88t0Kacs",
    ),
    (
        "Civilization VI",
        "Strategy",
        "Xây dựng đế chế trường tồn theo thời gian qua chiến lược theo lượt.",
        790000,
        "civ6_demo.zip",
        "",
        "https://www.youtube.com/watch?v=5KdE0p2joJw",
    ),
    (
        "Age of Empires IV",
        "Strategy",
        "Chiến thuật thời gian thực tái hiện những trận đánh lịch sử.",
        590000,
        "aoe4_demo.zip",
        "",
        "https://www.youtube.com/watch?v=TTaCrP_U4ao",
    ),
    (
        "Forza Horizon 5",
        "Racing",
        "Đua xe thế giới mở rực rỡ sắc màu tại Mexico.",
        1150000,
        "fh5_demo.zip",
        "",
        "https://www.youtube.com/watch?v=FYH9n37B7Yw",
    ),
    (
        "Need for Speed Heat",
        "Racing",
        "Đua xe đường phố ngày và đêm đầy kịch tính.",
        450000,
        "nfsheat_demo.zip",
        "",
        "https://www.youtube.com/watch?v=p4Q3uh2RaZo",
    ),
    (
        "Sekiro: Shadows Die Twice",
        "Action",
        "Hành động kiếm thuật đỉnh cao lấy bối cảnh Nhật Bản thời Chiến Quốc.",
        890000,
        "sekiro_demo.zip",
        "",
        "https://www.youtube.com/watch?v=rXMX4YJ7Lks",
    ),
]


def parse_database_url(database_url: str) -> tuple[str, str]:
    """Return (db_type, target) for sqlite:/// and postgresql:// URLs."""
    if database_url.startswith("sqlite:///"):
        return "sqlite", database_url[len("sqlite:///") :]
    if database_url.startswith("postgresql://"):
        return "postgresql", database_url
    if database_url.startswith("postgres://"):
        return "postgresql", "postgresql://" + database_url[len("postgres://") :]
    raise ValueError(f"Unsupported DATABASE_URL scheme: {database_url}")


def utc_now_str() -> str:
    """Return current UTC timestamp formatted for SQLite and PostgreSQL."""
    return datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0).strftime(
        "%Y-%m-%d %H:%M:%S"
    )


def format_timestamp(value: Any) -> str:
    """Convert database timestamp values to consistent ISO-8601 strings."""
    if isinstance(value, datetime):
        return value.replace(microsecond=0).isoformat(sep=" ")
    return str(value) if value is not None else ""


def escape_like(term: str) -> str:
    """Escape SQL LIKE wildcard characters for safe literal substring searches."""
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def is_integrity_error(exc: Exception) -> bool:
    """Return True when an exception represents a database integrity violation."""
    if isinstance(exc, sqlite3.IntegrityError):
        return True
    if psycopg2 is not None and isinstance(exc, psycopg2.IntegrityError):
        return True
    return False


class DatabaseConnection:
    """Thin parameterized-query wrapper over a SQLite or PostgreSQL connection."""

    def __init__(self, raw_conn: Any, db_type: str) -> None:
        self._conn = raw_conn
        self.db_type = db_type

    def _adapt_query(self, query: str) -> str:
        if self.db_type == "postgresql":
            return query.replace("?", "%s")
        return query

    def execute(self, query: str, params: Sequence[Any] = ()) -> Any:
        cursor = self._conn.cursor()
        cursor.execute(self._adapt_query(query), tuple(params))
        return cursor

    def fetchone(self, query: str, params: Sequence[Any] = ()) -> dict[str, Any] | None:
        cursor = self.execute(query, params)
        try:
            row = cursor.fetchone()
            return dict(row) if row is not None else None
        finally:
            cursor.close()

    def fetchall(self, query: str, params: Sequence[Any] = ()) -> list[dict[str, Any]]:
        cursor = self.execute(query, params)
        try:
            return [dict(row) for row in cursor.fetchall()]
        finally:
            cursor.close()

    def execute_rowcount(self, query: str, params: Sequence[Any] = ()) -> int:
        cursor = self.execute(query, params)
        try:
            return int(cursor.rowcount)
        finally:
            cursor.close()

    def insert_returning_id(self, query: str, params: Sequence[Any] = ()) -> int:
        if self.db_type == "postgresql":
            cursor = self.execute(query + " RETURNING id", params)
            try:
                row = cursor.fetchone()
                return int(row["id"])
            finally:
                cursor.close()

        cursor = self.execute(query, params)
        try:
            return int(cursor.lastrowid)
        finally:
            cursor.close()


class Database:
    """Database manager providing transactional connections, schema init, and seeding."""

    def __init__(self, database_url: str) -> None:
        self.database_url = database_url
        self.db_type, self.target = parse_database_url(database_url)
        self._memory_conn: sqlite3.Connection | None = None
        self._memory_lock = threading.RLock()

        if self.db_type == "sqlite" and self.target != ":memory:":
            parent = Path(self.target).parent
            if str(parent) not in {"", "."}:
                parent.mkdir(parents=True, exist_ok=True)
        elif self.db_type == "sqlite" and self.target == ":memory:":
            conn = sqlite3.connect(":memory:", check_same_thread=False)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA foreign_keys = ON")
            self._memory_conn = conn

    def _open_raw_connection(self) -> Any:
        if self.db_type == "sqlite":
            if self._memory_conn is not None:
                return self._memory_conn
            conn = sqlite3.connect(self.target, timeout=15.0)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA foreign_keys = ON")
            return conn

        if psycopg2 is None:
            raise RuntimeError("psycopg2-binary is required for PostgreSQL connections")
        conn = psycopg2.connect(self.target, cursor_factory=RealDictCursor)
        conn.set_client_encoding("UTF8")
        return conn

    @contextmanager
    def transaction(self) -> Iterator[DatabaseConnection]:
        """Yield a connection inside a transaction; commit on success, rollback on error."""
        if self.db_type == "sqlite" and self._memory_conn is not None:
            with self._memory_lock:
                wrapper = DatabaseConnection(self._memory_conn, self.db_type)
                try:
                    yield wrapper
                    self._memory_conn.commit()
                except Exception:
                    self._memory_conn.rollback()
                    raise
            return

        raw_conn = self._open_raw_connection()
        wrapper = DatabaseConnection(raw_conn, self.db_type)
        try:
            yield wrapper
            raw_conn.commit()
        except Exception:
            raw_conn.rollback()
            raise
        finally:
            raw_conn.close()

    def _ensure_sqlite_migrations(self, raw_conn: sqlite3.Connection) -> None:
        user_cols = {
            row["name"] for row in raw_conn.execute("PRAGMA table_info(users)").fetchall()
        }
        if "token_version" not in user_cols:
            raw_conn.execute(
                "ALTER TABLE users ADD COLUMN token_version INTEGER NOT NULL DEFAULT 1"
            )
        pay_cols = {
            row["name"] for row in raw_conn.execute("PRAGMA table_info(payments)").fetchall()
        }
        if "discount_amount" not in pay_cols:
            raw_conn.execute(
                "ALTER TABLE payments ADD COLUMN discount_amount INTEGER NOT NULL DEFAULT 0"
            )
        if "coupon_code" not in pay_cols:
            raw_conn.execute("ALTER TABLE payments ADD COLUMN coupon_code TEXT")

    def init_schema(self) -> None:
        """Create tables and indexes if they do not already exist."""
        if self.db_type == "sqlite":
            if self._memory_conn is not None:
                with self._memory_lock:
                    self._memory_conn.executescript(SQLITE_SCHEMA)
                    self._ensure_sqlite_migrations(self._memory_conn)
                    self._memory_conn.execute("PRAGMA foreign_keys = ON")
                return
            raw_conn = self._open_raw_connection()
            try:
                raw_conn.executescript(SQLITE_SCHEMA)
                self._ensure_sqlite_migrations(raw_conn)
                raw_conn.execute("PRAGMA foreign_keys = ON")
            finally:
                raw_conn.close()
            return

        schema_sql = POSTGRES_SCHEMA_PATH.read_text(encoding="utf-8")
        with self.transaction() as conn:
            cursor = conn.execute(schema_sql)
            cursor.close()
            for stmt in (
                "ALTER TABLE users "
                "ADD COLUMN IF NOT EXISTS token_version INTEGER NOT NULL DEFAULT 1",
                "ALTER TABLE payments "
                "ADD COLUMN IF NOT EXISTS discount_amount INTEGER NOT NULL DEFAULT 0",
                "ALTER TABLE payments ADD COLUMN IF NOT EXISTS coupon_code VARCHAR(64)",
            ):
                alter_cur = conn.execute(stmt)
                alter_cur.close()

    def seed_demo_data(self) -> dict[str, int]:
        """Idempotently populate demo users, games, completed transactions, and payments."""
        inserted = {"users": 0, "games": 0, "transactions": 0, "payments": 0}
        with self.transaction() as conn:
            user_count = int(conn.fetchone("SELECT COUNT(*) AS count FROM users")["count"])
            game_count = int(conn.fetchone("SELECT COUNT(*) AS count FROM games")["count"])

            user_ids: list[int] = []
            if user_count == 0:
                for name, email, password in DEMO_USERS:
                    pw_hash = generate_password_hash(password)
                    user_id = conn.insert_returning_id(
                        "INSERT INTO users (name, email, password) VALUES (?, ?, ?)",
                        (name, email.lower(), pw_hash),
                    )
                    user_ids.append(user_id)
                    inserted["users"] += 1

            game_ids: list[int] = []
            if game_count == 0:
                for game in DEMO_GAMES:
                    game_id = conn.insert_returning_id(
                        "INSERT INTO games "
                        "(name, genre, description, price, demo_file, images, videos) "
                        "VALUES (?, ?, ?, ?, ?, ?, ?)",
                        game,
                    )
                    game_ids.append(game_id)
                    inserted["games"] += 1

            if user_count == 0 and game_count == 0:
                for user_idx, game_idx, ts, method, tx_number in DEMO_ORDERS:
                    price = DEMO_GAMES[game_idx][3]
                    tx_id = conn.insert_returning_id(
                        "INSERT INTO transactions "
                        "(user_id, game_id, price, status, created_at, updated_at) "
                        "VALUES (?, ?, ?, 'completed', ?, ?)",
                        (user_ids[user_idx], game_ids[game_idx], price, ts, ts),
                    )
                    inserted["transactions"] += 1
                    conn.insert_returning_id(
                        "INSERT INTO payments "
                        "(transaction_id, payment_method, amount, transaction_id_number) "
                        "VALUES (?, ?, ?, ?)",
                        (tx_id, method, price, tx_number),
                    )
                    inserted["payments"] += 1

            coupon_count = int(conn.fetchone("SELECT COUNT(*) AS count FROM coupons")["count"])
            if coupon_count == 0:
                for coupon in DEMO_COUPONS:
                    conn.execute_rowcount(
                        "INSERT INTO coupons "
                        "(code, discount_type, discount_value, min_order_amount, "
                        "max_uses, used_count, expires_at, active) "
                        "VALUES (?, ?, ?, ?, ?, 0, ?, ?)",
                        coupon,
                    )

            review_count = int(conn.fetchone("SELECT COUNT(*) AS count FROM reviews")["count"])
            if review_count == 0 and user_ids and game_ids:
                for user_idx, game_idx, rating, comment, ts in DEMO_REVIEWS:
                    conn.execute_rowcount(
                        "INSERT INTO reviews "
                        "(user_id, game_id, rating, comment, created_at, updated_at) "
                        "VALUES (?, ?, ?, ?, ?, ?)",
                        (user_ids[user_idx], game_ids[game_idx], rating, comment, ts, ts),
                    )

        return inserted

    def seed_extended_games(self) -> int:
        """Idempotently insert additional curated catalog games for extended demos."""
        inserted = 0
        with self.transaction() as conn:
            existing = {
                row["name"].lower()
                for row in conn.fetchall("SELECT name FROM games")
            }
            for game in EXTENDED_GAMES:
                if game[0].lower() in existing:
                    continue
                conn.insert_returning_id(
                    "INSERT INTO games "
                    "(name, genre, description, price, demo_file, images, videos) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?)",
                    game,
                )
                inserted += 1
        return inserted

    def ping(self) -> bool:
        """Verify database connectivity."""
        with self.transaction() as conn:
            row = conn.fetchone("SELECT 1 AS ok")
            return bool(row and row["ok"] == 1)

    def close(self) -> None:
        """Release any persistent in-memory connection."""
        if self._memory_conn is not None:
            with self._memory_lock:
                self._memory_conn.close()
                self._memory_conn = None
