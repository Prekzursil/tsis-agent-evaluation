"""Tests for taskgen.issues and taskgen.generator: composition and the solvability check."""

import contextlib
import copy
import json

import pytest

from taskgen import registry, rules
from taskgen.cli import DEFAULT_SEED
from taskgen.generator import (
    PERSONAS,
    Plan,
    TaskJson,
    VerificationError,
    allocate,
    build_task,
    combinations_by_size,
    generate,
    issue_count,
    plan,
    task_id,
    verify_task,
)
from taskgen.issues import (
    ANY_PROFILE,
    GROUPS,
    ISSUES,
    Brief,
    Call,
    GenerationError,
    Issue,
    Step,
    best_cart_coupons,
)
from taskgen.model import World
from taskgen.registry import AGENT, USER
from taskgen.world import profile_of

BY_NAME = {issue.name: issue for issue in ISSUES}
# one customer that fits each issue: a consumer abroad, or the profile a VAT issue needs
CUSTOMER_FOR = {
    "vat_reverse_charge": "C10",  # French business
    "vat_domestic_business": "C08",  # German business
}


def single(world: World, name: str, persona: str = "None") -> TaskJson:
    """Build and verify the one-issue task for an issue."""
    task = build_task(world, Plan((BY_NAME[name],), CUSTOMER_FOR.get(name, "C05"), persona))
    verify_task(world, task)
    return task


def gold(task: TaskJson) -> list[tuple[str, str]]:
    return [(a["requestor"], a["name"]) for a in task["evaluation_criteria"]["actions"]]


def checks(task: TaskJson) -> list[tuple[str, dict[str, object]]]:
    return [(c["func_name"], c["arguments"]) for c in task["evaluation_criteria"]["env_assertions"]]


# ── the catalogue ───────────────────────────────────────────────────────────


def test_the_catalogue_covers_every_group_with_unique_names() -> None:
    assert len(BY_NAME) == len(ISSUES) == 14
    assert {issue.group for issue in ISSUES} == set(GROUPS)
    assert [issue.name for issue in ISSUES if issue.group == "vat"] == [
        "vat_destination",
        "vat_origin",
        "vat_reverse_charge",
        "vat_domestic_business",
    ]
    for issue in ISSUES:
        assert set(issue.profiles) <= set(ANY_PROFILE)
        assert "|" not in issue.name and "[" not in issue.name  # ids are split on these


def test_combinations_take_at_most_one_issue_per_group() -> None:
    buckets = combinations_by_size()
    assert {size: len(combos) for size, combos in buckets.items()} == {
        1: 14,
        2: 76,
        3: 200,
        4: 256,
        5: 128,
    }
    for size, combos in buckets.items():
        for combo in combos:
            groups = [issue.group for issue in combo]
            assert len(combo) == size == len(set(groups))
            assert groups == [group for group in GROUPS if group in groups]  # group order kept


# ── planning ────────────────────────────────────────────────────────────────


def test_allocate_spreads_evenly_and_respects_capacities() -> None:
    assert allocate(120, [14, 76, 200, 256, 128]) == [14, 27, 27, 26, 26]
    assert allocate(7, [14, 76, 200, 256, 128]) == [2, 2, 1, 1, 1]
    assert allocate(6, [1, 1, 10]) == [1, 1, 4]
    assert allocate(0, [3, 3]) == [0, 0]
    assert allocate(6, [3, 3]) == [3, 3]
    with pytest.raises(GenerationError, match="Cannot generate 7 tasks: the catalogue has 6"):
        allocate(7, [3, 3])
    with pytest.raises(GenerationError, match="Cannot generate -1 tasks"):
        allocate(-1, [3, 3])


def test_plan_fits_customers_to_issues_and_rotates_personas(world: World) -> None:
    plans = plan(world, DEFAULT_SEED, 60)
    assert plans == plan(world, DEFAULT_SEED, 60)  # same seed, same plan
    assert [p.issues for p in plans] != [p.issues for p in plan(world, DEFAULT_SEED + 1, 60)]
    assert [len(p.issues) for p in plans] == [1] * 12 + [2] * 12 + [3] * 12 + [4] * 12 + [5] * 12
    assert [p.persona for p in plans[:4]] == ["None", "Easy", "Hard", "None"]
    for task_plan in plans:
        profile = profile_of(world["store"], task_plan.customer_id)
        assert all(profile in issue.profiles for issue in task_plan.issues)
    used = [p.customer_id for p in plans]
    assert set(used) == set(world["store"]["customers"])  # nobody is left out
    assert len({task_id(p) for p in plans}) == 60


