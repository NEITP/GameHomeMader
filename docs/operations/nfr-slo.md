# NFR, SLI/SLO & Error Budget — Games Traders

| Category | Target | Measurement |
| :--- | :--- | :--- |
| Availability | 99.9% (~43.2 min/30d budget) | `/api/health`, Prometheus `up` |
| API Latency (p95) | <= 200 ms | `benchmarks/k6/store-load.js` |
| Data Integrity | Atomic checkout transactions (no oversell/double-spend) | `pytest` integration suite |
| RPO / RTO | RPO: WAL/backup schedule / RTO: < 15 min | 3-2-1 DB backup |
