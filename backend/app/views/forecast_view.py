"""View serializers for Demand Forecasting & Reorder Suggestions (MVC: View)."""


def render_forecast_response(
    *,
    location: dict | None,
    parameters: dict,
    summary: dict,
    items: list[dict],
) -> dict:
    return {
        "location": location,
        "parameters": parameters,
        "summary": summary,
        "items": items,
    }
