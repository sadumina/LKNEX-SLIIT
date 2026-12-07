from fastapi.testclient import TestClient

from app.main import app


def test_production_vercel_origin_passes_login_preflight():
    with TestClient(app) as client:
        response = client.options(
            "/api/auth/login",
            headers={
                "Origin": "https://lknex-sliit.vercel.app",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "content-type",
            },
        )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == (
        "https://lknex-sliit.vercel.app"
    )
    assert response.headers["access-control-allow-credentials"] == "true"
