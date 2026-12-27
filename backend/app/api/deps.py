from dataclasses import dataclass
from uuid import UUID

import jwt
from fastapi import Depends, Query, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.core.exceptions import AppError
from app.core.security import decode_token
from app.models.auth import User

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass
class PaginationParams:
    page: int = Query(1, ge=1)
    page_size: int = Query(20, ge=1, le=100)

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if not credentials:
        raise AppError(
            code="UNAUTHORIZED",
            message="Authentication credentials were not provided",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )
    try:
        payload = decode_token(credentials.credentials)
    except jwt.PyJWTError as exc:
        raise AppError(
            code="INVALID_TOKEN",
            message="Invalid or expired authentication token",
            status_code=status.HTTP_401_UNAUTHORIZED,
        ) from exc

    if payload.get("type") != "access":
        raise AppError(
            code="INVALID_TOKEN_TYPE",
            message="Access token required",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    user_id = UUID(payload["sub"])
    user = db.scalar(
        select(User)
        .options(joinedload(User.role), joinedload(User.organization))
        .where(User.id == user_id)
    )
    if not user or not user.is_active:
        raise AppError(
            code="USER_INACTIVE",
            message="User account not found or inactive",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )
    return user


def require_roles(*allowed_roles: str):
    def dependency(current_user: User = Depends(get_current_user)) -> User:
        role_name = current_user.role.name if current_user.role else ""
        if role_name not in allowed_roles:
            raise AppError(
                code="FORBIDDEN",
                message=f"Role '{role_name}' is not authorized for this action",
                status_code=status.HTTP_403_FORBIDDEN,
            )
        return current_user

    return dependency
