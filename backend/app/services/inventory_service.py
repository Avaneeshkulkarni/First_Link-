from fastapi import status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.exceptions import AppError
from app.models.auth import User
from app.models.logistics import Commodity, Inventory, InventoryTransaction, Warehouse
from app.schemas.logistics import InventoryTransactionCreateRequest
from app.services.auth_service import record_audit_log


def apply_inventory_transaction(
    db: Session,
    actor: User,
    payload: InventoryTransactionCreateRequest,
) -> tuple[Inventory, InventoryTransaction]:
    warehouse = db.scalar(
        select(Warehouse).where(
            Warehouse.id == payload.warehouse_id,
            Warehouse.organization_id == actor.organization_id,
        )
    )
    if not warehouse:
        raise AppError(
            code="WAREHOUSE_NOT_FOUND",
            message="Warehouse not found in your organization",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    commodity = db.scalar(select(Commodity).where(Commodity.id == payload.commodity_id))
    if not commodity:
        raise AppError(
            code="COMMODITY_NOT_FOUND",
            message="Commodity not found",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    inv = db.scalar(
        select(Inventory)
        .where(
            Inventory.warehouse_id == payload.warehouse_id,
            Inventory.commodity_id == payload.commodity_id,
        )
        .with_for_update()
    )
    if not inv:
        inv = Inventory(
            warehouse_id=payload.warehouse_id,
            commodity_id=payload.commodity_id,
            quantity_available=0,
            quantity_reserved=0,
        )
        db.add(inv)
        db.flush()

    qty = payload.quantity
    delta = 0

    if payload.tx_type == "inbound":
        inv.quantity_available += qty
        delta = qty
    elif payload.tx_type == "outbound":
        if inv.quantity_available < qty:
            raise AppError(
                code="INSUFFICIENT_INVENTORY",
                message=f"Insufficient available stock ({inv.quantity_available} < {qty})",
                status_code=status.HTTP_400_BAD_REQUEST,
                details={
                    "available": inv.quantity_available,
                    "requested": qty,
                    "commodity_code": commodity.code,
                },
            )
        inv.quantity_available -= qty
        delta = -qty
    elif payload.tx_type == "reserve":
        if inv.quantity_available < qty:
            raise AppError(
                code="INSUFFICIENT_INVENTORY",
                message=f"Cannot reserve {qty} units; only {inv.quantity_available} available",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        inv.quantity_available -= qty
        inv.quantity_reserved += qty
        delta = -qty
    elif payload.tx_type == "release":
        if inv.quantity_reserved < qty:
            raise AppError(
                code="INSUFFICIENT_RESERVED_INVENTORY",
                message=f"Cannot release {qty} units; only {inv.quantity_reserved} reserved",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        inv.quantity_reserved -= qty
        inv.quantity_available += qty
        delta = qty
    elif payload.tx_type == "adjustment":
        inv.quantity_available += qty
        delta = qty

    tx = InventoryTransaction(
        inventory_id=inv.id,
        tx_type=payload.tx_type,
        quantity_delta=delta,
        balance_after=inv.quantity_available,
        reference_type=payload.reference_type,
        reference_id=payload.reference_id,
        performed_by=actor.id,
        notes=payload.notes,
    )
    db.add(tx)
    record_audit_log(
        db=db,
        organization_id=actor.organization_id,
        user_id=actor.id,
        action=f"inventory.{payload.tx_type}",
        resource_type="inventory",
        resource_id=str(inv.id),
        details={"commodity": commodity.code, "quantity": qty, "balance_after": inv.quantity_available},
    )
    db.commit()

    hydrated = db.scalar(
        select(Inventory)
        .options(joinedload(Inventory.warehouse), joinedload(Inventory.commodity))
        .where(Inventory.id == inv.id)
    )
    db.refresh(tx)
    return hydrated, tx
