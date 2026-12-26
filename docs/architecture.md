# Architecture Overview

Games Traders uses a clean two-tier architecture separating a **PySide6 desktop client** from a **Flask REST API** backed by either **SQLite** (zero-config local default) or **PostgreSQL 16** (Docker Compose and production deployments).

## System Overview

- **Desktop Client (`client/`):** Communicates exclusively over JSON HTTP requests through `client/api_client.py` using a persistent `requests.Session` with Bearer token headers. The UI (`client/ui/`) uses dynamic Qt layouts and a dark-mode QSS stylesheet (`#1f232a` canvas, `#16191d` sidebar, `#252a34` cards, `#EC8482` accent) built on `PySide6-Essentials`.
- **API Server (`server/`):** Constructed via the `create_app(config=None)` factory in `server/app.py` with modular Blueprints under `server/routes/` (`health`, `auth`, `users`, `games`, `library`, `cart`, `payments`, `transactions`). Configuration is loaded from environment variables (and `.env`) via `python-dotenv` in `server/config.py`.
- **Database Layer (`server/db.py` & `database/`):** Abstracts PostgreSQL (`psycopg2` with `%s` placeholders) and SQLite (`sqlite3` with `?` placeholders) behind transactional context managers that commit on success, roll back on error, and always close connections. On startup, schema creation and idempotent demo seeding (`SEED_DEMO_DATA=true`) run automatically for zero-config local execution.

## Entity-Relationship Diagram (9 Tables)

```mermaid
erDiagram
    users ||--o{ revoked_tokens : revokes
    users ||--o{ transactions : places
    games ||--o{ transactions : included_in
    transactions ||--o| payments : settled_by
    users ||--o{ wishlists : saves
    games ||--o{ wishlists : saved_in
    users ||--o{ reviews : writes
    games ||--o{ reviews : rated_by
    coupons ||--o{ coupon_redemptions : redeemed_via
    users ||--o{ coupon_redemptions : claims

    users {
        INTEGER id PK
        VARCHAR_255 name
        VARCHAR_255 email UK
        VARCHAR_255 password
        INTEGER token_version
    }

    revoked_tokens {
        VARCHAR_64 token_hash PK
        INTEGER user_id FK
        TIMESTAMP revoked_at
    }

    games {
        INTEGER id PK
        VARCHAR_255 name
        VARCHAR_255 genre
        TEXT description
        INTEGER price
        VARCHAR_255 demo_file
        TEXT images
        TEXT videos
    }

    transactions {
        INTEGER id PK
        INTEGER user_id FK
        INTEGER game_id FK
        INTEGER price
        VARCHAR_32 status
        TIMESTAMP created_at
        TIMESTAMP updated_at
    }

    payments {
        INTEGER id PK
        INTEGER transaction_id FK, UK
        VARCHAR_64 payment_method
        INTEGER amount
        INTEGER discount_amount
        VARCHAR_64 coupon_code
        VARCHAR_255 transaction_id_number UK
    }

    wishlists {
        INTEGER id PK
        INTEGER user_id FK
        INTEGER game_id FK
        TIMESTAMP created_at
    }

    reviews {
        INTEGER id PK
        INTEGER user_id FK
        INTEGER game_id FK
        INTEGER rating
        TEXT comment
        TIMESTAMP created_at
        TIMESTAMP updated_at
    }

    coupons {
        INTEGER id PK
        VARCHAR_64 code UK
        VARCHAR_16 discount_type
        INTEGER discount_value
        INTEGER min_order_amount
        INTEGER max_uses
        INTEGER used_count
        TIMESTAMP expires_at
        INTEGER active
    }

    coupon_redemptions {
        INTEGER id PK
        INTEGER coupon_id FK
        INTEGER user_id FK
        INTEGER discount_amount
        TIMESTAMP redeemed_at
    }
```

## Authentication, Revocation & Rate-Limiting Flow

