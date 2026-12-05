"""Tests for the two tool sides (taskgen.desk, taskgen.shopper) and taskgen.registry."""

import inspect

import pytest

from taskgen import desk, registry, rules, shopper
from taskgen.model import Order, World
from taskgen.rules import RuleError
from taskgen.world import GUEST, INVOICED, PENDING, RETURNABLE, order_id

P5, V5, D5, G5 = (order_id("C05", role) for role in (PENDING, INVOICED, RETURNABLE, GUEST))


def stored(world: World, order: str) -> Order:
    return world["store"]["orders"][order]


# ── the agent's read tools ──────────────────────────────────────────────────


def test_find_customer_by_email_ignores_case_and_spaces(world: World) -> None:
    found = desk.find_customer_by_email(world, "  Giulia.Romano@Example.com ")
    assert found["customer_id"] == "C05"
    with pytest.raises(RuleError, match="No customer found with email nobody@example.com"):
        desk.find_customer_by_email(world, "nobody@example.com")


def test_lookups_return_copies_and_refuse_unknown_keys(world: World) -> None:
    assert desk.get_customer(world, "C05")["name"] == "Giulia Romano"
    assert desk.get_coupon_details(world, "WELCOME10")["stackable"] is False
    assert desk.get_vat_settings(world)["destination_vat_since"] == "2026-09-01"
    order = desk.get_order_details(world, V5)
    order["status"] = "tampered"
    desk.get_vat_settings(world)["rates"]["DE"] = 0
    assert stored(world, V5)["status"] == "delivered"
    assert world["store"]["vat"]["rates"]["DE"] == 19
    with pytest.raises(RuleError, match="Customer C99 not found"):
        desk.get_customer(world, "C99")
    with pytest.raises(RuleError, match="Order #ORD-9 not found"):
        desk.get_order_details(world, "#ORD-9")
    with pytest.raises(RuleError, match="Coupon NOPE does not exist"):
        desk.get_coupon_details(world, "NOPE")


# ── the agent's write tools ─────────────────────────────────────────────────


def test_assign_coupon_moves_a_promised_coupon_into_the_wallet(world: World) -> None:
    with pytest.raises(RuleError, match="Coupon SORRY8 was not promised to customer C05"):
        desk.assign_coupon_to_customer(world, "C05", "SORRY8")
    desk.init_promise_coupon(world, "C05", "SORRY8")
    assert not desk.assert_coupon_assigned(world, "C05", "SORRY8")
    updated = desk.assign_coupon_to_customer(world, "C05", "SORRY8")
    assert (updated["coupons"], updated["promised_coupons"]) == (["SORRY8"], [])
    assert world["app"]["accounts"]["C05"]["wallet"] == ["SORRY8"]
    assert desk.assert_coupon_assigned(world, "C05", "SORRY8")
    assert not desk.assert_coupon_assigned(world, "C05", "SPRING5")


def test_apply_coupon_to_order_uses_the_coupon_up_and_leaves_a_credit(world: World) -> None:
    with pytest.raises(RuleError, match="coupons can only be applied to pending orders"):
        desk.apply_coupon_to_order(world, V5, "BULK12")
    with pytest.raises(RuleError, match="Coupon BULK12 is not in the customer's coupon wallet"):
        desk.apply_coupon_to_order(world, P5, "BULK12")
    desk.init_grant_coupon(world, "C05", "BULK12")
    desk.init_grant_coupon(world, "C05", "SAVE20")
    with pytest.raises(RuleError, match="Coupon SAVE20 expired on 2026-09-30"):
        desk.apply_coupon_to_order(world, P5, "SAVE20")
    assert not desk.assert_order_coupons(world, P5, ["BULK12"])
    order = desk.apply_coupon_to_order(world, P5, "BULK12")  # 12 % of 244.00
    assert (order["coupon_codes"], order["discount"]) == (["BULK12"], 29.28)
    assert (order["gross_total"], order["balance_due"]) == (267.94, -35.72)
    assert world["store"]["customers"]["C05"]["coupons"] == ["SAVE20"]
    assert world["app"]["accounts"]["C05"]["wallet"] == ["SAVE20"]
    assert desk.assert_order_coupons(world, P5, ["BULK12"])
    assert not desk.assert_settled(world, P5)
    assert desk.refund_order_credit(world, P5)["balance_due"] == 0.0
    assert desk.assert_settled(world, P5)
    with pytest.raises(RuleError, match="has no credit to refund"):
        desk.refund_order_credit(world, P5)


