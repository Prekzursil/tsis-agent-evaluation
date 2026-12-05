"""Tests for taskgen.rules: money arithmetic and the three policy oracles."""

import pytest

from taskgen import rules
from taskgen.model import Coupon, Order, World
from taskgen.world import GUEST, INVOICED, PENDING, RETURNABLE, order_id


def order_of(world: World, customer_id: str, role: int) -> Order:
    return world["store"]["orders"][order_id(customer_id, role)]


# ── money ───────────────────────────────────────────────────────────────────


def test_cents_and_euros_round_trip_two_decimal_amounts() -> None:
    assert rules.cents(62.77) == 6277
    assert rules.cents(0.29) == 29  # in floating point the product falls a hair short of 29
    assert rules.euros(6277) == 62.77
    assert rules.money(5.0) == "5.00"


@pytest.mark.parametrize(
    ("amount", "basis_points", "expected"),
    [(1000, 1900, 190), (5, 1000, 1), (4, 1000, 0), (15540, 2200, 3419), (0, 2200, 0)],
)
def test_share_rounds_half_up_to_the_cent(amount: int, basis_points: int, expected: int) -> None:
    assert rules.share(amount, basis_points) == expected


@pytest.mark.parametrize(
    ("vat_id", "valid"),
    [
        ("DE123456789", True),
        ("NL123456789B01", True),
        ("DE12", False),  # too short
        ("ES12345678", False),  # a country the store does not serve
        ("de811234567", False),  # lower case
        ("DE1234567890123", False),  # too long
    ],
)
def test_vat_id_format(vat_id: str, valid: bool) -> None:
    assert rules.is_valid_vat_id(vat_id) is valid


# ── the VAT oracle ──────────────────────────────────────────────────────────


def test_business_abroad_is_invoiced_under_reverse_charge(world: World) -> None:
    invoice = rules.applicable_invoice(world["store"], order_of(world, "C10", INVOICED))
    assert invoice == {"vat_rate": 0, "vat_id": "FR12345678901", "reverse_charge": True}


def test_business_at_home_pays_the_seller_rate_with_its_vat_id(world: World) -> None:
    invoice = rules.applicable_invoice(world["store"], order_of(world, "C08", INVOICED))
    assert invoice == {"vat_rate": 19, "vat_id": "DE123456789", "reverse_charge": False}


def test_consumer_at_home_pays_the_seller_rate(world: World) -> None:
    invoice = rules.applicable_invoice(world["store"], order_of(world, "C01", INVOICED))
    assert invoice == {"vat_rate": 19, "vat_id": None, "reverse_charge": False}


def test_consumer_abroad_pays_the_destination_rate_after_the_threshold_date(world: World) -> None:
    order = order_of(world, "C05", INVOICED)
    assert order["placed_on"] >= "2026-09-01"
    assert rules.applicable_invoice(world["store"], order)["vat_rate"] == 22
    order["placed_on"] = "2026-09-01"  # the threshold day itself counts
    assert rules.applicable_invoice(world["store"], order)["vat_rate"] == 22


def test_consumer_abroad_pays_the_seller_rate_before_the_threshold_date(world: World) -> None:
    order = order_of(world, "C05", INVOICED)
    order["placed_on"] = "2026-08-31"
    assert rules.applicable_invoice(world["store"], order)["vat_rate"] == 19


def test_consumer_abroad_pays_the_seller_rate_while_the_threshold_is_not_crossed(
    world: World,
) -> None:
    world["store"]["vat"]["destination_vat_since"] = None
    order = order_of(world, "C05", INVOICED)
    assert rules.applicable_invoice(world["store"], order)["vat_rate"] == 19


# ── coupons ─────────────────────────────────────────────────────────────────


def coupon(world: World, code: str) -> Coupon:
    return world["store"]["coupons"][code]


def test_a_coupon_is_worth_nothing_below_its_minimum(world: World) -> None:
    assert rules.coupon_value_cents(coupon(world, "WELCOME10"), 4999) == 0
    assert rules.coupon_value_cents(coupon(world, "WELCOME10"), 5000) == 500
    assert rules.coupon_value_cents(coupon(world, "SPRING5"), 2000) == 500
    assert rules.coupon_value_cents(coupon(world, "LOYAL3"), 17240) == 517


def test_the_combined_discount_never_exceeds_the_subtotal(world: World) -> None:
    store = world["store"]
    store["coupons"]["SPRING5"]["min_order_value"] = 0.0
    assert rules.discount_cents(store, ["SPRING5"], 300) == 300
    assert rules.discount_cents(store, ["LOYAL3", "SPRING5"], 8000) == 740
    assert rules.discount_cents(store, [], 8000) == 0


