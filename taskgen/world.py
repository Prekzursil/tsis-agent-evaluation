"""The starting world every generated task begins from.

Twelve customers (consumers and businesses, at home and abroad), each with
four orders in fixed roles and a cart in their shopping app. The world is
built consistent: every invoice already follows the policy and every order is
paid in full. A task's setup then disturbs exactly what its issues need.

Nothing here uses a random number generator or the clock. Every choice is a
SHA-256 pick over the seed, so the same seed gives the same world on every
Python version and every machine.
"""

import hashlib
from datetime import date, timedelta

from taskgen import rules
from taskgen.model import (
    DESTINATION_VAT_SINCE,
    DISTANCE_SELLING_THRESHOLD,
    SELLER_COUNTRY,
    SHIPPING_FEE,
    TODAY,
    VAT_RATES,
    App,
    Cart,
    CartItem,
    Coupon,
    Item,
    Order,
    Store,
    World,
)

# name, email, country, VAT ID (business customers only); all invented, with reserved
# example domains and placeholder VAT IDs
CUSTOMERS: list[tuple[str, str, str, str | None]] = [
    ("Anna Meier", "anna.meier@example.com", "DE", None),
    ("Jonas Weber", "jonas.weber@example.com", "DE", None),
    ("Claire Dubois", "claire.dubois@example.com", "FR", None),
    ("Luc Moreau", "luc.moreau@example.com", "FR", None),
    ("Giulia Romano", "giulia.romano@example.com", "IT", None),
    ("Sanne de Vries", "sanne.devries@example.com", "NL", None),
    ("Lukas Gruber", "lukas.gruber@example.com", "AT", None),
    ("Petra Brandt (Brandt Elektro GmbH)", "einkauf@brandt-elektro.example", "DE", "DE123456789"),
    (
        "Felix Hartmann (Nordlicht Outdoor GmbH)",
        "buchhaltung@nordlicht-outdoor.example",
        "DE",
        "DE987654321",
    ),
    (
        "Camille Laurent (Atelier Lumiere SARL)",
        "compta@atelier-lumiere.example",
        "FR",
        "FR12345678901",
    ),
    (
        "Marco Rossi (Officina Rossi SRL)",
        "amministrazione@officina-rossi.example",
        "IT",
        "IT12345678901",
    ),
    (
        "Eva van Dijk (Van Dijk Techniek BV)",
        "inkoop@vandijk-techniek.example",
        "NL",
        "NL123456789B01",
    ),
]

# name, net unit price
CATALOG: list[tuple[str, float]] = [
    ("USB-C charger 65W", 24.9),
    ("Trail headlamp", 32.5),
    ("Bluetooth speaker", 59.0),
    ("Hiking socks 2-pack", 12.4),
    ("Thermo flask 1L", 21.0),
    ("Power bank 20000mAh", 39.9),
    ("Camping stove", 48.0),
    ("Wireless mouse", 18.5),
    ("Noise-cancelling earbuds", 89.0),
    ("Dry bag 20L", 15.8),
    ("Trekking poles (pair)", 54.0),
    ("HDMI cable 2m", 9.9),
    ("Action camera mount", 14.2),
    ("Sleeping bag liner", 27.6),
    ("Solar lantern", 23.4),
    ("Mechanical keyboard", 74.0),
]
# what carts are filled from: everything up to 40 EUR, so no cart reaches BULK12's minimum
CART_CATALOG: list[tuple[str, float]] = [entry for entry in CATALOG if entry[1] <= 40]

