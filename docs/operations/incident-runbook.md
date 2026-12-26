# Incident Response Runbook — Games Traders

**References:** NIST SP 800-61 Rev. 3, NIST CSF 2.0, ISO 22301:2019.

- **SEV1:** Payment/order corruption or confirmed credential exposure.
- **SEV2:** Store API unreachable or HTTP 5xx > 5%.
- **SEV3:** Coupon/review/wishlist degradation.
- **SEV4:** Cosmetic UI or docs defect.

```bash
curl -fsS http://127.0.0.1:5000/api/health
curl -fsS http://127.0.0.1:5000/metrics
ruff check server client tests && QT_QPA_PLATFORM=offscreen python -m pytest -v
```
Rollback via PR revert on `master` or previous immutable Docker image digest. Maintain 3-2-1 encrypted backups of the database volume.
