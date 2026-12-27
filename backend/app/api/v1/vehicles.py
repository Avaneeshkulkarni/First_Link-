from uuid import UUID
from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.core.database import get_db
from app.core.exceptions import AppError
from app.models.auth import User
from app.models.logistics import Vehicle
from app.schemas.logistics import VehicleCreateRequest, VehicleResponse, VehicleUpdateRequest

router = APIRouter(prefix="/vehicles", tags=["Vehicles"])


@router.get("", response_model=list[VehicleResponse])
def list_vehicles(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[VehicleResponse]:
    items = db.scalars(
        select(Vehicle)
        .where(Vehicle.organization_id == current_user.organization_id)
        .order_by(Vehicle.registration_no)
    ).all()
    return [VehicleResponse.model_validate(v) for v in items]


@router.post("", response_model=VehicleResponse, status_code=201)
def create_vehicle(
    payload: VehicleCreateRequest,
    current_user: User = Depends(require_roles("admin", "commander", "logistics_officer")),
    db: Session = Depends(get_db),
) -> VehicleResponse:
    if db.scalar(select(Vehicle).where(Vehicle.registration_no == payload.registration_no)):
        raise AppError(
            code="VEHICLE_EXISTS",
            message="A vehicle with this registration number already exists",
            status_code=status.HTTP_409_CONFLICT,
        )
    v = Vehicle(organization_id=current_user.organization_id, **payload.model_dump())
    db.add(v)
    db.commit()
    db.refresh(v)
    return VehicleResponse.model_validate(v)


@router.patch("/{vehicle_id}", response_model=VehicleResponse)
def update_vehicle(
    vehicle_id: UUID,
    payload: VehicleUpdateRequest,
    current_user: User = Depends(require_roles("admin", "commander", "logistics_officer", "field_responder")),
    db: Session = Depends(get_db),
) -> VehicleResponse:
    v = db.scalar(
        select(Vehicle).where(
            Vehicle.id == vehicle_id, Vehicle.organization_id == current_user.organization_id
        )
    )
    if not v:
        raise AppError(
            code="VEHICLE_NOT_FOUND",
            message="Vehicle not found",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    for key, val in payload.model_dump(exclude_none=True).items():
        setattr(v, key, val)
    db.commit()
    db.refresh(v)
    return VehicleResponse.model_validate(v)
