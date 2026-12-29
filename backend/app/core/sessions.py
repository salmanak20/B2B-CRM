import base64
import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from cryptography.fernet import Fernet, InvalidToken
from fastapi import HTTPException, Request
from sqlalchemy import delete, select
from app.core.config import settings
from app.core.cookies import session_cookie_samesite, session_cookie_secure
from app.core.provider import auth_request
from app.models.session import AuthSession
from app.models.user import User

def utcnow():
    return datetime.now(timezone.utc)

def aware(value):
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value

def session_key(value):
    return hashlib.sha256(value.encode()).hexdigest()

def cipher():
    return Fernet(base64.urlsafe_b64encode(hashlib.sha256(settings.JWT_SECRET_KEY.encode()).digest()))

def encrypt(value):
    return cipher().encrypt(value.encode()).decode() if value else None

def decrypt(value):
    try:
        return cipher().decrypt(value.encode()).decode() if value else None
    except InvalidToken:
        raise HTTPException(401, "Session expired. Please sign in again.")

def create_session(db, response, user, request: Request, remember=False, provider=None, recovery=False):
    raw = secrets.token_urlsafe(48)
    seconds = (settings.REMEMBER_DAYS * 86400 if remember else settings.SESSION_HOURS * 3600)
    session = AuthSession(id=session_key(raw), user_id=user.id, expires_at=utcnow()+timedelta(seconds=seconds), recovery=recovery)
    if provider:
        set_provider_tokens(session, provider)
    db.add(session)
    db.commit()
    response.set_cookie(settings.SESSION_COOKIE_NAME, raw, httponly=True, secure=session_cookie_secure(request),
                        samesite=session_cookie_samesite(request), path="/api", max_age=seconds if remember else None)
    response.headers["Cache-Control"] = "no-store"
    return session

def set_provider_tokens(session, data):
    session.access_token = encrypt(data["access_token"])
    session.refresh_token = encrypt(data["refresh_token"])
    session.access_expires_at = utcnow()+timedelta(seconds=data.get("expires_in",3600))

def provider_session(*args, **kwargs):
    """A provider that no longer accepts the stored tokens means the session ended."""
    try:
        return auth_request(*args, **kwargs)
    except HTTPException as error:
        if error.status_code == 401:
            raise HTTPException(401, "Session expired. Please sign in again.")
        raise

def load_session(db, raw, lock=False):
    query = select(AuthSession).where(AuthSession.id==session_key(raw))
    if lock:
        query = query.with_for_update().execution_options(populate_existing=True)
    session = db.scalar(query)
    if not session or aware(session.expires_at) <= utcnow():
        raise HTTPException(401, "Session expired. Please sign in again.")
    return session

def needs_refresh(session):
    return aware(session.access_expires_at) <= utcnow()+timedelta(seconds=30)

def current_session(db, raw):
    if not raw:
        return None
    # Read without a lock: a page sends many requests at once, and a row lock held
    # for a whole request would make them wait for each other.
    session = load_session(db, raw)
    if settings.AUTH_PROVIDER == "supabase":
        if not session.access_token:
            raise HTTPException(401, "Please sign in again.")
        if needs_refresh(session):
            # Refresh tokens work once, so only one request may exchange them.
            session = load_session(db, raw, lock=True)
            if needs_refresh(session):
                data = provider_session("POST", "/token?grant_type=refresh_token", {"refresh_token":decrypt(session.refresh_token)})
                set_provider_tokens(session,data)
            db.commit()
        identity = provider_session("GET", "/user", token=decrypt(session.access_token))
        user = db.get(User,session.user_id)
        if not user or identity.get("id") != user.auth_user_id:
            raise HTTPException(401,"Invalid session")
    return session

def revoke_user_sessions(db, user_id):
    db.execute(delete(AuthSession).where(AuthSession.user_id==user_id))
    db.commit()