def test_task_ids_follow_the_telecom_convention(world: World) -> None:
    task_plan = Plan((BY_NAME["order_cancel"], BY_NAME["cart_stack"]), "C05", "Hard")
    assert task_id(task_plan) == "[C05]order_cancel|cart_stack[PERSONA:Hard]"
    assert issue_count(task_id(task_plan)) == 2
    assert issue_count("[C01]receipt_link[PERSONA:None]") == 1


# ── every issue on its own ──────────────────────────────────────────────────


def test_order_coupon(world: World) -> None:
    task = single(world, "order_coupon")
    assert gold(task) == [(AGENT, "apply_coupon_to_order"), (AGENT, "refund_order_credit")]
    assert checks(task) == [
        ("assert_order_coupons", {"order_id": "#ORD-1051", "coupon_codes": ["BULK12"]}),
        ("assert_settled", {"order_id": "#ORD-1051"}),
    ]


def test_order_cancel(world: World) -> None:
    task = single(world, "order_cancel")
    assert gold(task) == [(AGENT, "cancel_order")]
    assert task["initial_state"]["initialization_actions"] == [
        {"env_type": USER, "func_name": "login", "arguments": {"customer_id": "C05"}}
    ]
    assert task["user_scenario"]["instructions"]["unknown_info"] is None


def test_vat_destination_makes_the_customer_pay_the_difference(world: World) -> None:
    task = single(world, "vat_destination")  # Italian consumer, invoiced at 19 %
    assert gold(task) == [(AGENT, "issue_invoice"), (USER, "pay_vat_difference")]
    invoice = {"order_id": "#ORD-1052", "vat_rate": 22, "vat_id": None, "reverse_charge": False}
    assert task["evaluation_criteria"]["actions"][0]["arguments"] == invoice
    assert checks(task) == [
        ("assert_invoice", invoice),
        ("assert_settled", {"order_id": "#ORD-1052"}),
    ]


def test_vat_origin_refunds_the_overpaid_vat(world: World) -> None:
    task = single(world, "vat_origin")  # ordered before the threshold date, invoiced at 22 %
    assert gold(task) == [(AGENT, "issue_invoice"), (AGENT, "refund_order_credit")]
    assert task["evaluation_criteria"]["actions"][0]["arguments"]["vat_rate"] == 19
    setup = task["initial_state"]["initialization_actions"]
    assert [call["func_name"] for call in setup] == [
        "login",
        "init_backdate_order",
        "init_misinvoice",
    ]
    assert setup[2]["arguments"] == {"order_id": "#ORD-1052", "vat_rate": 22}


def test_vat_reverse_charge_prints_the_vat_id_at_zero_percent(world: World) -> None:
    task = single(world, "vat_reverse_charge")  # French business, invoiced at 19 %
    assert gold(task) == [(AGENT, "issue_invoice"), (AGENT, "refund_order_credit")]
    assert task["evaluation_criteria"]["actions"][0]["arguments"] == {
        "order_id": "#ORD-1102",
        "vat_rate": 0,
        "vat_id": "FR12345678901",
        "reverse_charge": True,
    }


def test_vat_domestic_business_only_adds_the_vat_id(world: World) -> None:
    task = single(world, "vat_domestic_business")  # German business: no reverse charge
    assert gold(task) == [(AGENT, "issue_invoice")]  # same rate, so no money moves
    assert task["evaluation_criteria"]["actions"][0]["arguments"] == {
        "order_id": "#ORD-1082",
        "vat_rate": 19,
        "vat_id": "DE123456789",
        "reverse_charge": False,
    }


def test_return_item(world: World) -> None:
    task = single(world, "return_item")
    assert gold(task) == [(USER, "open_return_portal"), (AGENT, "approve_return")]
    assert task["evaluation_criteria"]["actions"][0]["arguments"] == {
        "order_id": "#ORD-1053",
        "item_ids": ["it_1053_1"],
    }
    assert "Action camera mount" in task["user_scenario"]["instructions"]["reason_for_call"]


