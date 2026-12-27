from uuid import UUID
from fastapi import APIRouter, Depends, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.api.deps import PaginationParams, get_current_user, require_roles
from app.core.database import get_db
from app.models.auth import Role, User
from app.schemas.auth import (
    OrganizationResponse,
    RoleResponse,
    UserCreateRequest,
    UserResponse,
    UserUpdateRequest,
)
from app.schemas.common import PaginatedResponse
from app.services.auth_service import create_org_user, ensure_default_roles, update_org_user

router = APIRouter(prefix="/users", tags=["Users & Organizations"])


@router.get("", response_model=PaginatedResponse[UserResponse])
def list_users(
    pagination: PaginationParams = Depends(),
    current_user: User = Depends(require_roles("admin", "commander")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[UserResponse]:
    base_query = select(User).where(User.organization_id == current_user.organization_id)
    total = db.scalar(select(func.count()).select_from(base_query.subquery())) or 0
    users = db.scalars(
        base_query.options(joinedload(User.role), joinedload(User.organization))
        .order_by(User.created_at.desc())
        .offset(pagination.offset)
        .limit(pagination.page_size)
    ).all()
    return PaginatedResponse(
        items=[UserResponse.model_validate(u) for u in users],
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
    )


@router.post("", response_model=UserResponse, status_code=201)
def create_user(
    payload: UserCreateRequest,
    request: Request,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> UserResponse:
    ip = request.client.host if request.client else None
    user = create_org_user(db, current_user, payload, ip_address=ip)
    return UserResponse.model_validate(user)


@router.patch("/{user_id}", response_model=UserResponse)
def patch_user(
    user_id: UUID,
    payload: UserUpdateRequest,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> UserResponse:
    user = update_org_user(db, current_user, user_id, payload)
    return UserResponse.model_validate(user)


@router.get("/roles", response_model=list[RoleResponse])
def list_roles(
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[RoleResponse]:
    ensure_default_roles(db)
    db.commit()
    roles = db.scalars(select(Role).order_by(Role.name)).all()
    return [RoleResponse.model_validate(r) for r in roles]


@router.get("/organization", response_model=OrganizationResponse)
def get_my_organization(
    current_user: User = Depends(get_current_user),
) -> OrganizationResponse:
    return OrganizationResponse.model_validate(current_user.organization)
