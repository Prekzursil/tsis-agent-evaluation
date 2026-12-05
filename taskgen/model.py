"""State shapes and constants of the generated store domain.

The whole world is plain JSON data: two dictionaries, ``store`` (the support
agent's back office) and ``app`` (the customer's shopping app). Every rule,
tool and check in this package reads and writes those dictionaries, so the
same code runs inside the tau2 harness (Python 3.12) and under this
repository's gate (Python 3.15). Keep this package free of syntax newer than
Python 3.12; ``tests/test_taskgen_compat.py`` enforces it.

Amounts are EUR with two decimals. They are computed in integer cents
(``taskgen.rules``) and stored as ``cents / 100``.
"""

from typing import TypedDict

DOMAIN = "ecommerce4"

# The domain's reference date. It is stored in the database (``store.today``),
# printed in the policy and read by every tool, so the agent, the tools and
# the generated tasks can never disagree about "today".
TODAY = "2026-11-16"

SELLER_COUNTRY = "DE"
VAT_RATES: dict[str, int] = {"DE": 19, "FR": 20, "IT": 22, "NL": 21, "AT": 20}
COUNTRY_NAMES: dict[str, str] = {
    "DE": "Germany",
    "FR": "France",
    "IT": "Italy",
    "NL": "the Netherlands",
    "AT": "Austria",
}
DISTANCE_SELLING_THRESHOLD = 10000.0
DESTINATION_VAT_SINCE = "2026-09-01"
RETURN_WINDOW_DAYS = 30
SHIPPING_FEE = 4.9


class Item(TypedDict):
    """One line of an order. ``unit_price`` is net (without VAT)."""

    item_id: str
    name: str
    quantity: int
    unit_price: float
    final_sale: bool
    returned: bool


class Invoice(TypedDict):
    """The tax treatment printed on an order's invoice."""

    vat_rate: int
    vat_id: str | None
    reverse_charge: bool


class Order(TypedDict):
    """An order. The fields after ``net_paid`` are derived by ``recompute_order``."""

    order_id: str
    customer_id: str
    status: str
    placed_on: str
    delivered_on: str | None
    ship_to_country: str
    items: list[Item]
    coupon_codes: list[str]
    shipping_fee: float
    linked: bool
    receipt_code: str
    return_request: list[str]
    invoice: Invoice
    net_paid: float
    subtotal: float
    discount: float
    net_total: float
    vat_amount: float
    gross_total: float
    balance_due: float


class Customer(TypedDict):
    """A customer. Business customers are the ones with a ``vat_id``."""

    customer_id: str
    name: str
    email: str
    country: str
    vat_id: str | None
    coupons: list[str]
    promised_coupons: list[str]


class Coupon(TypedDict):
    """A coupon. ``kind`` is ``percent`` or ``fixed``; ``value`` follows it."""

    code: str
    kind: str
    value: float
    min_order_value: float
    expires_on: str
    stackable: bool


class VatSettings(TypedDict):
    """The store's VAT position, as the agent can look it up."""

    seller_country: str
    rates: dict[str, int]
    distance_selling_threshold: float
    cross_border_sales_ytd: float
    destination_vat_since: str | None


class Store(TypedDict):
    """The support agent's database."""

    today: str
    vat: VatSettings
    customers: dict[str, Customer]
    coupons: dict[str, Coupon]
    orders: dict[str, Order]


class CartItem(TypedDict):
    """One line of the cart in the shopping app."""

    name: str
    quantity: int
    unit_price: float


class Cart(TypedDict):
    """The customer's cart. Only the customer can see or change it."""

    items: list[CartItem]
    coupon_codes: list[str]
    subtotal: float
    discount: float
    total: float


class AppItem(TypedDict):
    """What the app shows about one item of an order. ``note`` flags what cannot go back."""

    item_id: str
    name: str
    quantity: int
    note: str


class AppOrder(TypedDict):
    """What the app shows the customer about one of their orders."""

    status: str
    gross_total: float
    balance_due: float
    vat_rate: int
    return_status: str
    items: list[AppItem]


class Account(TypedDict):
    """One customer's shopping app. ``wallet`` and ``orders`` mirror the store."""

    cart: Cart
    receipt_at_hand: str | None
    scanned_receipts: list[str]
    wallet: list[str]
    orders: dict[str, AppOrder]


class App(TypedDict):
    """The customer-side database: one shopping app account per customer."""

    active_customer: str | None
    accounts: dict[str, Account]


class World(TypedDict):
    """Both databases together: what every rule and tool operates on."""

    store: Store
    app: App
