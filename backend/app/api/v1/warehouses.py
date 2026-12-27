from uuid import UUID
from fastapi import APIRouter, Depends, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import PaginationParams, get_current_user, require_roles
from app.core.database import get_db
from app.core.exceptions import AppError
from app.models.auth import User
from app.models.logistics import Warehouse
from app.schemas.common import PaginatedResponse
from app.schemas.logistics import WarehouseCreateRequest, WarehouseResponse, WarehouseUpdateRequest

router = APIRouter(prefix="/warehouses", tags=["Warehouses"])


@router.get("", response_model=PaginatedResponse[WarehouseResponse])
def list_warehouses(
    pagination: PaginationParams = Depends(),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PaginatedResponse[WarehouseResponse]:
    q = select(Warehouse).where(Warehouse.organization_id == current_user.organization_id)
    total = db.scalar(select(func.count()).select_from(q.subquery())) or 0
    items = db.scalars(
        q.order_by(Warehouse.name).offset(pagination.offset).limit(pagination.page_size)
    ).all()
    return PaginatedResponse(
        items=[WarehouseResponse.model_validate(w) for w in items],
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
    )


@router.post("", response_model=WarehouseResponse, status_code=201)
def create_warehouse(
    payload: WarehouseCreateRequest,
    current_user: User = Depends(require_roles("admin", "commander", "logistics_officer")),
    db: Session = Depends(get_db),
) -> WarehouseResponse:
    wh = Warehouse(organization_id=current_user.organization_id, **payload.model_dump())
    db.add(wh)
    db.commit()
    db.refresh(wh)
    return WarehouseResponse.model_validate(wh)


@router.patch("/{warehouse_id}", response_model=WarehouseResponse)
def update_warehouse(
    warehouse_id: UUID,
    payload: WarehouseUpdateRequest,
    current_user: User = Depends(require_roles("admin", "commander", "logistics_officer")),
    db: Session = Depends(get_db),
) -> WarehouseResponse:
    wh = db.scalar(
        select(Warehouse).where(
            Warehouse.id == warehouse_id, Warehouse.organization_id == current_user.organization_id
        )
    )
    if not wh:
        raise AppError(
            code="WAREHOUSE_NOT_FOUND",
            message="Warehouse not found",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    for key, val in payload.model_dump(exclude_none=True).items():
        setattr(wh, key, val)
    db.commit()
    db.refresh(wh)
    return WarehouseResponse.model_validate(wh)
