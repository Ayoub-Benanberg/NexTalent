from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def auth_headers() -> dict[str, str]:
    response = client.post("/api/auth/login", json={"email": "hr@nextalent.local", "password": "Password123!"})
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_health_demo_has_no_secrets():
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["mode"] == "demo"
    assert "A2A_API_KEY" not in str(body)


def test_protected_cases_require_auth():
    response = client.get("/api/cases")
    assert response.status_code == 401


def test_login_success_and_failure():
    assert client.post("/api/auth/login", json={"email": "hr@nextalent.local", "password": "bad"}).status_code == 401
    response = client.post("/api/auth/login", json={"email": "hr@nextalent.local", "password": "Password123!"})
    assert response.status_code == 200
    assert response.json()["user"]["email"] == "hr@nextalent.local"


def test_case_creation_and_plan_generation_duplicate():
    headers = auth_headers()
    created = client.post(
        "/api/cases",
        headers=headers,
        json={
            "first_name": "Nora",
            "last_name": "Saidi",
            "email": "nora.saidi@example.com",
            "job_title": "Frontend Developer",
            "department": "Engineering",
            "start_date": "2026-09-01",
            "preferred_language": "French",
            "location": "Rabat",
        },
    )
    assert created.status_code == 201
    case_id = created.json()["id"]
    upload = client.post(
        f"/api/cases/{case_id}/documents",
        headers=headers,
        files={"file": ("cv.pdf", b"React TypeScript Git REST APIs", "application/pdf")},
    )
    assert upload.status_code == 201
    first = client.post(f"/api/cases/{case_id}/plans/generate", headers=headers)
    second = client.post(f"/api/cases/{case_id}/plans/generate", headers=headers)
    assert first.status_code == 202
    assert second.status_code == 202
    assert second.json()["duplicate"] is True
    detail = client.get(f"/api/cases/{case_id}", headers=headers)
    assert detail.status_code == 200
    assert detail.json()["plans"][0]["status"] == "UNDER_REVIEW"


def test_callback_requires_secret():
    headers = auth_headers()
    runs = client.get("/api/agent-runs", headers=headers).json()
    response = client.post(
        f"/api/agent-runs/{runs[0]['id']}/callback",
        json={"request_id": runs[0]["request_id"], "case_id": runs[0]["case_id"], "operation": runs[0]["operation"], "status": "COMPLETED"},
    )
    assert response.status_code == 401