def test_issue_invoice_prints_what_it_is_told_and_never_moves_money(world: World) -> None:
    assert desk.assert_invoice(world, V5, 22, None, False)
    lower = desk.issue_invoice(world, V5, 19)
    assert lower["invoice"] == {"vat_rate": 19, "vat_id": None, "reverse_charge": False}
    assert (lower["gross_total"], lower["net_paid"], lower["balance_due"]) == (
        184.93,
        189.59,
        -4.66,
    )
    assert not desk.assert_invoice(world, V5, 22, None, False)
    zero = desk.issue_invoice(world, V5, 0, "IT12345678901", True)
    assert (zero["vat_amount"], zero["balance_due"]) == (0.0, -34.19)
    assert desk.assert_invoice(world, V5, 0, "IT12345678901", True)
    assert world["app"]["accounts"]["C05"]["orders"][V5]["vat_rate"] == 0


def test_issue_invoice_refuses_malformed_requests(world: World) -> None:
    with pytest.raises(RuleError, match="VAT ID DE12 is not valid"):
        desk.issue_invoice(world, V5, 19, "DE12")
    with pytest.raises(RuleError, match="go together"):
        desk.issue_invoice(world, V5, 0)
    with pytest.raises(RuleError, match="go together"):
        desk.issue_invoice(world, V5, 19, "IT12345678901", True)
    with pytest.raises(RuleError, match="needs the customer's VAT ID"):
        desk.issue_invoice(world, V5, 0, None, True)
    with pytest.raises(RuleError, match="7 % is not a VAT rate this store uses"):
        desk.issue_invoice(world, V5, 7)
    desk.cancel_order(world, P5)
    with pytest.raises(RuleError, match="is cancelled; it cannot be invoiced"):
        desk.issue_invoice(world, P5, 22)
    assert stored(world, V5)["invoice"]["vat_rate"] == 22  # nothing was changed on the way


def test_approve_return_marks_the_items_and_refunds_them(world: World) -> None:
    with pytest.raises(RuleError, match="has no open return request"):
        desk.approve_return(world, D5)
    first, second, third = (item["item_id"] for item in stored(world, D5)["items"])
    stored(world, D5)["return_request"] = [first, third]
    assert not desk.assert_returned(world, D5, [first, third])
    order = desk.approve_return(world, D5)  # 14.20 and 2 x 48.00 go back, 2 x 32.50 stay
    assert [item["returned"] for item in order["items"]] == [True, False, True]
    assert (order["subtotal"], order["gross_total"], order["net_paid"]) == (65.0, 85.28, 85.28)
    assert (order["return_request"], order["balance_due"]) == ([], 0.0)
    assert desk.assert_returned(world, D5, [third, first])
    assert not desk.assert_returned(world, D5, [first])
    assert not desk.assert_returned(world, D5, [first, second, third])
    assert world["app"]["accounts"]["C05"]["orders"][D5]["return_status"] == "returned"


def test_approve_return_does_not_refund_more_than_was_paid(world: World) -> None:
    order = stored(world, D5)
    order["net_paid"] = 50.0  # the customer still owes most of the order
    order["return_request"] = [order["items"][0]["item_id"]]
    approved = desk.approve_return(world, D5)
    assert (approved["net_paid"], approved["balance_due"]) == (50.0, 152.4)
    stored(world, D5)["return_request"] = [order["items"][1]["item_id"]]
    assert not desk.assert_returned(world, D5, [order["items"][0]["item_id"]])  # request still open


def test_cancel_order_refunds_everything(world: World) -> None:
    with pytest.raises(RuleError, match="only pending orders can be cancelled"):
        desk.cancel_order(world, V5)
    assert not desk.assert_order_status(world, P5, "cancelled")
    order = desk.cancel_order(world, P5)
    assert (order["status"], order["gross_total"], order["net_paid"]) == ("cancelled", 0.0, 0.0)
    assert desk.assert_order_status(world, P5, "cancelled") and desk.assert_settled(world, P5)
    assert world["app"]["accounts"]["C05"]["orders"][P5]["status"] == "cancelled"


# ── the agent side's setup helpers ──────────────────────────────────────────


