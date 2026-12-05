"""The store's rules as pure functions over the world state.

Three of these functions are the *oracle* the generator trusts and the agent
has to reproduce from the written policy: ``applicable_invoice`` (place of
supply, the distance-selling threshold and reverse charge), ``rank_coupon_sets``
(which coupons combine, and which combination is best) and ``return_problem``
(the return window and final-sale items). The rest derive amounts.
"""

import re
from datetime import date
from itertools import combinations

from taskgen.model import (
    RETURN_WINDOW_DAYS,
    VAT_RATES,
    Cart,
    Coupon,
    Invoice,
    Item,
    Order,
    Store,
    World,
)

VAT_ID_PATTERN = re.compile(r"[A-Z]{2}[A-Z0-9]{8,12}")


class RuleError(ValueError):
    """A tool refused a request. The message is what the caller gets to read."""


def cents(amount: float) -> int:
    """Convert a stored two-decimal EUR amount to integer cents."""
    return round(amount * 100)


def euros(amount_cents: int) -> float:
    """Convert integer cents to the stored two-decimal EUR amount."""
    return amount_cents / 100


def money(amount: float) -> str:
    """Format an amount the way every message in this domain prints it."""
    return f"{amount:.2f}"


def share(amount_cents: int, basis_points: int) -> int:
    """Return ``basis_points`` of a non-negative amount, rounded half up to the cent."""
    return (amount_cents * basis_points + 5000) // 10000


def is_valid_vat_id(vat_id: str) -> bool:
    """Check the EU format: a served country's code, then 8 to 12 letters or digits."""
    return VAT_ID_PATTERN.fullmatch(vat_id) is not None and vat_id[:2] in VAT_RATES


def applicable_invoice(store: Store, order: Order) -> Invoice:
    """Return the tax treatment the policy prescribes for an order.

    A business customer (VAT ID on the profile) from another EU country is
    invoiced under reverse charge at 0 %; a business in the seller's country
    pays the seller's rate with its VAT ID printed. A consumer pays the
    destination country's rate if the order ships abroad and was placed on or
    after the day the store crossed the distance-selling threshold, and the
    seller's rate otherwise.
    """
    vat = store["vat"]
    seller = vat["seller_country"]
    vat_id = store["customers"][order["customer_id"]]["vat_id"]
    if vat_id is not None:
        if vat_id[:2] != seller:
            return {"vat_rate": 0, "vat_id": vat_id, "reverse_charge": True}
        return {"vat_rate": vat["rates"][seller], "vat_id": vat_id, "reverse_charge": False}
    destination = order["ship_to_country"]
    since = vat["destination_vat_since"]
    if destination != seller and since is not None and order["placed_on"] >= since:
        return {"vat_rate": vat["rates"][destination], "vat_id": None, "reverse_charge": False}
    return {"vat_rate": vat["rates"][seller], "vat_id": None, "reverse_charge": False}


def coupon_value_cents(coupon: Coupon, subtotal_cents: int) -> int:
    """Return what one coupon takes off at this subtotal: nothing below its minimum."""
    if subtotal_cents < cents(coupon["min_order_value"]):
        return 0
    if coupon["kind"] == "percent":
        return share(subtotal_cents, round(coupon["value"] * 100))
    return cents(coupon["value"])


def discount_cents(store: Store, codes: list[str], subtotal_cents: int) -> int:
    """Return the combined discount of the applied coupons, capped at the subtotal."""
    total = sum(coupon_value_cents(store["coupons"][code], subtotal_cents) for code in codes)
    return min(total, subtotal_cents)


def coupon_problem(store: Store, code: str, subtotal_cents: int, applied: list[str]) -> str | None:
    """Explain why a coupon cannot be added next to ``applied``, or return None."""
    coupon = store["coupons"].get(code)
    if coupon is None:
        return f"Coupon {code} does not exist."
    if code in applied:
        return f"Coupon {code} is already applied."
    if store["today"] > coupon["expires_on"]:
        return f"Coupon {code} expired on {coupon['expires_on']}."
    if subtotal_cents < cents(coupon["min_order_value"]):
        return (
            f"Coupon {code} needs a subtotal of at least {money(coupon['min_order_value'])} EUR; "
            f"the subtotal is {money(euros(subtotal_cents))} EUR."
        )
    if applied and not (coupon["stackable"] and all_stackable(store, applied)):
        return (
            f"Coupon {code} cannot be combined with {', '.join(applied)}: "
            "only stackable coupons can be used together."
        )
    return None


def all_stackable(store: Store, codes: list[str]) -> bool:
    """Tell whether every one of these coupons may be combined with others."""
    return all(store["coupons"][code]["stackable"] for code in codes)


