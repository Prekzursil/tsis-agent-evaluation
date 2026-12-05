"""Loader + offline full validation for the GENERATED `ecommerce4` domain
(dual-control store domain; tasks composed by the repository's `taskgen`
package; 2026-12-05).

Registers the domain into tau2's registry through the documented contract
(register_domain + register_tasks) and proves, fully offline (no LLM calls),
with the harness's own Task model, Environment and evaluators:

GLOBAL
  1. the domain and its task set are registered
  2. at least 100 tasks load through the registry loader, with unique ids
  3. the 'base' split covers every id and the difficulty splits partition it
  4. a fresh Environment exposes exactly the 11 agent tools and the 8 customer
     tools, each with a description and an OpenAI schema
  5. the data files on disk are exactly what `taskgen` generates under THIS
     interpreter (the harness's Python 3.12; the repository gate runs 3.15)
  6. every issue of the catalogue and each of the four customer-side tools the
     decision memo names is exercised by at least one reference solution
  7. the date anchor: the policy states the database's `today`, and coupon
     expiry follows that date, not the wall clock
  8. negative control: in every task with an invoice correction, the reference
     trajectory with a WRONG VAT treatment (one the tool accepts) scores 0.0,
     so the agent's judgment is what is graded

PER TASK (the telecom generator's verify_task pattern, harness-side)
  a. the setup (initialization_actions) runs clean through Environment.set_state
  b. broken before / no prefix fix / fixed after: the env assertions do not all
     hold before any reference step, every step is accepted, and they all hold
     after the last one
  c. the harness's EnvironmentEvaluator scores the reference trajectory 1.0 on
     the task's declared basis: DB match (both databases) and every assertion
  d. the empty trajectory scores 0.0 (not trivially solvable)
  e. the harness's final databases equal the pure `taskgen` replay of the same
     task (the adapter adds nothing and loses nothing)
  f. the harness's Orchestrator plays the reference solution end to end with
     two scripted participants (no model): the agent's calls and the customer's
     calls are routed to their own toolkits, the customer ends the chat, and
     evaluate_simulation (EvaluationType.ALL) returns 1.0

Run from the lane root with the harness interpreter (Python 3.12):
    repo/.venv/bin/python poc/load_ecommerce4.py        (Linux / WSL)
"""

import copy
import json
import sys
from collections import deque
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))  # lane root -> import poc.ecommerce4

from loguru import logger  # noqa: E402
from tau2.agent.base_agent import HalfDuplexAgent  # noqa: E402
from tau2.data_model.message import AssistantMessage, ToolCall, UserMessage  # noqa: E402
from tau2.data_model.run_config import CommunicateScoring  # noqa: E402
from tau2.data_model.semantic_communication import CommunicateScorer  # noqa: E402
from tau2.data_model.simulation import TerminationReason  # noqa: E402
from tau2.data_model.tasks import EnvFunctionCall  # noqa: E402
from tau2.evaluator.evaluator import EvaluationType, evaluate_simulation  # noqa: E402
from tau2.evaluator.evaluator_env import EnvironmentEvaluator  # noqa: E402
from tau2.orchestrator.orchestrator import Orchestrator  # noqa: E402
from tau2.registry import registry  # noqa: E402
from tau2.user.user_simulator_base import STOP, HalfDuplexUser  # noqa: E402

from poc.ecommerce4.data_model import DATA_DIR, DB_PATH, StoreDB  # noqa: E402
from poc.ecommerce4.environment import (  # noqa: E402
    get_environment,
    get_task_split,
    get_tasks,
)

from taskgen import cli as taskgen_cli  # noqa: E402  (importable once data_model set sys.path)
from taskgen import registry as engine  # noqa: E402
from taskgen.issues import ISSUES  # noqa: E402
from taskgen.rules import RuleError  # noqa: E402
from taskgen.world import build_world  # noqa: E402

DOMAIN_NAME = "ecommerce4"
MINIMUM_TASKS = 100
GLOBAL_CHECKS = 8
NAMED_CUSTOMER_TOOLS = {
    "apply_coupon_in_cart",
    "pay_vat_difference",
    "scan_receipt",
    "open_return_portal",
}


def register() -> str:
    """The documented registration contract for a custom domain."""
    registry.register_domain(get_environment, DOMAIN_NAME)
    registry.register_tasks(get_tasks, DOMAIN_NAME, get_task_split)
    return DOMAIN_NAME


def fresh_env(task):
    """A fresh Environment with the task's setup applied through the harness."""
    env = registry.get_env_constructor(DOMAIN_NAME)()
    env.set_state(
        initialization_data=task.initial_state.initialization_data,
        initialization_actions=task.initial_state.initialization_actions,
        message_history=[],
    )
    return env


