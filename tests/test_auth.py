"""
SkinSense AI - Authentication & Google OAuth Security Tests
Verifies that:
1. Missing or invalid Google tokens are rejected (no fake simulated auth).
2. Unauthorized requests to /api/auth/me are blocked.
3. Logout terminates session cleanly.
"""
import pytest
from starlette.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_google_auth_missing_token():
    """Verify that empty/missing Google token is rejected with 400 Bad Request."""
    response = client.post("/api/auth/google", json={})
    assert response.status_code == 400
    assert "detail" in response.json()


def test_google_auth_invalid_token():
    """Verify that fake or invalid Google token fails verification (401 Unauthorized)."""
    response = client.post("/api/auth/google", json={"accessToken": "invalid_fake_token_12345"})
    assert response.status_code == 401
    assert "detail" in response.json()
    assert "Invalid, revoked, or expired" in response.json()["detail"]


def test_auth_me_unauthenticated():
    """Verify that unauthenticated /api/auth/me requests return 401."""
    response = client.get("/api/auth/me")
    assert response.status_code == 401


def test_auth_logout():
    """Verify that logout endpoint succeeds."""
    response = client.post("/api/auth/logout")
    assert response.status_code == 200
    assert response.json() == {"success": True}


def test_google_auth_cancelled_callback():
    """Verify that user-cancelled Google login redirects with error and creates no session."""
    response = client.get("/api/auth/google/callback?error=access_denied")
    assert response.status_code == 200
    assert "Authentication Cancelled" in response.text
    assert "com.skinsense.ai://auth?error=" in response.text


def test_google_auth_exchange_invalid_code():
    """Verify that fake authorization code is rejected with 401."""
    response = client.post(
        "/api/auth/google/exchange",
        json={"code": "fake_auth_code_999", "redirect_uri": "http://localhost:8000/api/auth/google/callback"}
    )
    assert response.status_code == 401
    assert "detail" in response.json()


def test_google_session_provisioning_and_me():
    """Verify genuine user provisioning and authenticated /api/auth/me retrieval."""
    from app.routers.auth import provision_google_session
    mock_profile = {
        "sub": "google-test-sub-123456",
        "email": "tester.automated@skinsense.ai",
        "name": "Automated Tester",
        "picture": "https://example.com/photo.jpg",
        "email_verified": True
    }
    session = provision_google_session(mock_profile)
    assert session["success"] is True
    assert "token" in session
    assert session["user"]["email"] == "tester.automated@skinsense.ai"
    assert session["user"]["name"] == "Automated Tester"

    # Now verify token against /api/auth/me
    token = session["token"]
    me_resp = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_resp.status_code == 200
    assert me_resp.json()["user"]["email"] == "tester.automated@skinsense.ai"


def test_register_login_and_user_history():
    """Verify production email/password registration, login, and scan history persistence."""
    import uuid
    unique_email = f"deploy_test_{uuid.uuid4().hex[:8]}@skinsense.ai"
    reg_resp = client.post(
        "/api/auth/register",
        json={"name": "Deploy Tester", "email": unique_email, "password": "StrongPassword123"}
    )
    assert reg_resp.status_code == 200
    reg_data = reg_resp.json()
    assert reg_data["success"] is True
    assert reg_data["user"]["email"] == unique_email
    assert "token" in reg_data

    # Reject wrong password
    bad_login = client.post(
        "/api/auth/login",
        json={"email": unique_email, "password": "WrongPassword"}
    )
    assert bad_login.status_code == 401

    # Valid login
    login_resp = client.post(
        "/api/auth/login",
        json={"email": unique_email, "password": "StrongPassword123", "rememberMe": True}
    )
    assert login_resp.status_code == 200
    token = login_resp.json()["token"]

    # History requires auth
    unauth_hist = client.get("/api/user/history")
    assert unauth_hist.status_code == 401

    # Save and retrieve scan history
    sample_scan = {"condition_id": "healthy", "skin_health_score": 88, "timestamp": "2026-11-29T00:00:00Z"}
    save_resp = client.post(
        "/api/user/history",
        json={"scan": sample_scan},
        headers={"Authorization": f"Bearer {token}"}
    )
    assert save_resp.status_code == 200
    assert save_resp.json()["success"] is True

    get_resp = client.get("/api/user/history", headers={"Authorization": f"Bearer {token}"})
    assert get_resp.status_code == 200
    history = get_resp.json()["history"]
    assert len(history) >= 1
    assert history[0]["condition_id"] == "healthy"



