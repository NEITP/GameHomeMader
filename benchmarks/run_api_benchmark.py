"""Benchmark Games Traders Flask REST API latency (p50/p95/p99) against SQLite."""

from __future__ import annotations

import argparse
import json
import platform
import statistics
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from server.app import create_app  # noqa: E402


def _pct(values: list[float], q: float) -> float:
    s = sorted(values)
    idx = min(len(s) - 1, int(round((len(s) - 1) * q)))
    return round(s[idx], 3)


def _measure(client, method: str, path: str, iterations: int, **kwargs) -> dict:
    samples: list[float] = []
    for _ in range(iterations):
        t0 = time.perf_counter()
        resp = client.open(path, method=method, **kwargs)
        samples.append((time.perf_counter() - t0) * 1000)
        assert resp.status_code < 400, (method, path, resp.status_code, resp.get_data(as_text=True))
    return {
        "endpoint": f"{method} {path}",
        "iterations": iterations,
        "p50_ms": _pct(samples, 0.50),
        "p95_ms": _pct(samples, 0.95),
        "p99_ms": _pct(samples, 0.99),
        "mean_ms": round(statistics.mean(samples), 3),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--iterations", type=int, default=40)
    args = parser.parse_args()

    with tempfile.TemporaryDirectory() as td:
        db_path = Path(td) / "bench.db"
        app = create_app(
            {
                "DATABASE_URL": f"sqlite:///{db_path.as_posix()}",
                "SECRET_KEY": "bench-secret",
                "SEED_DEMO_DATA": True,
                "AUTH_RATE_LIMIT": 10000,
            }
        )
        app.extensions["db"].seed_extended_games()
        client = app.test_client()

        login_resp = client.post(
            "/api/auth/login",
            json={"email": "nguyenvanan@example.com", "password": "123456"},
        )
        token = login_resp.get_json()["token"]
        headers = {"Authorization": f"Bearer {token}"}

        # Seed wishlist & cart items for authenticated read benchmarks
        client.post("/api/wishlist", headers=headers, json={"game_id": 4})
        client.post("/api/cart", headers=headers, json={"game_id": 2})

        results = [
            _measure(client, "GET", "/api/health", args.iterations),
            _measure(client, "GET", "/api/games", args.iterations),
            _measure(client, "GET", "/api/games?q=action&sort=price_desc", args.iterations),
            _measure(
                client,
                "POST",
                "/api/auth/login",
                max(10, args.iterations // 4),
                json={"email": "nguyenvanan@example.com", "password": "123456"},
            ),
            _measure(client, "GET", "/api/wishlist", args.iterations, headers=headers),
            _measure(client, "GET", "/api/cart", args.iterations, headers=headers),
            _measure(
                client,
                "POST",
                "/api/coupons/validate",
                args.iterations,
                headers=headers,
                json={"code": "WELCOME10"},
            ),
            _measure(client, "GET", "/api/library", args.iterations, headers=headers),
            _measure(client, "GET", "/api/users/me/stats", args.iterations, headers=headers),
        ]

        # Measure atomic checkout once per fresh user cycle (10 iterations)
        co_samples: list[float] = []
        for idx in range(10):
            reg = client.post(
                "/api/auth/register",
                json={
                    "name": f"Bench {idx}",
                    "email": f"bench{idx}@example.com",
                    "password": "benchpassword123",
                },
            )
            tok = reg.get_json()["token"]
            hdr = {"Authorization": f"Bearer {tok}"}
            client.post("/api/cart", headers=hdr, json={"game_id": 2})
            t0 = time.perf_counter()
            co = client.post(
                "/api/payments/checkout",
                headers=hdr,
                json={"payment_method": "Visa", "coupon_code": "WELCOME10"},
            )
            co_samples.append((time.perf_counter() - t0) * 1000)
            assert co.status_code == 201
        results.append(
            {
                "endpoint": "POST /api/payments/checkout (coupon)",
                "iterations": len(co_samples),
                "p50_ms": _pct(co_samples, 0.50),
                "p95_ms": _pct(co_samples, 0.95),
                "p99_ms": _pct(co_samples, 0.99),
                "mean_ms": round(statistics.mean(co_samples), 3),
            }
        )

        app.extensions["db"].close()
        report = {
            "environment": {
                "python": platform.python_version(),
                "os": platform.system(),
                "machine": platform.machine(),
                "catalog_games": 15,
            },
            "results": results,
        }
        print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
