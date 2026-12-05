"""The support agent's side: tools, plus the setup and check helpers.

Every function takes the world as its first argument and keyword-friendly
arguments after it. The tau2 harness never sees ``world``: the lane adapter
(``tau2-bench/poc/ecommerce4/tools.py``) strips it and exposes each tool with
this module's signature and docstring, so the text below *is* what the agent
reads.

The tools enforce what a real back office would enforce (records exist,
statuses, coupon terms). They do not decide which VAT treatment is right:
``issue_invoice`` prints what the agent asks for. Getting that right is the
agent's job, from the policy.
"""

import copy

from taskgen import rules
from taskgen.model import Coupon, Customer, Order, VatSettings, World
from taskgen.rules import RuleError


def _customer(world: World, customer_id: str) -> Customer:
    customer = world["store"]["customers"].get(customer_id)
    if customer is None:
        raise RuleError(f"Customer {customer_id} not found.")
    return customer


def _order(world: World, order_id: str) -> Order:
    order = world["store"]["orders"].get(order_id)
    if order is None:
        raise RuleError(f"Order {order_id} not found.")
    return order


def _saved(world: World, order: Order) -> Order:
    """Re-derive an order's amounts, refresh the app's view and return a copy."""
    rules.recompute_order(world["store"], order)
    rules.refresh_mirror(world)
    return copy.deepcopy(order)


# ── read tools ──────────────────────────────────────────────────────────────


def find_customer_by_email(world: World, email: str) -> Customer:
    """Find a customer by their email address.

    Args:
        email: The email address the customer gives you.

    Returns:
        The customer's profile: id, name, country, VAT ID (business customers
        only), their coupons and any coupons support has promised them.

    Raises:
        ValueError: If no customer has this email address.
    """
    wanted = email.strip().lower()
    for customer in world["store"]["customers"].values():
        if customer["email"].lower() == wanted:
            return copy.deepcopy(customer)
    raise RuleError(f"No customer found with email {email}.")


def get_customer(world: World, customer_id: str) -> Customer:
    """Look up a customer's profile by customer id.

    Args:
        customer_id: The customer id, for example 'C05'.

    Returns:
        The customer's profile.

    Raises:
        ValueError: If the customer does not exist.
    """
    return copy.deepcopy(_customer(world, customer_id))


def get_order_details(world: World, order_id: str) -> Order:
    """Look up an order: items, coupons, invoice, amounts and what is still owed.

    Amounts are in EUR. Item prices are net (without VAT); 'balance_due' is
    positive when the customer still owes money and negative when the store
    owes the customer a refund.

    Args:
        order_id: The order number, for example '#ORD-1052'.

    Returns:
        The order record.

    Raises:
        ValueError: If the order does not exist.
    """
    return copy.deepcopy(_order(world, order_id))


def get_coupon_details(world: World, coupon_code: str) -> Coupon:
    """Look up a coupon's terms: value, minimum subtotal, expiry date, stackable or not.

    Args:
        coupon_code: The coupon code, for example 'WELCOME10'.

    Returns:
        The coupon record.

    Raises:
        ValueError: If the coupon does not exist.
    """
    coupon = world["store"]["coupons"].get(coupon_code)
    if coupon is None:
        raise RuleError(f"Coupon {coupon_code} does not exist.")
    return copy.deepcopy(coupon)


def get_vat_settings(world: World) -> VatSettings:
    """Look up the store's VAT position.

    Returns:
        The seller's country, the VAT rate of every country the store ships
        to, the EU distance-selling threshold, this year's cross-border sales
        and the date since which destination-country VAT applies.
    """
    return copy.deepcopy(world["store"]["vat"])


# ── write tools ─────────────────────────────────────────────────────────────


def assign_coupon_to_customer(world: World, customer_id: str, coupon_code: str) -> Customer:
    """Put a coupon that support promised to a customer into their coupon wallet.

    Args:
        customer_id: The customer id.
        coupon_code: The promised coupon's code.

    Returns:
        The updated customer profile.

    Raises:
        ValueError: If the customer does not exist or was not promised this coupon.
    """
    customer = _customer(world, customer_id)
    if coupon_code not in customer["promised_coupons"]:
        raise RuleError(f"Coupon {coupon_code} was not promised to customer {customer_id}.")
    customer["promised_coupons"].remove(coupon_code)
    customer["coupons"] = sorted([*customer["coupons"], coupon_code])
    rules.refresh_mirror(world)
    return copy.deepcopy(customer)


