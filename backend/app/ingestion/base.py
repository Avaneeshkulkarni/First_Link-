from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
import httpx
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from app.models.incident import Incident


@dataclass
class RawObservationRecord:
    metric_name: str
    metric_value: float
    unit: str
    observed_at: datetime
    data_origin: str  # "live" | "delayed" | "simulated" | "historical"
    observation_layer: str = "observed"
    confidence: float = 0.85
    geographic_coverage: str = ""
    geom_geojson: dict | None = None
    raw_payload: dict = field(default_factory=dict)


@dataclass
class ConnectorResult:
    source_name: str
    status: str  # "active" | "auth_required" | "unconfigured" | "unavailable" | "error"
    observations: list[RawObservationRecord] = field(default_factory=list)
    road_segments: list[dict] = field(default_factory=list)
    shelters: list[dict] = field(default_factory=list)
    error_message: str | None = None


class RateLimitOrTransientError(Exception):
    pass


class BaseConnector(ABC):
    source_name: str
    refresh_interval_minutes: int = 60
    timeout_seconds: float = 12.0

    @abstractmethod
    def fetch(self, incident: Incident) -> ConnectorResult:
        ...

    @retry(
        retry=retry_if_exception_type((httpx.TimeoutException, httpx.NetworkError, RateLimitOrTransientError)),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=6),
        reraise=True,
    )
    def _request(self, method: str, url: str, **kwargs) -> httpx.Response:
        kwargs.setdefault("timeout", self.timeout_seconds)
        resp = httpx.request(method, url, **kwargs)
        if resp.status_code in (429, 502, 503, 504):
            raise RateLimitOrTransientError(f"HTTP {resp.status_code} from {url}")
        resp.raise_for_status()
        return resp
