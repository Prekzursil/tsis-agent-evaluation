"""The catalogue of atomic issues the generator composes tasks from.

An issue is the tau2 paper's atomic subtask ``({f_init}, {f_sol}, {f_assert})``:

* ``setup``  - f_init: setup function calls that put the issue into the world;
* ``solve``  - f_sol: the tool calls, by the agent or by the customer, that resolve it;
* ``expect`` - f_assert: assertions on the final state.

Issues come in groups of mutually exclusive variants, one group per thing a
customer has (a pending order, an invoiced order, a returnable order, a guest
purchase, the cart). A task takes at most one issue per group, so its issues
never fight over the same record, and the number of issues is the difficulty.

``solve`` and ``expect`` take their targets from the issue's own definition
or from the oracles in ``taskgen.rules``, never from the state they are about
to check.
"""

import copy
from collections.abc import Callable
from dataclasses import dataclass

from taskgen import rules
from taskgen.model import COUNTRY_NAMES, World
from taskgen.registry import AGENT, USER
from taskgen.world import GUEST, INVOICED, PENDING, RETURNABLE, order_id

GROUPS = ("order", "vat", "return", "receipt", "cart")
ANY_PROFILE = ("consumer_home", "consumer_abroad", "business_home", "business_abroad")


class GenerationError(RuntimeError):
    """The generator met a task it must not emit."""


@dataclass(frozen=True)
class Call:
    """A function call on one side's environment: a setup step or an assertion."""

    env_type: str
    func_name: str
    arguments: dict[str, object]


@dataclass(frozen=True)
class Step:
    """One tool call of the reference solution, by the agent or by the customer."""

    requestor: str
    name: str
    arguments: dict[str, object]


@dataclass(frozen=True)
class Brief:
    """What the simulated customer is told about one issue."""

    want: str
    known: str
    unknown: str
    behaviour: str


@dataclass(frozen=True)
class Issue:
    """An atomic subtask. See the module docstring."""

    name: str
    group: str
    profiles: tuple[str, ...]
    purpose: str
    policy: str
    setup: Callable[[World, str], list[Call]]
    solve: Callable[[World, str], list[Step]]
    expect: Callable[[World, str], list[Call]]
    brief: Callable[[World, str], Brief]


def _no_setup(world: World, customer_id: str) -> list[Call]:
    return []


# ── group "order": the pending order ────────────────────────────────────────

ORDER_COUPON = "BULK12"


def _order_coupon_setup(world: World, customer_id: str) -> list[Call]:
    grant: dict[str, object] = {"customer_id": customer_id, "coupon_code": ORDER_COUPON}
    return [Call(AGENT, "init_grant_coupon", grant)]


def _order_coupon_solve(world: World, customer_id: str) -> list[Step]:
    pending = order_id(customer_id, PENDING)
    return [
        Step(AGENT, "apply_coupon_to_order", {"order_id": pending, "coupon_code": ORDER_COUPON}),
        Step(AGENT, "refund_order_credit", {"order_id": pending}),
    ]


def _order_coupon_expect(world: World, customer_id: str) -> list[Call]:
    pending = order_id(customer_id, PENDING)
    return [
        Call(AGENT, "assert_order_coupons", {"order_id": pending, "coupon_codes": [ORDER_COUPON]}),
        Call(AGENT, "assert_settled", {"order_id": pending}),
    ]


def _order_coupon_brief(world: World, customer_id: str) -> Brief:
    pending = order_id(customer_id, PENDING)
    return Brief(
        want=(
            f"You want your {ORDER_COUPON} coupon applied to your order {pending}, which has "
            "not shipped yet, and the difference paid back to you."
        ),
        known=f"Your pending order is {pending}. You already paid for it in full.",
        unknown="",
        behaviour="",
    )


def _order_cancel_solve(world: World, customer_id: str) -> list[Step]:
    return [Step(AGENT, "cancel_order", {"order_id": order_id(customer_id, PENDING)})]


def _order_cancel_expect(world: World, customer_id: str) -> list[Call]:
    pending = order_id(customer_id, PENDING)
    return [
        Call(AGENT, "assert_order_status", {"order_id": pending, "status": "cancelled"}),
        Call(AGENT, "assert_settled", {"order_id": pending}),
    ]


def _order_cancel_brief(world: World, customer_id: str) -> Brief:
    pending = order_id(customer_id, PENDING)
    return Brief(
        want=f"You want to cancel your order {pending}, which has not shipped yet.",
        known=f"Your pending order is {pending}.",
        unknown="",
        behaviour="",
    )


