"""The customer's side: the shopping app's tools, plus setup and check helpers.

These are the things only the customer can do: change the cart, pay a balance,
scan a paper receipt and open the return portal. The support agent has no tool
for any of them and cannot see the cart at all, so a task that needs one of
them is only solved when the agent talks the customer through it. That is the
dual-control part of the domain.

Tool results are plain sentences, the way an app shows them, because the
harness's simulated user reads them like a person would.
"""

from taskgen import rules
from taskgen.model import Account, Order, World
from taskgen.rules import RuleError, money


def _account(world: World) -> tuple[str, Account]:
    customer_id = world["app"]["active_customer"]
    if customer_id is None:
        raise RuleError("You are not logged in to the shopping app.")
    return customer_id, world["app"]["accounts"][customer_id]


def _own_order(world: World, customer_id: str, order_id: str) -> Order:
    order = world["store"]["orders"].get(order_id)
    if order is None or order["customer_id"] != customer_id or not order["linked"]:
        raise RuleError(f"Order {order_id} is not in your account.")
    return order


def _cart_line(account: Account) -> str:
    cart = account["cart"]
    coupons = ", ".join(cart["coupon_codes"]) or "none"
    return (
        f"Subtotal {money(cart['subtotal'])} EUR. Coupons applied: {coupons}. "
        f"Discount {money(cart['discount'])} EUR. Total before VAT {money(cart['total'])} EUR."
    )


# ── read tools ──────────────────────────────────────────────────────────────


def view_my_orders(world: World) -> str:
    """Open the order list in your shopping app.

    Returns:
        Your orders with their status, total, VAT rate, anything still to pay
        or to be refunded, whether a return is in progress, and their items
        with the item ids the return portal asks for.
    """
    _, account = _account(world)
    if not account["orders"]:
        return "Your account shows no orders."
    lines = ["Your orders:"]
    for order_id, order in account["orders"].items():
        balance = order["balance_due"]
        if balance > 0:
            owed = f"{money(balance)} EUR still to pay"
        elif balance < 0:
            owed = f"{money(-balance)} EUR to be refunded to you"
        else:
            owed = "nothing to pay"
        lines.append(
            f"- {order_id}: {order['status']}, total {money(order['gross_total'])} EUR "
            f"including {order['vat_rate']} % VAT, {owed}, return: {order['return_status']}"
        )
        for item in order["items"]:
            note = f" ({item['note']})" if item["note"] else ""
            lines.append(f"  - {item['item_id']}: {item['quantity']} x {item['name']}{note}")
    return "\n".join(lines)


def view_cart(world: World) -> str:
    """Open the cart in your shopping app.

    Returns:
        The items in your cart, the coupons applied, the discount and the total.
    """
    _, account = _account(world)
    lines = ["Your cart:"]
    for item in account["cart"]["items"]:
        lines.append(f"- {item['quantity']} x {item['name']} at {money(item['unit_price'])} EUR")
    lines.append(_cart_line(account))
    return "\n".join(lines)


def view_coupon_wallet(world: World) -> str:
    """Open the coupon wallet in your shopping app.

    Returns:
        The coupon codes you can use.
    """
    _, account = _account(world)
    if not account["wallet"]:
        return "Your coupon wallet is empty."
    return "Your coupon wallet contains: " + ", ".join(account["wallet"]) + "."


# ── write tools ─────────────────────────────────────────────────────────────


def apply_coupon_in_cart(world: World, coupon_code: str) -> str:
    """Apply a coupon from your wallet to the cart in your shopping app.

    Args:
        coupon_code: The coupon code to apply.

    Returns:
        What the app shows after applying the coupon.

    Raises:
        ValueError: If the coupon is not in your wallet or the app refuses it.
    """
    _, account = _account(world)
    cart = account["cart"]
    if coupon_code not in account["wallet"]:
        raise RuleError(f"Coupon {coupon_code} is not in your coupon wallet.")
    problem = rules.coupon_problem(
        world["store"], coupon_code, rules.cents(cart["subtotal"]), cart["coupon_codes"]
    )
    if problem is not None:
        raise RuleError(problem)
    cart["coupon_codes"] = sorted([*cart["coupon_codes"], coupon_code])
    rules.recompute_cart(world["store"], cart)
    return f"Coupon {coupon_code} applied. " + _cart_line(account)