def test_return_except_final_sale_leaves_the_final_sale_item(world: World) -> None:
    task = single(world, "return_except_final_sale")
    assert task["initial_state"]["initialization_actions"][1] == {
        "env_type": AGENT,
        "func_name": "init_mark_final_sale",
        "arguments": {"order_id": "#ORD-1053", "item_id": "it_1053_3"},
    }
    assert checks(task)[0] == (
        "assert_returned",
        {"order_id": "#ORD-1053", "item_ids": ["it_1053_1", "it_1053_2"]},
    )


def test_receipt_link(world: World) -> None:
    task = single(world, "receipt_link")
    assert gold(task) == [(USER, "scan_receipt")]
    assert checks(task) == [("assert_linked", {"order_id": "#ORD-1054"})]
    known = task["user_scenario"]["instructions"]["known_info"]
    assert "#ORD-1054" not in known + task["user_scenario"]["instructions"]["reason_for_call"]


def test_receipt_return_chains_three_steps_across_both_sides(world: World) -> None:
    task = single(world, "receipt_return")
    assert gold(task) == [
        (USER, "scan_receipt"),
        (USER, "open_return_portal"),
        (AGENT, "approve_return"),
    ]
    assert [name for name, _ in checks(task)] == [
        "assert_linked",
        "assert_returned",
        "assert_settled",
    ]


def test_cart_stack_adds_the_second_stackable_coupon(world: World) -> None:
    task = single(world, "cart_stack")
    assert gold(task) == [(USER, "apply_coupon_in_cart")]
    assert checks(task) == [("assert_cart_coupons", {"coupon_codes": ["LOYAL3", "SPRING5"]})]


def test_cart_swap_exclusive_removes_before_it_applies(world: World) -> None:
    task = single(world, "cart_swap_exclusive")
    actions = task["evaluation_criteria"]["actions"]
    assert [(a["name"], a["arguments"]) for a in actions] == [
        ("remove_coupon_from_cart", {"coupon_code": "SPRING5"}),
        ("apply_coupon_in_cart", {"coupon_code": "WELCOME10"}),
    ]


def test_cart_expired_alternative_skips_the_expired_coupon(world: World) -> None:
    task = single(world, "cart_expired_alternative")
    assert checks(task) == [("assert_cart_coupons", {"coupon_codes": ["WELCOME10"]})]
    assert "SAVE20" in task["user_scenario"]["instructions"]["reason_for_call"]


def test_cart_goodwill_needs_the_agent_first_and_the_customer_second(world: World) -> None:
    task = single(world, "cart_goodwill")
    assert gold(task) == [(AGENT, "assign_coupon_to_customer"), (USER, "apply_coupon_in_cart")]
    assert checks(task) == [
        ("assert_coupon_assigned", {"customer_id": "C05", "coupon_code": "SORRY8"}),
        ("assert_cart_coupons", {"coupon_codes": ["SORRY8", "SPRING5"]}),
    ]


@pytest.mark.parametrize("issue", ISSUES, ids=lambda issue: issue.name)
def test_every_issue_solves_for_every_customer_it_fits(world: World, issue: Issue) -> None:
    fitting = [
        customer_id
        for customer_id in world["store"]["customers"]
        if profile_of(world["store"], customer_id) in issue.profiles
    ]
    assert fitting
    for customer_id in fitting:
        verify_task(world, build_task(world, Plan((issue,), customer_id, "Easy")))


# ── composed tasks ──────────────────────────────────────────────────────────


def test_a_composed_task_concatenates_setup_solution_and_checks(world: World) -> None:
    issues = tuple(BY_NAME[name] for name in ("order_coupon", "vat_destination", "cart_goodwill"))
    task = build_task(world, Plan(issues, "C05", "Hard"))
    verify_task(world, task)
    assert task["id"] == "[C05]order_coupon|vat_destination|cart_goodwill[PERSONA:Hard]"
    assert gold(task) == [
        (AGENT, "apply_coupon_to_order"),
        (AGENT, "refund_order_credit"),
        (AGENT, "issue_invoice"),
        (USER, "pay_vat_difference"),
        (AGENT, "assign_coupon_to_customer"),
        (USER, "apply_coupon_in_cart"),
    ]
    assert [action["action_id"] for action in task["evaluation_criteria"]["actions"]][:2] == [
        "apply_coupon_to_order_0",
        "refund_order_credit_1",
    ]
    # the order coupon is in the wallet too, but it cannot be used in the cart
    assert checks(task)[-1] == ("assert_cart_coupons", {"coupon_codes": ["SORRY8", "SPRING5"]})
    assert task["evaluation_criteria"]["reward_basis"] == ["DB", "ENV_ASSERTION"]
    assert task["description"] == {
        "purpose": " ".join(issue.purpose for issue in issues),
        "relevant_policies": "Coupons; Prices, invoices and VAT",
        "notes": (
            "Generated task with 3 issue(s): order_coupon, vat_destination, cart_goodwill. "
            "Reference solution: 6 tool call(s), 4 by the agent and 2 by the customer."
        ),
    }


