import secrets

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from core.config import get_settings
from core.security import create_access_token, create_refresh_token, decode_refresh_token, get_password_hash, verify_password
from models.user import User
from schemas.auth import LoginRequest, RegisterRequest, TokenResponse

settings = get_settings()


class AuthService:
    @staticmethod
    def login(payload: LoginRequest, db: Session) -> tuple[TokenResponse, str]:
        user = db.query(User).filter(User.email == payload.email).first()
        if not user:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")

        try:
            valid_password = verify_password(payload.password, user.password_hash)
        except ValueError:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")

        if not valid_password:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")

        return AuthService._issue_tokens(user)

    @staticmethod
    def _issue_tokens(user: User) -> tuple[TokenResponse, str]:
        return (
            TokenResponse(
                access_token=create_access_token(subject=user.email, role=user.role),
                csrf_token="",
            ),
            create_refresh_token(subject=user.email),
        )

    @staticmethod
    def login_guest(db: Session) -> tuple[TokenResponse, str]:
        """Sign a visitor in to the shared read-only account. No password is involved."""
        user = db.query(User).filter(User.email == settings.guest_email).first()
        if settings.guest_login_enabled and user is None:
            # Random and never stored in plain text, so the account can't be used through /login.
            user = User(
                email=settings.guest_email,
                password_hash=get_password_hash(secrets.token_urlsafe(32)),
                role="guest",
            )
            db.add(user)
            db.commit()
            db.refresh(user)
        # A normal account that already uses this address must never be handed out.
        if not settings.guest_login_enabled or user is None or user.role != "guest":
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Guest access is not available")
        return AuthService._issue_tokens(user)

    @staticmethod
    def register(payload: RegisterRequest, db: Session) -> User:
        if payload.email == settings.guest_email:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email already registered")

        existing_user = db.query(User).filter(User.email == payload.email).first()
        if existing_user:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email already registered")

        user = User(
            email=payload.email,
            password_hash=get_password_hash(payload.password),
            role="user",  # never taken from the request: sign-up is public
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return user

    @staticmethod
    def refresh(refresh_token: str, db: Session) -> tuple[TokenResponse, str]:
        try:
            email = decode_refresh_token(refresh_token)
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token") from exc

        user = db.query(User).filter(User.email == email).first()
        if not user:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")

        if user.role == "guest" and not settings.guest_login_enabled:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Guest access is not available")

        return AuthService._issue_tokens(user)
