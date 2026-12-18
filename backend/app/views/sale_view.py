"""View serializers and receipt builders for POS Billing (MVC: View)."""

from decimal import Decimal
import html

from app.core.config import settings
from app.models.sale import Sale, SaleItem, SalePayment


def _num(val: Decimal | float | int | None) -> float:
    return float(round(Decimal(str(val or 0)), 2))


def _fmt_taka(val: Decimal | float | int | None, symbol: str = "৳") -> str:
    amount = Decimal(str(val or 0)).quantize(Decimal("0.01"))
    return f"{symbol}{amount:,.2f}"


def render_item(item: SaleItem) -> dict:
    return {
        "id": item.id,
        "product_id": item.product_id,
        "product_name": item.product_name,
        "sku": item.sku,
        "unit_symbol": item.unit_symbol,
        "quantity": item.quantity,
        "unit_price": _num(item.unit_price),
        "cost_price": _num(item.cost_price),
        "line_discount": _num(item.line_discount),
        "line_total": _num(item.line_total),
    }


def render_payment(payment: SalePayment) -> dict:
    return {
        "id": payment.id,
        "method": payment.method,
        "amount": _num(payment.amount),
        "reference": payment.reference,
    }


def render_sale(
    sale: Sale,
    *,
    email_error: str | None = None,
) -> dict:
    data = {
        "id": sale.id,
        "invoice_number": sale.invoice_number,
        "location_id": sale.location_id,
        "location_name": sale.location_name,
        "cashier_user_id": sale.cashier_user_id,
        "cashier_name": sale.cashier_name,
        "customer_name": sale.customer_name,
        "customer_phone": sale.customer_phone,
        "customer_email": sale.customer_email,
        "status": sale.status,
        "subtotal": _num(sale.subtotal),
        "discount_type": sale.discount_type,
        "discount_value": _num(sale.discount_value),
        "discount_amount": _num(sale.discount_amount),
        "taxable_amount": _num(sale.taxable_amount),
        "vat_rate": _num(sale.vat_rate),
        "vat_amount": _num(sale.vat_amount),
        "total_amount": _num(sale.total_amount),
        "amount_paid": _num(sale.amount_paid),
        "change_due": _num(sale.change_due),
        "total_items": sale.total_items,
        "payment_summary": sale.payment_summary,
        "notes": sale.notes,
        "email_status": sale.email_status,
        "email_sent_at": sale.email_sent_at.isoformat() if sale.email_sent_at else None,
        "void_reason": sale.void_reason,
        "voided_by": sale.voided_by,
        "voided_at": sale.voided_at.isoformat() if sale.voided_at else None,
        "created_at": sale.created_at.isoformat() if sale.created_at else None,
        "items": [render_item(i) for i in sale.items],
        "payments": [render_payment(p) for p in sale.payments],
        "currency_symbol": settings.currency_symbol or "৳",
    }
    if email_error:
        data["email_error"] = email_error
    return data


def render_sales(sales: list[Sale]) -> list[dict]:
    return [render_sale(s) for s in sales]


def render_receipt(sale: Sale) -> dict:
    symbol = settings.currency_symbol or "৳"
    return {
        "shop": {
            "name": settings.shop_name,
            "branch": sale.location_name,
            "address": settings.shop_address,
            "phone": settings.shop_phone,
        },
        "currency_symbol": symbol,
        "sale": render_sale(sale),
    }


def render_receipt_text(sale: Sale) -> str:
    symbol = settings.currency_symbol or "৳"
    created = sale.created_at.strftime("%Y-%m-%d %H:%M") if sale.created_at else ""
    lines = [
        f"{settings.shop_name} - {sale.location_name}",
        settings.shop_address,
    ]
    if settings.shop_phone:
        lines.append(f"Phone: {settings.shop_phone}")
    lines.extend([
        "-" * 42,
        f"Invoice: {sale.invoice_number}",
        f"Date:    {created}",
        f"Cashier: {sale.cashier_name}",
    ])
    if sale.customer_name:
        lines.append(f"Customer: {sale.customer_name}")
    if sale.status == "VOIDED":
        lines.append("*** VOIDED RECEIPT ***")
    lines.append("-" * 42)
    for item in sale.items:
        lines.append(f"{item.product_name} ({item.sku})")
        lines.append(
            f"  {item.quantity} x {_fmt_taka(item.unit_price, symbol)}"
            + (f" - disc {_fmt_taka(item.line_discount, symbol)}" if item.line_discount else "")
            + f" = {_fmt_taka(item.line_total, symbol)}"
        )
    lines.append("-" * 42)
    lines.append(f"Subtotal:        {_fmt_taka(sale.subtotal, symbol)}")
    if Decimal(str(sale.discount_amount)) > 0:
        lines.append(f"Discount:       -{_fmt_taka(sale.discount_amount, symbol)}")
    if Decimal(str(sale.vat_amount)) > 0 or Decimal(str(sale.vat_rate)) > 0:
        lines.append(f"VAT ({_num(sale.vat_rate)}%):      {_fmt_taka(sale.vat_amount, symbol)}")
    lines.append(f"TOTAL:           {_fmt_taka(sale.total_amount, symbol)}")
    lines.append("-" * 42)
    for p in sale.payments:
        ref = f" ({p.reference})" if p.reference else ""
        lines.append(f"Paid {p.method}{ref}: {_fmt_taka(p.amount, symbol)}")
    if Decimal(str(sale.change_due)) > 0:
        lines.append(f"Change Due:      {_fmt_taka(sale.change_due, symbol)}")
    lines.append("-" * 42)
    lines.append("Thank you for shopping with us!")
    return "\n".join(lines)