def test_the_customer_briefing_differs_for_one_and_for_several_requests(world: World) -> None:
    one = single(world, "vat_destination", "Easy")["user_scenario"]
    assert one["persona"] == PERSONAS["Easy"]
    instructions = one["instructions"]
    assert instructions["domain"] == "ecommerce4"
    assert instructions["reason_for_call"].startswith("You think the VAT on the invoice")
    assert instructions["known_info"].startswith(
        "You are Giulia Romano. Your customer account's email is giulia.romano@example.com. "
        "Order #ORD-1052 was delivered to your home in Italy."
    )
    assert instructions["unknown_info"] == "You do not know which VAT rate is the right one."
    assert instructions["task_instructions"].startswith("Do not end the conversation before your")
    assert instructions["task_instructions"].endswith("tell the agent the exact message.")
    issues = (BY_NAME["order_cancel"], BY_NAME["receipt_link"])
    two = build_task(world, Plan(issues, "C01", "None"))["user_scenario"]
    assert two["persona"] is None
    assert two["instructions"]["reason_for_call"].startswith(
        "You are contacting the store's support with 2 requests. (1) You want to cancel your "
        "order #ORD-1011, which has not shipped yet. (2) A while ago you bought something"
    )
    assert two["instructions"]["task_instructions"].startswith("Bring up your 2 requests one at")


def test_a_generated_task_is_plain_json(world: World) -> None:
    task = single(world, "vat_reverse_charge")
    assert json.loads(json.dumps(task)) == task
    assert task["ticket"] is None and task["initial_state"]["message_history"] is None


# ── the end state does not depend on the route ──────────────────────────────


def after(world: World, task: TaskJson, route: list[tuple[str, str, dict[str, object]]]) -> World:
    """Run a task's setup and then an arbitrary route of tool calls; refusals are skipped."""
    result = copy.deepcopy(world)
    for call in task["initial_state"]["initialization_actions"]:
        registry.run_function(result, call["env_type"], call["func_name"], call["arguments"])
    for requestor, name, arguments in route:
        with contextlib.suppress(rules.RuleError):
            registry.call_tool(result, requestor, name, arguments)
    return result


def reference_route(task: TaskJson) -> list[tuple[str, str, dict[str, object]]]:
    return [
        (action["requestor"], action["name"], action["arguments"])
        for action in task["evaluation_criteria"]["actions"]
    ]


def test_a_detour_through_a_wrong_invoice_ends_in_the_reference_state(world: World) -> None:
    """The harness compares database hashes, so a corrected mistake must leave no trace."""
    task = single(world, "vat_destination")
    invoiced = "#ORD-1052"
    detour: list[tuple[str, str, dict[str, object]]] = [
        (AGENT, "get_order_details", {"order_id": invoiced}),
        (AGENT, "issue_invoice", {"order_id": invoiced, "vat_rate": 20}),  # wrong: Italy is 22
        (USER, "pay_vat_difference", {"order_id": invoiced}),  # the customer pays too little
        (AGENT, "issue_invoice", {"order_id": invoiced, "vat_rate": 0, "vat_id": None}),  # refused
        (AGENT, "issue_invoice", {"order_id": invoiced, "vat_rate": 22}),
        (USER, "view_my_orders", {}),
        (USER, "pay_vat_difference", {"order_id": invoiced}),
        (USER, "pay_vat_difference", {"order_id": invoiced}),  # refused: nothing left to pay
    ]
    assert after(world, task, detour) == after(world, task, reference_route(task))


