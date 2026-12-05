"""Compose issues into tasks and prove that every task is solvable.

A task is one customer plus at most one issue from each group. Its setup is
the issues' setup calls, its reference solution their tool calls in group
order, its acceptance test their assertions. Nothing is emitted before
``verify_task`` has replayed it, following the check in tau2's telecom
generator (``src/tau2/domains/telecom/tasks/manager.py``, ``verify_task``)
and tightening it:

1. broken before  - after setup, the assertions do not all hold;
2. no prefix fix  - they still do not all hold before any later step;
3. fixed after    - they all hold once the last step has run;
4. no spare step  - leaving any single step out leaves the task unsolved.

``build_task`` adds a fifth check while composing: every issue on its own is
unsettled after setup, so no issue rides along already solved.
"""

import copy
from collections.abc import Sequence
from itertools import product
from typing import NamedTuple, TypedDict

from taskgen import registry
from taskgen.issues import GROUPS, ISSUES, Call, GenerationError, Issue, Step
from taskgen.model import DOMAIN, World
from taskgen.registry import AGENT, USER
from taskgen.rules import RuleError
from taskgen.world import build_world, profile_of, stable_pick

PERSONAS: dict[str, str | None] = {
    "None": None,
    "Easy": (
        "You shop online a lot and are comfortable with apps. You are friendly and patient: "
        "you follow instructions one step at a time and confirm what you see on the screen."
    ),
    "Hard": (
        "You rarely use apps and get nervous when you are asked to tap through menus. You "
        "answer briefly, give information only when you are asked for it, and need each step "
        "explained in plain words before you do it."
    ),
}
REWARD_BASIS = ["DB", "ENV_ASSERTION"]
APP_RULES = (
    "Use your shopping app only when the agent asks you to check or do something in it, and "
    "then report exactly what the app shows. Never make up what the app shows. If the app "
    "refuses something, tell the agent the exact message."
)


class VerificationError(GenerationError):
    """A composed task failed the solvability check."""


class CallJson(TypedDict):
    """A setup function call, in the harness's ``EnvFunctionCall`` shape."""

    env_type: str
    func_name: str
    arguments: dict[str, object]


class AssertionJson(CallJson):
    """A final-state assertion, in the harness's ``EnvAssertion`` shape."""

    assert_value: bool
    message: None


class ActionJson(TypedDict):
    """One step of the reference solution, in the harness's ``Action`` shape."""

    action_id: str
    requestor: str
    name: str
    arguments: dict[str, object]
    info: None
    compare_args: None


class InitialStateJson(TypedDict):
    """The harness's ``InitialState``: only setup calls are used."""

    initialization_data: None
    initialization_actions: list[CallJson]
    message_history: None


class CriteriaJson(TypedDict):
    """The harness's ``EvaluationCriteria``."""

    actions: list[ActionJson]
    env_assertions: list[AssertionJson]
    communicate_info: None
    nl_assertions: None
    reward_basis: list[str]


class InstructionsJson(TypedDict):
    """The harness's ``StructuredUserInstructions``."""

    domain: str
    reason_for_call: str
    known_info: str
    unknown_info: str | None
    task_instructions: str


class ScenarioJson(TypedDict):
    """The harness's ``UserScenario``."""

    persona: str | None
    instructions: InstructionsJson


class DescriptionJson(TypedDict):
    """The harness's task ``Description``."""

    purpose: str
    relevant_policies: str
    notes: str


class TaskJson(TypedDict):
    """A task in the harness's native ``Task`` schema."""

    id: str
    description: DescriptionJson
    user_scenario: ScenarioJson
    ticket: None
    initial_state: InitialStateJson
    evaluation_criteria: CriteriaJson


class Plan(NamedTuple):
    """What one task is made of."""

    issues: tuple[Issue, ...]
    customer_id: str
    persona: str


class Domain(NamedTuple):
    """Everything the generator emits: the starting world, the tasks and the splits."""

    world: World
    tasks: list[TaskJson]
    splits: dict[str, list[str]]


def combinations_by_size() -> dict[int, list[tuple[Issue, ...]]]:
    """List every way to take at most one issue per group, by number of issues."""
    options: list[list[Issue | None]] = [
        [*(issue for issue in ISSUES if issue.group == group), None] for group in GROUPS
    ]
    buckets: dict[int, list[tuple[Issue, ...]]] = {size + 1: [] for size in range(len(GROUPS))}
    for choice in product(*options):
        chosen = tuple(issue for issue in choice if issue is not None)
        if chosen:
            buckets[len(chosen)].append(chosen)
    return buckets