def test_setup_helpers_disturb_exactly_what_they_name(world: World) -> None:
    desk.init_misinvoice(world, V5, 19)
    order = stored(world, V5)
    assert order["invoice"] == {"vat_rate": 19, "vat_id": None, "reverse_charge": False}
    assert (order["gross_total"], order["net_paid"], order["balance_due"]) == (184.93, 184.93, 0.0)
    desk.init_backdate_order(world, V5, "2026-08-24", "2026-08-28")
    assert (order["placed_on"], order["delivered_on"]) == ("2026-08-24", "2026-08-28")
    desk.init_grant_coupon(world, "C05", "SPRING5")
    desk.init_grant_coupon(world, "C05", "SPRING5")  # granting twice changes nothing
    desk.init_promise_coupon(world, "C05", "SORRY8")
    desk.init_promise_coupon(world, "C05", "SORRY8")
    customer = world["store"]["customers"]["C05"]
    assert (customer["coupons"], customer["promised_coupons"]) == (["SPRING5"], ["SORRY8"])
    assert world["app"]["accounts"]["C05"]["wallet"] == ["SPRING5"]
    last = stored(world, D5)["items"][-1]["item_id"]
    desk.init_mark_final_sale(world, D5, last)
    assert [item["final_sale"] for item in stored(world, D5)["items"]] == [False, False, True]
    assert not desk.assert_linked(world, G5) and desk.assert_linked(world, D5)


# ── the customer's app ──────────────────────────────────────────────────────


def test_the_app_needs_a_logged_in_customer(world: World) -> None:
    with pytest.raises(RuleError, match="You are not logged in to the shopping app"):
        shopper.view_cart(world)
    with pytest.raises(RuleError, match="No shopping app account for customer C99"):
        shopper.login(world, "C99")
    shopper.login(world, "C05")
    assert world["app"]["active_customer"] == "C05"


def test_view_my_orders_reports_what_is_owed_in_either_direction(world: World) -> None:
    shopper.login(world, "C05")
    desk.issue_invoice(world, V5, 19)  # credit of 4.66
    stored(world, D5)["net_paid"] = 200.0  # 19.72 still to pay
    stored(world, D5)["return_request"] = ["it_1053_2"]
    stored(world, D5)["items"][0]["returned"] = True
    stored(world, D5)["items"][2]["final_sale"] = True
    rules.recompute_order(world["store"], stored(world, D5))
    rules.refresh_mirror(world)
    assert shopper.view_my_orders(world) == (
        "Your orders:\n"
        "- #ORD-1051: pending, total 303.66 EUR including 22 % VAT, nothing to pay, return: none\n"
        "  - it_1051_1: 2 x Camping stove\n"
        "  - it_1051_2: 2 x Mechanical keyboard\n"
        "- #ORD-1052: delivered, total 184.93 EUR including 19 % VAT, "
        "4.66 EUR to be refunded to you, return: none\n"
        "  - it_1052_1: 1 x Trail headlamp\n"
        "  - it_1052_2: 2 x Bluetooth speaker\n"
        "- #ORD-1053: delivered, total 202.40 EUR including 22 % VAT, "
        "2.40 EUR still to pay, return: requested\n"
        "  - it_1053_1: 1 x Action camera mount (returned)\n"
        "  - it_1053_2: 2 x Trail headlamp\n"
        "  - it_1053_3: 2 x Camping stove (final sale)"
    )
    for order in world["store"]["orders"].values():
        order["linked"] = False
    rules.refresh_mirror(world)
    assert shopper.view_my_orders(world) == "Your account shows no orders."


def test_cart_and_wallet_views(world: World) -> None:
    shopper.login(world, "C05")
    assert shopper.view_coupon_wallet(world) == "Your coupon wallet is empty."
    assert shopper.view_cart(world) == (
        "Your cart:\n"
        "- 1 x Dry bag 20L at 15.80 EUR\n"
        "- 1 x USB-C charger 65W at 24.90 EUR\n"
        "- 1 x Wireless mouse at 18.50 EUR\n"
        "Subtotal 59.20 EUR. Coupons applied: none. Discount 0.00 EUR. "
        "Total before VAT 59.20 EUR."
    )
    desk.init_grant_coupon(world, "C05", "SPRING5")
    desk.init_grant_coupon(world, "C05", "LOYAL3")
    assert shopper.view_coupon_wallet(world) == "Your coupon wallet contains: LOYAL3, SPRING5."


