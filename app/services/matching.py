from __future__ import annotations

from decimal import Decimal

from app.schemas.common import LineItem
from app.schemas.delivery_note import DeliveryNote
from app.schemas.invoice import Invoice
from app.schemas.purchase_order import PurchaseOrder


def close_money(a: Decimal, b: Decimal, tolerance: Decimal = Decimal("0.02")) -> bool:
    return abs(a - b) <= tolerance


def close_quantity(a: Decimal, b: Decimal, tolerance: Decimal = Decimal("0.0001")) -> bool:
    return abs(a - b) <= tolerance


def _by_item(lines: list[LineItem]) -> dict[str, list[LineItem]]:
    # The shared line schema has a description but no SKU or PO line reference.
    groups: dict[str, list[LineItem]] = {}
    for line in lines:
        key = " ".join(line.description.casefold().split())
        groups.setdefault(key, []).append(line)
    return groups


def _quantity(lines: list[LineItem]) -> Decimal:
    return sum((line.quantity for line in lines), Decimal("0"))


def _prices_match(billed: list[LineItem], ordered: list[LineItem]) -> bool:
    # Pair quantities in price order so one rate can cover several rows,
    # without averaging away offsetting price changes on the same item.
    invoice = sorted((line.unit_price, line.quantity) for line in billed)
    po = sorted((line.unit_price, line.quantity) for line in ordered)
    while invoice and po:
        inv_price, inv_qty = invoice.pop()
        po_price, po_qty = po.pop()
        if not close_money(inv_price, po_price):
            return False
        if inv_qty > po_qty:
            invoice.append((inv_price, inv_qty - po_qty))
        elif po_qty > inv_qty:
            po.append((po_price, po_qty - inv_qty))
    return True  # Quantity differences are reported separately.


def match_invoice_po_delivery(
    invoice: Invoice,
    purchase_order: PurchaseOrder | None,
    delivery_note: DeliveryNote | None,
) -> dict:
    reasons: list[str] = []
    billed = _by_item(invoice.line_items)

    if purchase_order is None:
        reasons.append("missing_purchase_order")
    else:
        if invoice.po_number != purchase_order.po_number:
            reasons.append("po_number_mismatch")

        if invoice.vendor.name.lower() != purchase_order.vendor.name.lower():
            reasons.append("vendor_mismatch")

        if invoice.currency != purchase_order.currency:
            reasons.append("currency_mismatch")

        if not close_money(invoice.subtotal, purchase_order.subtotal):
            reasons.append("subtotal_mismatch")

        if not close_money(invoice.tax_amount, purchase_order.tax_amount):
            reasons.append("tax_mismatch")

        if not close_money(invoice.total_amount, purchase_order.total_amount):
            reasons.append("total_mismatch")

        ordered = _by_item(purchase_order.line_items)
        if billed.keys() != ordered.keys():
            reasons.append("po_item_mismatch")
        common = billed.keys() & ordered.keys()
        if any(not close_quantity(_quantity(billed[k]), _quantity(ordered[k])) for k in common):
            reasons.append("po_quantity_mismatch")
        if any(not _prices_match(billed[k], ordered[k]) for k in common):
            reasons.append("unit_price_mismatch")

    if delivery_note is None:
        reasons.append("missing_delivery_note")
    else:
        if invoice.po_number != delivery_note.po_number:
            reasons.append("delivery_po_number_mismatch")

        if invoice.vendor.name.lower() != delivery_note.vendor.name.lower():
            reasons.append("delivery_vendor_mismatch")

        if delivery_note.delivery_status.lower() not in {"delivered", "complete", "received"}:
            reasons.append("delivery_not_complete")

        delivered = _by_item(delivery_note.delivered_items)
        if billed.keys() != delivered.keys():
            reasons.append("delivery_item_mismatch")
        if not close_quantity(_quantity(invoice.line_items), _quantity(delivery_note.delivered_items)) or any(
            not close_quantity(_quantity(billed[k]), _quantity(delivered[k]))
            for k in billed.keys() & delivered.keys()
        ):
            reasons.append("delivery_quantity_mismatch")

    return {
        "match_status": "matched" if not reasons else "mismatch",
        "mismatch_reasons": reasons,
    }
