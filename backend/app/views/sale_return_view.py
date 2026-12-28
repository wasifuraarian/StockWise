"""View serializers and return receipt builders (MVC: View) - Feature 4."""

from decimal import Decimal
import html

from app.core.config import settings
from app.models.sale_return import SaleReturn, SaleReturnItem


def _num(val: Decimal | float | int | None) -> float:
    return float(round(Decimal(str(val or 0)), 2))


def _fmt(val: Decimal | float | int | None, symbol: str = "৳") -> str:
    amount = Decimal(str(val or 0)).quantize(Decimal("0.01"))
    return f"{symbol}{amount:,.2f}"


def render_return_item(item: SaleReturnItem) -> dict:
    return {
        "id": item.id,
        "sale_item_id": item.sale_item_id,
        "product_id": item.product_id,
        "product_name": item.product_name,
        "sku": item.sku,
        "unit_symbol": item.unit_symbol,
        "quantity": item.quantity,
        "line_refund": _num(item.line_refund),
    }


def render_return(sale_return: SaleReturn) -> dict:
    return {
        "id": sale_return.id,
        "return_number": sale_return.return_number,
        "sale_id": sale_return.sale_id,
        "invoice_number": sale_return.invoice_number,
        "customer_name": sale_return.customer_name,
        "location_id": sale_return.location_id,
        "location_name": sale_return.location_name,
        "processed_by_name": sale_return.processed_by_name,
        "refund_method": sale_return.refund_method,
        "refund_amount": _num(sale_return.refund_amount),
        "reason": sale_return.reason,
        "notes": sale_return.notes,
        "total_units": sale_return.total_units,
        "created_at": sale_return.created_at.isoformat() if sale_return.created_at else None,
        "items": [render_return_item(i) for i in sale_return.items],
        "currency_symbol": settings.currency_symbol or "৳",
    }


def render_returns(returns: list[SaleReturn]) -> list[dict]:
    return [render_return(r) for r in returns]


def render_return_html(sale_return: SaleReturn) -> str:
    """Printable return / refund slip (opened in a new window by the page)."""
    symbol = settings.currency_symbol or "৳"
    esc = html.escape
    created = sale_return.created_at.strftime("%Y-%m-%d %H:%M") if sale_return.created_at else ""
    rows = "".join(
        "<tr>"
        f"<td style='padding:6px 0;border-bottom:1px dashed #d1d5db'>{esc(i.product_name)}"
        f"<br><small style='color:#6b7280'>{esc(i.sku)} · {i.quantity} returned</small></td>"
        "<td style='padding:6px 0;border-bottom:1px dashed #d1d5db;text-align:right;"
        f"vertical-align:top;white-space:nowrap'>{esc(_fmt(i.line_refund, symbol))}</td></tr>"
        for i in sale_return.items
    )
    phone = f"<div>{esc(settings.shop_phone)}</div>" if settings.shop_phone else ""
    customer = (
        f"<div><strong>Customer:</strong> {esc(sale_return.customer_name)}</div>"
        if sale_return.customer_name
        else ""
    )
    notes = f"<div><strong>Note:</strong> {esc(sale_return.notes)}</div>" if sale_return.notes else ""
    return (
        "<!doctype html><html><head><meta charset='utf-8'>"
        f"<title>Return {esc(sale_return.return_number)}</title></head>"
        "<body style='font-family:-apple-system,Segoe UI,Roboto,Arial,sans-serif;"
        "background:#f8fafc;color:#111827;padding:24px'>"
        "<div style='max-width:380px;margin:0 auto;background:#fff;padding:20px;"
        "border:1px solid #e5e7eb;border-radius:8px'>"
        "<div style='text-align:center;margin-bottom:12px'>"
        f"<div style='font-size:18px;font-weight:700'>{esc(settings.shop_name)}</div>"
        f"<div style='font-size:13px;color:#4b5563'>{esc(sale_return.location_name)}</div>"
        f"<div style='font-size:12px;color:#6b7280'>{esc(settings.shop_address)}</div>{phone}</div>"
        "<div style='background:#fef3c7;color:#92400e;padding:6px;text-align:center;"
        "font-weight:700;margin:8px 0;border-radius:4px'>RETURN / REFUND SLIP</div>"
        "<div style='font-size:12px;border-top:1px solid #e5e7eb;border-bottom:1px solid #e5e7eb;"
        "padding:8px 0;margin-bottom:10px'>"
        f"<div><strong>Return:</strong> {esc(sale_return.return_number)}</div>"
        f"<div><strong>Original invoice:</strong> {esc(sale_return.invoice_number)}</div>"
        f"<div><strong>Date:</strong> {esc(created)}</div>"
        f"<div><strong>Processed by:</strong> {esc(sale_return.processed_by_name)}</div>"
        f"{customer}"
        f"<div><strong>Reason:</strong> {esc(sale_return.reason)}</div>{notes}</div>"
        f"<table style='width:100%;border-collapse:collapse;font-size:13px'>{rows}</table>"
        "<div style='display:flex;justify-content:space-between;font-size:16px;font-weight:700;"
        "border-top:1px solid #111827;margin-top:10px;padding-top:6px'>"
        f"<span>Refund ({esc(sale_return.refund_method)})</span>"
        f"<span>{esc(_fmt(sale_return.refund_amount, symbol))}</span></div>"
        "<div style='text-align:center;font-size:12px;color:#6b7280;margin-top:14px'>"
        "Returned items have been added back to stock.</div></div></body></html>"
    )