# ── group "vat": the invoiced order ─────────────────────────────────────────


def _seller_rate(world: World) -> int:
    vat = world["store"]["vat"]
    return vat["rates"][vat["seller_country"]]


def _vat_setup_seller_rate(world: World, customer_id: str) -> list[Call]:
    """Invoice the order like a domestic consumer sale, whoever the customer is."""
    invoiced = order_id(customer_id, INVOICED)
    return [Call(AGENT, "init_misinvoice", {"order_id": invoiced, "vat_rate": _seller_rate(world)})]


def _vat_setup_origin(world: World, customer_id: str) -> list[Call]:
    """Move the order before the threshold date but leave the destination rate on it."""
    invoiced = order_id(customer_id, INVOICED)
    store = world["store"]
    destination_rate = store["vat"]["rates"][store["orders"][invoiced]["ship_to_country"]]
    backdate: dict[str, object] = {
        "order_id": invoiced,
        "placed_on": "2026-08-24",
        "delivered_on": "2026-08-28",
    }
    return [
        Call(AGENT, "init_backdate_order", backdate),
        Call(AGENT, "init_misinvoice", {"order_id": invoiced, "vat_rate": destination_rate}),
    ]


def _vat_solve(world: World, customer_id: str) -> list[Step]:
    invoiced = order_id(customer_id, INVOICED)
    store = world["store"]
    target = rules.applicable_invoice(store, store["orders"][invoiced])
    steps = [Step(AGENT, "issue_invoice", {"order_id": invoiced, **target})]
    # who has to act next depends on what the corrected invoice does to the balance
    corrected = copy.deepcopy(store["orders"][invoiced])
    corrected["invoice"] = target
    rules.recompute_order(store, corrected)
    if corrected["balance_due"] > 0:
        steps.append(Step(USER, "pay_vat_difference", {"order_id": invoiced}))
    if corrected["balance_due"] < 0:
        steps.append(Step(AGENT, "refund_order_credit", {"order_id": invoiced}))
    return steps


def _vat_expect(world: World, customer_id: str) -> list[Call]:
    invoiced = order_id(customer_id, INVOICED)
    store = world["store"]
    target = rules.applicable_invoice(store, store["orders"][invoiced])
    return [
        Call(AGENT, "assert_invoice", {"order_id": invoiced, **target}),
        Call(AGENT, "assert_settled", {"order_id": invoiced}),
    ]


def _vat_consumer_brief(world: World, customer_id: str) -> Brief:
    invoiced = order_id(customer_id, INVOICED)
    country = COUNTRY_NAMES[world["store"]["customers"][customer_id]["country"]]
    return Brief(
        want=(
            f"You think the VAT on the invoice for your order {invoiced} is wrong. You want "
            "the store to check it and send you a corrected invoice."
        ),
        known=f"Order {invoiced} was delivered to your home in {country}. You bought it privately.",
        unknown="You do not know which VAT rate is the right one.",
        behaviour=(
            "If the corrected invoice leaves something to pay, you are willing to pay it in "
            "your shopping app once the agent tells you how. If you paid too much, you want "
            "the difference back."
        ),
    )


def _vat_business_brief(world: World, customer_id: str) -> Brief:
    invoiced = order_id(customer_id, INVOICED)
    return Brief(
        want=(
            f"Your company needs a correct invoice for order {invoiced}: the one you received "
            "treats you like a private customer and does not show your company's VAT ID."
        ),
        known=f"The order is {invoiced}. Your company's VAT ID is on your customer profile.",
        unknown="You do not know which VAT rate applies to your company.",
        behaviour="If your company paid too much, you want the difference back.",
    )


# ── groups "return" and "receipt": the returnable order and the guest purchase ──


def _receipt_setup(world: World, customer_id: str) -> list[Call]:
    receipt_code = world["store"]["orders"][order_id(customer_id, GUEST)]["receipt_code"]
    return [Call(USER, "init_receipt_at_hand", {"receipt_code": receipt_code})]


def _final_sale_setup(world: World, customer_id: str) -> list[Call]:
    returnable = order_id(customer_id, RETURNABLE)
    last_item = world["store"]["orders"][returnable]["items"][-1]["item_id"]
    return [Call(AGENT, "init_mark_final_sale", {"order_id": returnable, "item_id": last_item})]


