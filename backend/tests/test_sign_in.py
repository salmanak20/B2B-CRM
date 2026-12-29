"""Sign-in contract, role access and first-administrator setup."""
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import jwt
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.api.routes.auth as auth_routes
import app.db.bootstrap_admin as bootstrap
from app.core.config import Settings, settings
from app.core.provider import ProviderError, auth_request
from app.core.security import hash_password, verify_password
from app.db.seed import seed_db
from app.db.session import Base
from app.models.role import Role
from app.models.user import User
from tests.utils import auth_headers, create_company, create_lead, create_user

LOGIN = "/api/v1/auth/login"
ME = "/api/v1/auth/me"
PASSWORD = "CorrectHorse-Battery1"
ROLES = ["admin", "sales_manager", "sales_rep", "viewer"]


def bearer(claims, key=None):
    token = jwt.encode(claims, key or settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
    return {"Authorization": f"Bearer {token}"}


def later(**delta):
    return datetime.now(timezone.utc) + timedelta(**delta)


# --- Password sign-in -------------------------------------------------------

@pytest.mark.parametrize("role", ROLES)
def test_each_role_signs_in_with_json(client, db, role):
    user = create_user(db, role, password=PASSWORD)
    response = client.post(LOGIN, json={"email": user.email, "password": PASSWORD})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["user"]["id"] == user.id and body["user"]["role"]["name"] == role
    assert "password" not in response.text
    claims = jwt.decode(body["access_token"], settings.JWT_SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
    assert claims["sub"] == str(user.id) and claims["role"] == role and claims["exp"]
    # Both the browser cookie and the bearer token identify the same person.
    assert client.get(ME).json()["id"] == user.id
    client.cookies.clear()
    me = client.get(ME, headers={"Authorization": f"Bearer {body['access_token']}"}).json()
    assert me["id"] == user.id and me["role"]["name"] == role


def test_form_sign_in_still_works_and_email_ignores_case_and_spaces(client, db):
    user = create_user(db, password=PASSWORD)
    assert client.post(LOGIN, data={"username": f" {user.email.upper()} ", "password": PASSWORD}).status_code == 200


def test_wrong_password_and_unknown_email_look_the_same(client, db):
    user = create_user(db, password=PASSWORD)
    wrong = client.post(LOGIN, json={"email": user.email, "password": "not-the-password"})
    unknown = client.post(LOGIN, json={"email": f"{uuid4().hex}@example.com", "password": PASSWORD})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json() == {"detail": "Incorrect email or password"}


@pytest.mark.parametrize("body,field", [
    ({"password": PASSWORD}, "email"),
    ({"email": "  ", "password": PASSWORD}, "email"),
    ({"email": "not-an-email", "password": PASSWORD}, "email"),
    ({"email": "someone@example.com"}, "password"),
    ({"email": "someone@example.com", "password": ""}, "password"),
])
def test_missing_or_malformed_credentials(client, body, field):
    for response in (client.post(LOGIN, json=body), client.post(LOGIN, data=body)):
        assert response.status_code == 422
        assert [e["loc"][-1] for e in response.json()["detail"]] == [field]
        assert PASSWORD not in response.text


@pytest.mark.parametrize("content", ["{", "[]", "null"])
def test_malformed_json_is_rejected(client, content):
    assert client.post(LOGIN, content=content, headers={"Content-Type": "application/json"}).status_code == 422


def test_inactive_account_is_explained_only_with_the_right_password(client, db):
    user = create_user(db, password=PASSWORD)
    user.is_active = False
    db.commit()
    right = client.post(LOGIN, json={"email": user.email, "password": PASSWORD})
    wrong = client.post(LOGIN, json={"email": user.email, "password": "not-the-password"})
    assert right.status_code == wrong.status_code == 401
    assert "deactivated" in right.json()["detail"]
    assert wrong.json()["detail"] == "Incorrect email or password"
    assert "set-cookie" not in right.headers


# --- Tokens -----------------------------------------------------------------

def test_invalid_expired_and_missing_tokens_are_401(client, db):
    user = create_user(db)
    sub = str(user.id)
    assert client.get(ME).status_code == 401
    assert client.get(ME, headers={"Authorization": "Bearer not.a.token"}).status_code == 401
    assert client.get(ME, headers=bearer({"sub": sub, "exp": later(hours=1)}, "another-key-" * 4)).status_code == 401
    assert client.get(ME, headers=bearer({"sub": sub})).status_code == 401, "tokens must expire"
    expired = client.get(ME, headers=bearer({"sub": sub, "exp": later(hours=-1)}))
    assert expired.status_code == 401 and "expired" in expired.json()["detail"]
    assert client.get(ME, headers=bearer({"sub": sub, "exp": later(hours=1)})).status_code == 200


def test_role_claim_cannot_raise_access(client, db):
    rep = create_user(db)
    headers = bearer({"sub": str(rep.id), "role": "admin", "exp": later(hours=1)})
    assert client.get("/api/v1/users", headers=headers).status_code == 403


def test_deactivation_ends_an_issued_token(client, db):
    user = create_user(db)
    headers = auth_headers(client, user.email)
    user.is_active = False
    db.commit()
    assert client.get(ME, headers=headers).status_code == 401


# --- Role access ------------------------------------------------------------

def test_only_administrators_reach_administrator_endpoints(client, db):
    admin_role = db.query(Role).filter_by(name="admin").one().id
    target = create_user(db)
    invite = {"name": "New Admin", "password": PASSWORD, "role_id": admin_role}
    for role in ROLES:
        headers = auth_headers(client, create_user(db, role).email)
        expected = 200 if role == "admin" else 403
        assert client.get("/api/v1/users", headers=headers).status_code == expected
        assert client.get("/api/v1/roles", headers=headers).status_code == expected
        assert client.get(f"/api/v1/users/{target.id}", headers=headers).status_code == expected
        created = client.post("/api/v1/users", headers=headers, json={**invite, "email": f"{uuid4().hex}@example.com"})
        assert created.status_code == expected
        assert "password" not in created.text
    for role in ROLES[1:]:
        headers = auth_headers(client, create_user(db, role).email)
        assert client.put(f"/api/v1/users/{target.id}", headers=headers, json={"role_id": admin_role}).status_code == 403


def test_users_cannot_change_their_own_role_or_register_as_administrator(client, db):
    admin_role = db.query(Role).filter_by(name="admin").one().id
    rep = create_user(db)
    headers = auth_headers(client, rep.email)
    changed = client.put("/api/v1/users/me", headers=headers, json={"name": "Rep", "role_id": admin_role, "role": "admin"})
    assert changed.json()["role"]["name"] == "sales_rep"
    registered = client.post("/api/v1/auth/register", json={
        "name": "Sneaky", "email": f"{uuid4().hex}@example.com", "password": PASSWORD, "role": "admin", "role_id": admin_role})
    assert registered.status_code == 200 and registered.json()["role"]["name"] == "sales_rep"


def test_dashboard_data_follows_the_role(client, db):
    rep = auth_headers(client, create_user(db).email)
    other = auth_headers(client, create_user(db).email)
    create_company(client, rep)
    create_lead(client, rep)

    def totals(headers):
        response = client.get("/api/v1/dashboard/summary", headers=headers)
        assert response.status_code == 200
        return response.json()["total_companies"], response.json()["total_leads"]

    assert totals(rep) == (1, 1)
    assert totals(other) == (0, 0)
    everyone = {role: totals(auth_headers(client, create_user(db, role).email)) for role in ["admin", "sales_manager", "viewer"]}
    assert len(set(everyone.values())) == 1 and everyone["admin"][0] >= 1
    viewer = auth_headers(client, create_user(db, "viewer").email)
    assert client.post("/api/v1/companies", headers=viewer, json={"name": "Nope"}).status_code == 403
    assert client.get("/api/v1/dashboard/summary").status_code == 401


def test_email_case_change_does_not_break_sign_in(client, db):
    user = create_user(db, password=PASSWORD)
    headers = auth_headers(client, user.email, PASSWORD)
    changed = client.put("/api/v1/users/me", headers=headers, json={"email": user.email.replace("sales_rep", "SALES_REP")})
    assert changed.status_code == 200 and changed.json()["email"] == changed.json()["email"].lower()
    assert client.post(LOGIN, json={"email": user.email, "password": PASSWORD}).status_code == 200


# --- Supabase sign-in -------------------------------------------------------

@pytest.mark.parametrize("status,code,expected,text", [
    (400, "invalid_credentials", 401, "Incorrect email or password"),
    (400, "email_not_confirmed", 401, "Confirm your email"),
    (401, None, 503, "not configured correctly"),
])
def test_provider_failures_are_explained(client, monkeypatch, status, code, expected, text):
    def refuse(*args, **kwargs):
        raise ProviderError(401, "Unable to authenticate or complete this account operation.", status, code)
    monkeypatch.setattr(settings, "AUTH_PROVIDER", "supabase")
    monkeypatch.setattr(auth_routes, "auth_request", refuse)
    response = client.post(LOGIN, json={"email": "someone@example.com", "password": PASSWORD})
    assert response.status_code == expected and text in response.json()["detail"]


def test_provider_account_without_workspace_access(client, db, monkeypatch):
    identity = {"id": str(uuid4()), "email_confirmed_at": "2026-12-29T00:00:00Z"}
    monkeypatch.setattr(settings, "AUTH_PROVIDER", "supabase")
    monkeypatch.setattr(auth_routes, "auth_request", lambda *a, **k: {"user": identity})
    body = {"email": "someone@example.com", "password": PASSWORD}
    assert "does not have access" in client.post(LOGIN, json=body).json()["detail"]
    user = create_user(db)
    user.auth_user_id, user.is_active = identity["id"], False
    db.commit()
    response = client.post(LOGIN, json=body)
    assert response.status_code == 401 and "deactivated" in response.json()["detail"]


@pytest.mark.parametrize("key,authorization", [("sb_secret_example", None), ("eyJlegacy", "Bearer eyJlegacy")])
def test_admin_key_header_matches_key_type(monkeypatch, key, authorization):
    import httpx
    sent = {}
    def capture(method, url, headers, **kwargs):
        sent.update(headers)
        return httpx.Response(200, json={})
    monkeypatch.setattr(settings, "SUPABASE_URL", "https://project.supabase.co")
    monkeypatch.setattr(settings, "SUPABASE_SERVICE_ROLE_KEY", key)
    monkeypatch.setattr(httpx, "request", capture)
    auth_request("GET", "/admin/users/1", admin=True)
    assert sent["apikey"] == key and sent.get("Authorization") == authorization


# --- Local origins ----------------------------------------------------------

def test_vite_loopback_address_can_sign_in(client, db):
    user = create_user(db, password=PASSWORD)
    body = {"email": user.email, "password": PASSWORD}
    for origin in ["http://127.0.0.1:5173", "http://localhost:5173"]:
        response = client.post(LOGIN, json=body, headers={"Origin": origin})
        assert response.status_code == 200 and response.headers["access-control-allow-origin"] == origin
    assert client.post(LOGIN, json=body, headers={"Origin": "http://127.0.0.1:9999"}).status_code == 403


def test_production_does_not_gain_loopback_origins():
    production = Settings(_env_file=None, ENVIRONMENT="production", AUTH_PROVIDER="supabase", DEBUG=False, COOKIE_SECURE=True,
                          DATABASE_URL="postgresql://db.example.com/crm", JWT_SECRET_KEY="k" * 40,
                          SUPABASE_URL="https://project.supabase.co", SUPABASE_PUBLISHABLE_KEY="key",
                          FRONTEND_URL="https://crm.example.com", CORS_ORIGINS=["https://crm.example.com"])
    assert production.trusted_origins == ["https://crm.example.com", "https://tauri.localhost"]


# --- First administrator ----------------------------------------------------

@pytest.fixture
def empty_db(monkeypatch):
    """A database with no administrator, separate from the shared test database."""
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine)
    monkeypatch.setattr(bootstrap, "SessionLocal", factory)
    for name in ["ADMIN_EMAIL", "ADMIN_NAME", "ADMIN_PASSWORD"]:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(settings, "DATABASE_URL", "sqlite:///:memory:")
    with factory() as session:
        yield session


def admins(session):
    session.expire_all()
    return session.query(User).join(Role).filter(Role.name == "admin").all()


def test_bootstrap_creates_one_administrator_and_refuses_duplicates(empty_db, monkeypatch, capsys):
    monkeypatch.setenv("ADMIN_EMAIL", "Owner@Example.com")
    monkeypatch.setenv("ADMIN_PASSWORD", PASSWORD)
    bootstrap.main([])
    [admin] = admins(empty_db)
    assert admin.email == "owner@example.com" and admin.is_active and admin.role.description == "Administrator"
    assert admin.password_hash != PASSWORD and verify_password(PASSWORD, admin.password_hash)
    original = admin.password_hash

    monkeypatch.setenv("ADMIN_PASSWORD", "Another-Password-123")
    with pytest.raises(SystemExit, match="already exists and can sign in"):
        bootstrap.main([])
    with pytest.raises(SystemExit, match="An administrator already exists"):
        bootstrap.main(["--email", "second@example.com"])
    with pytest.raises(SystemExit, match="An administrator already exists"):
        bootstrap.main(["--email", "second@example.com", "--repair"])
    [admin] = admins(empty_db)
    assert admin.password_hash == original and empty_db.query(User).count() == 1

    bootstrap.main(["--repair"])
    [admin] = admins(empty_db)
    assert verify_password("Another-Password-123", admin.password_hash)
    assert PASSWORD not in capsys.readouterr().out


def test_bootstrap_check_is_read_only(empty_db, capsys):
    bootstrap.main(["--email", "owner@example.com", "--check"])
    assert "'administrators_total': 0" in capsys.readouterr().out
    assert empty_db.query(Role).count() == 0


def test_bootstrap_rejects_weak_passwords(empty_db, monkeypatch):
    monkeypatch.setenv("ADMIN_PASSWORD", "short")
    with pytest.raises(SystemExit, match="at least 12"):
        bootstrap.main(["--email", "owner@example.com"])
    assert empty_db.query(User).count() == 0


def test_bootstrap_refuses_local_passwords_on_a_hosted_database(empty_db, monkeypatch):
    monkeypatch.setattr(settings, "DATABASE_URL", "postgresql://user:secret@pooler.example.com/postgres")
    with pytest.raises(SystemExit, match="requires Supabase Auth"):
        bootstrap.main(["--email", "owner@example.com"])
    assert empty_db.query(User).count() == 0


def test_supabase_bootstrap_creates_login_and_promotes_existing_profile(empty_db, monkeypatch):
    seed_db(empty_db)
    rep = empty_db.query(Role).filter_by(name="sales_rep").one()
    empty_db.add(User(name="Owner", email="owner@example.com", password_hash=hash_password("old"), role_id=rep.id, is_active=True))
    # An administrator who was never linked to Supabase cannot sign in, so must not block setup.
    admin_role = empty_db.query(Role).filter_by(name="admin").one()
    empty_db.add(User(name="Legacy", email="legacy@example.com", password_hash="x", role_id=admin_role.id, is_active=True))
    empty_db.commit()
    owner_id = empty_db.query(User).filter_by(email="owner@example.com").one().id
    identity, calls = str(uuid4()), []
    def provider(method, path, data=None, **kwargs):
        calls.append((method, path, data, kwargs))
        return {"id": identity}
    monkeypatch.setattr(settings, "AUTH_PROVIDER", "supabase")
    monkeypatch.setattr(bootstrap, "auth_request", provider)
    monkeypatch.setenv("ADMIN_PASSWORD", PASSWORD)
    with pytest.raises(SystemExit, match="Use --create"):
        bootstrap.main(["--email", "owner@example.com"])
    bootstrap.main(["--email", "owner@example.com", "--create"])
    [(method, path, data, kwargs)] = calls
    assert (method, path, kwargs) == ("POST", "/admin/users", {"admin": True})
    assert data["password"] == PASSWORD and data["email_confirm"] is True
    empty_db.expire_all()
    owner = empty_db.get(User, owner_id)
    assert owner.role.name == "admin" and owner.auth_user_id == identity
    assert not verify_password(PASSWORD, owner.password_hash), "the CRM keeps no copy of a Supabase password"
    with pytest.raises(SystemExit, match="An administrator already exists"):
        bootstrap.main(["--email", "second@example.com", "--create"])
    assert len(calls) == 1, "Supabase must not be called when setup is refused"


def test_supabase_bootstrap_failure_leaves_no_account(empty_db, monkeypatch):
    def exists(*args, **kwargs):
        raise ProviderError(400, "Unable", 422, "email_exists")
    monkeypatch.setattr(settings, "AUTH_PROVIDER", "supabase")
    monkeypatch.setattr(bootstrap, "auth_request", exists)
    monkeypatch.setenv("ADMIN_PASSWORD", PASSWORD)
    with pytest.raises(SystemExit, match="--auth-user-id"):
        bootstrap.main(["--email", "owner@example.com", "--create"])
    assert empty_db.query(User).count() == 0
