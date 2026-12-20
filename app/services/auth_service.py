from datetime import datetime, timezone
import jwt

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import (
    create_access_token,
    create_refresh_token,
    hash_password,
    hash_token,
    verify_password,
    decode_token
)
from app.models.user import User
from app.repositories.user_repo import UserRepository
from app.schemas.auth import LoginRequest, RegisterRequest, RegisterResponse, TokenPairResponse,LogoutRequest, RefreshRequest


class AuthService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = UserRepository(db)

    def _issue_tokens(self, user: User) -> TokenPairResponse:
        access_token = create_access_token(subject=str(user.id), role=user.global_role)
        refresh_token, jti, expires_at = create_refresh_token(subject=str(user.id))

        self.repo.save_refresh_token(
            user_id=user.id,
            jti=jti,
            token_hash=hash_token(refresh_token),
            expires_at=expires_at,
        )
        self.db.commit()
        self.db.refresh(user)

        return TokenPairResponse(
            access_token=access_token,
            refresh_token=refresh_token,
            token_type="bearer",
            expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            user=user,
        )

    def register(self, payload: RegisterRequest) -> RegisterResponse:
        if self.repo.get_by_email(payload.email):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This user email is registered before.",
            )

        user = self.repo.create_user(
            first_name=payload.first_name,
            last_name=payload.last_name,
            email=payload.email,
            password_hash=hash_password(payload.password),
            department_or_org=payload.department_or_org,
            skills=payload.skills,
        )
        tokens = self._issue_tokens(user)
        return RegisterResponse(user=user, tokens=tokens)

    def login(self, payload: LoginRequest) -> TokenPairResponse:
        user = self.repo.get_by_email(payload.email)
        if not user or not verify_password(payload.password, user.password_hash):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Email or password is incorrect.",
            )

        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="This account is disabled.",
            )

        return self._issue_tokens(user)

    def refresh(self, payload: RefreshRequest) -> TokenPairResponse:
        invalid_exc = HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token is invalid, expired, or revoked.",
        )

        try:
            claims = decode_token(payload.refresh_token)
        except jwt.PyJWTError:
            raise invalid_exc

        if claims.get("type") != "refresh":
            raise invalid_exc

        jti = claims.get("jti")
        sub = claims.get("sub")
        if not jti or not sub:
            raise invalid_exc

        record = self.repo.get_refresh_token_by_jti(jti)
        if not record:
            raise invalid_exc

        now = datetime.now(timezone.utc)
        expires_at = record.expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)

        incoming_hash = hash_token(payload.refresh_token)
        if record.revoked or record.token_hash != incoming_hash or expires_at <= now:
            raise invalid_exc

        user = self.repo.get_by_id(record.user_id)
        if not user or str(user.id) != sub:
            raise invalid_exc

        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Account is temporarily suspended.",
            )

        # Rotation: эски refresh токенди жабабыз, жаңы access + refresh жубун беребиз
        self.repo.revoke_refresh_token(record)
        return self._issue_tokens(user)

    def logout(self, payload: LogoutRequest) -> dict[str, str]:
        try:
            claims = decode_token(payload.refresh_token)
        except jwt.PyJWTError:
            return {"detail": "Logged out."}

        if claims.get("type") == "refresh" and claims.get("jti"):
            record = self.repo.get_refresh_token_by_jti(claims["jti"])
            if record and record.token_hash == hash_token(payload.refresh_token) and not record.revoked:
                self.repo.revoke_refresh_token(record)
                self.db.commit()

        return {"detail": "Logged out."}