def allocate(count: int, capacities: Sequence[int]) -> list[int]:
    """Spread ``count`` tasks over the difficulty levels as evenly as their sizes allow."""
    if not 0 <= count <= sum(capacities):
        raise GenerationError(
            f"Cannot generate {count} tasks: the catalogue has {sum(capacities)} combinations."
        )
    quotas = [0] * len(capacities)
    remaining = count
    while remaining:
        for level, capacity in enumerate(capacities):
            if remaining and quotas[level] < capacity:
                quotas[level] += 1
                remaining -= 1
    return quotas


def plan(world: World, seed: int, count: int) -> list[Plan]:
    """Choose the tasks: which issues, for which customer, with which persona."""
    store = world["store"]
    buckets = combinations_by_size()
    sizes = sorted(buckets)
    quotas = allocate(count, [len(buckets[size]) for size in sizes])
    plans: list[Plan] = []
    used = dict.fromkeys(store["customers"], 0)
    for size, quota in zip(sizes, quotas, strict=True):
        ordered = sorted(
            buckets[size],
            key=lambda combo: stable_pick(seed, "combo", *(issue.name for issue in combo)),
        )
        for combo in ordered[:quota]:
            names = [issue.name for issue in combo]
            eligible = [
                customer_id
                for customer_id in store["customers"]
                if all(profile_of(store, customer_id) in issue.profiles for issue in combo)
            ]
            # the eligible customer used least so far; the seed breaks ties
            customer_id = min(
                eligible,
                key=lambda candidate: (used[candidate], stable_pick(seed, candidate, *names)),
            )
            used[customer_id] += 1
            persona = list(PERSONAS)[len(plans) % len(PERSONAS)]
            plans.append(Plan(combo, customer_id, persona))
    return plans


def task_id(task_plan: Plan) -> str:
    """Name a task after its customer, its issues and its persona (the telecom convention)."""
    names = "|".join(issue.name for issue in task_plan.issues)
    return f"[{task_plan.customer_id}]{names}[PERSONA:{task_plan.persona}]"


def issue_count(identifier: str) -> int:
    """Read the difficulty, the number of issues, back from a task id."""
    return identifier.count("|") + 1


def _assertion(call: Call) -> AssertionJson:
    return {
        "env_type": call.env_type,
        "func_name": call.func_name,
        "arguments": call.arguments,
        "assert_value": True,
        "message": None,
    }


def _holds(world: World, assertions: Sequence[AssertionJson]) -> bool:
    """Tell whether every assertion holds in this world."""
    return all(
        registry.run_function(world, check["env_type"], check["func_name"], check["arguments"])
        == check["assert_value"]
        for check in assertions
    )


def _scenario(world: World, task_plan: Plan) -> ScenarioJson:
    issues, customer_id, persona = task_plan
    customer = world["store"]["customers"][customer_id]
    briefs = [issue.brief(world, customer_id) for issue in issues]
    if len(briefs) == 1:
        reason = briefs[0].want
        closing = (
            "Do not end the conversation before your request is settled or the agent has "
            "explained why it cannot be done."
        )
    else:
        wants = " ".join(f"({number}) {brief.want}" for number, brief in enumerate(briefs, 1))
        reason = f"You are contacting the store's support with {len(briefs)} requests. {wants}"
        closing = (
            f"Bring up your {len(briefs)} requests one at a time, in any order, and do not end "
            "the conversation before each of them is settled or the agent has explained why "
            "it cannot be done."
        )
    known = [f"You are {customer['name']}. Your customer account's email is {customer['email']}."]
    known += [brief.known for brief in briefs]
    unknown = [brief.unknown for brief in briefs if brief.unknown]
    behaviour = [brief.behaviour for brief in briefs if brief.behaviour]
    return {
        "persona": PERSONAS[persona],
        "instructions": {
            "domain": DOMAIN,
            "reason_for_call": reason,
            "known_info": " ".join(known),
            "unknown_info": " ".join(unknown) or None,
            "task_instructions": " ".join([closing, *behaviour, APP_RULES]),
        },
    }


