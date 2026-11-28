"""Stock count view.

MVC role: View. Renders the stock data the controller passes in.
"""

from app.models.stock import StockCount
from app.schemas.stock import StockCountOut, StockSummary
from app.views import bind


def render_count(record: StockCount) -> dict:
    return bind(StockCountOut, record)


def render_counts(records: list[StockCount]) -> list[dict]:
    return [render_count(record) for record in records]


def render_summary(summary: dict) -> dict:
    return bind(StockSummary, summary)