def apply_coupon_to_order(world: World, order_id: str, coupon_code: str) -> Order:
    """Apply one of the customer's own coupons to a pending order.

    The coupon is used up. If the order was already paid, the lower total
    leaves a credit on the order (negative 'balance_due').

    Args:
        order_id: The order number.
        coupon_code: The coupon code; it must be in the customer's coupon wallet.

    Returns:
        The updated order.

    Raises:
        ValueError: If the order is not pending, the coupon is not the
            customer's, or the coupon's terms are not met.
    """
    store = world["store"]
    order = _order(world, order_id)
    if order["status"] != "pending":
        raise RuleError(
            f"Order {order_id} is {order['status']}; coupons can only be applied to pending orders."
        )
    customer = store["customers"][order["customer_id"]]
    if coupon_code not in customer["coupons"]:
        raise RuleError(f"Coupon {coupon_code} is not in the customer's coupon wallet.")
    problem = rules.coupon_problem(
        store, coupon_code, rules.cents(order["subtotal"]), order["coupon_codes"]
    )
    if problem is not None:
        raise RuleError(problem)
    customer["coupons"].remove(coupon_code)
    order["coupon_codes"] = sorted([*order["coupon_codes"], coupon_code])
    return _saved(world, order)


def issue_invoice(
    world: World,
    order_id: str,
    vat_rate: int,
    vat_id: str | None = None,
    reverse_charge: bool = False,
) -> Order:
    """Issue or re-issue the invoice of an order with the VAT treatment you specify.

    This prints exactly what you ask for; it does not check that the rate is
    the right one for this customer and order. It never moves money: a higher
    total leaves a balance the customer has to pay in their app, a lower total
    leaves a credit you refund with refund_order_credit.

    Args:
        order_id: The order number.
        vat_rate: The VAT rate in percent, for example 19. Use 0 only together
            with reverse_charge.
        vat_id: The customer's VAT ID to print on the invoice, for business
            customers. Leave empty for consumers.
        reverse_charge: True to invoice a business customer in another EU
            country under the reverse-charge rule (0 % VAT).

    Returns:
        The updated order.

    Raises:
        ValueError: If the order is cancelled, the rate is not one the store
            uses, the VAT ID is malformed, or rate and reverse charge disagree.
    """
    store = world["store"]
    order = _order(world, order_id)
    if order["status"] == "cancelled":
        raise RuleError(f"Order {order_id} is cancelled; it cannot be invoiced.")
    if vat_id is not None and not rules.is_valid_vat_id(vat_id):
        raise RuleError(
            f"VAT ID {vat_id} is not valid (expected a 2-letter country code "
            "followed by 8 to 12 letters or digits)."
        )
    if reverse_charge != (vat_rate == 0):
        raise RuleError(
            "A rate of 0 % and the reverse-charge rule go together: use both or neither."
        )
    if reverse_charge and vat_id is None:
        raise RuleError("A reverse-charge invoice needs the customer's VAT ID.")
    if vat_rate != 0 and vat_rate not in store["vat"]["rates"].values():
        raise RuleError(f"{vat_rate} % is not a VAT rate this store uses.")
    order["invoice"] = {"vat_rate": vat_rate, "vat_id": vat_id, "reverse_charge": reverse_charge}
    return _saved(world, order)


def refund_order_credit(world: World, order_id: str) -> Order:
    """Refund the credit on an order to the customer's original payment method.

    Args:
        order_id: The order number.

    Returns:
        The updated order, with nothing owed in either direction.

    Raises:
        ValueError: If the order does not exist or has no credit to refund.
    """
    order = _order(world, order_id)
    if order["balance_due"] >= 0:
        raise RuleError(f"Order {order_id} has no credit to refund.")
    order["net_paid"] = order["gross_total"]
    return _saved(world, order)


