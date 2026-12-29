"""Behaviour that only shows on the hosted site: slash redirects and parallel requests."""
from datetime import timedelta

import pytest
from sqlalchemy import event

from app.core import sessions
from app.core.config import settings
from app.models.session import AuthSession
from app.models.user import User
from tests.conftest import engine


@pytest.mark.parametrize("path", ["notifications", "audit-logs", "search?q=acme"])
@pytest.mark.parametrize("slash", ["", "/"])
def test_collections_answer_with_and_without_a_trailing_slash(client, path, slash):
    login = client.post("/api/v1/auth/login", data={"username": "admin@example.com", "password": "adminpass"})
    assert login.status_code == 200
    name, _, query = path.partition("?")
    response = client.get(f"/api/v1/{name}{slash}" + (f"?{query}" if query else ""), follow_redirects=False)
    assert response.status_code == 200


@pytest.fixture
def provider_login(db, monkeypatch):
    """A stored session backed by a fake identity provider, with every row lock recorded."""
    user = db.query(User).filter(User.email == "admin@example.com").one()
    previous = user.auth_user_id
    user.auth_user_id = "provider-admin"
    row = AuthSession(id=sessions.session_key("raw-cookie"), user_id=user.id,
                      expires_at=sessions.utcnow() + timedelta(hours=1))
    sessions.set_provider_tokens(row, {"access_token": "first", "refresh_token": "once", "expires_in": 3600})
    db.add(row)
    db.commit()
    calls, locks = [], []

    def provider(method, path, *args, **kwargs):
        calls.append(path)
        if path.startswith("/token"):
            return {"access_token": "second", "refresh_token": "next", "expires_in": 3600}
        return {"id": "provider-admin"}

    def record(conn, statement, *_):
        if getattr(statement, "_for_update_arg", None) is not None:
            locks.append(statement)

    monkeypatch.setattr(settings, "AUTH_PROVIDER", "supabase")
    monkeypatch.setattr(sessions, "auth_request", provider)
    event.listen(engine, "before_execute", record)
    yield row, calls, locks
    event.remove(engine, "before_execute", record)
    db.rollback()
    db.delete(row)
    user.auth_user_id = previous
    db.commit()


def test_ordinary_requests_do_not_lock_the_session(db, provider_login):
    _, calls, locks = provider_login
    assert sessions.current_session(db, "raw-cookie")
    assert calls == ["/user"]
    assert locks == []


def test_expiring_tokens_are_refreshed_once_under_a_lock(db, provider_login):
    row, calls, locks = provider_login
    row.access_expires_at = sessions.utcnow()
    db.commit()
    sessions.current_session(db, "raw-cookie")
    sessions.current_session(db, "raw-cookie")
    assert [path for path in calls if path.startswith("/token")] == ["/token?grant_type=refresh_token"]
    assert len(locks) == 1
    assert sessions.decrypt(row.access_token) == "second"
