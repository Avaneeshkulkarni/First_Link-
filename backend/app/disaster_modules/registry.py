from app.disaster_modules.base import BaseDisasterModule, DataSourceSpec, ModuleCapability


class FloodModule(BaseDisasterModule):
    disaster_type = "flood"
    display_name = "Floods (Maharashtra)"
    version = "0.1.0"
    status = "active"

    def get_capability(self) -> ModuleCapability:
        return ModuleCapability(
            disaster_type=self.disaster_type,
            display_name=self.display_name,
            version=self.version,
            status=self.status,
            supported_capabilities=[
                "rainfall_ingestion",
                "river_gauge_tracking",
                "flood_extent_overlay",
                "road_inundation_routing",
                "demand_forecasting",
            ],
            data_sources=[
                DataSourceSpec(
                    name="OpenStreetMap",
                    dataset="Maharashtra Road Network, Bridges, Shelters",
                    url="https://overpass-api.de/api/interpreter",
                    update_frequency="continuous",
                    geographic_coverage="Maharashtra, India",
                    license="ODbL",
                ),
                DataSourceSpec(
                    name="WorldPop",
                    dataset="India 100m Population Raster",
                    url="https://hub.worldpop.org/rest/data/pop/wpgp",
                    update_frequency="annual",
                    geographic_coverage="India",
                    license="CC-BY-4.0",
                ),
                DataSourceSpec(
                    name="NASA GPM IMERG",
                    dataset="Half-hourly Global Precipitation",
                    url="https://gpm.nasa.gov/data/imerg",
                    update_frequency="30-min / daily",
                    geographic_coverage="Global",
                    license="NASA Open Data",
                    auth_required=True,
                ),
                DataSourceSpec(
                    name="Copernicus GFM / EMS",
                    dataset="Global Flood Monitoring & Rapid Mapping",
                    url="https://emergency.copernicus.eu/",
                    update_frequency="event-driven",
                    geographic_coverage="Global",
                    license="Copernicus Open",
                    auth_required=True,
                ),
                DataSourceSpec(
                    name="IMD",
                    dataset="District Rainfall Warnings",
                    url="https://mausam.imd.gov.in/",
                    update_frequency="3-hourly",
                    geographic_coverage="India",
                    license="Public Portal",
                ),
                DataSourceSpec(
                    name="CWC",
                    dataset="River Gauge Water Levels",
                    url="https://ffs.india-water.gov.in/",
                    update_frequency="hourly",
                    geographic_coverage="India River Basins",
                    license="Public Portal",
                ),
            ],
        )

    def get_demand_modifiers(self, severity: str) -> dict[str, float]:
        multipliers = {
            "low": 0.6,
            "moderate": 1.0,
            "high": 1.35,
            "critical": 1.75,
        }
        base = multipliers.get(severity, 1.0)
        return {
            "water": base * 1.2,
            "food_kit": base * 1.0,
            "medicine": base * 1.15,
            "medical_supply": base * 1.1,
            "shelter": base * 1.25,
        }


class PlannedDisasterStub(BaseDisasterModule):
    def __init__(self, disaster_type: str, display_name: str) -> None:
        self.disaster_type = disaster_type
        self.display_name = display_name
        self.version = "0.0.1-stub"
        self.status = "planned"

    def get_capability(self) -> ModuleCapability:
        return ModuleCapability(
            disaster_type=self.disaster_type,
            display_name=self.display_name,
            version=self.version,
            status=self.status,
            supported_capabilities=[],
            data_sources=[],
        )

    def get_demand_modifiers(self, severity: str) -> dict[str, float]:
        return {"water": 1.0, "food_kit": 1.0, "medicine": 1.0, "medical_supply": 1.0, "shelter": 1.0}


class DisasterModuleRegistry:
    def __init__(self) -> None:
        self._modules: dict[str, BaseDisasterModule] = {}

    def register(self, module: BaseDisasterModule) -> None:
        self._modules[module.disaster_type] = module

    def get(self, disaster_type: str) -> BaseDisasterModule | None:
        return self._modules.get(disaster_type)

    def list_all(self) -> list[BaseDisasterModule]:
        return list(self._modules.values())


registry = DisasterModuleRegistry()
registry.register(FloodModule())
registry.register(PlannedDisasterStub("cyclone", "Cyclones"))
registry.register(PlannedDisasterStub("earthquake", "Earthquakes"))
registry.register(PlannedDisasterStub("wildfire", "Wildfires"))
