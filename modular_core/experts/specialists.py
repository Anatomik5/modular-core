"""Optional deterministic providers. Call install(app.hub) before handling requests."""

from ..core.exchange import Hub
from . import intervals, percentages, units


def install(hub: Hub) -> None:
    extra = Hub()
    extra.mount("units", units.solve)
    extra.mount("percentages", percentages.solve)
    extra.mount("intervals", intervals.solve)
    hub.extend(extra)
