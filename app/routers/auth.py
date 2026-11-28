"""
SkinSense AI - Authentication & Google OAuth 2.0 API Router
Genuine token verification and OAuth code exchange against Google Identity Services.
"""
import os
import json
import time
import urllib.request
import urllib.parse
from pathlib import Path
from typing import Optional, Dict, Any, List
from pydantic import BaseModel
from fastapi import APIRouter, HTTPException, Depends, Response, Request, status
from fastapi.responses import HTMLResponse

from app.core.config import settings
from app.core.security import (
    create_access_token, decode_access_token,
    get_current_user_optional, get_current_user_required
)

router = APIRouter(tags=["Authentication"])

DB_PATH = settings.DATA_DIR / "users.json"
GOOGLE_USERINFO_URL = "https://www.googleapis.com/oauth2/v3/userinfo"
GOOGLE_TOKENINFO_URL = "https://oauth2.googleapis.com/tokeninfo"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"


class GoogleAuthRequest(BaseModel):
    accessToken: Optional[str] = None
    credential: Optional[str] = None


class GoogleCodeExchangeRequest(BaseModel):
    code: str
    redirect_uri: str


class LoginRequest(BaseModel):
    email: str
    password: str
    rememberMe: Optional[bool] = False


class RegisterRequest(BaseModel):
    name: str
    email: str
    password: str


def load_users() -> List[Dict[str, Any]]:
    if not DB_PATH.exists():
        return []
    try:
        with open(DB_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return []


def save_users(users: List[Dict[str, Any]]) -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(DB_PATH, "w", encoding="utf-8") as f:
        json.dump(users, f, indent=2, ensure_ascii=False)


def verify_google_token(access_token: Optional[str], credential: Optional[str]) -> Optional[Dict[str, Any]]:
    # 1. Access Token verification via Google userinfo
    if access_token:
        try:
            req = urllib.request.Request(
                GOOGLE_USERINFO_URL,
                headers={"Authorization": f"Bearer {access_token}"}
            )
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                if "sub" in data and "email" in data:
                    return {
                        "sub": data["sub"],
                        "email": data["email"].lower().strip(),
                        "name": data.get("name") or data.get("given_name") or data["email"].split("@")[0],
                        "picture": data.get("picture", ""),
                        "email_verified": data.get("email_verified") in [True, "true"]
                    }
        except Exception:
            pass

    # 2. Credential ID Token verification via Google tokeninfo
    if credential:
        try:
            url = f"{GOOGLE_TOKENINFO_URL}?id_token={urllib.parse.quote(credential)}"
            req = urllib.request.Request(url)
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                if "sub" in data and "email" in data:
                    return {
                        "sub": data["sub"],
                        "email": data["email"].lower().strip(),
                        "name": data.get("name") or data.get("given_name") or data["email"].split("@")[0],
                        "picture": data.get("picture", ""),
                        "email_verified": data.get("email_verified") in [True, "true"]
                    }
        except Exception:
            pass

    return None


def exchange_google_code(code: str, redirect_uri: str) -> Optional[Dict[str, Any]]:
    client_id = settings.GOOGLE_CLIENT_ID or os.environ.get("GOOGLE_CLIENT_ID", "")
    client_secret = settings.GOOGLE_CLIENT_SECRET or os.environ.get("GOOGLE_CLIENT_SECRET", "")
    if not client_id or not client_secret:
        return None

    try:
        post_data = urllib.parse.urlencode({
            "code": code,
            "client_id": client_id,
            "client_secret": client_secret,
            "redirect_uri": redirect_uri,
            "grant_type": "authorization_code"
        }).encode("utf-8")

        req = urllib.request.Request(
            GOOGLE_TOKEN_URL,
            data=post_data,
            headers={"Content-Type": "application/x-www-form-urlencoded"}
        )
        with urllib.request.urlopen(req, timeout=12) as resp:
            token_resp = json.loads(resp.read().decode("utf-8"))
            access_token = token_resp.get("access_token")
            id_token = token_resp.get("id_token")
            return verify_google_token(access_token, id_token)
    except Exception as e:
        print(f"[Auth] Google OAuth code exchange failed: {e}")
        return None


def provision_google_session(profile: Dict[str, Any], response: Optional[Response] = None) -> Dict[str, Any]:
    if not profile.get("email_verified"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Google account email is not verified."
        )

    email = profile["email"]
    name = profile["name"]
    picture = profile["picture"]
    google_id = profile["sub"]

    users = load_users()
    user = next((u for u in users if u.get("email") == email or u.get("googleId") == google_id), None)

    if not user:
        user = {
            "id": f"usr-g-{int(time.time()*1000)}",
            "name": name,
            "email": email,
            "picture": picture,
            "googleId": google_id,
            "authProvider": "google",
            "createdAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "lastLoginAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "history": []
        }
        users.append(user)
    else:
        user["name"] = name
        if picture:
            user["picture"] = picture
        user["googleId"] = google_id
        user["authProvider"] = user.get("authProvider") or "google"
        user["lastLoginAt"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

    save_users(users)

    token = create_access_token({
        "id": user["id"],
        "email": user["email"],
        "name": user["name"],
        "picture": user.get("picture", "")
    })

    if response:
        response.set_cookie(
            key="token",
            value=token,
            httponly=True,
            samesite="lax",
            max_age=7 * 24 * 3600,
            path="/"
        )

    return {
        "success": True,
        "user": {
            "id": user["id"],
            "name": user["name"],
            "email": user["email"],
            "picture": user.get("picture", "")
        },
        "token": token
    }


@router.post("/api/auth/google")
async def auth_google(req: GoogleAuthRequest, response: Response):
    """
    Verifies authentic Google OAuth 2.0 token against Google APIs.
    Recognizes returning users, provisions new accounts, and returns a signed session JWT.
    """
    if not req.accessToken and not req.credential:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No Google access token or credential provided."
        )

    profile = verify_google_token(req.accessToken, req.credential)
    if not profile:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Google authentication failed: Invalid, revoked, or expired token."
        )

    return provision_google_session(profile, response)