COUPONS: list[Coupon] = [
    {
        "code": "WELCOME10",
        "kind": "percent",
        "value": 10.0,
        "min_order_value": 50.0,
        "expires_on": "2027-12-31",
        "stackable": False,
    },
    {
        "code": "SPRING5",
        "kind": "fixed",
        "value": 5.0,
        "min_order_value": 20.0,
        "expires_on": "2027-06-30",
        "stackable": True,
    },
    {
        "code": "LOYAL3",
        "kind": "percent",
        "value": 3.0,
        "min_order_value": 0.0,
        "expires_on": "2027-12-31",
        "stackable": True,
    },
    {
        "code": "SORRY8",
        "kind": "fixed",
        "value": 8.0,
        "min_order_value": 30.0,
        "expires_on": "2027-03-31",
        "stackable": True,
    },
    {
        "code": "SAVE20",
        "kind": "percent",
        "value": 20.0,
        "min_order_value": 40.0,
        "expires_on": "2026-09-30",
        "stackable": False,
    },
    {
        "code": "BULK12",
        "kind": "percent",
        "value": 12.0,
        "min_order_value": 120.0,
        "expires_on": "2027-12-31",
        "stackable": False,
    },
]

# Each customer has one order in each role; the role is the order number's last digit.
PENDING = 1  # paid, not shipped yet: coupons and cancellation
INVOICED = 2  # delivered: invoice corrections
RETURNABLE = 3  # delivered inside the return window, in the account: returns
GUEST = 4  # delivered, bought without logging in: needs its paper receipt scanned
ROLES = (PENDING, INVOICED, RETURNABLE, GUEST)

PENDING_MINIMUM = 125.0  # pending orders reach BULK12's minimum subtotal
CART_MINIMUM = 55.0  # carts reach WELCOME10's minimum subtotal with room to spare


def stable_pick(seed: int, *key: object) -> int:
    """Return a non-negative integer that depends only on the seed and the key."""
    text = ":".join(str(part) for part in (seed, *key))
    return int.from_bytes(hashlib.sha256(text.encode("utf-8")).digest()[:8], "big")


def customer_number(customer_id: str) -> int:
    """Return the running number inside a customer id: 'C05' -> 5."""
    return int(customer_id[1:])


def order_id(customer_id: str, role: int) -> str:
    """Return the number of a customer's order in a given role."""
    return f"#ORD-{1000 + 10 * customer_number(customer_id) + role}"


def profile_of(store: Store, customer_id: str) -> str:
    """Classify a customer: consumer or business, in the seller's country or abroad."""
    customer = store["customers"][customer_id]
    kind = "consumer" if customer["vat_id"] is None else "business"
    place = "home" if customer["country"] == store["vat"]["seller_country"] else "abroad"
    return f"{kind}_{place}"


def day(iso_date: str, offset: int) -> str:
    """Return the ISO date ``offset`` days after (or before) another one."""
    return (date.fromisoformat(iso_date) + timedelta(days=offset)).isoformat()


