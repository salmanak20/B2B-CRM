from datetime import timedelta
from urllib.parse import quote
import logging
from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel, EmailStr, TypeAdapter, ValidationError, field_validator
from sqlalchemy import select, delete
from app.api.deps import SessionDep, CurrentActiveUser
from app.core.config import settings
from app.core.cookies import session_cookie_samesite, session_cookie_secure
from app.core.security import hash_password, verify_password, create_access_token
from app.core.provider import ProviderError, auth_request
from app.core.sessions import create_session, current_session, session_key, decrypt, revoke_user_sessions
from app.core.rate_limit import limit_auth
from app.crud.user import get_user_by_email, create_user
from app.crud.audit_log import log_event
from app.models.role import Role
from app.models.user import User
from app.models.session import AuthSession
from app.schemas.auth import UserLogin, UserRegister
from app.schemas.user import UserResponse

router=APIRouter(prefix="/auth",tags=["auth"])
INACTIVE_ACCOUNT="This account has been deactivated. Contact your administrator."

class EmailRequest(BaseModel):
    email: EmailStr

class RecoveryVerify(BaseModel):
    token_hash: str
    type: str = "recovery"

class PasswordChange(BaseModel):
    password: str
    current_password: str | None = None
    _validate_password = field_validator("password")(UserRegister.secure_password.__func__)

# Compared when no account matches, so response time does not reveal which emails exist.
UNKNOWN_USER_HASH = hash_password("no-account-has-this-password")
LOGIN_REQUEST_BODY = {"requestBody": {"required": True, "content": {
    "application/json": {"schema": {"type": "object", "required": ["email", "password"], "properties": {
        "email": {"type": "string", "format": "email"}, "password": {"type": "string", "format": "password"}}}},
    "application/x-www-form-urlencoded": {"schema": {"type": "object", "required": ["username", "password"], "properties": {
        "username": {"type": "string", "format": "email"}, "password": {"type": "string", "format": "password"}}}}}}}

async def login_credentials(request: Request) -> UserLogin:
    """Accept JSON {email, password} and the OAuth2 form {username, password} used by existing clients."""
    if request.headers.get("content-type", "").split(";")[0].strip().lower() == "application/json":
        try:
            body = await request.json()
        except ValueError:
            body = None
        if not isinstance(body, dict):
            raise RequestValidationError([{"loc": ("body",), "msg": "Send a JSON object with email and password", "type": "value_error"}])
        email, password = body.get("email"), body.get("password")
    else:
        form = await request.form()
        email, password = form.get("username") or form.get("email"), form.get("password")
    errors = []
    email = email.strip() if isinstance(email, str) else ""
    if not email:
        errors.append({"loc": ("body", "email"), "msg": "Enter your email address", "type": "missing"})
    else:
        try:
            email = TypeAdapter(EmailStr).validate_python(email).lower()
        except ValidationError:
            errors.append({"loc": ("body", "email"), "msg": "Enter a valid email address", "type": "value_error"})
    if not isinstance(password, str) or not password:
        errors.append({"loc": ("body", "password"), "msg": "Enter your password", "type": "missing"})
    if errors:
        raise RequestValidationError(errors)
    return UserLogin(email=email, password=password)

def provider_login(credentials: UserLogin):
    """Password check at Supabase, with failures the person can act on."""
    try:
        return auth_request("POST","/token?grant_type=password",{"email":credentials.email,"password":credentials.password})
    except ProviderError as error:
        if error.provider_code == "email_not_confirmed":
            raise HTTPException(401,"Confirm your email address using the link in your invitation, then sign in.")
        if error.provider_status in {401,403}:
            # Wrong passwords are 400s. This means Supabase refused the server's own API key.
            logging.getLogger(__name__).error("Supabase rejected the configured publishable key (HTTP %s)", error.provider_status)
            raise HTTPException(503,"Sign-in is not configured correctly. Contact your administrator.")
        raise HTTPException(401,"Incorrect email or password")

def linked_user(db, identity):
    if not identity.get("id"):
        raise HTTPException(401,"Invalid provider identity")
    user=db.scalar(select(User).where(User.auth_user_id==identity.get("id")))
    if not user or not identity.get("email_confirmed_at"):
        raise HTTPException(401,"This account does not have access to this workspace. Contact your administrator.")
    if not user.is_active:
        raise HTTPException(401,INACTIVE_ACCOUNT)
    return user

@router.get("/config")
def auth_config():
    return {"provider":settings.AUTH_PROVIDER,"recovery_available":settings.AUTH_PROVIDER=="supabase",
            "session_hours":settings.SESSION_HOURS,"remember_days":settings.REMEMBER_DAYS,"sso_available":False}

@router.post("/register",response_model=UserResponse)
def register(user_in:UserRegister,db:SessionDep,request:Request):
    if not settings.ALLOW_SELF_REGISTRATION or settings.AUTH_PROVIDER!="legacy":
        raise HTTPException(403,"Ask your administrator for an invitation")
    limit_auth(db,request,user_in.email,"register")
    if get_user_by_email(db,user_in.email.lower()):
        raise HTTPException(409,"An account with this email already exists")
    role=db.scalar(select(Role).where(Role.name=="sales_rep"))
    if not role:
        raise HTTPException(503,"Workspace has not been initialized")
    user_in.email=user_in.email.lower()
    user=create_user(db,user_in,role.id)
    log_event(db,"User Created",user.id,"User",user.id,"Account registered")
    return user