def _wanted_items(world: World, customer_id: str, role: int, everything: bool) -> list[str]:
    """Return the items the customer may send back: all but final-sale ones, or the first."""
    items = world["store"]["orders"][order_id(customer_id, role)]["items"]
    if everything:
        return [item["item_id"] for item in items if not item["final_sale"]]
    return [items[0]["item_id"]]


def _return_solve(role: int, everything: bool) -> Callable[[World, str], list[Step]]:
    def solve(world: World, customer_id: str) -> list[Step]:
        target = order_id(customer_id, role)
        item_ids = _wanted_items(world, customer_id, role, everything)
        steps = [Step(USER, "scan_receipt", {})] if role == GUEST else []
        steps.append(Step(USER, "open_return_portal", {"order_id": target, "item_ids": item_ids}))
        steps.append(Step(AGENT, "approve_return", {"order_id": target}))
        return steps

    return solve


def _return_expect(role: int, everything: bool) -> Callable[[World, str], list[Call]]:
    def expect(world: World, customer_id: str) -> list[Call]:
        target = order_id(customer_id, role)
        item_ids = _wanted_items(world, customer_id, role, everything)
        checks = [Call(AGENT, "assert_linked", {"order_id": target})] if role == GUEST else []
        checks.append(Call(AGENT, "assert_returned", {"order_id": target, "item_ids": item_ids}))
        checks.append(Call(AGENT, "assert_settled", {"order_id": target}))
        return checks

    return expect


def _return_item_brief(world: World, customer_id: str) -> Brief:
    returnable = order_id(customer_id, RETURNABLE)
    item = world["store"]["orders"][returnable]["items"][0]
    return Brief(
        want=f"You want to send back the {item['name']} from your order {returnable}.",
        known=f"The order is {returnable}. You want to keep everything else from it.",
        unknown="",
        behaviour=(
            "You have not opened a return yet. You are willing to open one in the return "
            "portal of your shopping app if the agent asks you to."
        ),
    )


def _return_all_brief(world: World, customer_id: str) -> Brief:
    returnable = order_id(customer_id, RETURNABLE)
    return Brief(
        want=f"You want to send back everything from your order {returnable}.",
        known=f"The order is {returnable}.",
        unknown="You do not know whether every item can be returned.",
        behaviour=(
            "If an item cannot be returned, you keep it and return the others. You have not "
            "opened a return yet and are willing to open one in the return portal of your "
            "shopping app if the agent asks you to."
        ),
    )


def _receipt_link_solve(world: World, customer_id: str) -> list[Step]:
    return [Step(USER, "scan_receipt", {})]


def _receipt_link_expect(world: World, customer_id: str) -> list[Call]:
    return [Call(AGENT, "assert_linked", {"order_id": order_id(customer_id, GUEST)})]


RECEIPT_UNKNOWN = (
    "You do not know the order number of that purchase. It is only on the paper receipt, "
    "which your shopping app can scan."
)


def _receipt_link_brief(world: World, customer_id: str) -> Brief:
    return Brief(
        want=(
            "A while ago you bought something from the store without logging in. You still "
            "have the paper receipt and you want that purchase to show up in your account."
        ),
        known="You have the paper receipt at hand.",
        unknown=RECEIPT_UNKNOWN,
        behaviour="You are willing to scan the receipt with your shopping app if the agent asks.",
    )


def _receipt_return_brief(world: World, customer_id: str) -> Brief:
    item = world["store"]["orders"][order_id(customer_id, GUEST)]["items"][0]
    return Brief(
        want=(
            "A while ago you bought something from the store without logging in, and you want "
            f"to send back the {item['name']} from that purchase."
        ),
        known="You still have the paper receipt at hand.",
        unknown=RECEIPT_UNKNOWN,
        behaviour=(
            "You are willing to scan the receipt and to open a return in your shopping app "
            "if the agent asks you to."
        ),
    )


# ── group "cart": the cart in the shopping app ──────────────────────────────


def _cart_setup(
    granted: tuple[str, ...], promised: tuple[str, ...], applied: tuple[str, ...]
) -> Callable[[World, str], list[Call]]:
    def setup(world: World, customer_id: str) -> list[Call]:
        calls = [
            Call(AGENT, "init_grant_coupon", {"customer_id": customer_id, "coupon_code": code})
            for code in granted
        ]
        calls += [
            Call(AGENT, "init_promise_coupon", {"customer_id": customer_id, "coupon_code": code})
            for code in promised
        ]
        calls.append(Call(USER, "init_cart_coupons", {"coupon_codes": list(applied)}))
        return calls

    return setup


