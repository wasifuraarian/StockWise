"""View serializer for the Supply Chain Dashboard (MVC: View)."""


def render_supply_chain(
    *,
    period: dict,
    kpis: dict,
    stock_by_location: list[dict],
    delivery_times: dict,
    best_sellers: list[dict],
    slow_movers: list[dict],
    suppliers: list[dict],
) -> dict:
    return {
        "period": period,
        "kpis": kpis,
        "stock_by_location": stock_by_location,
        "delivery_times": delivery_times,
        "best_sellers": best_sellers,
        "slow_movers": slow_movers,
        "suppliers": suppliers,
    }