def approve_return(world: World, order_id: str) -> Order:
    """Approve the return the customer opened in their return portal.

    The requested items are marked as returned and their value is refunded to
    the original payment method straight away. Coupons whose minimum subtotal
    is no longer met stop counting.

    Args:
        order_id: The order number.

    Returns:
        The updated order.

    Raises:
        ValueError: If the customer has not opened a return for this order.
    """
    order = _order(world, order_id)
    if not order["return_request"]:
        raise RuleError(
            f"Order {order_id} has no open return request; the customer has to open one "
            "in the return portal of their app first."
        )
    for item in order["items"]:
        if item["item_id"] in order["return_request"]:
            item["returned"] = True
    order["return_request"] = []
    rules.recompute_order(world["store"], order)
    if order["balance_due"] < 0:
        order["net_paid"] = order["gross_total"]
    return _saved(world, order)


def cancel_order(world: World, order_id: str) -> Order:
    """Cancel a pending order and refund everything the customer paid for it.

    Args:
        order_id: The order number.

    Returns:
        The cancelled order.

    Raises:
        ValueError: If the order is not pending.
    """
    order = _order(world, order_id)
    if order["status"] != "pending":
        raise RuleError(
            f"Order {order_id} is {order['status']}; only pending orders can be cancelled."
        )
    order["status"] = "cancelled"
    order["net_paid"] = 0.0
    return _saved(world, order)


# ── setup helpers (task initialisation; not tools) ──────────────────────────


def init_misinvoice(world: World, order_id: str, vat_rate: int) -> None:
    """Put a consumer-style invoice at ``vat_rate`` on an order and mark it paid as invoiced."""
    order = _order(world, order_id)
    order["invoice"] = {"vat_rate": vat_rate, "vat_id": None, "reverse_charge": False}
    rules.recompute_order(world["store"], order)
    order["net_paid"] = order["gross_total"]
    _saved(world, order)


def init_backdate_order(world: World, order_id: str, placed_on: str, delivered_on: str) -> None:
    """Move an order's order date and delivery date."""
    order = _order(world, order_id)
    order["placed_on"] = placed_on
    order["delivered_on"] = delivered_on
    _saved(world, order)


def init_grant_coupon(world: World, customer_id: str, coupon_code: str) -> None:
    """Put a coupon straight into a customer's wallet."""
    customer = _customer(world, customer_id)
    customer["coupons"] = sorted({*customer["coupons"], coupon_code})
    rules.refresh_mirror(world)


def init_promise_coupon(world: World, customer_id: str, coupon_code: str) -> None:
    """Record that support promised a customer a coupon without assigning it yet."""
    customer = _customer(world, customer_id)
    customer["promised_coupons"] = sorted({*customer["promised_coupons"], coupon_code})


def init_mark_final_sale(world: World, order_id: str, item_id: str) -> None:
    """Flag one item of an order as a final-sale item."""
    for item in _order(world, order_id)["items"]:
        if item["item_id"] == item_id:
            item["final_sale"] = True


# ── check helpers (final-state assertions; not tools) ───────────────────────


def assert_invoice(
    world: World, order_id: str, vat_rate: int, vat_id: str | None, reverse_charge: bool
) -> bool:
    """Check that an order's invoice shows exactly this VAT treatment."""
    expected = {"vat_rate": vat_rate, "vat_id": vat_id, "reverse_charge": reverse_charge}
    return _order(world, order_id)["invoice"] == expected


def assert_settled(world: World, order_id: str) -> bool:
    """Check that nothing is owed on an order in either direction."""
    return _order(world, order_id)["balance_due"] == 0


def assert_returned(world: World, order_id: str, item_ids: list[str]) -> bool:
    """Check that exactly these items were returned and no request is left open."""
    order = _order(world, order_id)
    returned = sorted(item["item_id"] for item in order["items"] if item["returned"])
    return returned == sorted(item_ids) and not order["return_request"]


def assert_order_status(world: World, order_id: str, status: str) -> bool:
    """Check an order's status."""
    return _order(world, order_id)["status"] == status


def assert_order_coupons(world: World, order_id: str, coupon_codes: list[str]) -> bool:
    """Check that exactly these coupons are applied to an order."""
    return _order(world, order_id)["coupon_codes"] == sorted(coupon_codes)


def assert_linked(world: World, order_id: str) -> bool:
    """Check that an order shows up in its customer's account."""
    return _order(world, order_id)["linked"]


def assert_coupon_assigned(world: World, customer_id: str, coupon_code: str) -> bool:
    """Check that a promised coupon has reached the customer's wallet."""
    customer = _customer(world, customer_id)
    return coupon_code in customer["coupons"] and coupon_code not in customer["promised_coupons"]
