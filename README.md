# Games Traders — Desktop Game Store & Library

A full-stack desktop game storefront and library built with **PySide6**, **Flask**, and **PostgreSQL / SQLite**. Browse games, manage a persistent shopping cart, complete atomic checkouts, and launch titles from a personal library with dark-mode desktop UI and token-authenticated REST APIs.

![Python 3.12](https://img.shields.io/badge/Python-3.12+-3776AB?logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3.x-000000?logo=flask&logoColor=white)
![Database](https://img.shields.io/badge/Database-PostgreSQL%20%7C%20SQLite-4169E1?logo=postgresql&logoColor=white)
![PySide6](https://img.shields.io/badge/UI-PySide6--Essentials-41CD52?logo=qt&logoColor=white)
[![CI](https://img.shields.io/badge/CI-GitHub%20Actions-2088FF?logo=githubactions&logoColor=white)](.github/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-EC8482.svg)](LICENSE)

## Key Features

- **Authentication & Security:** Registration, login, and server-side **token revocation** (`POST /api/auth/logout` + `revoked_tokens`), automatic session invalidation via `token_version` rotation on password change, thread-safe sliding-window brute-force rate limiting (`429` + `Retry-After`), `scrypt` password hashing, HTTP security headers (`nosniff`, `DENY`, `no-referrer`, `no-store`), and `100%` parameterized SQL.
- **Store Browsing & Discovery:** Server-side search across title/genre/description, genre & price-range filtering, **sorting** (`Featured`, `Price: Low/High`, `Name A–Z`, `Top Rated`), optional pagination, and optional hiding of owned titles.
- **Game Detail & Verified Reviews:** Artwork preview, genre tag, star rating summary, trailer link launcher (validated `http`/`https`), wishlist toggle, and **verified-owner community reviews** (create/update/delete, `403` for unowned games).
- **Wishlist, Cart, Promo Coupons & Atomic Checkout:** Dedicated **Wishlist** page with one-click **Move to Cart**, persistent **Cart** with **Clear Cart** and **promo code validation** (`WELCOME10`, `GAMER100K`, `VIP20`, rejecting expired `EXPIRED50`), atomic checkout distributing integer discounts across payments and clearing purchased titles from the wishlist.
- **Orders, Receipts, Library & Profile Analytics:** Dedicated **Order History** page with downloadable/copyable **Markdown receipts**, searchable **Library**, **Profile** with 2×3 real spending analytics (**Total Spent**, **Wishlist**, **Top Genre**, **Orders**), and **Dark ↔ Light theme toggle**.
- **OpenAPI 3.1, Benchmarks & Hardened Docker:** Interactive Swagger UI at `/api/docs` (schema exported to [`docs/openapi.json`](docs/openapi.json)), non-root slim Docker image (`requirements-server.txt`, no `PySide6`), live full-stack E2E tests, and **k6** load test reports.

## Screenshots

| Store | Game Detail & Reviews |
| :---: | :---: |
| ![Store view](docs/screenshots/store.png) | ![Detail view](docs/screenshots/detail.png) |

| Wishlist | Cart & Promo Coupon |
| :---: | :---: |
| ![Wishlist view](docs/screenshots/wishlist.png) | ![Cart view](docs/screenshots/cart.png) |

| Order History | Profile & Analytics |
| :---: | :---: |
| ![Orders view](docs/screenshots/orders.png) | ![Profile view](docs/screenshots/profile.png) |

| Login | Library |
| :---: | :---: |
| ![Login screen](docs/screenshots/login.png) | ![Library view](docs/screenshots/library.png) |

## Documentation & Benchmarks

- [`docs/architecture.md`](docs/architecture.md): 9-table ER diagram, Auth/Revocation/Rate-Limit sequence diagram, Atomic Checkout + Coupon flow, and security model.
- [`docs/openapi.json`](docs/openapi.json): OpenAPI 3.1 specification covering all 22 API paths (live Swagger UI at `http://127.0.0.1:5000/api/docs`).
- [`docs/performance-benchmark.md`](docs/performance-benchmark.md): Single-process SQLite API latency (p50/p95/p99) and k6 concurrent load test (`20 VUs`, `5,473` requests, `266.63 req/s`, `0.00%` error).
- [`docs/defense-runbook.md`](docs/defense-runbook.md): Deployment guide, `--extended` 15-game seed demo, 10–12 min defense script, and live security checks.

## Architecture Overview

```mermaid
flowchart LR
    Client["PySide6 Desktop Client"] -->|"JSON over HTTP + Bearer Token"| API["Flask REST API (Blueprints)"]
    API --> Auth["Auth Layer (Werkzeug + itsdangerous)"]
    API --> DB["DB Layer (100% Parameterized SQL)"]
    DB --> SQLite[("SQLite (local default)")]
    DB --> Postgres[("PostgreSQL 16 (Docker Compose)")]
```

See [docs/architecture.md](docs/architecture.md) for the entity-relationship diagram, security model, and refactor highlights from the legacy prototype.

## Project Structure

```text
GameHomeMader/
├── .github/
│   └── workflows/
│       └── ci.yml              # Ruff lint + headless Pytest CI pipeline
├── client/                     # PySide6 desktop client
│   ├── assets/                 # Trimmed game covers, avatar, and UI icons
│   ├── ui/                     # Dark-mode QSS theme, widgets, and main window
│   ├── api_client.py           # Typed HTTP client with Bearer session handling
│   ├── main.py                 # Desktop entrypoint (python -m client.main)
│   └── models.py               # Client-side dataclasses
├── database/
│   ├── schema.sql              # PostgreSQL DDL (users, games, transactions, payments)
│   └── seed.sql                # Idempotent PostgreSQL seed data with hashed passwords
├── docs/
│   ├── screenshots/            # Application UI captures
│   └── architecture.md         # ER diagram, security model, and refactor notes
├── server/                     # Flask REST API
│   ├── routes/                 # Modular Blueprints per resource
│   ├── app.py                  # create_app() factory and server entrypoint
│   ├── auth.py                 # Password hashing, signed tokens, auth decorators
│   ├── config.py               # Environment-driven configuration (.env support)
│   ├── db.py                   # Dual SQLite/PostgreSQL parameterized DB layer
│   └── seed.py                 # Idempotent seed CLI (python -m server.seed)
├── tests/
│   ├── conftest.py             # Shared test fixtures and temp SQLite DB setup
│   ├── test_backend.py         # API, auth, SQLi, isolation, and checkout tests
│   └── test_client.py          # ApiClient unit tests and offscreen Qt UI tests
├── .env.example                # Environment variable template
├── .gitignore
├── Dockerfile                  # python:3.12-slim backend container
├── docker-compose.yml          # PostgreSQL 16 + Flask API stack
├── LICENSE                     # MIT License
├── pyproject.toml              # Project, pytest, and ruff configuration
├── README.md
├── requirements.txt            # Runtime dependencies (PySide6-Essentials)
└── requirements-dev.txt        # Runtime + pytest and ruff
```

## Quickstart

### 1. Zero-Config Local Demo (SQLite Default)

```bash
python -m venv .venv
```

Activate the virtual environment:

- **Windows (PowerShell):** `.venv\Scripts\Activate.ps1`
- **macOS / Linux:** `source .venv/bin/activate`

Install dependencies and start the backend API (automatically creates and seeds `gamestraders.db`):

```bash
pip install -r requirements-dev.txt
python -m server.app
```

In a second terminal (with the same virtual environment activated), launch the desktop client:

```bash
python -m client.main
```

**Demo credentials:** `nguyenvanan@example.com` / `123456`

By default, the client connects to `http://127.0.0.1:5000`. Override it with the `API_BASE_URL` environment variable if needed.

### 2. PostgreSQL via Docker Compose

```bash
cp .env.example .env
docker compose up --build
```

Docker Compose starts `postgres:16-alpine`, initializes `database/schema.sql` and `database/seed.sql`, and connects the Flask server through `DATABASE_URL`. To re-run idempotent seeding manually against a configured database:

```bash
python -m server.seed
```

Once the API container is running on port `5000`, start the desktop client locally with `python -m client.main`.

## REST API Summary

All endpoints exchange JSON (`Content-Type: application/json`) and return errors as `{"error": "<message>"}`. Protected routes require `Authorization: Bearer <token>` and return `401` when missing or invalid.

| Method & Path | Auth | Query / Body | Description |
| :--- | :---: | :--- | :--- |
| `GET /api/health` | None | — | Service status and active database engine (`sqlite` or `postgresql`) |
| `POST /api/auth/register` | None | `{"name", "email", "password"}` | Create account (`password >= 6` chars), return token and user (`201`) |
| `POST /api/auth/login` | None | `{"email", "password"}` | Authenticate credentials, return signed token and user (`200`) |
| `GET /api/auth/me` | Required | — | Return the currently authenticated user profile |
| `PUT /api/users/me` | Required | `{"name"?, "email"?, "password"?}` | Update profile fields with conflict checks (`409` on duplicate email) |
| `GET /api/games` | Optional | `?q=&genre=&exclude_owned=` | List catalog games with `owned` and `in_cart` flags when authenticated |
| `GET /api/games/<id>` | Optional | — | Fetch a single game by ID (`404` if missing) |
| `GET /api/library` | Required | `?q=` | List games with completed transactions for the current user |
| `GET /api/cart` | Required | — | List pending cart transactions and computed integer VND `total` |
| `POST /api/cart` | Required | `{"game_id"}` | Add a game to cart (`404` missing, `409` owned or already in cart) |
| `DELETE /api/cart/<game_id>` | Required | — | Remove a pending game from the current user's cart |
| `POST /api/payments/checkout` | Required | `{"payment_method"}` | Atomically pay for pending items and complete transactions (`201`) |
| `GET /api/transactions` | Required | — | Return transaction history scoped to the current user |

Allowed checkout methods (case-insensitive): `Cash`, `Credit Card`, `PayPal`, `Visa`.

## Testing & Linting

Run the full backend and offscreen PySide6 test suite:

```bash
# macOS / Linux / Git Bash
QT_QPA_PLATFORM=offscreen pytest -v

# Windows PowerShell
$env:QT_QPA_PLATFORM="offscreen"; pytest -v
```

Run Ruff static checks:

```bash
ruff check server client tests
```

## License

This project is licensed under the MIT License. See [LICENSE](LICENSE) for details.