def build_task(base: World, task_plan: Plan) -> TaskJson:
    """Compose one task: run the setup, derive the solution, collect the assertions."""
    issues, customer_id, _ = task_plan
    identifier = task_id(task_plan)
    world = copy.deepcopy(base)
    setup = [Call(USER, "login", {"customer_id": customer_id})]
    registry.run_function(world, USER, "login", setup[0].arguments)
    for issue in issues:
        for call in issue.setup(world, customer_id):
            registry.run_function(world, call.env_type, call.func_name, call.arguments)
            setup.append(call)
    start = copy.deepcopy(world)
    steps: list[Step] = []
    for issue in issues:
        for step in issue.solve(world, customer_id):
            registry.call_tool(world, step.requestor, step.name, step.arguments)
            steps.append(step)
    assertions: list[AssertionJson] = []
    for issue in issues:
        expected = [_assertion(call) for call in issue.expect(world, customer_id)]
        if _holds(start, expected):
            raise GenerationError(f"{identifier}: {issue.name} is already settled after setup.")
        assertions += expected
    by_agent = sum(step.requestor == AGENT for step in steps)
    names = ", ".join(issue.name for issue in issues)
    return {
        "id": identifier,
        "description": {
            "purpose": " ".join(issue.purpose for issue in issues),
            "relevant_policies": "; ".join(sorted({issue.policy for issue in issues})),
            "notes": (
                f"Generated task with {len(issues)} issue(s): {names}. Reference solution: "
                f"{len(steps)} tool call(s), {by_agent} by the agent and "
                f"{len(steps) - by_agent} by the customer."
            ),
        },
        "user_scenario": _scenario(start, task_plan),
        "ticket": None,
        "initial_state": {
            "initialization_data": None,
            "initialization_actions": [
                {
                    "env_type": call.env_type,
                    "func_name": call.func_name,
                    "arguments": call.arguments,
                }
                for call in setup
            ],
            "message_history": None,
        },
        "evaluation_criteria": {
            "actions": [
                {
                    "action_id": f"{step.name}_{position}",
                    "requestor": step.requestor,
                    "name": step.name,
                    "arguments": step.arguments,
                    "info": None,
                    "compare_args": None,
                }
                for position, step in enumerate(steps)
            ],
            "env_assertions": assertions,
            "communicate_info": None,
            "nl_assertions": None,
            "reward_basis": list(REWARD_BASIS),
        },
    }


def _attempt(world: World, action: ActionJson) -> bool:
    """Make one reference tool call; tell whether the tool accepted it."""
    try:
        registry.call_tool(world, action["requestor"], action["name"], action["arguments"])
    except RuleError:
        return False
    return True


def verify_task(base: World, task: TaskJson) -> None:
    """Replay a task on the plain world and raise unless it passes all four checks."""
    identifier = task["id"]
    actions = task["evaluation_criteria"]["actions"]
    assertions = task["evaluation_criteria"]["env_assertions"]
    start = copy.deepcopy(base)
    for call in task["initial_state"]["initialization_actions"]:
        registry.run_function(start, call["env_type"], call["func_name"], call["arguments"])
    if not actions:
        raise VerificationError(f"{identifier}: there is no reference solution.")
    world = copy.deepcopy(start)
    for position, action in enumerate(actions):
        if _holds(world, assertions):
            raise VerificationError(
                f"{identifier}: already solved after {position} of {len(actions)} steps."
            )
        if not _attempt(world, action):
            raise VerificationError(f"{identifier}: step {position} ({action['name']}) is refused.")
    if not _holds(world, assertions):
        raise VerificationError(f"{identifier}: not solved after all {len(actions)} steps.")
    for skipped, action in enumerate(actions):
        trial = copy.deepcopy(start)
        for other in actions[:skipped] + actions[skipped + 1 :]:
            _attempt(trial, other)
        if _holds(trial, assertions):
            raise VerificationError(
                f"{identifier}: solved without step {skipped} ({action['name']})."
            )


def generate(seed: int, count: int) -> Domain:
    """Generate the domain: the starting world, ``count`` verified tasks and their splits."""
    world = build_world(seed)
    tasks = [build_task(world, task_plan) for task_plan in plan(world, seed, count)]
    for task in tasks:
        verify_task(world, task)
    identifiers = [task["id"] for task in tasks]
    splits = {"base": identifiers}
    for size in range(1, len(GROUPS) + 1):
        splits[f"difficulty_{size}"] = [name for name in identifiers if issue_count(name) == size]
    return Domain(world, tasks, splits)