@router.post("/login",openapi_extra=LOGIN_REQUEST_BODY)
def login(db:SessionDep,request:Request,response:Response,credentials:Annotated[UserLogin,Depends(login_credentials)]):
    limit_auth(db,request,credentials.email)
    remember=request.query_params.get("remember")=="true"
    provider=None
    if settings.AUTH_PROVIDER=="supabase":
        provider=provider_login(credentials)
        user=linked_user(db,provider.get("user",{}))
    else:
        user=get_user_by_email(db,credentials.email)
        if not verify_password(credentials.password,user.password_hash if user else UNKNOWN_USER_HASH) or not user:
            raise HTTPException(401,"Incorrect email or password")
        if not user.is_active:
            # Only reached with the correct password, so this reveals nothing to strangers.
            raise HTTPException(401,INACTIVE_ACCOUNT)
    previous=request.cookies.get(settings.SESSION_COOKIE_NAME)
    if previous:
        db.execute(delete(AuthSession).where(AuthSession.id==session_key(previous)))
    create_session(db,response,user,request,remember,provider)
    log_event(db,"Login",user.id,"User",user.id,"User signed in")
    result={"user":UserResponse.model_validate(user).model_dump(mode="json"),"token_type":"cookie",
            "expires_in":(settings.REMEMBER_DAYS*86400 if remember else settings.SESSION_HOURS*3600)}
    if settings.AUTH_PROVIDER=="legacy" and settings.ENVIRONMENT!="production":
        result.update(access_token=create_access_token(user.id,expires_delta=timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),claims={"role":user.role.name}),token_type="bearer")
    return result

@router.get("/me",response_model=UserResponse)
def me(current_user:CurrentActiveUser):
    return current_user

@router.post("/logout",status_code=204)
def logout(db:SessionDep,request:Request,response:Response):
    raw=request.cookies.get(settings.SESSION_COOKIE_NAME)
    if raw:
        session=db.get(AuthSession,session_key(raw))
        if session:
            if settings.AUTH_PROVIDER=="supabase" and session.access_token:
                try:
                    auth_request("POST","/logout?scope=local",token=decrypt(session.access_token))
                except HTTPException:
                    pass
            db.delete(session)
            db.commit()
    response.delete_cookie(settings.SESSION_COOKIE_NAME,path="/api",secure=session_cookie_secure(request),httponly=True,samesite=session_cookie_samesite(request))

@router.post("/forgot-password")
def forgot(body:EmailRequest,db:SessionDep,request:Request):
    limit_auth(db,request,body.email,"recovery")
    if settings.AUTH_PROVIDER!="supabase":
        raise HTTPException(503,"Account recovery requires the configured production identity provider")
    try:
        auth_request("POST","/recover?redirect_to="+quote(settings.FRONTEND_URL.rstrip('/')+"/login",safe=""),{"email":str(body.email)})
    except HTTPException as error:
        if error.status_code>=500 or error.status_code==429:
            raise
    return {"message":"If this account exists, a recovery email will arrive shortly."}

@router.post("/recovery/verify")
def recovery(body:RecoveryVerify,db:SessionDep,request:Request,response:Response):
    limit_auth(db,request,"recovery-link","verify")
    if settings.AUTH_PROVIDER!="supabase" or body.type not in {"recovery","invite"}:
        raise HTTPException(400,"Invalid recovery link")
    data=auth_request("POST","/verify",{"token_hash":body.token_hash,"type":body.type})
    user=linked_user(db,data.get("user",{}))
    create_session(db,response,user,request,provider=data,recovery=True)
    return {"message":"Link verified. Set a new password."}

@router.post("/password")
def change_password(body:PasswordChange,db:SessionDep,request:Request,response:Response,current_user:CurrentActiveUser):
    if settings.AUTH_PROVIDER!="supabase":
        raise HTTPException(503,"Password changes require the production identity provider")
    session=current_session(db,request.cookies.get(settings.SESSION_COOKIE_NAME))
    if not session or not session.recovery:
        if not body.current_password:
            raise HTTPException(422,"Enter your current password")
        auth_request("POST","/token?grant_type=password",{"email":current_user.email,"password":body.current_password})
    if not session:
        raise HTTPException(401,"Please sign in again")
    auth_request("PUT","/user",{"password":body.password},token=decrypt(session.access_token))
    auth_request("POST","/logout?scope=global",token=decrypt(session.access_token))
    revoke_user_sessions(db,current_user.id)
    log_event(db,"Password Changed",current_user.id,"User",current_user.id,"Password changed using identity provider")
    response.delete_cookie(settings.SESSION_COOKIE_NAME,path="/api",secure=session_cookie_secure(request),httponly=True,samesite=session_cookie_samesite(request))
    return {"message":"Password updated. Please sign in again."}
