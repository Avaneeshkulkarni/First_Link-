from dataclasses import asdict
from fastapi import APIRouter, Depends, status

from app.api.deps import get_current_user
from app.core.exceptions import AppError
from app.disaster_modules.registry import registry
from app.models.auth import User

router = APIRouter(prefix="/disaster-modules", tags=["Disaster Modules"])


@router.get("")
def list_disaster_modules(_: User = Depends(get_current_user)) -> list[dict]:
    return [asdict(m.get_capability()) for m in registry.list_all()]


@router.get("/{disaster_type}")
def get_disaster_module(disaster_type: str, _: User = Depends(get_current_user)) -> dict:
    mod = registry.get(disaster_type)
    if not mod:
        raise AppError(
            code="MODULE_NOT_FOUND",
            message=f"Disaster module '{disaster_type}' is not registered",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    return asdict(mod.get_capability())