```mermaid
sequenceDiagram
    participant C as "PySide6 Client"
    participant API as "Flask API (/api/auth/*)"
    participant RL as "AuthRateLimiter"
    participant DB as "SQLite / PostgreSQL"

    C->>API: "POST /api/auth/login"
    API->>RL: "check_and_record(ip, 'login')"
    alt "Rate limit exceeded"
        RL-->>API: "retry_after seconds"
        API-->>C: "429 Too Many Requests + Retry-After"
    else "Allowed"
        API->>DB: "SELECT user + token_version"
        API->>API: "verify scrypt hash + sign Bearer token (tv, jti)"
        API-->>C: "200 OK { token, user }"
    end
    C->>API: "PUT /api/users/me (password change)"
    API->>DB: "UPDATE password, token_version = token_version + 1"
    API-->>C: "200 OK { user, token (new tv) }"
    C->>API: "POST /api/auth/logout"
    API->>DB: "INSERT INTO revoked_tokens (sha256(token))"
    API-->>C: "200 OK (subsequent reuse -> 401)"
```

## Atomic Checkout & Coupon Redemption Flow

```mermaid
sequenceDiagram
    participant C as "PySide6 Client"
    participant API as "POST /api/payments/checkout"
    participant DB as "Single DB Transaction"

    C->>API: "{ payment_method, coupon_code }"
    API->>DB: "BEGIN (SELECT pending transactions FOR UPDATE on PG)"
    API->>DB: "evaluate_coupon (active, expiry, max_uses, min_order, single-use)"
    API->>API: "Distribute integer discount across items"
    loop "For each pending game"
        API->>DB: "INSERT INTO payments (amount, discount_amount, coupon_code, UUID)"
        API->>DB: "UPDATE transactions SET status = 'completed'"
        API->>DB: "DELETE FROM wishlists (user_id, game_id)"
    end
    API->>DB: "INSERT INTO coupon_redemptions + UPDATE coupons.used_count"
    API->>DB: "COMMIT"
    API-->>C: "201 Created { subtotal, discount_amount, total_paid, payments }"
```

Notes on constraints and integrity:

- `users.email`, `payments.transaction_id`, and `payments.transaction_id_number` carry `UNIQUE` constraints; checkout generates unique receipt numbers with UUIDs.
- Foreign keys use `ON DELETE CASCADE` so deleting a parent user, game, or transaction keeps referential integrity intact.
- Prices and payment amounts are stored as non-negative integer VND values (`INTEGER CHECK (price >= 0)` / `amount >= 0`) rather than floating-point numbers or invalid `INT(10)` syntax.
- `transactions.status` is constrained to `pending`, `completed`, or `cancelled`, with a partial unique index on active `(user_id, game_id)` rows preventing duplicate cart or owned entries. Checkout transitions `pending` to `completed` atomically inside a single database transaction during `POST /api/payments/checkout`.

## Security Model

- **100% Parameterized SQL:** Every query in `server/db.py` and route handlers binds user input via driver placeholders (`%s` for PostgreSQL, `?` for SQLite). String interpolation and `.format()` SQL construction are prohibited, preventing SQL injection payloads such as `' OR 1=1 --`.
- **Password Hashing:** User passwords are stored exclusively as salted hashes generated by `werkzeug.security.generate_password_hash` and verified with `check_password_hash`. Both SQL seed data (`database/seed.sql`) and Python seeding (`server/seed.py`) insert hashed passwords; no endpoint ever returns a password or hash.
- **Signed Bearer Tokens:** `server/auth.py` issues time-limited tokens signed with `itsdangerous.URLSafeTimedSerializer`. `@require_auth` rejects missing, malformed, tampered, or expired tokens with `401 Unauthorized`; `@optional_auth` enriches public game responses with `owned` and `in_cart` flags when a valid token is supplied.
- **Per-User Authorization & Isolation:** Cart items, library queries, profile updates, and transaction history are always scoped to the authenticated token's user ID. One user cannot view, remove, or check out another user's records.
- **Environment-Based Secrets & Safe Defaults:** `DATABASE_URL`, `SECRET_KEY`, `FLASK_HOST`, `FLASK_PORT`, `FLASK_DEBUG`, and `SEED_DEMO_DATA` are configured via environment variables (see `.env.example`). No database credentials are hardcoded, and `FLASK_DEBUG` defaults to `false`.
- **Client Input & URL Safety:** The client validates trailer URLs for `http`/`https` schemes before delegating to the OS browser handler via `QDesktopServices`, and performs no client-side password comparisons or local database dumps.

