from lokaleai.security import hash_password, totp_now, verify_password, verify_totp


def test_password_hash_roundtrip():
    h = hash_password("geheim-wachtwoord")
    assert verify_password("geheim-wachtwoord", h)
    assert not verify_password("fout", h)
    assert not verify_password("x", "garbage")


def test_totp():
    from lokaleai.security import new_totp_secret

    s = new_totp_secret()
    assert verify_totp(s, totp_now(s))
    assert not verify_totp(s, "abc")


def test_setup_only_once(client):
    st = client.get("/api/auth/status").json()
    assert st["needs_setup"] is True
    assert client.post("/api/auth/setup", json={"username": "a", "password": "short"}).status_code == 400
    assert client.post("/api/auth/setup", json={"username": "a", "password": "long enough pw"}).status_code == 200
    assert client.post("/api/auth/setup", json={"username": "b", "password": "long enough pw"}).status_code == 409


def test_csrf_header_required(client):
    r = client.post("/api/auth/login", json={"username": "x", "password": "y"}, headers={"X-LAI": ""})
    assert r.status_code == 403


def test_login_mfa_flow(admin):
    c = admin
    c.post("/api/auth/logout")
    assert c.get("/api/plugins").status_code == 401
    assert c.post("/api/auth/login", json={"username": "admin", "password": "wrong"}).status_code == 401
    r = c.post("/api/auth/login", json={"username": "admin", "password": "correct horse battery"})
    assert r.json() == {"mfa_required": True}
    assert c.get("/api/plugins").status_code == 401  # MFA pending
    wrong = "000000" if totp_now(c.totp_secret) != "000000" else "111111"
    assert c.post("/api/auth/mfa", json={"code": wrong}).status_code == 401
    assert c.post("/api/auth/mfa", json={"code": totp_now(c.totp_secret)}).status_code == 200
    assert c.get("/api/plugins").status_code == 200


def test_admin_needs_mfa(client):
    client.post("/api/auth/setup", json={"username": "admin", "password": "long enough pw"})
    r = client.post("/api/p/ollama/load", json={"model": "llama3.1:8b"})
    assert r.status_code == 403 and r.json()["detail"] == "mfa_setup_required"


def test_viewer_cannot_admin(admin):
    c = admin
    assert c.post("/api/users", json={"username": "kijk", "password": "kijker-wachtwoord", "role": "viewer"}).status_code == 200
    c.post("/api/auth/logout")
    c.post("/api/auth/login", json={"username": "kijk", "password": "kijker-wachtwoord"})
    assert c.get("/api/p/ollama/status").status_code == 200
    assert c.post("/api/p/ollama/unload", json={"model": "x", "confirm": "x"}).status_code == 403
    assert c.get("/api/users").status_code == 403


def test_oidc_disabled_by_default(client):
    assert client.get("/api/auth/oidc/start", follow_redirects=False).status_code == 404


def test_rate_limit(client):
    client.post("/api/auth/setup", json={"username": "admin", "password": "long enough pw"})
    client.post("/api/auth/logout")
    codes = [client.post("/api/auth/login", json={"username": "rl", "password": "x"}).status_code for _ in range(10)]
    assert codes[-1] == 429


def test_oidc_link_and_login(client, settings, monkeypatch):
    """Full OIDC flow against a mocked IdP: link from a local account, then SSO login; unknown sub is refused."""
    import httpx

    c = client.ctx
    c.settings.oidc_issuer = "https://idp.example/app/"
    c.settings.oidc_client_id = "lokale-ai"
    c.settings.oidc_client_secret = ""
    seen = {}
    sub = {"v": "user-123"}

    def handler(req: httpx.Request):
        if req.url.path.endswith("openid-configuration"):
            return httpx.Response(
                200,
                json={
                    "authorization_endpoint": "https://idp.example/authorize",
                    "token_endpoint": "https://idp.example/token",
                    "userinfo_endpoint": "https://idp.example/userinfo",
                },
            )
        if req.url.path == "/token":
            seen["form"] = req.content.decode()
            return httpx.Response(200, json={"access_token": "at"})
        if req.url.path == "/userinfo":
            return httpx.Response(200, json={"sub": sub["v"]})
        return httpx.Response(404)

    c.http = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    client.post("/api/auth/setup", json={"username": "admin", "password": "long enough pw"})
    r = client.get("/api/auth/oidc/start?link=1", follow_redirects=False)
    state = r.headers["location"].split("state=")[1].split("&")[0]
    r = client.get(f"/api/auth/oidc/callback?code=x&state={state}", follow_redirects=False)
    assert r.headers["location"].startswith("/#/account")
    assert "client_secret" not in seen["form"] and "code_verifier" in seen["form"]
    client.post("/api/auth/logout")
    r = client.get("/api/auth/oidc/start", follow_redirects=False)
    state = r.headers["location"].split("state=")[1].split("&")[0]
    r = client.get(f"/api/auth/oidc/callback?code=x&state={state}", follow_redirects=False)
    assert r.headers["location"] == "/#/"
    assert client.get("/api/plugins").status_code == 200
    client.post("/api/auth/logout")
    sub["v"] = "someone-else"
    r = client.get("/api/auth/oidc/start", follow_redirects=False)
    state = r.headers["location"].split("state=")[1].split("&")[0]
    r = client.get(f"/api/auth/oidc/callback?code=x&state={state}", follow_redirects=False)
    assert "oidc_not_linked" in r.headers["location"]


def test_security_headers(client, settings):
    r = client.get("/")
    h = r.headers
    assert h["x-content-type-options"] == "nosniff" and h["x-frame-options"] == "DENY"
    assert "frame-ancestors 'none'" in h["content-security-policy"] and "object-src 'none'" in h["content-security-policy"]
    assert "camera=()" in h["permissions-policy"] and h["referrer-policy"] == "same-origin"
    assert "strict-transport-security" not in h  # HSTS only when LAI_HSTS is on (a proxy usually sets it)
    settings.hsts = True
    assert "max-age=" in client.get("/").headers["strict-transport-security"]


def test_error_codes_translated():
    """Every error code the API can return has an English and a Dutch message."""
    import glob
    import json
    import re

    codes = set()
    for f in glob.glob("lokaleai/**/*.py", recursive=True):
        s = open(f).read()
        codes |= set(re.findall(r'HTTPException\(\s*\d+\s*,\s*(?:detail=)?["\']([a-z_0-9]+)["\']', s))
        codes |= set(re.findall(r'"(?:detail|error)":\s*"([a-z_0-9]+)"', s))
    codes |= {"bad_value", "invalid_input", "not_found", "network"}
    for lang in ("en", "nl"):
        d = json.load(open(f"lokaleai/static/i18n/{lang}.json"))
        missing = sorted(c for c in codes if f"err.{c}" not in d)
        assert not missing, (lang, missing)
