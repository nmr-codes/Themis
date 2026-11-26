from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session, joinedload

from app.core.errors import forbidden, unauthorized
from app.core.security import decode_token
from app.db.session import get_db
from app.models import Specialist, User

bearer = HTTPBearer(auto_error=False)


def user_from_token(db: Session, token: str) -> User | None:
    user_id = decode_token(token, "access")
    if not user_id:
        return None
    user = db.get(User, user_id, options=[joinedload(User.profile)])
    if user is None or not user.is_active or user.profile is None:
        return None
    return user


def get_optional_user(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer), db: Session = Depends(get_db)
) -> User | None:
    if creds is None:
        return None
    return user_from_token(db, creds.credentials)


def get_current_user(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer), db: Session = Depends(get_db)
) -> User:
    if creds is None:
        raise unauthorized()
    user = user_from_token(db, creds.credentials)
    if user is None:
        raise unauthorized("Token yaroqsiz yoki muddati tugagan", "invalid_token")
    return user


def require_roles(*roles: str):
    def dep(user: User = Depends(get_current_user)) -> User:
        if user.profile.role not in roles:
            raise forbidden("Bu amal uchun ruxsatingiz yo'q")
        return user

    return dep


require_admin = require_roles("admin")
require_client = require_roles("user")


def get_current_specialist(
    user: User = Depends(require_roles("specialist")), db: Session = Depends(get_db)
) -> Specialist:
    specialist = db.query(Specialist).filter(Specialist.user_id == user.id).one_or_none()
    if specialist is None:
        raise forbidden("Advokat profili topilmadi", "no_specialist_profile")
    return specialist


def request_ip(request: Request) -> str | None:
    return request.client.host if request.client else None