def all_hold(env, task) -> bool:
    return all(
        env.run_env_assertion(assertion, raise_assertion_error=False)
        for assertion in task.evaluation_criteria.env_assertions
    )


def reference_trajectory(task, wrong_vat: bool = False) -> list:
    """The reference solution as the harness records a conversation's tool calls.

    With ``wrong_vat`` every invoice is issued with a treatment the tool accepts
    but the policy does not prescribe; later steps may then be refused.
    """
    env = fresh_env(task)
    messages = []
    for action in task.evaluation_criteria.actions:
        arguments = action.arguments
        if wrong_vat and action.name == "issue_invoice":
            wrong_rate = 19 if arguments["vat_rate"] != 19 else 22
            arguments = {"order_id": arguments["order_id"], "vat_rate": wrong_rate}
        call = ToolCall(
            id=action.action_id,
            name=action.name,
            arguments=arguments,
            requestor=action.requestor,
        )
        response = env.get_response(call)
        if response.error and not wrong_vat:
            raise RuntimeError(f"Reference action failed: {action.name} -> {response.content}")
        if action.requestor == "assistant":
            messages.append(AssistantMessage(role="assistant", tool_calls=[call]))
        else:
            messages.append(UserMessage(role="user", tool_calls=[call]))
        messages.append(response)
    return messages


def tool_call(action) -> ToolCall:
    return ToolCall(
        id=action.action_id,
        name=action.name,
        arguments=action.arguments,
        requestor=action.requestor,
    )


class ScriptedAgent(HalfDuplexAgent):
    """Plays the agent's half of a reference solution. No model is involved."""

    def __init__(self, tools, domain_policy, script):
        super().__init__(tools=tools, domain_policy=domain_policy)
        self.script = script

    def get_init_state(self, message_history=None):
        return {}

    def generate_next_message(self, message, state):
        if self.script and self.script[0].requestor == "assistant":
            call = tool_call(self.script.popleft())
            return AssistantMessage(role="assistant", tool_calls=[call], cost=0.0), state
        text = (
            "Please do the next step in your shopping app."
            if self.script
            else "Everything is settled."
        )
        return AssistantMessage(role="assistant", content=text, cost=0.0), state


class ScriptedUser(HalfDuplexUser):
    """Plays the customer's half of a reference solution. No model is involved."""

    def __init__(self, tools, script, opening):
        super().__init__(instructions=None, tools=tools)
        self.script = script
        self.opening = opening

    def get_init_state(self, message_history=None):
        return {"opened": False}

    def generate_next_message(self, message, state):
        if not state["opened"]:
            state["opened"] = True
            return UserMessage(role="user", content=self.opening, cost=0.0), state
        if self.script and self.script[0].requestor == "user":
            call = tool_call(self.script.popleft())
            return UserMessage(role="user", tool_calls=[call], cost=0.0), state
        text = "Done. What is next?" if self.script else f"Thank you, that is all. {STOP}"
        return UserMessage(role="user", content=text, cost=0.0), state


def orchestrated_run(task):
    """Run the reference solution through the harness's own Orchestrator."""
    env = registry.get_env_constructor(DOMAIN_NAME)()
    script = deque(task.evaluation_criteria.actions)
    agent = ScriptedAgent(env.get_tools(), env.get_policy(), script)
    user = ScriptedUser(
        env.get_user_tools(), script, task.user_scenario.instructions.reason_for_call
    )
    simulation = Orchestrator(
        domain=DOMAIN_NAME,
        agent=agent,
        user=user,
        environment=env,
        task=task,
        max_steps=60,
    ).run()
    reward = evaluate_simulation(
        simulation=simulation,
        task=task,
        evaluation_type=EvaluationType.ALL,
        solo_mode=False,
        domain=DOMAIN_NAME,
        communicate_scoring=CommunicateScoring(scorer=CommunicateScorer.SUBSTRING),
    )
    return simulation, reward


def engine_final_world(base_world, raw_task) -> dict:
    """Replay a task with the plain `taskgen` engine, without the harness."""
    world = copy.deepcopy(base_world)
    for call in raw_task["initial_state"]["initialization_actions"]:
        engine.run_function(world, call["env_type"], call["func_name"], call["arguments"])
    for action in raw_task["evaluation_criteria"]["actions"]:
        engine.call_tool(world, action["requestor"], action["name"], action["arguments"])
    return world


def expired_coupon_response(today):
    """Try the expired SAVE20 coupon in a cart, optionally with another database date."""
    db = StoreDB.load(str(DB_PATH))
    if today is not None:
        db.today = today
    env = get_environment(db=db)
    env.run_env_function_calls(
        [
            EnvFunctionCall(env_type="user", func_name="login", arguments={"customer_id": "C01"}),
            EnvFunctionCall(
                env_type="assistant",
                func_name="init_grant_coupon",
                arguments={"customer_id": "C01", "coupon_code": "SAVE20"},
            ),
        ]
    )
    return env.get_response(
        ToolCall(
            id="date_anchor",
            name="apply_coupon_in_cart",
            arguments={"coupon_code": "SAVE20"},
            requestor="user",
        )
    )