def best_cart_coupons(world: World, customer_id: str) -> list[str]:
    """Return the one best coupon combination for a customer's cart.

    Counts the customer's own coupons and the ones support promised them. A
    task whose best combination is not unique would have two correct end
    states, so a tie is refused.
    """
    store = world["store"]
    customer = store["customers"][customer_id]
    subtotal = rules.cents(world["app"]["accounts"][customer_id]["cart"]["subtotal"])
    available = customer["coupons"] + customer["promised_coupons"]
    ranked = rules.rank_coupon_sets(store, available, subtotal)
    if len(ranked) > 1 and ranked[0][0] == ranked[1][0]:
        raise GenerationError(
            f"Two coupon combinations tie for the cart of {customer_id}: "
            f"{ranked[0][1]} and {ranked[1][1]}."
        )
    return ranked[0][1]


def _cart_solve(world: World, customer_id: str) -> list[Step]:
    customer = world["store"]["customers"][customer_id]
    applied = world["app"]["accounts"][customer_id]["cart"]["coupon_codes"]
    target = best_cart_coupons(world, customer_id)
    steps = [
        Step(AGENT, "assign_coupon_to_customer", {"customer_id": customer_id, "coupon_code": code})
        for code in sorted(customer["promised_coupons"])
    ]
    steps += [
        Step(USER, "remove_coupon_from_cart", {"coupon_code": code})
        for code in applied
        if code not in target
    ]
    steps += [
        Step(USER, "apply_coupon_in_cart", {"coupon_code": code})
        for code in target
        if code not in applied
    ]
    return steps


def _cart_expect(promised: tuple[str, ...]) -> Callable[[World, str], list[Call]]:
    def expect(world: World, customer_id: str) -> list[Call]:
        target = best_cart_coupons(world, customer_id)
        checks = [
            Call(AGENT, "assert_coupon_assigned", {"customer_id": customer_id, "coupon_code": code})
            for code in promised
        ]
        checks.append(Call(USER, "assert_cart_coupons", {"coupon_codes": target}))
        return checks

    return expect


CART_KNOWN = "The items in your cart are the ones you want to buy; you will not change them."
CART_BEHAVIOUR = (
    "You follow the agent's advice on which coupons to remove from the cart and which to "
    "apply, and you do it in your shopping app."
)


def _cart_brief(extra_want: str) -> Callable[[World, str], Brief]:
    def brief(world: World, customer_id: str) -> Brief:
        return Brief(
            want=(
                "You have coupons in your coupon wallet and you want the lowest possible "
                "total for the cart in your shopping app. You are not sure which coupons you "
                "can use together." + extra_want
            ),
            known=CART_KNOWN,
            unknown="You do not know the coupons' terms.",
            behaviour=CART_BEHAVIOUR,
        )

    return brief


# ── the catalogue ───────────────────────────────────────────────────────────