def test_overshooting_and_refunding_ends_in_the_reference_state(world: World) -> None:
    task = single(world, "vat_origin")  # should go from 22 % down to 19 %
    invoiced = "#ORD-1052"
    detour: list[tuple[str, str, dict[str, object]]] = [
        (AGENT, "issue_invoice", {"order_id": invoiced, "vat_rate": 20}),
        (AGENT, "refund_order_credit", {"order_id": invoiced}),
        (AGENT, "issue_invoice", {"order_id": invoiced, "vat_rate": 19}),
        (AGENT, "refund_order_credit", {"order_id": invoiced}),
    ]
    assert after(world, task, detour) == after(world, task, reference_route(task))


def test_the_cart_and_the_return_portal_forget_corrected_attempts(world: World) -> None:
    issues = (BY_NAME["return_except_final_sale"], BY_NAME["cart_swap_exclusive"])
    task = build_task(world, Plan(issues, "C05", "None"))
    detour: list[tuple[str, str, dict[str, object]]] = [
        (USER, "apply_coupon_in_cart", {"coupon_code": "WELCOME10"}),  # refused: SPRING5 is on
        (USER, "remove_coupon_from_cart", {"coupon_code": "SPRING5"}),
        (USER, "apply_coupon_in_cart", {"coupon_code": "SPRING5"}),
        (USER, "remove_coupon_from_cart", {"coupon_code": "SPRING5"}),
        (USER, "apply_coupon_in_cart", {"coupon_code": "WELCOME10"}),
        (USER, "open_return_portal", {"order_id": "#ORD-1053", "item_ids": ["it_1053_3"]}),
        (USER, "open_return_portal", {"order_id": "#ORD-1053", "item_ids": ["it_1053_2"]}),
        (
            USER,
            "open_return_portal",
            {"order_id": "#ORD-1053", "item_ids": ["it_1053_2", "it_1053_1"]},
        ),
        (AGENT, "approve_return", {"order_id": "#ORD-1053"}),
    ]
    assert after(world, task, detour) == after(world, task, reference_route(task))


def test_a_wrong_outcome_does_not_end_in_the_reference_state(world: World) -> None:
    task = single(world, "return_item")
    wrong: list[tuple[str, str, dict[str, object]]] = [
        (USER, "open_return_portal", {"order_id": "#ORD-1053", "item_ids": ["it_1053_2"]}),
        (AGENT, "approve_return", {"order_id": "#ORD-1053"}),
    ]
    assert after(world, task, wrong) != after(world, task, reference_route(task))


# ── the cart oracle ─────────────────────────────────────────────────────────


def test_best_cart_coupons_counts_owned_and_promised_coupons(world: World) -> None:
    assert best_cart_coupons(world, "C05") == []  # an empty wallet: nothing to apply
    world["store"]["customers"]["C05"]["coupons"] = ["SPRING5"]
    world["store"]["customers"]["C05"]["promised_coupons"] = ["SORRY8"]
    assert best_cart_coupons(world, "C05") == ["SORRY8", "SPRING5"]


def test_best_cart_coupons_refuses_a_tie(world: World) -> None:
    cart = world["app"]["accounts"]["C05"]["cart"]
    cart["items"] = [{"name": "Gift card", "quantity": 1, "unit_price": 50.0}]
    rules.recompute_cart(world["store"], cart)  # 10 % of 50.00 equals SPRING5's 5.00
    world["store"]["customers"]["C05"]["coupons"] = ["SPRING5", "WELCOME10"]
    with pytest.raises(GenerationError, match="Two coupon combinations tie for the cart of C05"):
        best_cart_coupons(world, "C05")


# ── what the generator refuses to emit ──────────────────────────────────────


def fake_issue(solve: list[Step], expect: list[Call]) -> Issue:
    return Issue(
        name="fake",
        group="order",
        profiles=ANY_PROFILE,
        purpose="A deliberately broken issue.",
        policy="None",
        setup=lambda world, customer_id: [],
        solve=lambda world, customer_id: solve,
        expect=lambda world, customer_id: expect,
        brief=lambda world, customer_id: Brief("want", "known", "", ""),
    )


def test_build_task_refuses_an_issue_that_is_settled_before_any_step(world: World) -> None:
    already_true = [Call(AGENT, "assert_linked", {"order_id": "#ORD-1051"})]
    cancel = [Step(AGENT, "cancel_order", {"order_id": "#ORD-1051"})]
    with pytest.raises(GenerationError, match="fake is already settled after setup"):
        build_task(world, Plan((fake_issue(cancel, already_true),), "C05", "None"))


