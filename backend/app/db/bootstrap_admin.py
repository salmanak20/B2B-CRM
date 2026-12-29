"""Explicit, audited setup of the first administrator; never seeds a password or CRM data.

Refuses to run when another administrator can already sign in. That administrator adds
further administrators from User Management.
"""
import argparse
import getpass
import os
import secrets
from pydantic import EmailStr, TypeAdapter, ValidationError
from sqlalchemy import select
from app.core.config import settings
from app.core.provider import ProviderError, auth_request
from app.core.security import hash_password
from app.schemas.auth import UserRegister
from app.db.session import SessionLocal
from app.db.seed import seed_db
from app.models.user import User
from app.models.role import Role
from app.crud.audit_log import log_event
from app.crud.user import get_user_by_email

def can_sign_in(user):
    """Active, and linked to a provider identity when the provider holds the passwords."""
    return bool(user.is_active and (settings.AUTH_PROVIDER!='supabase' or user.auth_user_id))

def administrators(db):
    return list(db.scalars(select(User).join(Role).where(Role.name=='admin').order_by(User.id)).all())

def guard(db,email,repair):
    """Stop before any change unless this run creates, completes or repairs the only administrator."""
    if any(can_sign_in(a) and a.email.lower()!=email for a in administrators(db)):
        raise SystemExit('An administrator already exists. Sign in with that account and use User Management to add others. No changes were made.')
    user=get_user_by_email(db,email)
    if user and user.role.name=='admin' and can_sign_in(user) and not repair:
        raise SystemExit('This administrator already exists and can sign in. No changes were made. Use --repair to replace its password or provider link.')
    return user

def read_password():
    password=os.environ.get('ADMIN_PASSWORD')
    if not password:
        password=getpass.getpass('New administrator password (12 or more characters): ')
        if getpass.getpass('Repeat password: ')!=password:raise SystemExit('Passwords do not match')
    try:UserRegister.secure_password(password)
    except ValueError as error:raise SystemExit(str(error))
    return password

def provider_identity(args,email):
    """Return the Supabase Auth user ID. Supabase stores and hashes the password."""
    try:
        if args.auth_user_id:
            identity=auth_request('GET','/admin/users/'+args.auth_user_id,admin=True)
            if identity.get('email','').lower()!=email:raise SystemExit('Provider email does not match requested administrator')
            if not identity.get('email_confirmed_at'):raise SystemExit('Verify the provider email before binding the administrator')
        elif args.invite:
            identity=auth_request('POST','/invite',{'email':email,'data':{'name':args.name}},admin=True)
        else:
            identity=auth_request('POST','/admin/users',{'email':email,'password':read_password(),'email_confirm':True,
                                                         'user_metadata':{'name':args.name}},admin=True)
    except ProviderError as error:
        if error.provider_code=='email_exists':
            raise SystemExit('Supabase Auth already has this email. Copy its User UID from Authentication > Users and rerun with --auth-user-id.')
        if error.provider_status in {401,403}:
            raise SystemExit('Supabase refused SUPABASE_SERVICE_ROLE_KEY. Check that it is the secret or service_role key of this project.')
        raise SystemExit(f'Supabase could not complete the request ({error.provider_code or error.provider_status}). No CRM account was changed.')
    return identity['id']

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--email',default=os.environ.get('ADMIN_EMAIL'),help='Defaults to the ADMIN_EMAIL environment variable')
    parser.add_argument('--name',default=os.environ.get('ADMIN_NAME') or 'Workspace Administrator')
    parser.add_argument('--check',action='store_true',help='Read-only account lookup')
    method=parser.add_mutually_exclusive_group()
    method.add_argument('--create',action='store_true',help='Create the Supabase login with a password from the prompt or ADMIN_PASSWORD')
    method.add_argument('--invite',action='store_true',help='Send a Supabase account invitation')
    method.add_argument('--auth-user-id',help='Bind an existing verified provider identity after checking its email')
    parser.add_argument('--repair',action='store_true',help='Replace the password or provider link of the existing administrator with this email')
    args=parser.parse_args(argv)
    if not args.email:parser.error('Provide --email or set ADMIN_EMAIL')
    try:email=TypeAdapter(EmailStr).validate_python(args.email.strip()).lower()
    except ValidationError:parser.error('Enter a valid email address')
    supabase=settings.AUTH_PROVIDER=='supabase'
    with SessionLocal() as db:
        if args.check:
            user=get_user_by_email(db,email);admins=administrators(db)
            print({'auth_provider':settings.AUTH_PROVIDER,'exists':bool(user),'administrator':bool(user and user.role.name=='admin'),
                   'active':bool(user and user.is_active),'provider_linked':bool(user and user.auth_user_id),
                   'administrators_total':len(admins),'administrators_able_to_sign_in':sum(map(can_sign_in,admins))})
            return
        if supabase:
            if not (args.create or args.invite or args.auth_user_id):
                raise SystemExit('Use --create, --invite or --auth-user-id. No changes were made to user accounts.')
        elif args.create or args.invite or args.auth_user_id:
            raise SystemExit('--create, --invite and --auth-user-id need AUTH_PROVIDER=supabase. No changes were made.')
        elif settings.ENVIRONMENT=='production' or not settings.database_is_local:
            raise SystemExit('A hosted database requires Supabase Auth. Set AUTH_PROVIDER=supabase with its keys. No changes were made.')
        guard(db,email,args.repair)
        seed_db(db)
        # Serialize concurrent runs on the role row, then check again while holding it.
        role=db.scalar(select(Role).where(Role.name=='admin').with_for_update())
        user=guard(db,email,args.repair)
        if supabase:
            provider_id=provider_identity(args,email);password=secrets.token_urlsafe(36)
        else:
            provider_id=None;password=read_password()
        if user:
            user.role_id=role.id;user.is_active=True;user.auth_user_id=provider_id
            if not supabase:user.password_hash=hash_password(password)
        else:
            user=User(name=args.name,email=email,password_hash=hash_password(password),role_id=role.id,is_active=True,auth_user_id=provider_id)
            db.add(user)
        db.commit();db.refresh(user)
        log_event(db,'Administrator Provisioned',user.id,'User',user.id,'Explicit administrator bootstrap')
        print('Administrator profile configured. Existing CRM ownership IDs were preserved.')

if __name__=='__main__':main()
