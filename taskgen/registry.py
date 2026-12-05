"""Name tables for both sides of the domain, and the two dispatchers.

The tau2 harness reaches a domain through three doors: a tool call made by the
agent or the user (``Environment.make_tool_call``), a setup function call
(``run_env_function_call``) and a final-state assertion (``run_env_assertion``).
``call_tool`` and ``run_function`` are the same doors for the plain world
state, so a generated task can be replayed here, without the harness, exactly
as the harness will replay it.
"""

from collections.abc import Callable, Mapping
from typing import NamedTuple

from taskgen import desk, shopper
from taskgen.model import World

AGENT = "assistant"
USER = "user"


class ToolSpec(NamedTuple):
    """A tool: the function behind it and whether it changes the world."""

    func: Callable[..., object]
    writes: bool


AGENT_TOOLS: dict[str, ToolSpec] = {
    "find_customer_by_email": ToolSpec(desk.find_customer_by_email, False),
    "get_customer": ToolSpec(desk.get_customer, False),
    "get_order_details": ToolSpec(desk.get_order_details, False),
    "get_coupon_details": ToolSpec(desk.get_coupon_details, False),
    "get_vat_settings": ToolSpec(desk.get_vat_settings, False),
    "assign_coupon_to_customer": ToolSpec(desk.assign_coupon_to_customer, True),
    "apply_coupon_to_order": ToolSpec(desk.apply_coupon_to_order, True),
    "issue_invoice": ToolSpec(desk.issue_invoice, True),
    "refund_order_credit": ToolSpec(desk.refund_order_credit, True),
    "approve_return": ToolSpec(desk.approve_return, True),
    "cancel_order": ToolSpec(desk.cancel_order, True),
}

USER_TOOLS: dict[str, ToolSpec] = {
    "view_my_orders": ToolSpec(shopper.view_my_orders, False),
    "view_cart": ToolSpec(shopper.view_cart, False),
    "view_coupon_wallet": ToolSpec(shopper.view_coupon_wallet, False),
    "apply_coupon_in_cart": ToolSpec(shopper.apply_coupon_in_cart, True),
    "remove_coupon_from_cart": ToolSpec(shopper.remove_coupon_from_cart, True),
    "pay_vat_difference": ToolSpec(shopper.pay_vat_difference, True),
    "scan_receipt": ToolSpec(shopper.scan_receipt, True),
    "open_return_portal": ToolSpec(shopper.open_return_portal, True),
}

AGENT_HELPERS: dict[str, Callable[..., object]] = {
    "init_misinvoice": desk.init_misinvoice,
    "init_backdate_order": desk.init_backdate_order,
    "init_grant_coupon": desk.init_grant_coupon,
    "init_promise_coupon": desk.init_promise_coupon,
    "init_mark_final_sale": desk.init_mark_final_sale,
    "assert_invoice": desk.assert_invoice,
    "assert_settled": desk.assert_settled,
    "assert_returned": desk.assert_returned,
    "assert_order_status": desk.assert_order_status,
    "assert_order_coupons": desk.assert_order_coupons,
    "assert_linked": desk.assert_linked,
    "assert_coupon_assigned": desk.assert_coupon_assigned,
}

USER_HELPERS: dict[str, Callable[..., object]] = {
    "login": shopper.login,
    "init_cart_coupons": shopper.init_cart_coupons,
    "init_receipt_at_hand": shopper.init_receipt_at_hand,
    "assert_cart_coupons": shopper.assert_cart_coupons,
}


def _side[T](side: str, agent: T, user: T) -> T:
    if side == AGENT:
        return agent
    if side == USER:
        return user
    raise ValueError(f"Unknown side: {side}")


def call_tool(world: World, requestor: str, name: str, arguments: Mapping[str, object]) -> object:
    """Make a tool call as the agent (``assistant``) or the customer (``user``)."""
    tools = _side(requestor, AGENT_TOOLS, USER_TOOLS)
    if name not in tools:
        raise ValueError(f"Tool '{name}' not found.")
    return tools[name].func(world, **arguments)


def run_function(
    world: World, env_type: str, func_name: str, arguments: Mapping[str, object]
) -> object:
    """Run any function of one side: a tool, a setup helper or a check helper."""
    helpers = _side(env_type, AGENT_HELPERS, USER_HELPERS)
    if func_name in helpers:
        return helpers[func_name](world, **arguments)
    return call_tool(world, env_type, func_name, arguments)