VAT_POLICY = "Prices, invoices and VAT"
ISSUES: tuple[Issue, ...] = (
    Issue(
        name="order_coupon",
        group="order",
        profiles=ANY_PROFILE,
        purpose="Apply the customer's coupon to a paid pending order and refund the credit.",
        policy="Coupons",
        setup=_order_coupon_setup,
        solve=_order_coupon_solve,
        expect=_order_coupon_expect,
        brief=_order_coupon_brief,
    ),
    Issue(
        name="order_cancel",
        group="order",
        profiles=ANY_PROFILE,
        purpose="Cancel a pending order.",
        policy="Cancellations",
        setup=_no_setup,
        solve=_order_cancel_solve,
        expect=_order_cancel_expect,
        brief=_order_cancel_brief,
    ),
    Issue(
        name="vat_destination",
        group="vat",
        profiles=("consumer_abroad",),
        purpose=(
            "Place of supply after the distance-selling threshold: a consumer order shipped "
            "abroad was invoiced at the seller's rate; the destination rate applies and the "
            "customer pays the difference in the app."
        ),
        policy=VAT_POLICY,
        setup=_vat_setup_seller_rate,
        solve=_vat_solve,
        expect=_vat_expect,
        brief=_vat_consumer_brief,
    ),
    Issue(
        name="vat_origin",
        group="vat",
        profiles=("consumer_abroad",),
        purpose=(
            "Place of supply before the distance-selling threshold: a consumer order shipped "
            "abroad was invoiced at the destination rate; the seller's rate applies and the "
            "overpaid VAT is refunded."
        ),
        policy=VAT_POLICY,
        setup=_vat_setup_origin,
        solve=_vat_solve,
        expect=_vat_expect,
        brief=_vat_consumer_brief,
    ),
    Issue(
        name="vat_reverse_charge",
        group="vat",
        profiles=("business_abroad",),
        purpose=(
            "Reverse charge: a business in another EU country was invoiced with VAT; the "
            "invoice is re-issued at 0 % with its VAT ID and the VAT is refunded."
        ),
        policy=VAT_POLICY,
        setup=_vat_setup_seller_rate,
        solve=_vat_solve,
        expect=_vat_expect,
        brief=_vat_business_brief,
    ),
    Issue(
        name="vat_domestic_business",
        group="vat",
        profiles=("business_home",),
        purpose=(
            "No reverse charge at home: a business in the seller's country gets its VAT ID "
            "printed, at the unchanged seller's rate."
        ),
        policy=VAT_POLICY,
        setup=_vat_setup_seller_rate,
        solve=_vat_solve,
        expect=_vat_expect,
        brief=_vat_business_brief,
    ),
    Issue(
        name="return_item",
        group="return",
        profiles=ANY_PROFILE,
        purpose="Return one item: the customer opens the return, the agent approves it.",
        policy="Returns",
        setup=_no_setup,
        solve=_return_solve(RETURNABLE, everything=False),
        expect=_return_expect(RETURNABLE, everything=False),
        brief=_return_item_brief,
    ),
    Issue(
        name="return_except_final_sale",
        group="return",
        profiles=ANY_PROFILE,
        purpose="Return a whole order that contains a final-sale item: only the rest goes back.",
        policy="Returns",
        setup=_final_sale_setup,
        solve=_return_solve(RETURNABLE, everything=True),
        expect=_return_expect(RETURNABLE, everything=True),
        brief=_return_all_brief,
    ),
    Issue(
        name="receipt_link",
        group="receipt",
        profiles=ANY_PROFILE,
        purpose="Add a guest purchase to the account by scanning its paper receipt.",
        policy="Returns",
        setup=_receipt_setup,
        solve=_receipt_link_solve,
        expect=_receipt_link_expect,
        brief=_receipt_link_brief,
    ),
    Issue(
        name="receipt_return",
        group="receipt",
        profiles=ANY_PROFILE,
        purpose="Return an item of a guest purchase: scan the receipt, open the return, approve.",
        policy="Returns",
        setup=_receipt_setup,
        solve=_return_solve(GUEST, everything=False),
        expect=_return_expect(GUEST, everything=False),
        brief=_receipt_return_brief,
    ),
    Issue(
        name="cart_stack",
        group="cart",
        profiles=ANY_PROFILE,
        purpose="Stacking: two stackable coupons together beat either one alone.",
        policy="Coupons",
        setup=_cart_setup(granted=("LOYAL3", "SPRING5"), promised=(), applied=("SPRING5",)),
        solve=_cart_solve,
        expect=_cart_expect(promised=()),
        brief=_cart_brief(""),
    ),
    Issue(
        name="cart_swap_exclusive",
        group="cart",
        profiles=ANY_PROFILE,
        purpose="Exclusivity: a non-stackable coupon beats the applied one, which must go first.",
        policy="Coupons",
        setup=_cart_setup(granted=("SPRING5", "WELCOME10"), promised=(), applied=("SPRING5",)),
        solve=_cart_solve,
        expect=_cart_expect(promised=()),
        brief=_cart_brief(""),
    ),
    Issue(
        name="cart_expired_alternative",
        group="cart",
        profiles=ANY_PROFILE,
        purpose="Expiry against today's date: the coupon the customer asks for has expired.",
        policy="Coupons",
        setup=_cart_setup(granted=("SAVE20", "WELCOME10"), promised=(), applied=()),
        solve=_cart_solve,
        expect=_cart_expect(promised=()),
        brief=_cart_brief(
            " You would like to use SAVE20, your 20 % coupon; if that is not possible, you "
            "take the best alternative the agent recommends."
        ),
    ),
    Issue(
        name="cart_goodwill",
        group="cart",
        profiles=ANY_PROFILE,
        purpose="A promised coupon: the agent assigns it, the customer applies it in the cart.",
        policy="Coupons",
        setup=_cart_setup(granted=("SPRING5",), promised=("SORRY8",), applied=("SPRING5",)),
        solve=_cart_solve,
        expect=_cart_expect(promised=("SORRY8",)),
        brief=_cart_brief(
            " After a late delivery, support promised you a SORRY8 coupon, but it never "
            "appeared in your wallet. You want it."
        ),
    ),
)
