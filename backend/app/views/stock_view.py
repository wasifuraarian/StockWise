"""Stock count view.

MVC role: View. Renders the stock data the controller passes in.
"""

from app.models.location import Location
from app.models.stock import StockCount
from app.schemas.stock import (
    LocationOut,
    StockCountBatchOut,
    StockCountOut,
    StockLevelOut,
    StockSummary,
)
from app.views import bind


def render_count(record: StockCount) -> dict:
    return bind(StockCountOut, record)


def render_counts(records: list[StockCount]) -> list[dict]:
    return [render_count(record) for record in records]


def render_batch(records: list[StockCount]) -> dict:
    return StockCountBatchOut(
        recorded=[StockCountOut.model_validate(record) for record in records],
        pending=sum(1 for record in records if record.status == "PENDING"),
        matched=sum(1 for record in records if record.status == "MATCHED"),
    ).model_dump(mode="json")


def render_locations(locations: list[Location]) -> list[dict]:
    return [bind(LocationOut, location) for location in locations]


def render_levels(levels: list[dict]) -> list[dict]:
    return [bind(StockLevelOut, level) for level in levels]


def render_summary(summary: dict) -> dict:
    return bind(StockSummary, summary)
