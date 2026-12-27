from uuid import UUID
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user, require_roles
from app.core.database import get_db
from app.core.exceptions import AppError
from app.models.auth import User
from app.models.logistics import Commodity, Inventory, InventoryTransaction, Warehouse
from app.schemas.logistics import (
    CommodityCreateRequest,
    CommodityResponse,
    InventoryResponse,
    InventoryTransactionCreateRequest,
    InventoryTransactionResponse,
)
from app.services.inventory_service import apply_inventory_transaction

router = APIRouter(prefix="/inventory", tags=["Inventory & Commodities"])


@router.get("/commodities", response_model=list[CommodityResponse])
def list_commodities(
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[CommodityResponse]:
    items = db.scalars(select(Commodity).order_by(Commodity.name)).all()
    return [CommodityResponse.model_validate(c) for c in items]


@router.post("/commodities", response_model=CommodityResponse, status_code=201)
def create_commodity(
    payload: CommodityCreateRequest,
    _: User = Depends(require_roles("admin", "logistics_officer")),
    db: Session = Depends(get_db),
) -> CommodityResponse:
    if db.scalar(select(Commodity).where(Commodity.code == payload.code)):
        raise AppError(
            code="COMMODITY_EXISTS",
            message=f"Commodity code '{payload.code}' already exists",
            status_code=status.HTTP_409_CONFLICT,
        )
    c = Commodity(**payload.model_dump())
    db.add(c)
    db.commit()
    db.refresh(c)
    return CommodityResponse.model_validate(c)


@router.get("", response_model=list[InventoryResponse])
def list_inventory(
    warehouse_id: UUID | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[InventoryResponse]:
    q = (
        select(Inventory)
        .join(Warehouse)
        .options(joinedload(Inventory.warehouse), joinedload(Inventory.commodity))
        .where(Warehouse.organization_id == current_user.organization_id)
    )
    if warehouse_id:
        q = q.where(Inventory.warehouse_id == warehouse_id)
    items = db.scalars(q).all()
    return [InventoryResponse.model_validate(i) for i in items]


@router.post("/transactions", response_model=InventoryTransactionResponse, status_code=201)
def create_inventory_transaction(
    payload: InventoryTransactionCreateRequest,
    current_user: User = Depends(require_roles("admin", "commander", "logistics_officer")),
    db: Session = Depends(get_db),
) -> InventoryTransactionResponse:
    _, tx = apply_inventory_transaction(db, current_user, payload)
    return InventoryTransactionResponse.model_validate(tx)


@router.get("/transactions", response_model=list[InventoryTransactionResponse])
def list_inventory_transactions(
    warehouse_id: UUID | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[InventoryTransactionResponse]:
    q = (
        select(InventoryTransaction)
        .join(Inventory)
        .join(Warehouse)
        .where(Warehouse.organization_id == current_user.organization_id)
    )
    if warehouse_id:
        q = q.where(Inventory.warehouse_id == warehouse_id)
    txs = db.scalars(q.order_by(InventoryTransaction.created_at.desc()).limit(100)).all()
    return [InventoryTransactionResponse.model_validate(t) for t in txs]
