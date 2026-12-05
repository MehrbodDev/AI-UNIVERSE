from app.version import APP_VERSION


def test_system_info_reports_the_release_version(client):
    response = client.get("/api/v1/system/info")

    assert response.status_code == 200
    assert response.json()["version"] == APP_VERSION == "0.1.0-alpha"


def test_health_and_readiness_report_initialized_services(client):
    health = client.get("/api/v1/system/health")
    ready = client.get("/api/v1/system/ready")

    assert health.status_code == 200
    assert ready.status_code == 200
    assert ready.json()["checks"] == {
        "database": "ok",
        "redis": "ok",
        "registry": "ok",
    }


def test_api_documentation_keeps_its_own_content_policy(client):
    response = client.get("/docs")

    assert response.status_code == 200
    assert "content-security-policy" not in response.headers


def test_readiness_fails_when_throttle_backend_is_unavailable(client):
    class FailingThrottle:
        async def ping(self):
            raise RuntimeError("Redis unavailable")

    original = client.app.state.throttle
    client.app.state.throttle = FailingThrottle()

    try:
        ready = client.get("/api/v1/system/ready")
    finally:
        client.app.state.throttle = original

    assert ready.status_code == 503
    assert ready.json()["status"] == "not_ready"
    assert ready.json()["checks"]["redis"] == "error"
