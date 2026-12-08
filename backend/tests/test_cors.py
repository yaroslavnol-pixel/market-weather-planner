from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app

PREVIEW_ORIGIN = "https://preview--market-weather-planner.lovable.app"
EXISTING_PREVIEW_ORIGIN = "https://id-preview--667683ea-0f30-4355-8816-f4a52a7980d7.lovable.app"
PUBLISHED_ORIGIN = "https://market-weather-planner.lovable.app"
ALLOWED_ORIGINS = (EXISTING_PREVIEW_ORIGIN, PREVIEW_ORIGIN, PUBLISHED_ORIGIN)


def cors_client() -> TestClient:
    return TestClient(
        create_app(Settings(frontend_origins=ALLOWED_ORIGINS)),
        raise_server_exceptions=False,
    )


def test_new_preview_origin_is_allowed_without_removing_existing_origins():
    with cors_client() as client:
        for origin in ALLOWED_ORIGINS:
            response = client.get("/api/v1/health", headers={"Origin": origin})
            assert response.status_code == 200
            assert response.headers["access-control-allow-origin"] == origin
            assert response.headers.get("access-control-allow-credentials") is None


def test_comparison_post_preflight_accepts_frontend_method_and_headers():
    with cors_client() as client:
        response = client.options(
            "/api/v1/portfolio/compare",
            headers={
                "Origin": PREVIEW_ORIGIN,
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "content-type,x-request-id",
            },
        )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == PREVIEW_ORIGIN
    assert response.headers["access-control-allow-methods"] == "GET, POST"
    allowed_headers = response.headers["access-control-allow-headers"].lower()
    assert "content-type" in allowed_headers
    assert "x-request-id" in allowed_headers


def test_health_get_preflight_is_handled_by_cors_middleware():
    with cors_client() as client:
        response = client.options(
            "/api/v1/health",
            headers={
                "Origin": PREVIEW_ORIGIN,
                "Access-Control-Request-Method": "GET",
            },
        )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == PREVIEW_ORIGIN


def test_unlisted_origin_receives_no_cors_approval():
    origin = "https://unlisted.example"
    with cors_client() as client:
        health = client.get("/api/v1/health", headers={"Origin": origin})
        preflight = client.options(
            "/api/v1/portfolio/compare",
            headers={
                "Origin": origin,
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "content-type",
            },
        )
    assert "access-control-allow-origin" not in health.headers
    assert preflight.status_code == 400
    assert "access-control-allow-origin" not in preflight.headers


def test_error_responses_retain_cors_headers():
    app = create_app(Settings(frontend_origins=ALLOWED_ORIGINS))

    @app.get("/cors-test-error")
    def cors_test_error():
        raise RuntimeError("sensitive details must not leak")

    with TestClient(app, raise_server_exceptions=False) as client:
        not_found = client.get("/api/v1/assets/XYZ", headers={"Origin": PREVIEW_ORIGIN})
        internal_error = client.get("/cors-test-error", headers={"Origin": PREVIEW_ORIGIN})
        unlisted_error = client.get("/cors-test-error", headers={"Origin": "https://unlisted.example"})
    assert not_found.status_code == 404
    assert not_found.headers["access-control-allow-origin"] == PREVIEW_ORIGIN
    assert internal_error.status_code == 500
    assert internal_error.headers["access-control-allow-origin"] == PREVIEW_ORIGIN
    assert "sensitive details" not in internal_error.text
    assert unlisted_error.status_code == 500
    assert "access-control-allow-origin" not in unlisted_error.headers