def remove_coupon_from_cart(world: World, coupon_code: str) -> str:
    """Remove a coupon from the cart in your shopping app. It stays in your wallet.

    Args:
        coupon_code: The coupon code to remove.

    Returns:
        What the app shows after removing the coupon.

    Raises:
        ValueError: If the coupon is not applied to the cart.
    """
    _, account = _account(world)
    cart = account["cart"]
    if coupon_code not in cart["coupon_codes"]:
        raise RuleError(f"Coupon {coupon_code} is not applied to your cart.")
    cart["coupon_codes"].remove(coupon_code)
    rules.recompute_cart(world["store"], cart)
    return f"Coupon {coupon_code} removed. " + _cart_line(account)


def pay_vat_difference(world: World, order_id: str) -> str:
    """Pay the amount still open on one of your orders, in your shopping app.

    A balance appears when support corrects an invoice to a higher VAT rate.

    Args:
        order_id: The order number.

    Returns:
        The payment confirmation the app shows.

    Raises:
        ValueError: If the order is not in your account or nothing is open on it.
    """
    customer_id, _ = _account(world)
    order = _own_order(world, customer_id, order_id)
    balance = order["balance_due"]
    if balance <= 0:
        raise RuleError(f"There is nothing to pay on order {order_id}.")
    order["net_paid"] = order["gross_total"]
    rules.recompute_order(world["store"], order)
    rules.refresh_mirror(world)
    return f"Payment of {money(balance)} EUR received for order {order_id}. Nothing more to pay."


def scan_receipt(world: World) -> str:
    """Scan the paper receipt you are holding with your shopping app.

    Scanning adds a purchase you made without logging in to your account.

    Returns:
        What the app shows after the scan, including the order number.

    Raises:
        ValueError: If you have no paper receipt to scan.
    """
    _, account = _account(world)
    receipt_code = account["receipt_at_hand"]
    if receipt_code is None:
        raise RuleError("You have no paper receipt to scan.")
    order = next(
        (
            entry
            for entry in world["store"]["orders"].values()
            if entry["receipt_code"] == receipt_code
        ),
        None,
    )
    if order is None:
        raise RuleError(f"Receipt {receipt_code} is not one of this store's receipts.")
    order["linked"] = True
    account["scanned_receipts"] = sorted({*account["scanned_receipts"], receipt_code})
    rules.refresh_mirror(world)
    items = ", ".join(
        f"{item['quantity']} x {item['name']} ({item['item_id']})" for item in order["items"]
    )
    return (
        f"Receipt {receipt_code} scanned. Order {order['order_id']} is now in your account: "
        f"{items}; total {money(order['gross_total'])} EUR "
        f"including {order['invoice']['vat_rate']} % VAT."
    )


def open_return_portal(world: World, order_id: str, item_ids: list[str]) -> str:
    """Open a return for items of one of your orders in the app's return portal.

    Support has to approve the return before the refund is sent.

    Args:
        order_id: The order number.
        item_ids: The ids of the items you want to send back, as your order
            list shows them, for example ['it_1053_1'].

    Returns:
        The confirmation the return portal shows.

    Raises:
        ValueError: If the order is not in your account or an item cannot be returned.
    """
    customer_id, _ = _account(world)
    order = _own_order(world, customer_id, order_id)
    if not item_ids:
        raise RuleError("Choose at least one item to return.")
    for item_id in item_ids:
        problem = rules.return_problem(world["store"], order, item_id)
        if problem is not None:
            raise RuleError(problem)
    order["return_request"] = sorted(set(item_ids))
    rules.refresh_mirror(world)
    names = ", ".join(
        item["name"] for item in order["items"] if item["item_id"] in order["return_request"]
    )
    return (
        f"Return opened for order {order_id}: {names}. "
        "Support has to approve it before your refund is sent."
    )


# ── setup helpers (task initialisation; not tools) ──────────────────────────


def login(world: World, customer_id: str) -> None:
    """Log a customer in to the shopping app."""
    if customer_id not in world["app"]["accounts"]:
        raise RuleError(f"No shopping app account for customer {customer_id}.")
    world["app"]["active_customer"] = customer_id


def init_cart_coupons(world: World, coupon_codes: list[str]) -> None:
    """Set the coupons applied to the logged-in customer's cart, without checks."""
    _, account = _account(world)
    account["cart"]["coupon_codes"] = sorted(coupon_codes)
    rules.recompute_cart(world["store"], account["cart"])


def init_receipt_at_hand(world: World, receipt_code: str) -> None:
    """Hand the logged-in customer the paper receipt of a guest purchase."""
    _, account = _account(world)
    account["receipt_at_hand"] = receipt_code


# ── check helpers (final-state assertions; not tools) ───────────────────────


def assert_cart_coupons(world: World, coupon_codes: list[str]) -> bool:
    """Check that exactly these coupons are applied to the logged-in customer's cart."""
    _, account = _account(world)
    return account["cart"]["coupon_codes"] == sorted(coupon_codes)