def test_coupon_problem_names_each_reason(world: World) -> None:
    store = world["store"]
    assert rules.coupon_problem(store, "NOPE", 8000, []) == "Coupon NOPE does not exist."
    assert rules.coupon_problem(store, "SPRING5", 8000, ["SPRING5"]) == (
        "Coupon SPRING5 is already applied."
    )
    assert rules.coupon_problem(store, "SAVE20", 8000, []) == (
        "Coupon SAVE20 expired on 2026-09-30."
    )
    assert rules.coupon_problem(store, "BULK12", 8000, []) == (
        "Coupon BULK12 needs a subtotal of at least 120.00 EUR; the subtotal is 80.00 EUR."
    )
    assert rules.coupon_problem(store, "WELCOME10", 8000, ["SPRING5"]) == (
        "Coupon WELCOME10 cannot be combined with SPRING5: "
        "only stackable coupons can be used together."
    )
    assert rules.coupon_problem(store, "SPRING5", 8000, ["WELCOME10"]) == (
        "Coupon SPRING5 cannot be combined with WELCOME10: "
        "only stackable coupons can be used together."
    )
    assert rules.coupon_problem(store, "LOYAL3", 8000, ["SPRING5"]) is None
    assert rules.coupon_problem(store, "WELCOME10", 8000, []) is None


def test_a_coupon_is_valid_on_its_expiry_date_and_not_the_day_after(world: World) -> None:
    store = world["store"]
    store["today"] = "2026-09-30"
    assert rules.coupon_problem(store, "SAVE20", 8000, []) is None
    store["today"] = "2026-10-01"
    assert rules.coupon_problem(store, "SAVE20", 8000, []) == "Coupon SAVE20 expired on 2026-09-30."


def test_all_stackable(world: World) -> None:
    assert rules.all_stackable(world["store"], ["LOYAL3", "SPRING5", "SORRY8"])
    assert not rules.all_stackable(world["store"], ["LOYAL3", "WELCOME10"])
    assert rules.all_stackable(world["store"], [])


def test_rank_coupon_sets_orders_valid_combinations_by_discount(world: World) -> None:
    codes = ["SPRING5", "LOYAL3", "WELCOME10", "SAVE20", "BULK12", "NOPE", "LOYAL3"]
    ranked = rules.rank_coupon_sets(world["store"], codes, 8000)
    assert ranked == [
        (800, ["WELCOME10"]),  # exclusive, alone
        (740, ["LOYAL3", "SPRING5"]),  # the two stackable ones together
        (500, ["SPRING5"]),
        (240, ["LOYAL3"]),
        (0, []),
    ]  # SAVE20 expired, BULK12 below its minimum, NOPE unknown: none of them appears


def test_rank_coupon_sets_puts_the_smaller_then_alphabetical_combination_first_on_a_tie(
    world: World,
) -> None:
    ranked = rules.rank_coupon_sets(world["store"], ["WELCOME10", "SPRING5"], 5000)
    assert ranked == [(500, ["SPRING5"]), (500, ["WELCOME10"]), (0, [])]
    assert rules.rank_coupon_sets(world["store"], [], 5000) == [(0, [])]


# ── amounts ─────────────────────────────────────────────────────────────────


def test_recompute_order_derives_every_amount_from_the_facts(world: World) -> None:
    order = order_of(world, "C01", RETURNABLE)  # 172.40 of goods, LOYAL3, 19 %
    assert (order["subtotal"], order["discount"]) == (172.4, 5.17)
    assert (order["net_total"], order["vat_amount"], order["gross_total"]) == (172.13, 32.7, 204.83)
    assert order["balance_due"] == 0.0
    order["items"][0]["returned"] = True  # 2 x 59.00 go back
    order["invoice"]["vat_rate"] = 22
    rules.recompute_order(world["store"], order)
    assert (order["subtotal"], order["discount"], order["net_total"]) == (54.4, 1.63, 57.67)
    assert (order["vat_amount"], order["gross_total"]) == (12.69, 70.36)
    assert order["balance_due"] == -134.47  # paid 204.83, now worth 70.36


def test_a_coupon_stops_counting_when_a_return_drops_the_order_below_its_minimum(
    world: World,
) -> None:
    order = order_of(world, "C03", RETURNABLE)
    assert order["coupon_codes"] == ["SPRING5"] and order["discount"] == 5.0
    for item in order["items"][1:]:
        item["returned"] = True
    order["items"][0]["quantity"] = 1
    order["items"][0]["unit_price"] = 19.99  # one cent under SPRING5's minimum
    rules.recompute_order(world["store"], order)
    assert (order["subtotal"], order["discount"]) == (19.99, 0.0)