def rank_coupon_sets(
    store: Store, codes: list[str], subtotal_cents: int
) -> list[tuple[int, list[str]]]:
    """Rank every valid combination of the given coupons, best discount first.

    A combination is valid when each coupon exists, has not expired, meets its
    minimum and, if there is more than one, all of them are stackable. The
    empty combination is always valid. Ties rank the smaller combination first.
    """
    usable = sorted(
        code for code in set(codes) if coupon_problem(store, code, subtotal_cents, []) is None
    )
    ranked: list[tuple[int, list[str]]] = [(0, [])]
    for size in range(1, len(usable) + 1):
        for combo in combinations(usable, size):
            chosen = list(combo)
            if size == 1 or all_stackable(store, chosen):
                ranked.append((discount_cents(store, chosen, subtotal_cents), chosen))
    ranked.sort(key=lambda entry: (-entry[0], len(entry[1]), entry[1]))
    return ranked


def recompute_order(store: Store, order: Order) -> None:
    """Derive an order's amounts from its facts.

    The amounts are a function of the facts only (items not returned, coupons,
    shipping fee, VAT rate, money received), never of the path that led there:
    two histories that end in the same facts end in the same order.
    """
    subtotal = discount = net_total = vat_amount = 0
    if order["status"] != "cancelled":
        subtotal = sum(
            cents(item["unit_price"]) * item["quantity"]
            for item in order["items"]
            if not item["returned"]
        )
        discount = discount_cents(store, order["coupon_codes"], subtotal)
        net_total = subtotal - discount + cents(order["shipping_fee"])
        vat_amount = share(net_total, order["invoice"]["vat_rate"] * 100)
    gross_total = net_total + vat_amount
    order["subtotal"] = euros(subtotal)
    order["discount"] = euros(discount)
    order["net_total"] = euros(net_total)
    order["vat_amount"] = euros(vat_amount)
    order["gross_total"] = euros(gross_total)
    order["balance_due"] = euros(gross_total - cents(order["net_paid"]))


def recompute_cart(store: Store, cart: Cart) -> None:
    """Derive the cart's subtotal, discount and total (before VAT)."""
    subtotal = sum(cents(item["unit_price"]) * item["quantity"] for item in cart["items"])
    discount = discount_cents(store, cart["coupon_codes"], subtotal)
    cart["subtotal"] = euros(subtotal)
    cart["discount"] = euros(discount)
    cart["total"] = euros(subtotal - discount)


def return_problem(store: Store, order: Order, item_id: str) -> str | None:
    """Explain why an item cannot be returned today, or return None."""
    delivered_on = order["delivered_on"]
    if order["status"] != "delivered" or delivered_on is None:
        return (
            f"Order {order['order_id']} has not been delivered; "
            "only delivered orders can be returned."
        )
    days = (date.fromisoformat(store["today"]) - date.fromisoformat(delivered_on)).days
    if days > RETURN_WINDOW_DAYS:
        return (
            f"Order {order['order_id']} was delivered {days} days ago; "
            f"the {RETURN_WINDOW_DAYS}-day return window has closed."
        )
    item = next((entry for entry in order["items"] if entry["item_id"] == item_id), None)
    if item is None:
        return f"Item {item_id} is not part of order {order['order_id']}."
    if item["returned"]:
        return f"Item {item_id} ({item['name']}) has already been returned."
    if item["final_sale"]:
        return f"Item {item_id} ({item['name']}) is a final-sale item and cannot be returned."
    return None


def return_status(order: Order) -> str:
    """Summarise an order's return state the way the app shows it."""
    if order["return_request"]:
        return "requested"
    if any(item["returned"] for item in order["items"]):
        return "returned"
    return "none"


def item_note(item: Item) -> str:
    """Say what the app prints next to an item that cannot be returned (any more)."""
    if item["returned"]:
        return "returned"
    return "final sale" if item["final_sale"] else ""


def refresh_mirror(world: World) -> None:
    """Rebuild what each customer's app shows from the store's records.

    The wallet lists the customer's own coupons and the order list shows the
    orders linked to the account, item by item. Every tool calls this after it
    writes, so the customer-side database never lags behind the store.
    """
    store = world["store"]
    for customer_id, account in world["app"]["accounts"].items():
        account["wallet"] = sorted(store["customers"][customer_id]["coupons"])
        account["orders"] = {
            order_id: {
                "status": order["status"],
                "gross_total": order["gross_total"],
                "balance_due": order["balance_due"],
                "vat_rate": order["invoice"]["vat_rate"],
                "return_status": return_status(order),
                "items": [
                    {
                        "item_id": item["item_id"],
                        "name": item["name"],
                        "quantity": item["quantity"],
                        "note": item_note(item),
                    }
                    for item in order["items"]
                ],
            }
            for order_id, order in sorted(store["orders"].items())
            if order["customer_id"] == customer_id and order["linked"]
        }
