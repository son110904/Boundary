import bcrypt as _bcrypt
from fastapi import Depends, HTTPException, Request, status
from itsdangerous import BadSignature, URLSafeTimedSerializer
from sqlmodel import Session, select

from app.database import get_session
from app.models import User

SECRET_KEY = "boundary-app-secret-key-change-in-production"
SESSION_COOKIE = "boundary_session"
MAX_AGE = 60 * 60 * 24 * 30  # 30 days

serializer = URLSafeTimedSerializer(SECRET_KEY)


def hash_password(plain: str) -> str:
    return _bcrypt.hashpw(plain.encode(), _bcrypt.gensalt()).decode()


def verify_password(plain: str, hashed: str) -> bool:
    return _bcrypt.checkpw(plain.encode(), hashed.encode())


def authenticate_user(login: str, password: str, db: Session) -> User | None:
    user = db.exec(select(User).where(User.username == login)).first()
    if not user and "@" in login:
        user = db.exec(select(User).where(User.email == login)).first()
    if not user or not verify_password(password, user.hashed_password):
        return None
    return user


def create_session_token(username: str) -> str:
    return serializer.dumps(username)


def get_current_user(request: Request, db: Session = Depends(get_session)) -> User:
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)
    try:
        username = serializer.loads(token, max_age=MAX_AGE)
    except BadSignature:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)
    user = db.exec(select(User).where(User.username == username)).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)
    return user


def get_current_user_or_none(request: Request, db: Session = Depends(get_session)) -> User | None:
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        return None
    try:
        username = serializer.loads(token, max_age=MAX_AGE)
    except BadSignature:
        return None
    return db.exec(select(User).where(User.username == username)).first()
