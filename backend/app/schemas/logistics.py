from datetime import datetime
from typing import Literal
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field


class WarehouseCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    code: str = Field(min_length=2, max_length=50)
    capacity_tons: float = Field(gt=0, default=500.0)
    status: Literal["operational", "limited", "closed"] = "operational"
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)
    address: str = ""
    contact_name: str = ""
    contact_phone: str = ""
    is_verified: bool = True
    is_sample: bool = False


class WarehouseUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=200)
    capacity_tons: float | None = Field(default=None, gt=0)
    status: Literal["operational", "limited", "closed"] | None = None
    address: str | None = None
    lat: float | None = Field(default=None, ge=-90, le=90)
    lon: float | None = Field(default=None, ge=-180, le=180)
    contact_name: str | None = None
    contact_phone: str | None = None
    is_verified: bool | None = None


class WarehouseResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    name: str
    code: str
    capacity_tons: float
    status: str
    lat: float
    lon: float
    address: str
    contact_name: str
    contact_phone: str
    is_verified: bool
    is_sample: bool
    created_at: datetime


class CommodityCreateRequest(BaseModel):
    code: str = Field(min_length=2, max_length=50)
    name: str = Field(min_length=2, max_length=150)
    category: Literal["water", "food_kit", "medicine", "medical_supply", "shelter", "other"]
    unit: str = Field(min_length=1, max_length=32)
    weight_kg_per_unit: float = Field(gt=0, default=1.0)
    volume_m3_per_unit: float = Field(gt=0, default=0.01)
    is_critical: bool = True


class CommodityResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    code: str
    name: str
    category: str
    unit: str
    weight_kg_per_unit: float
    volume_m3_per_unit: float
    is_critical: bool


class InventoryTransactionCreateRequest(BaseModel):
    warehouse_id: UUID
    commodity_id: UUID
    tx_type: Literal["inbound", "outbound", "reserve", "release", "adjustment"]
    quantity: int = Field(gt=0)
    reference_type: str = Field(default="manual", max_length=64)
    reference_id: str | None = Field(default=None, max_length=100)
    notes: str = ""


class InventoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    warehouse_id: UUID
    commodity_id: UUID
    quantity_available: int
    quantity_reserved: int
    reorder_threshold: int
    warehouse: WarehouseResponse | None = None
    commodity: CommodityResponse | None = None


class InventoryTransactionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    inventory_id: UUID
    tx_type: str
    quantity_delta: int
    balance_after: int
    reference_type: str
    reference_id: str | None
    performed_by: UUID | None
    notes: str
    created_at: datetime


class VehicleCreateRequest(BaseModel):
    warehouse_id: UUID | None = None
    registration_no: str = Field(min_length=3, max_length=64)
    vehicle_type: Literal["truck", "pickup", "ambulance", "boat", "helicopter", "van"]
    capacity_kg: float = Field(gt=0, default=5000.0)
    capacity_m3: float = Field(gt=0, default=20.0)
    status: Literal["available", "dispatched", "maintenance", "unavailable"] = "available"
    current_lat: float | None = Field(default=None, ge=-90, le=90)
    current_lon: float | None = Field(default=None, ge=-180, le=180)


class VehicleUpdateRequest(BaseModel):
    warehouse_id: UUID | None = None
    status: Literal["available", "dispatched", "maintenance", "unavailable"] | None = None
    capacity_kg: float | None = Field(default=None, gt=0)
    capacity_m3: float | None = Field(default=None, gt=0)
    current_lat: float | None = Field(default=None, ge=-90, le=90)
    current_lon: float | None = Field(default=None, ge=-180, le=180)


class VehicleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    warehouse_id: UUID | None
    registration_no: str
    vehicle_type: str
    capacity_kg: float
    capacity_m3: float
    status: str
    current_lat: float | None
    current_lon: float | None
    created_at: datetime
