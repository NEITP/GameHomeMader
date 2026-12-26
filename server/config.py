"""Environment-driven configuration for the Games Traders server."""

from __future__ import annotations

import os
import secrets
from dataclasses import dataclass
from typing import Any, Mapping

from dotenv import load_dotenv


def _parse_bool(value: object, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return default
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Config:
    """Application configuration loaded from environment variables."""

    DATABASE_URL: str
    SECRET_KEY: str
    TOKEN_EXPIRES_SECONDS: int
    AUTH_RATE_LIMIT: int
    AUTH_RATE_WINDOW_SECONDS: int
    FLASK_HOST: str
    FLASK_PORT: int
    FLASK_DEBUG: bool
    SEED_DEMO_DATA: bool


def load_config(overrides: Mapping[str, Any] | None = None) -> Config:
    """Load configuration from `.env` / environment, applying optional overrides."""
    load_dotenv()

    values: dict[str, Any] = {
        "DATABASE_URL": os.getenv("DATABASE_URL") or "sqlite:///gamestraders.db",
        "SECRET_KEY": os.getenv("SECRET_KEY") or secrets.token_hex(32),
        "TOKEN_EXPIRES_SECONDS": int(os.getenv("TOKEN_EXPIRES_SECONDS") or "86400"),
        "AUTH_RATE_LIMIT": int(os.getenv("AUTH_RATE_LIMIT") or "20"),
        "AUTH_RATE_WINDOW_SECONDS": int(os.getenv("AUTH_RATE_WINDOW_SECONDS") or "60"),
        "FLASK_HOST": os.getenv("FLASK_HOST") or "127.0.0.1",
        "FLASK_PORT": int(os.getenv("FLASK_PORT") or "5000"),
        "FLASK_DEBUG": _parse_bool(os.getenv("FLASK_DEBUG"), default=False),
        "SEED_DEMO_DATA": _parse_bool(os.getenv("SEED_DEMO_DATA"), default=True),
    }

    if overrides:
        for key, val in overrides.items():
            if key in {"FLASK_DEBUG", "SEED_DEMO_DATA"}:
                values[key] = _parse_bool(val, default=values[key])
            elif key in {
                "FLASK_PORT",
                "TOKEN_EXPIRES_SECONDS",
                "AUTH_RATE_LIMIT",
                "AUTH_RATE_WINDOW_SECONDS",
            }:
                values[key] = int(val)
            else:
                values[key] = val

    return Config(**values)