@router.post("/api/auth/google/exchange")
async def auth_google_exchange(req: GoogleCodeExchangeRequest, response: Response):
    """
    Exchanges an OAuth 2.0 authorization code for tokens securely on the server.
    Ensures client secret is never exposed to frontend or mobile code.
    """
    profile = exchange_google_code(req.code, req.redirect_uri)
    if not profile:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Google authorization code exchange failed. Please sign in again."
        )
    return provision_google_session(profile, response)


@router.get("/api/auth/google/callback", response_class=HTMLResponse)
async def auth_google_callback(
    code: Optional[str] = None,
    error: Optional[str] = None,
    state: Optional[str] = None,
    request: Request = None
):
    """
    Handles redirect return from Google OAuth account selection.
    Dispatches session to native mobile app via deep link and/or browser window.opener.
    """
    if error or not code:
        err_msg = error or "Google authentication was cancelled by user."
        deep_link_cancel = f"com.skinsense.ai://auth?error={urllib.parse.quote(err_msg)}"
        html_error = f"""<!DOCTYPE html>
<html>
<head><meta charset="utf-8"><title>SkinSense AI Authentication Cancelled</title></head>
<body style="font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif;background:#FAF7F0;display:flex;align-items:center;justify-content:center;height:100vh;margin:0;color:#2A2420;">
  <div style="text-align:center;padding:2.5rem;background:white;border-radius:2rem;box-shadow:0 12px 30px rgba(0,0,0,0.06);max-width:420px;border:1px solid rgba(0,0,0,0.06);">
    <h2 style="font-family:serif;font-size:1.6rem;margin-bottom:0.5rem;color:#85341E;">Authentication Cancelled</h2>
    <p style="font-size:0.9rem;color:#554A42;line-height:1.5;">{err_msg}</p>
    <a href="{deep_link_cancel}" style="display:inline-block;margin-top:1.5rem;padding:0.75rem 1.75rem;background:#2A2420;color:#FAF7F0;border-radius:9999px;text-decoration:none;font-size:0.85rem;font-weight:600;">Return to SkinSense AI</a>
  </div>
  <script>
    if (window.opener) {{
      try {{ window.opener.postMessage({{ type: 'GOOGLE_AUTH_ERROR', error: '{err_msg}' }}, '*'); window.close(); }} catch(e) {{}}
    }}
    try {{ window.location.href = "{deep_link_cancel}"; }} catch(e) {{}}
  </script>
</body>
</html>"""
        return HTMLResponse(content=html_error, status_code=200)

    # Derive redirect URI that initiated this request
    redirect_uri = str(request.url).split('?')[0] if request else "http://localhost:8000/api/auth/google/callback"
    profile = exchange_google_code(code, redirect_uri)

    if not profile:
        err_msg = "Google token exchange failed. Token may have expired or was already redeemed."
        deep_link_fail = f"com.skinsense.ai://auth?error={urllib.parse.quote(err_msg)}"
        return HTMLResponse(content=f"<html><body><h3>{err_msg}</h3><script>try{{window.location.href='{deep_link_fail}';}}catch(e){{}}</script></body></html>", status_code=400)

    session_data = provision_google_session(profile)
    token = session_data["token"]
    user = session_data["user"]
    encoded_user = urllib.parse.quote(json.dumps(user))
    deep_link_success = f"com.skinsense.ai://auth?token={token}&user={encoded_user}"

    html_success = f"""<!DOCTYPE html>
<html>
<head><meta charset="utf-8"><title>SkinSense AI — Welcome</title></head>
<body style="font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif;background:#FAF7F0;display:flex;align-items:center;justify-content:center;height:100vh;margin:0;color:#2A2420;">
  <div style="text-align:center;padding:2.5rem;background:white;border-radius:2rem;box-shadow:0 12px 30px rgba(0,0,0,0.06);max-width:420px;border:1px solid rgba(0,0,0,0.06);">
    <div style="width:48px;height:48px;border-radius:50%;background:#EEF3EE;color:#3D5440;display:flex;align-items:center;justify-content:center;margin:0 auto 1rem auto;font-size:24px;">✓</div>
    <h2 style="font-family:serif;font-size:1.6rem;margin-bottom:0.5rem;">Welcome, {user.get('name', 'User')}</h2>
    <p style="font-size:0.9rem;color:#554A42;line-height:1.5;">Your Google account was authenticated successfully. Returning to your dashboard...</p>
    <a href="{deep_link_success}" style="display:inline-block;margin-top:1.5rem;padding:0.75rem 1.75rem;background:#2A2420;color:#FAF7F0;border-radius:9999px;text-decoration:none;font-size:0.85rem;font-weight:600;">Open SkinSense AI</a>
  </div>
  <script>
    const token = "{token}";
    const user = {json.dumps(user)};
    const deepLink = "{deep_link_success}";

    // 1. Post message to opener window if running in Web popup
    if (window.opener) {{
      try {{
        window.opener.postMessage({{ type: 'GOOGLE_AUTH_SUCCESS', token, user }}, '*');
        window.close();
      }} catch (e) {{}}
    }}

    // 2. Dispatch deep link redirect to bring mobile app to foreground
    setTimeout(function() {{
      try {{
        window.location.href = deepLink;
      }} catch (e) {{}}
    }}, 200);
  </script>
</body>
</html>"""
    return HTMLResponse(content=html_success, status_code=200)


@router.get("/api/auth/me")
async def get_me(current_user: Optional[Dict[str, Any]] = Depends(get_current_user_optional)):
    """Retrieves authenticated user profile information."""
    if not current_user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Unauthenticated"
        )
    users = load_users()
    user = next((u for u in users if u.get("id") == current_user.get("id")), None)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found"
        )
    return {
        "user": {
            "id": user["id"],
            "name": user["name"],
            "email": user["email"],
            "picture": user.get("picture", "")
        }
    }


@router.post("/api/auth/logout")
async def logout(response: Response):
    """Terminates session and clears cookie."""
    response.delete_cookie(key="token", path="/")
    return {"success": True}
