"""``python -m taskgen``: write the generated domain files, or check that they are current.

The files land next to the harness adapter, in ``tau2-bench/poc/ecommerce4/data``:

* ``db.json``           - the store database the agent's tools work on;
* ``user_db.json``      - the shopping-app database the customer's tools work on;
* ``policy.md``         - the policy the agent is given;
* ``tasks.json``        - the tasks, in the harness's native ``Task`` schema;
* ``split_tasks.json``  - ``base`` (all tasks) and one split per difficulty;
* ``generation.json``   - how the set was produced and what it contains.

Generation is a pure function of the seed and the count, so ``--check`` can
tell a stale committed file from a current one.
"""

import argparse
import json
from collections.abc import Sequence
from pathlib import Path

from taskgen import __version__
from taskgen.generator import Domain, generate, issue_count
from taskgen.issues import ISSUES
from taskgen.model import DOMAIN
from taskgen.policy import render_policy
from taskgen.registry import AGENT, AGENT_TOOLS, USER_TOOLS

DEFAULT_OUT = Path(__file__).resolve().parents[1] / "tau2-bench" / "poc" / DOMAIN / "data"
DEFAULT_SEED = 20261205
DEFAULT_COUNT = 120


def _dump(value: object) -> str:
    return json.dumps(value, indent=1, ensure_ascii=True) + "\n"


def summarise(domain: Domain, seed: int) -> dict[str, object]:
    """Describe a generated domain: what was asked for and what came out."""
    actions = [action for task in domain.tasks for action in task["evaluation_criteria"]["actions"]]
    by_agent = sum(action["requestor"] == AGENT for action in actions)
    return {
        "domain": DOMAIN,
        "generator_version": __version__,
        "seed": seed,
        "today": domain.world["store"]["today"],
        "tasks": len(domain.tasks),
        "tasks_per_difficulty": {
            name.removeprefix("difficulty_"): len(members)
            for name, members in domain.splits.items()
            if name != "base"
        },
        "tasks_per_issue": {
            issue.name: sum(issue.name in task["id"] for task in domain.tasks) for issue in ISSUES
        },
        "reference_tool_calls": {
            "total": len(actions),
            "by_agent": by_agent,
            "by_customer": len(actions) - by_agent,
        },
        "assertions": sum(
            len(task["evaluation_criteria"]["env_assertions"]) for task in domain.tasks
        ),
        "longest_task": max((issue_count(task["id"]) for task in domain.tasks), default=0),
        "agent_tools": sorted(AGENT_TOOLS),
        "customer_tools": sorted(USER_TOOLS),
    }


def render(seed: int, count: int) -> dict[str, str]:
    """Generate the domain and return every output file's text by file name."""
    domain = generate(seed, count)
    return {
        "db.json": _dump(domain.world["store"]),
        "user_db.json": _dump(domain.world["app"]),
        "policy.md": render_policy(domain.world["store"]),
        "tasks.json": _dump(domain.tasks),
        "split_tasks.json": _dump(domain.splits),
        "generation.json": _dump(summarise(domain, seed)),
    }


def stale(out: Path, files: dict[str, str]) -> list[str]:
    """Name the files in ``out`` that are missing or differ from ``files`` (line endings aside)."""
    differing: list[str] = []
    for name, text in files.items():
        path = out / name
        if not path.is_file() or path.read_text(encoding="utf-8").replace("\r\n", "\n") != text:
            differing.append(name)
    return differing


def main(argv: Sequence[str] | None = None) -> int:
    """Run the command line. Return 0 on success, 1 when ``--check`` finds stale files."""
    parser = argparse.ArgumentParser(
        prog="python -m taskgen",
        description="Write the generated ecommerce4 domain files, or check that they are current.",
    )
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="output directory")
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED, help="generation seed")
    parser.add_argument("--count", type=int, default=DEFAULT_COUNT, help="number of tasks")
    parser.add_argument(
        "--check", action="store_true", help="do not write; fail if the files are not current"
    )
    args = parser.parse_args(argv)
    out: Path = args.out
    files = render(args.seed, args.count)
    if args.check:
        differing = stale(out, files)
        if differing:
            print(f"STALE in {out}: {', '.join(differing)}")
            return 1
        print(f"Current: {len(files)} files in {out} match seed {args.seed}, {args.count} tasks.")
        return 0
    out.mkdir(parents=True, exist_ok=True)
    for name, text in files.items():
        (out / name).write_text(text, encoding="utf-8", newline="\n")
    print(f"Wrote {args.count} verified tasks and {len(files) - 1} other files to {out}.")
    return 0