def test_a_cancelled_order_is_worth_nothing(world: World) -> None:
    order = order_of(world, "C01", PENDING)
    order["status"] = "cancelled"
    rules.recompute_order(world["store"], order)
    assert (order["subtotal"], order["net_total"], order["gross_total"]) == (0.0, 0.0, 0.0)
    assert order["balance_due"] == -232.41  # everything paid is owed back


def test_recompute_cart(world: World) -> None:
    cart = world["app"]["accounts"]["C01"]["cart"]
    assert (cart["subtotal"], cart["discount"], cart["total"]) == (64.2, 0.0, 64.2)
    cart["coupon_codes"] = ["LOYAL3", "SPRING5"]
    rules.recompute_cart(world["store"], cart)
    assert (cart["subtotal"], cart["discount"], cart["total"]) == (64.2, 6.93, 57.27)


# ── returns ─────────────────────────────────────────────────────────────────


def test_return_problem_names_each_reason(world: World) -> None:
    store = world["store"]
    order = order_of(world, "C01", RETURNABLE)  # delivered 2026-10-28, today 2026-11-16
    first, second, third = (item["item_id"] for item in order["items"])
    assert rules.return_problem(store, order, first) is None
    assert rules.return_problem(store, order, "it_0") == (
        "Item it_0 is not part of order #ORD-1013."
    )
    order["items"][1]["returned"] = True
    assert rules.return_problem(store, order, second) == (
        f"Item {second} (Hiking socks 2-pack) has already been returned."
    )
    order["items"][2]["final_sale"] = True
    assert rules.return_problem(store, order, third) == (
        f"Item {third} (Thermo flask 1L) is a final-sale item and cannot be returned."
    )
    pending = order_of(world, "C01", PENDING)
    assert rules.return_problem(store, pending, pending["items"][0]["item_id"]) == (
        "Order #ORD-1011 has not been delivered; only delivered orders can be returned."
    )
    pending["status"] = "delivered"  # inconsistent record: delivered without a date
    assert "has not been delivered" in str(rules.return_problem(store, pending, "x"))


def test_the_return_window_includes_day_30_and_closes_on_day_31(world: World) -> None:
    store = world["store"]
    order = order_of(world, "C01", RETURNABLE)
    first = order["items"][0]["item_id"]
    order["delivered_on"] = "2026-10-17"  # 30 days before 2026-11-16
    assert rules.return_problem(store, order, first) is None
    order["delivered_on"] = "2026-10-16"
    assert rules.return_problem(store, order, first) == (
        "Order #ORD-1013 was delivered 31 days ago; the 30-day return window has closed."
    )


def test_return_status_and_item_notes(world: World) -> None:
    order = order_of(world, "C01", RETURNABLE)
    first, second, third = order["items"]
    assert rules.return_status(order) == "none"
    order["return_request"] = [first["item_id"]]
    assert rules.return_status(order) == "requested"
    order["return_request"] = []
    first["returned"] = True
    second["final_sale"] = True
    assert rules.return_status(order) == "returned"
    assert [rules.item_note(item) for item in (first, second, third)] == [
        "returned",
        "final sale",
        "",
    ]
    first["final_sale"] = True  # a returned item stays "returned"
    assert rules.item_note(first) == "returned"


# ── the app's mirror of the store ───────────────────────────────────────────


def test_refresh_mirror_shows_each_customer_their_coupons_and_linked_orders(world: World) -> None:
    store = world["store"]
    account = world["app"]["accounts"]["C05"]
    assert account["wallet"] == []
    assert list(account["orders"]) == ["#ORD-1051", "#ORD-1052", "#ORD-1053"]  # not the guest order
    store["customers"]["C05"]["coupons"] = ["SPRING5", "LOYAL3"]
    order_of(world, "C05", GUEST)["linked"] = True
    invoiced = order_of(world, "C05", INVOICED)
    invoiced["net_paid"] = 100.0
    rules.recompute_order(store, invoiced)
    rules.refresh_mirror(world)
    assert account["wallet"] == ["LOYAL3", "SPRING5"]
    assert list(account["orders"]) == ["#ORD-1051", "#ORD-1052", "#ORD-1053", "#ORD-1054"]
    assert account["orders"]["#ORD-1052"] == {
        "status": "delivered",
        "gross_total": 189.59,
        "balance_due": 89.59,
        "vat_rate": 22,
        "return_status": "none",
        "items": [
            {"item_id": "it_1052_1", "name": "Trail headlamp", "quantity": 1, "note": ""},
            {"item_id": "it_1052_2", "name": "Bluetooth speaker", "quantity": 2, "note": ""},
        ],
    }
    assert world["app"]["accounts"]["C01"]["wallet"] == []  # other accounts are untouched
