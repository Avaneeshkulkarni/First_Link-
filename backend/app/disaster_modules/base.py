from abc import ABC, abstractmethod
from dataclasses import dataclass, field


@dataclass(frozen=True)
class DataSourceSpec:
    name: str
    dataset: str
    url: str
    update_frequency: str
    geographic_coverage: str
    license: str
    auth_required: bool = False


@dataclass(frozen=True)
class ModuleCapability:
    disaster_type: str
    display_name: str
    version: str
    status: str  # "active" | "planned"
    supported_capabilities: list[str] = field(default_factory=list)
    data_sources: list[DataSourceSpec] = field(default_factory=list)


class BaseDisasterModule(ABC):
    """Contract that every disaster module (Flood, Cyclone, Earthquake, Wildfire) implements."""

    disaster_type: str
    display_name: str
    version: str
    status: str

    @abstractmethod
    def get_capability(self) -> ModuleCapability:
        ...

    @abstractmethod
    def get_demand_modifiers(self, severity: str) -> dict[str, float]:
        ...