def test_cart_coupons_follow_the_coupon_rules(world: World) -> None:
    shopper.login(world, "C05")
    with pytest.raises(RuleError, match="Coupon SPRING5 is not in your coupon wallet"):
        shopper.apply_coupon_in_cart(world, "SPRING5")
    for code in ("SPRING5", "LOYAL3", "WELCOME10"):
        desk.init_grant_coupon(world, "C05", code)
    assert shopper.apply_coupon_in_cart(world, "SPRING5") == (
        "Coupon SPRING5 applied. Subtotal 59.20 EUR. Coupons applied: SPRING5. "
        "Discount 5.00 EUR. Total before VAT 54.20 EUR."
    )
    with pytest.raises(RuleError, match="Coupon WELCOME10 cannot be combined with SPRING5"):
        shopper.apply_coupon_in_cart(world, "WELCOME10")
    assert "Coupons applied: LOYAL3, SPRING5. Discount 6.78 EUR" in shopper.apply_coupon_in_cart(
        world, "LOYAL3"
    )
    assert shopper.assert_cart_coupons(world, ["SPRING5", "LOYAL3"])
    with pytest.raises(RuleError, match="Coupon WELCOME10 is not applied to your cart"):
        shopper.remove_coupon_from_cart(world, "WELCOME10")
    assert shopper.remove_coupon_from_cart(world, "SPRING5") == (
        "Coupon SPRING5 removed. Subtotal 59.20 EUR. Coupons applied: LOYAL3. "
        "Discount 1.78 EUR. Total before VAT 57.42 EUR."
    )
    assert not shopper.assert_cart_coupons(world, ["SPRING5", "LOYAL3"])
    assert world["app"]["accounts"]["C05"]["wallet"] == ["LOYAL3", "SPRING5", "WELCOME10"]
    shopper.init_cart_coupons(world, ["WELCOME10", "SPRING5"])  # setup skips the checks
    cart = world["app"]["accounts"]["C05"]["cart"]
    assert (cart["coupon_codes"], cart["discount"]) == (["SPRING5", "WELCOME10"], 10.92)


def test_pay_vat_difference_settles_an_open_balance(world: World) -> None:
    shopper.login(world, "C05")
    with pytest.raises(RuleError, match="There is nothing to pay on order #ORD-1052"):
        shopper.pay_vat_difference(world, V5)
    desk.init_misinvoice(world, V5, 19)
    desk.issue_invoice(world, V5, 22)
    assert stored(world, V5)["balance_due"] == 4.66
    assert shopper.pay_vat_difference(world, V5) == (
        "Payment of 4.66 EUR received for order #ORD-1052. Nothing more to pay."
    )
    assert (stored(world, V5)["net_paid"], stored(world, V5)["balance_due"]) == (189.59, 0.0)
    assert world["app"]["accounts"]["C05"]["orders"][V5]["balance_due"] == 0.0
    for foreign in ("#ORD-9", order_id("C01", INVOICED), G5):  # unknown, someone else's, guest
        with pytest.raises(RuleError, match="is not in your account"):
            shopper.pay_vat_difference(world, foreign)


def test_scan_receipt_adds_the_guest_purchase_to_the_account(world: World) -> None:
    shopper.login(world, "C05")
    with pytest.raises(RuleError, match="You have no paper receipt to scan"):
        shopper.scan_receipt(world)
    shopper.init_receipt_at_hand(world, "RCPT-0000")
    with pytest.raises(RuleError, match="Receipt RCPT-0000 is not one of this store's receipts"):
        shopper.scan_receipt(world)
    shopper.init_receipt_at_hand(world, "RCPT-1054")
    message = shopper.scan_receipt(world)
    assert message == (
        "Receipt RCPT-1054 scanned. Order #ORD-1054 is now in your account: "
        "2 x Trail headlamp (it_1054_1), 1 x Thermo flask 1L (it_1054_2); "
        "total 110.90 EUR including 22 % VAT."
    )
    assert shopper.scan_receipt(world) == message  # scanning again changes nothing
    account = world["app"]["accounts"]["C05"]
    assert account["scanned_receipts"] == ["RCPT-1054"]
    assert desk.assert_linked(world, G5) and G5 in account["orders"]


