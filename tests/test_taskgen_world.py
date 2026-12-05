"""Tests for taskgen.world: the consistent, reproducible starting world."""

import json

import pytest

from taskgen import rules
from taskgen.cli import DEFAULT_SEED
from taskgen.model import DISTANCE_SELLING_THRESHOLD, TODAY, World
from taskgen.world import (
    CART_CATALOG,
    CATALOG,
    GUEST,
    INVOICED,
    PENDING,
    RETURNABLE,
    ROLES,
    build_world,
    customer_number,
    day,
    first_quantity,
    order_id,
    profile_of,
    stable_pick,
)


def test_stable_pick_depends_only_on_seed_and_key() -> None:
    # pinned: SHA-256 gives the same pick on every Python version and platform
    assert stable_pick(7, "a", 1) == 12133099721229610222
    assert stable_pick(7, "a", 2) == 14899753952732939133
    assert stable_pick(8, "a", 1) != stable_pick(7, "a", 1)


def test_ids_and_dates() -> None:
    assert customer_number("C05") == 5
    assert [order_id("C12", role) for role in ROLES] == [
        "#ORD-1121",
        "#ORD-1122",
        "#ORD-1123",
        "#ORD-1124",
    ]
    assert day("2026-11-16", -30) == "2026-10-17"
    assert day("2026-02-27", 2) == "2026-03-01"


@pytest.mark.parametrize(
    ("first_price", "rest", "minimum", "expected"),
    [
        (990, 1240, 12500, 12),  # 12 x 9.90 + 12.40 = 131.20, 11 would give 121.30
        (5000, 2500, 12500, 2),  # lands exactly on the minimum
        (2490, 9000, 5500, 1),  # the other lines already reach the minimum
        (2490, 3010, 5500, 1),  # exactly reached with one
    ],
)
def test_first_quantity_is_the_smallest_that_reaches_the_minimum(
    first_price: int, rest: int, minimum: int, expected: int
) -> None:
    assert first_quantity(first_price, rest, minimum) == expected
    assert expected * first_price + rest >= minimum


def test_the_cart_catalogue_stays_below_the_bulk_coupon(world: World) -> None:
    assert len(CATALOG) == 16 and len(CART_CATALOG) == 11  # the sizes the item picker relies on
    dearest_three = sum(sorted(price for _, price in CART_CATALOG)[-3:])
    assert dearest_three < world["store"]["coupons"]["BULK12"]["min_order_value"]


def test_the_world_has_twelve_customers_in_all_four_profiles(world: World) -> None:
    store = world["store"]
    assert list(store["customers"]) == [f"C{number:02d}" for number in range(1, 13)]
    profiles = [profile_of(store, customer_id) for customer_id in store["customers"]]
    assert profiles == (
        ["consumer_home"] * 2
        + ["consumer_abroad"] * 5
        + ["business_home"] * 2
        + ["business_abroad"] * 3
    )
    for customer in store["customers"].values():
        assert customer["vat_id"] is None or rules.is_valid_vat_id(customer["vat_id"])
        assert customer["vat_id"] is None or customer["vat_id"][:2] == customer["country"]
        assert (customer["coupons"], customer["promised_coupons"]) == ([], [])
    assert store["today"] == TODAY
    assert store["vat"]["cross_border_sales_ytd"] > DISTANCE_SELLING_THRESHOLD


def test_every_customer_has_one_order_per_role(world: World) -> None:
    store = world["store"]
    assert len(store["orders"]) == 48
    for customer_id, customer in store["customers"].items():
        pending, invoiced, returnable, guest = (
            store["orders"][order_id(customer_id, role)] for role in ROLES
        )
        assert pending["status"] == "pending" and pending["delivered_on"] is None
        assert pending["subtotal"] >= 125.0  # BULK12 can be applied
        assert invoiced["status"] == "delivered" and invoiced["placed_on"] >= "2026-10-05"
        assert returnable["status"] == "delivered" and len(returnable["items"]) == 3
        assert guest["status"] == "delivered" and not guest["linked"]
        assert pending["linked"] and invoiced["linked"] and returnable["linked"]
        for order in (pending, invoiced, returnable, guest):
            assert order["customer_id"] == customer_id
            assert order["ship_to_country"] == customer["country"]
            assert len({item["name"] for item in order["items"]}) == len(order["items"])
            assert order["receipt_code"] == "RCPT-" + order["order_id"][5:]
        for delivered in (returnable, guest):  # both can still be returned today
            first = delivered["items"][0]["item_id"]
            assert rules.return_problem(store, delivered, first) is None


def test_the_world_starts_consistent_with_the_policy(world: World) -> None:
    store = world["store"]
    for order in store["orders"].values():
        assert order["invoice"] == rules.applicable_invoice(store, order)
        assert order["balance_due"] == 0.0 and order["net_paid"] == order["gross_total"]
        assert order["return_request"] == []
        assert not any(item["returned"] or item["final_sale"] for item in order["items"])
    rates = {order["invoice"]["vat_rate"] for order in store["orders"].values()}
    assert rates == {0, 19, 20, 21, 22}  # every treatment occurs in the starting world


def test_every_cart_reaches_the_welcome_coupon_but_not_the_bulk_coupon(world: World) -> None:
    for customer_id, account in world["app"]["accounts"].items():
        cart = account["cart"]
        assert 55.0 <= cart["subtotal"] < 120.0, customer_id
        assert cart["coupon_codes"] == [] and cart["total"] == cart["subtotal"]
        assert len(cart["items"]) == 3
        assert account["receipt_at_hand"] is None and account["scanned_receipts"] == []
        assert account["wallet"] == []
        assert list(account["orders"]) == [
            order_id(customer_id, role) for role in (PENDING, INVOICED, RETURNABLE)
        ]
        assert order_id(customer_id, GUEST) not in account["orders"]
    assert world["app"]["active_customer"] is None


def test_the_world_is_reproducible_and_plain_json(world: World) -> None:
    assert build_world(DEFAULT_SEED) == world
    assert build_world(DEFAULT_SEED + 1) != world
    assert json.loads(json.dumps(world)) == world
