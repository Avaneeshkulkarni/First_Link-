from uuid import UUID
from fastapi import status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.exceptions import AppError
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.models.auth import Organization, Role, User
from app.models.governance import AuditLog
from app.schemas.auth import (
    LoginRequest,
    RegisterOrgAdminRequest,
    TokenResponse,
    UserCreateRequest,
    UserResponse,
    UserUpdateRequest,
)

DEFAULT_ROLES: list[dict] = [
    {
        "name": "admin",
        "description": "Organization administrator with full access",
        "permissions": ["*"],
    },
    {
        "name": "commander",
        "description": "Incident commander authorized to approve response plans",
        "permissions": ["incidents:*", "approvals:decide", "agents:run", "analytics:read"],
    },
    {
        "name": "logistics_officer",
        "description": "Manages warehouses, inventory, vehicles, and optimization",
        "permissions": ["warehouses:*", "inventory:*", "vehicles:*", "optimization:run"],
    },
    {
        "name": "analyst",
        "description": "GIS, impact assessment, and demand forecasting analyst",
        "permissions": ["geospatial:read", "impact:*", "demand:*", "scenarios:*"],
    },
    {
        "name": "field_responder",
        "description": "Submits field reports and updates delivery status",
        "permissions": ["field_reports:write", "deliveries:update"],
    },
    {
        "name": "viewer",
        "description": "Read-only dashboard access",
        "permissions": ["incidents:read", "analytics:read"],
    },
]


def ensure_default_roles(db: Session) -> dict[str, Role]:
    existing = {r.name: r for r in db.scalars(select(Role)).all()}
    created = False
    for role_def in DEFAULT_ROLES:
        if role_def["name"] not in existing:
            role = Role(**role_def)
            db.add(role)
            existing[role.name] = role
            created = True
    if created:
        db.flush()
    return existing


def record_audit_log(
    db: Session,
    organization_id: UUID,
    user_id: UUID | None,
    action: str,
    resource_type: str,
    resource_id: str | None = None,
    details: dict | None = None,
    ip_address: str | None = None,
) -> None:
    db.add(
        AuditLog(
            organization_id=organization_id,
            user_id=user_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            details=details or {},
            ip_address=ip_address,
        )
    )


def register_organization_admin(
    db: Session, payload: RegisterOrgAdminRequest, ip_address: str | None = None
) -> TokenResponse:
    roles = ensure_default_roles(db)

    if db.scalar(select(Organization).where(Organization.slug == payload.organization_slug)):
        raise AppError(
            code="ORG_SLUG_EXISTS",
            message="An organization with this slug already exists",
            status_code=status.HTTP_409_CONFLICT,
        )
    if db.scalar(select(User).where(User.email == payload.email)):
        raise AppError(
            code="EMAIL_EXISTS",
            message="A user with this email already exists",
            status_code=status.HTTP_409_CONFLICT,
        )

    org = Organization(
        name=payload.organization_name,
        slug=payload.organization_slug,
        region_code=payload.region_code,
    )
    db.add(org)
    db.flush()

    user = User(
        organization_id=org.id,
        role_id=roles["admin"].id,
        email=payload.email,
        full_name=payload.full_name,
        password_hash=hash_password(payload.password),
    )
    db.add(user)
    db.flush()

    record_audit_log(
        db=db,
        organization_id=org.id,
        user_id=user.id,
        action="auth.register_org_admin",
        resource_type="organization",
        resource_id=str(org.id),
        details={"email": user.email, "slug": org.slug},
        ip_address=ip_address,
    )
    db.commit()

    hydrated = db.scalar(
        select(User)
        .options(joinedload(User.role), joinedload(User.organization))
        .where(User.id == user.id)
    )
    return _issue_tokens(hydrated)