## Refactor Highlights

This portfolio branch replaces the legacy PySide2 / prototype implementation from `duong-nt2` across four areas:

### Repository & Asset Cleanup

- Removed the generated 5.09 MB `CLIENT/Ui/resources_rc.py` bundle and superseded Qt Designer files (`ui_UserForm13.py`, `UserForm.ui`, `resources.qrc`).
- Removed both duplicate copies of the 4.88 MB `video1.mp4` (`SERVER/Assets/videos/video1.mp4` and `CLIENT/Ui/Assets/videos/video1.mp4`).
- Removed bundled icon archives (`feather.zip` — 132.2 KB, `feather (1).zip` — 133 KB) and trimmed 550+ unused icon SVGs (out of 574 total) down to only the icons rendered by the UI.
- Removed obsolete dumps and scripts (`api.json`, `NewApi.json`, `LinkImageGames.txt`, `InitTable2.sql`, `fakedata1.sql`, legacy `CLIENT/` and `SERVER/` directories).

### Database & Schema Fixes

- Fixed invalid PostgreSQL `INT(10)` column syntax to standard `INTEGER`, added `TIMESTAMP DEFAULT CURRENT_TIMESTAMP`, `ON DELETE CASCADE` foreign keys, indexes, and `UNIQUE` constraints on `users.email` and `payments.transaction_id_number`.
- Corrected mismatched seed payment records where legacy `InitTable2.sql` paired payments against the wrong transaction amounts (e.g., transaction 1 priced at `1,290,000` had a payment of `1,090,000`, transaction 2 priced at `1,090,000` had `990,000`, transaction 3 priced at `990,000` had `1,390,000`, and transaction 5 lacked a payment).
- Embedded real Werkzeug password hashes in `database/seed.sql` so pure PostgreSQL initialization via Docker Compose supports login immediately.
- Removed hardcoded PostgreSQL password (`1009`) and added dual SQLite/PostgreSQL support for zero-config local runs.

### Backend API & Security Fixes

- Eliminated f-string SQL injection across user, transaction, and payment routes (`SERVER/mainSERVER.py` and `SERVER/Data/mainDB1.py`).
- Fixed runtime `list`-vs-`dict` indexing bugs where `get_api()` returned lists while routes accessed string keys such as `jsonDict['games'][f'game{id-1}']`, `.values()`, and `.pop(...)`, and removed the call to undefined `database.selectGameWhere()`.
- Replaced unauthenticated full-database `GET /` dumps and plaintext password handling with Blueprint-organized `/api/*` endpoints, signed Bearer authentication, server-side search restricted to `name`/`genre`/`description`, and atomic checkout.
- Switched default runtime from `debug=True` on `0.0.0.0` to `FLASK_DEBUG=false` on `127.0.0.1:5000` (overridden to `0.0.0.0` inside Docker).

### Desktop Client Fixes

- Migrated from legacy PySide2 + `Custom_Widgets` to `PySide6-Essentials` with a standalone QSS dark theme preserving the original `#EC8482` coral-pink palette.
- Fixed the `gender` -> `genre` typo in models (`CLIENT/Models.py`), removed static class-level ID counters (`game_number`, `usernumber`, `payment_number`, `transaction_number`), and dropped local `api.json` caching.
- Fixed client-side plaintext password verification and the crash when registering before logging in (where `self.client` was uninitialized).
- Connected persistent Qt signals once during `__init__` instead of re-binding inside page refresh methods, eliminating duplicate signal firing on search, checkout, and re-login.
- Replaced hardcoded 6-button Store/Library grids (`home_game_btn1..6`, `library_game_btn1..6`) and 9-row Cart limits (`gameOrderBox_1..9`) with dynamic scrollable layouts that scale to arbitrary catalog and cart sizes.
- Resolved local asset paths reliably using `pathlib` relative to the package instead of fragile working-directory backslash strings.
