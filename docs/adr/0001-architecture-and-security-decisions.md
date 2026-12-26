# ADR-0001: Server-Side Pricing, Parameterized SQL & Prometheus Telemetry

- **Status:** Accepted
- **Date:** 2026-12-26
- **Standards:** ISO/IEC/IEEE 32675:2022, OWASP ASVS v5.0.0, NIST SP 800-218

## Decision
Enforce all pricing/coupon/order totals on the Flask server, keep parameterized SQL queries with explicit state transitions, secure all responses with `nosniff`/`DENY`/CSP, and expose Prometheus telemetry on `GET /metrics` outside `/api/*` so OpenAPI 3.1 contracts remain unchanged.