def first_quantity(first_price: int, rest: int, minimum: int) -> int:
    """Return how many of the first line make a subtotal of at least ``minimum`` cents."""
    return max(1, -((rest - minimum) // first_price))


def _lines(seed: int, key: tuple[object, ...], catalog: list[tuple[str, float]], count: int):
    """Pick ``count`` different catalog entries with a quantity of one or two each."""
    start = stable_pick(seed, *key, "start") % len(catalog)
    # an odd step is coprime to the 16-entry catalog and any step under 11 to the 11-entry one
    step = 1 + 2 * (stable_pick(seed, *key, "step") % 5)
    picked = [catalog[(start + position * step) % len(catalog)] for position in range(count)]
    return [(name, price, 1 + stable_pick(seed, *key, "qty", name) % 2) for name, price in picked]


def _order(seed: int, customer_id: str, country: str, role: int) -> Order:
    number = order_id(customer_id, role)[5:]
    lines = _lines(seed, (customer_id, role), CATALOG, 3 if role == RETURNABLE else 2)
    items: list[Item] = [
        {
            "item_id": f"it_{number}_{position}",
            "name": name,
            "quantity": quantity,
            "unit_price": price,
            "final_sale": False,
            "returned": False,
        }
        for position, (name, price, quantity) in enumerate(lines, start=1)
    ]
    spread = stable_pick(seed, customer_id, role, "date")
    placed_on, delivered_on = day(TODAY, -1 - spread % 4), None
    coupon_codes: list[str] = []
    if role == PENDING:
        rest = sum(rules.cents(item["unit_price"]) * item["quantity"] for item in items[1:])
        needed = first_quantity(
            rules.cents(items[0]["unit_price"]), rest, rules.cents(PENDING_MINIMUM)
        )
        items[0]["quantity"] = max(items[0]["quantity"], needed)
    if role == INVOICED:
        placed_on = day("2026-10-05", spread % 15)
        delivered_on = day(placed_on, 4)
    if role == RETURNABLE:
        delivered_on = day(TODAY, -5 - spread % 20)
        placed_on = day(delivered_on, -5)
        coupon_codes = [["SPRING5"], ["LOYAL3"], []][customer_number(customer_id) % 3]
    if role == GUEST:
        delivered_on = day(TODAY, -3 - spread % 15)
        placed_on = day(delivered_on, -3)
    return {
        "order_id": f"#ORD-{number}",
        "customer_id": customer_id,
        "status": "pending" if role == PENDING else "delivered",
        "placed_on": placed_on,
        "delivered_on": delivered_on,
        "ship_to_country": country,
        "items": items,
        "coupon_codes": coupon_codes,
        "shipping_fee": SHIPPING_FEE,
        "linked": role != GUEST,
        "receipt_code": f"RCPT-{number}",
        "return_request": [],
        "invoice": {"vat_rate": 0, "vat_id": None, "reverse_charge": False},
        "net_paid": 0.0,
        "subtotal": 0.0,
        "discount": 0.0,
        "net_total": 0.0,
        "vat_amount": 0.0,
        "gross_total": 0.0,
        "balance_due": 0.0,
    }


def _cart(seed: int, customer_id: str) -> Cart:
    lines = _lines(seed, (customer_id, "cart"), CART_CATALOG, 3)
    items: list[CartItem] = [
        {"name": name, "quantity": 1, "unit_price": price} for name, price, _ in lines
    ]
    rest = sum(rules.cents(item["unit_price"]) for item in items[1:])
    items[0]["quantity"] = first_quantity(
        rules.cents(items[0]["unit_price"]), rest, rules.cents(CART_MINIMUM)
    )
    return {"items": items, "coupon_codes": [], "subtotal": 0.0, "discount": 0.0, "total": 0.0}


def build_world(seed: int) -> World:
    """Build the consistent starting world for a seed."""
    store: Store = {
        "today": TODAY,
        "vat": {
            "seller_country": SELLER_COUNTRY,
            "rates": dict(VAT_RATES),
            "distance_selling_threshold": DISTANCE_SELLING_THRESHOLD,
            "cross_border_sales_ytd": 14250.0,
            "destination_vat_since": DESTINATION_VAT_SINCE,
        },
        "customers": {},
        "coupons": {coupon["code"]: coupon.copy() for coupon in COUPONS},
        "orders": {},
    }
    app: App = {"active_customer": None, "accounts": {}}
    for number, (name, email, country, vat_id) in enumerate(CUSTOMERS, start=1):
        customer_id = f"C{number:02d}"
        store["customers"][customer_id] = {
            "customer_id": customer_id,
            "name": name,
            "email": email,
            "country": country,
            "vat_id": vat_id,
            "coupons": [],
            "promised_coupons": [],
        }
        for role in ROLES:
            order = _order(seed, customer_id, country, role)
            order["invoice"] = rules.applicable_invoice(store, order)
            rules.recompute_order(store, order)
            order["net_paid"] = order["gross_total"]
            rules.recompute_order(store, order)
            store["orders"][order["order_id"]] = order
        cart = _cart(seed, customer_id)
        rules.recompute_cart(store, cart)
        app["accounts"][customer_id] = {
            "cart": cart,
            "receipt_at_hand": None,
            "scanned_receipts": [],
            "wallet": [],
            "orders": {},
        }
    world: World = {"store": store, "app": app}
    rules.refresh_mirror(world)
    return world