def authenticate_user(
    db: Session, payload: LoginRequest, ip_address: str | None = None
) -> TokenResponse:
    user = db.scalar(
        select(User)
        .options(joinedload(User.role), joinedload(User.organization))
        .where(User.email == payload.email)
    )
    if not user or not verify_password(payload.password, user.password_hash):
        raise AppError(
            code="INVALID_CREDENTIALS",
            message="Invalid email or password",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )
    if not user.is_active:
        raise AppError(
            code="USER_INACTIVE",
            message="User account is disabled",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    record_audit_log(
        db=db,
        organization_id=user.organization_id,
        user_id=user.id,
        action="auth.login",
        resource_type="user",
        resource_id=str(user.id),
        ip_address=ip_address,
    )
    db.commit()
    return _issue_tokens(user)


def refresh_user_tokens(db: Session, refresh_token: str) -> TokenResponse:
    try:
        payload = decode_token(refresh_token)
    except Exception as exc:
        raise AppError(
            code="INVALID_REFRESH_TOKEN",
            message="Invalid or expired refresh token",
            status_code=status.HTTP_401_UNAUTHORIZED,
        ) from exc

    if payload.get("type") != "refresh":
        raise AppError(
            code="INVALID_TOKEN_TYPE",
            message="Refresh token required",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    user = db.scalar(
        select(User)
        .options(joinedload(User.role), joinedload(User.organization))
        .where(User.id == UUID(payload["sub"]))
    )
    if not user or not user.is_active:
        raise AppError(
            code="USER_INACTIVE",
            message="User account not found or inactive",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )
    return _issue_tokens(user)


def create_org_user(
    db: Session, actor: User, payload: UserCreateRequest, ip_address: str | None = None
) -> User:
    roles = ensure_default_roles(db)
    role = roles.get(payload.role_name)
    if not role:
        raise AppError(
            code="INVALID_ROLE",
            message=f"Unknown role '{payload.role_name}'",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    if db.scalar(select(User).where(User.email == payload.email)):
        raise AppError(
            code="EMAIL_EXISTS",
            message="A user with this email already exists",
            status_code=status.HTTP_409_CONFLICT,
        )

    user = User(
        organization_id=actor.organization_id,
        role_id=role.id,
        email=payload.email,
        full_name=payload.full_name,
        password_hash=hash_password(payload.password),
    )
    db.add(user)
    db.flush()

    record_audit_log(
        db=db,
        organization_id=actor.organization_id,
        user_id=actor.id,
        action="users.create",
        resource_type="user",
        resource_id=str(user.id),
        details={"email": user.email, "role": role.name},
        ip_address=ip_address,
    )
    db.commit()

    return db.scalar(
        select(User)
        .options(joinedload(User.role), joinedload(User.organization))
        .where(User.id == user.id)
    )


def update_org_user(
    db: Session, actor: User, target_user_id: UUID, payload: UserUpdateRequest
) -> User:
    target = db.scalar(
        select(User)
        .options(joinedload(User.role), joinedload(User.organization))
        .where(User.id == target_user_id, User.organization_id == actor.organization_id)
    )
    if not target:
        raise AppError(
            code="USER_NOT_FOUND",
            message="User not found in your organization",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    if payload.full_name is not None:
        target.full_name = payload.full_name
    if payload.is_active is not None:
        target.is_active = payload.is_active
    if payload.role_name is not None:
        roles = ensure_default_roles(db)
        if payload.role_name not in roles:
            raise AppError(
                code="INVALID_ROLE",
                message=f"Unknown role '{payload.role_name}'",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        target.role_id = roles[payload.role_name].id

    db.commit()
    db.refresh(target)
    return db.scalar(
        select(User)
        .options(joinedload(User.role), joinedload(User.organization))
        .where(User.id == target.id)
    )


def _issue_tokens(user: User) -> TokenResponse:
    role_name = user.role.name if user.role else "viewer"
    return TokenResponse(
        access_token=create_access_token(user.id, user.organization_id, role_name),
        refresh_token=create_refresh_token(user.id, user.organization_id, role_name),
        user=UserResponse.model_validate(user),
    )