def test_open_return_portal_takes_only_returnable_items(world: World) -> None:
    shopper.login(world, "C05")
    first, second, third = (item["item_id"] for item in stored(world, D5)["items"])
    with pytest.raises(RuleError, match="Choose at least one item to return"):
        shopper.open_return_portal(world, D5, [])
    with pytest.raises(RuleError, match="is not in your account"):
        shopper.open_return_portal(world, G5, ["x"])
    desk.init_mark_final_sale(world, D5, third)
    with pytest.raises(RuleError, match="is a final-sale item and cannot be returned"):
        shopper.open_return_portal(world, D5, [first, third])
    assert stored(world, D5)["return_request"] == []
    assert shopper.open_return_portal(world, D5, [second, first, second]) == (
        "Return opened for order #ORD-1053: Action camera mount, Trail headlamp. "
        "Support has to approve it before your refund is sent."
    )
    assert stored(world, D5)["return_request"] == [first, second]
    assert world["app"]["accounts"]["C05"]["orders"][D5]["return_status"] == "requested"
    shopper.open_return_portal(world, D5, [second])  # opening again replaces the request
    assert stored(world, D5)["return_request"] == [second]


# ── the registry ────────────────────────────────────────────────────────────


def test_call_tool_dispatches_by_side(world: World) -> None:
    registry.run_function(world, registry.USER, "login", {"customer_id": "C05"})
    assert (
        registry.call_tool(world, registry.AGENT, "get_customer", {"customer_id": "C05"})
        == (world["store"]["customers"]["C05"])
    )
    assert registry.call_tool(world, registry.USER, "view_coupon_wallet", {}) == (
        "Your coupon wallet is empty."
    )
    with pytest.raises(ValueError, match="Tool 'view_cart' not found"):
        registry.call_tool(world, registry.AGENT, "view_cart", {})  # the agent cannot see the cart
    with pytest.raises(ValueError, match="Tool 'cancel_order' not found"):
        registry.call_tool(world, registry.USER, "cancel_order", {"order_id": P5})
    with pytest.raises(ValueError, match="Unknown side: system"):
        registry.call_tool(world, "system", "get_customer", {"customer_id": "C05"})


def test_run_function_reaches_helpers_and_tools(world: World) -> None:
    grant = {"customer_id": "C05", "coupon_code": "SPRING5"}
    assert registry.run_function(world, registry.AGENT, "init_grant_coupon", grant) is None
    assert registry.run_function(world, registry.AGENT, "assert_linked", {"order_id": G5}) is False
    assert (
        registry.run_function(world, registry.AGENT, "get_vat_settings", {})
        == (world["store"]["vat"])
    )
    with pytest.raises(ValueError, match="Tool 'login' not found"):
        registry.run_function(world, registry.AGENT, "login", {"customer_id": "C05"})
    with pytest.raises(ValueError, match="Unknown side: nobody"):
        registry.run_function(world, "nobody", "login", {"customer_id": "C05"})


def test_the_tool_tables_match_the_decision_memo() -> None:
    assert {"apply_coupon_in_cart", "pay_vat_difference", "scan_receipt", "open_return_portal"} <= (
        set(registry.USER_TOOLS)
    )
    assert not set(registry.AGENT_TOOLS) & set(registry.USER_TOOLS)  # needed for solo mode
    assert not set(registry.AGENT_TOOLS) & set(registry.AGENT_HELPERS)
    assert not set(registry.USER_TOOLS) & set(registry.USER_HELPERS)
    writes = {name for name, spec in registry.AGENT_TOOLS.items() if spec.writes}
    assert writes == {
        "assign_coupon_to_customer",
        "apply_coupon_to_order",
        "issue_invoice",
        "refund_order_credit",
        "approve_return",
        "cancel_order",
    }
    assert {name for name, spec in registry.USER_TOOLS.items() if not spec.writes} == {
        "view_my_orders",
        "view_cart",
        "view_coupon_wallet",
    }


@pytest.mark.parametrize("name", [*registry.AGENT_TOOLS, *registry.USER_TOOLS])
def test_every_tool_documents_itself_for_the_harness(name: str) -> None:
    """The harness builds each tool's schema from this signature and docstring."""
    spec = {**registry.AGENT_TOOLS, **registry.USER_TOOLS}[name]
    assert spec.func.__name__ == name
    signature = inspect.signature(spec.func)
    parameters = list(signature.parameters.values())
    assert parameters[0].name == "world"
    documentation = inspect.getdoc(spec.func) or ""
    assert documentation.split("\n")[0].endswith(".")
    assert "Returns:" in documentation
    for parameter in parameters[1:]:
        assert parameter.annotation is not inspect.Parameter.empty
        assert f"    {parameter.name}: " in documentation, f"{name}: {parameter.name} undocumented"
    if name in registry.USER_TOOLS:  # the simulated customer reads plain sentences
        assert signature.return_annotation is str
