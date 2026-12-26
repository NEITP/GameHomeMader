"""Verify Prometheus /metrics exposition endpoint."""


def test_metrics_endpoint_returns_prometheus_text(client):
    client.get("/api/health")
    res = client.get("/metrics")
    assert res.status_code == 200
    assert "text/plain" in res.headers["Content-Type"]
    text = res.get_data(as_text=True)
    assert "gamestraders_process_uptime_seconds" in text
    assert "gamestraders_http_requests_total" in text
    assert "gamestraders_http_errors_total" in text