def render_receipt_html(sale: Sale) -> str:
    symbol = settings.currency_symbol or "৳"
    esc = html.escape
    created = sale.created_at.strftime("%Y-%m-%d %H:%M") if sale.created_at else ""
    rows = []
    for item in sale.items:
        disc = f"<br><small>Discount: -{esc(_fmt_taka(item.line_discount, symbol))}</small>" if item.line_discount else ""
        rows.append(
            f"<tr>"
            f"<td style='padding:6px 0;border-bottom:1px dashed #d1d5db'>{esc(item.product_name)}"
            f"<br><small style='color:#6b7280'>{esc(item.sku)} · {item.quantity} × {esc(_fmt_taka(item.unit_price, symbol))}</small>{disc}</td>"
            f"<td style='padding:6px 0;border-bottom:1px dashed #d1d5db;text-align:right;vertical-align:top;white-space:nowrap'>"
            f"{esc(_fmt_taka(item.line_total, symbol))}</td>"
            f"</tr>"
        )
    payments = "".join(
        f"<div style='display:flex;justify-content:space-between;font-size:13px;padding:2px 0'>"
        f"<span>{esc(p.method)}{(' (' + esc(p.reference) + ')') if p.reference else ''}</span>"
        f"<span>{esc(_fmt_taka(p.amount, symbol))}</span></div>"
        for p in sale.payments
    )
    void_banner = (
        "<div style='background:#fee2e2;color:#991b1b;padding:6px;text-align:center;"
        "font-weight:700;margin:8px 0;border-radius:4px'>VOIDED RECEIPT</div>"
        if sale.status == "VOIDED"
        else ""
    )
    phone_line = f"<div>{esc(settings.shop_phone)}</div>" if settings.shop_phone else ""
    customer_line = f"<div><strong>Customer:</strong> {esc(sale.customer_name)}</div>" if sale.customer_name else ""
    disc_line = (
        f"<div style='display:flex;justify-content:space-between'><span>Discount</span>"
        f"<span>-{esc(_fmt_taka(sale.discount_amount, symbol))}</span></div>"
        if Decimal(str(sale.discount_amount)) > 0
        else ""
    )
    vat_line = (
        f"<div style='display:flex;justify-content:space-between'><span>VAT ({_num(sale.vat_rate)}%)</span>"
        f"<span>{esc(_fmt_taka(sale.vat_amount, symbol))}</span></div>"
        if Decimal(str(sale.vat_amount)) > 0 or Decimal(str(sale.vat_rate)) > 0
        else ""
    )
    change_line = (
        f"<div style='display:flex;justify-content:space-between;font-weight:600'>"
        f"<span>Change Due</span><span>{esc(_fmt_taka(sale.change_due, symbol))}</span></div>"
        if Decimal(str(sale.change_due)) > 0
        else ""
    )
    return (
        "<!doctype html><html><head><meta charset='utf-8'>"
        f"<title>Receipt {esc(sale.invoice_number)}</title></head>"
        "<body style='font-family:-apple-system,Segoe UI,Roboto,Arial,sans-serif;"
        "background:#f8fafc;color:#111827;padding:24px'>"
        "<div style='max-width:380px;margin:0 auto;background:#fff;padding:20px;"
        "border:1px solid #e5e7eb;border-radius:8px'>"
        "<div style='text-align:center;margin-bottom:12px'>"
        f"<div style='font-size:18px;font-weight:700'>{esc(settings.shop_name)}</div>"
        f"<div style='font-size:13px;color:#4b5563'>{esc(sale.location_name)}</div>"
        f"<div style='font-size:12px;color:#6b7280'>{esc(settings.shop_address)}</div>"
        f"{phone_line}</div>{void_banner}"
        "<div style='font-size:12px;border-top:1px solid #e5e7eb;border-bottom:1px solid #e5e7eb;padding:8px 0;margin-bottom:10px'>"
        f"<div><strong>Invoice:</strong> {esc(sale.invoice_number)}</div>"
        f"<div><strong>Date:</strong> {esc(created)}</div>"
        f"<div><strong>Cashier:</strong> {esc(sale.cashier_name)}</div>"
        f"{customer_line}</div>"
        f"<table style='width:100%;border-collapse:collapse;font-size:13px'>{''.join(rows)}</table>"
        "<div style='margin-top:10px;font-size:13px;line-height:1.6'>"
        f"<div style='display:flex;justify-content:space-between'><span>Subtotal</span>"
        f"<span>{esc(_fmt_taka(sale.subtotal, symbol))}</span></div>"
        f"{disc_line}{vat_line}"
        "<div style='display:flex;justify-content:space-between;font-size:16px;font-weight:700;"
        "border-top:1px solid #111827;margin-top:6px;padding-top:6px'>"
        f"<span>Total</span><span>{esc(_fmt_taka(sale.total_amount, symbol))}</span></div></div>"
        f"<div style='margin-top:10px;border-top:1px dashed #d1d5db;padding-top:8px'>{payments}{change_line}</div>"
        "<div style='text-align:center;font-size:12px;color:#6b7280;margin-top:14px'>"
        "Thank you for shopping with us!</div></div></body></html>"
    )