def main() -> int:
    logger.remove()  # the harness logs every step at DEBUG; keep warnings and errors only
    logger.add(sys.stderr, level="WARNING")
    checks = []

    def check(name, ok, detail=""):
        checks.append(bool(ok))
        if not ok or not name.startswith("["):  # per-task passes are summarised, not listed
            print(f"{'PASS' if ok else 'FAIL'} {name}{(' — ' + detail) if detail else ''}")

    register()
    check(
        "1. domain and task set registered in tau2.registry",
        DOMAIN_NAME in registry.get_domains() and DOMAIN_NAME in registry.get_task_sets(),
        f"registry.get_domains()/get_task_sets() contain '{DOMAIN_NAME}'",
    )

    tasks = registry.get_tasks_loader(DOMAIN_NAME)("base")
    ids = [task.id for task in tasks]
    check(
        f"2. at least {MINIMUM_TASKS} generated tasks load via the registry loader, ids unique",
        len(tasks) >= MINIMUM_TASKS and len(set(ids)) == len(ids),
        f"loaded {len(tasks)} tasks (Task.model_validate on each)",
    )

    splits = registry.get_task_splits_loader(DOMAIN_NAME)()
    by_difficulty = {name: members for name, members in splits.items() if name != "base"}
    partition = sorted(member for members in by_difficulty.values() for member in members)
    check(
        "3. 'base' covers every task id; the difficulty splits partition it",
        set(splits["base"]) == set(ids) and partition == sorted(ids),
        f"splits={ {name: len(members) for name, members in splits.items()} }",
    )

    env = registry.get_env_constructor(DOMAIN_NAME)()
    agent_tools = {tool.name: tool for tool in env.get_tools()}
    user_tools = {tool.name: tool for tool in env.get_user_tools()}
    described = all(
        tool.short_desc and tool.openai_schema["function"]["parameters"]["type"] == "object"
        for tool in [*agent_tools.values(), *user_tools.values()]
    )
    check(
        "4. environment exposes the agent tools and the customer tools, all described",
        set(agent_tools) == set(engine.AGENT_TOOLS)
        and set(user_tools) == set(engine.USER_TOOLS)
        and described,
        f"{len(agent_tools)} agent tools {sorted(agent_tools)}; "
        f"{len(user_tools)} customer tools {sorted(user_tools)}",
    )

    generation = json.loads((DATA_DIR / "generation.json").read_text(encoding="utf-8"))
    seed = generation["seed"]
    stale = taskgen_cli.stale(DATA_DIR, taskgen_cli.render(seed, generation["tasks"]))
    check(
        "5. data files on disk equal a fresh generation under this interpreter",
        not stale,
        f"python {sys.version.split()[0]}, seed {seed}, {generation['tasks']} tasks; "
        f"stale files: {stale or 'none'}",
    )

    used_tools = {a.name for task in tasks for a in task.evaluation_criteria.actions}
    used_issues = {name for task in tasks for name in task.id.split("]")[1].split("[")[0].split("|")}
    check(
        "6. every catalogue issue and each named customer-side tool is exercised",
        used_issues == {issue.name for issue in ISSUES} and NAMED_CUSTOMER_TOOLS <= used_tools,
        f"{len(used_issues)} issues; customer-side tools used: "
        f"{sorted(used_tools & set(engine.USER_TOOLS))}",
    )

    today = env.tools.db.today
    refused = expired_coupon_response(None)
    accepted = expired_coupon_response("2026-09-30")
    check(
        "7. date anchor: the policy states the database's today; expiry follows it",
        f"Today's date is {today}" in env.get_policy()
        and refused.error
        and "expired" in refused.content
        and not accepted.error,
        f"today={today}: SAVE20 (expires 2026-09-30) refused in the cart; "
        "with the database's today set to 2026-09-30 the same call is accepted",
    )

    with_invoice = [
        task
        for task in tasks
        if any(action.name == "issue_invoice" for action in task.evaluation_criteria.actions)
    ]
    wrong_rewards = [
        EnvironmentEvaluator.calculate_reward(
            environment_constructor=get_environment,
            task=task,
            full_trajectory=reference_trajectory(task, wrong_vat=True),
        ).reward
        for task in with_invoice
    ]
    check(
        "8. negative control: a wrong VAT treatment the tool accepts scores 0.0",
        bool(with_invoice) and all(reward == 0.0 for reward in wrong_rewards),
        f"{len(with_invoice)} tasks with an invoice correction; "
        f"rewards with the wrong treatment: {sorted(set(wrong_rewards))}",
    )

    base_world = build_world(seed)
    raw_tasks = {raw["id"]: raw for raw in json.loads((DATA_DIR / "tasks.json").read_text("utf-8"))}
    steps = customer_steps = assertions = dual_control = orchestrated_messages = 0
    for task in tasks:
        actions = task.evaluation_criteria.actions
        steps += len(actions)
        by_customer = sum(action.requestor == "user" for action in actions)
        customer_steps += by_customer
        dual_control += by_customer > 0
        assertions += len(task.evaluation_criteria.env_assertions)

        # (a) setup runs clean through the harness
        try:
            live = fresh_env(task)
            setup_error = ""
        except Exception as error:  # noqa: BLE001 - any failure here is a failed check
            check(f"[{task.id}] a. setup runs clean", False, str(error)[:200])
            continue
        check(f"[{task.id}] a. setup runs clean", True, setup_error)

        # (b) broken before / no prefix fix / fixed after
        problem = ""
        for position, action in enumerate(actions):
            if all_hold(live, task):
                problem = f"already solved after {position} of {len(actions)} steps"
                break
            response = live.get_response(
                ToolCall(
                    id=action.action_id,
                    name=action.name,
                    arguments=action.arguments,
                    requestor=action.requestor,
                )
            )
            if response.error:
                problem = f"step {position} ({action.name}) refused: {response.content}"
                break
        if not problem and not all_hold(live, task):
            problem = "not solved after the last step"
        check(f"[{task.id}] b. broken before, no prefix fix, fixed after", not problem, problem)

        # (c) harness evaluator: reference trajectory scores 1.0 on the declared basis
        trajectory = reference_trajectory(task)
        reward = EnvironmentEvaluator.calculate_reward(
            environment_constructor=get_environment,
            task=task,
            full_trajectory=trajectory,
        )
        met = all(result.met for result in reward.env_assertions)
        check(
            f"[{task.id}] c. EnvironmentEvaluator scores the reference trajectory 1.0",
            reward.reward == 1.0 and reward.db_check.db_match and met,
            f"reward={reward.reward} db_match={reward.db_check.db_match} assertions_met={met}",
        )

        # (d) the empty trajectory scores 0.0
        empty = EnvironmentEvaluator.calculate_reward(
            environment_constructor=get_environment,
            task=task,
            full_trajectory=[],
        )
        check(
            f"[{task.id}] d. empty trajectory scores 0.0",
            empty.reward == 0.0,
            f"reward={empty.reward}",
        )

        # (e) the harness's final databases equal the plain-engine replay
        try:
            expected = engine_final_world(base_world, raw_tasks[task.id])
            same = (
                live.tools.db.model_dump() == expected["store"]
                and live.user_tools.db.model_dump() == expected["app"]
            )
            detail = "store and app databases identical"
        except RuleError as error:
            same, detail = False, f"engine replay refused a step: {error}"
        check(f"[{task.id}] e. harness state equals the taskgen replay", same, detail)

        # (f) the Orchestrator plays the reference solution with scripted participants
        try:
            simulation, outcome = orchestrated_run(task)
            results = [m for m in simulation.messages if m.role == "tool"]
            routed = [m.requestor for m in results] == [a.requestor for a in actions]
            played = (
                simulation.termination_reason == TerminationReason.USER_STOP
                and outcome.reward == 1.0
                and routed
                and not any(m.error for m in results)
            )
            detail = (
                f"termination={simulation.termination_reason.value} reward={outcome.reward} "
                f"tool_results={len(results)} routed_to_own_toolkits={routed}"
            )
        except Exception as error:  # noqa: BLE001 - any failure here is a failed check
            played, detail = False, f"orchestrator run failed: {str(error)[:200]}"
        orchestrated_messages += len(simulation.messages) if played else 0
        check(f"[{task.id}] f. Orchestrator run with scripted participants scores 1.0", played, detail)

    per_task = len(checks) - GLOBAL_CHECKS
    ok = all(checks)
    print(
        f"PER TASK: {sum(checks[GLOBAL_CHECKS:])}/{per_task} checks passed on {len(tasks)} tasks "
        f"(6 per task: setup, solvability, evaluator 1.0, empty 0.0, engine parity, "
        f"orchestrated run)"
    )
    print(
        f"SET: {len(tasks)} tasks, {steps} reference tool calls "
        f"({steps - customer_steps} by the agent, {customer_steps} by the customer), "
        f"{assertions} assertions; {dual_control} tasks need the customer to act; "
        f"{orchestrated_messages} messages in the orchestrated runs"
    )
    print(f"\n{'ALL PASS' if ok else 'FAILURES PRESENT'} ({sum(checks)}/{len(checks)} checks)")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