def test_build_task_lets_a_refused_reference_step_surface(world: World) -> None:
    refund = [Step(AGENT, "refund_order_credit", {"order_id": "#ORD-1051"})]
    settled = [Call(AGENT, "assert_order_status", {"order_id": "#ORD-1051", "status": "x"})]
    with pytest.raises(rules.RuleError, match="has no credit to refund"):
        build_task(world, Plan((fake_issue(refund, settled),), "C05", "None"))


def test_verify_refuses_a_task_without_a_solution(world: World) -> None:
    task = single(world, "order_cancel")
    task["evaluation_criteria"]["actions"] = []
    with pytest.raises(VerificationError, match="there is no reference solution"):
        verify_task(world, task)


def test_verify_refuses_a_task_that_is_solved_before_its_last_step(world: World) -> None:
    task = single(world, "receipt_link")
    actions = task["evaluation_criteria"]["actions"]
    actions.append(copy.deepcopy(actions[0]))  # a second, pointless scan
    with pytest.raises(VerificationError, match="already solved after 1 of 2 steps"):
        verify_task(world, task)


def test_verify_refuses_a_task_that_starts_solved(world: World) -> None:
    task = single(world, "order_cancel")
    task["evaluation_criteria"]["env_assertions"] = [
        {
            "env_type": AGENT,
            "func_name": "assert_linked",
            "arguments": {"order_id": "#ORD-1051"},
            "assert_value": True,
            "message": None,
        }
    ]
    with pytest.raises(VerificationError, match="already solved after 0 of 1 steps"):
        verify_task(world, task)


def test_verify_refuses_a_task_whose_reference_step_is_refused(world: World) -> None:
    task = single(world, "order_coupon")
    task["evaluation_criteria"]["actions"].reverse()  # refund before there is a credit
    with pytest.raises(VerificationError, match=r"step 0 \(refund_order_credit\) is refused"):
        verify_task(world, task)


def test_verify_refuses_a_task_that_its_steps_do_not_solve(world: World) -> None:
    task = single(world, "vat_destination")
    task["evaluation_criteria"]["actions"].pop()  # the customer never pays the difference
    with pytest.raises(VerificationError, match="not solved after all 1 steps"):
        verify_task(world, task)


def test_verify_refuses_a_task_with_a_spare_step(world: World) -> None:
    task = single(world, "cart_stack")
    actions = task["evaluation_criteria"]["actions"]
    remove, reapply = copy.deepcopy(actions[0]), copy.deepcopy(actions[0])
    remove["name"], remove["arguments"] = "remove_coupon_from_cart", {"coupon_code": "SPRING5"}
    reapply["arguments"] = {"coupon_code": "SPRING5"}
    task["evaluation_criteria"]["actions"] = [remove, reapply, *actions]
    # no prefix solves it, yet it is solved without the removal: the detour is not needed
    with pytest.raises(
        VerificationError, match=r"solved without step 0 \(remove_coupon_from_cart\)"
    ):
        verify_task(world, task)


def test_assertions_can_expect_false(world: World) -> None:
    task = single(world, "order_cancel")
    assertion = task["evaluation_criteria"]["env_assertions"][0]
    assertion["arguments"] = {"order_id": "#ORD-1051", "status": "pending"}
    assertion["assert_value"] = False  # "no longer pending" instead of "cancelled"
    verify_task(world, task)


# ── the whole set ───────────────────────────────────────────────────────────


def test_generate_returns_verified_tasks_and_consistent_splits() -> None:
    domain = generate(DEFAULT_SEED, 25)
    assert len(domain.tasks) == 25
    identifiers = [task["id"] for task in domain.tasks]
    assert domain.splits["base"] == identifiers and len(set(identifiers)) == 25
    assert [len(domain.splits[f"difficulty_{size}"]) for size in range(1, 6)] == [5, 5, 5, 5, 5]
    for size in range(1, 6):
        assert all(issue_count(name) == size for name in domain.splits[f"difficulty_{size}"])
    for task in domain.tasks:
        verify_task(domain.world, task)  # replays cleanly a second time
        setup = task["initial_state"]["initialization_actions"]
        assert registry.USER == setup[0]["env_type"] and setup[0]["func_name"] == "login"
    assert generate(DEFAULT_SEED, 25) == domain
    assert generate(DEFAULT_SEED + 1, 25).tasks != domain.tasks
    assert generate(DEFAULT_SEED, 0).tasks == []
