"""Tests for taskgen.cli and taskgen.policy, and the freshness of the committed domain files."""

import json
from pathlib import Path

import pytest

from taskgen import __main__ as entry_point
from taskgen import cli
from taskgen.generator import generate, verify_task
from taskgen.model import World
from taskgen.policy import render_policy
from taskgen.world import build_world

FILES = [
    "db.json",
    "user_db.json",
    "policy.md",
    "tasks.json",
    "split_tasks.json",
    "generation.json",
]


def test_the_module_entry_point_is_the_command_line() -> None:
    assert entry_point.main is cli.main


def test_the_policy_is_rendered_from_the_store(world: World) -> None:
    policy = render_policy(world["store"])
    assert "**Today's date is 2026-11-16.**" in policy
    assert "VAT rates: DE 19 %, FR 20 %, IT 22 %, NL 21 %, AT 20 %." in policy
    assert "ships to DE, FR, IT, NL, AT." in policy
    assert "threshold\n       of 10,000 EUR." in policy
    assert "within 30 days of delivery" in policy
    assert "{" not in policy and "}" not in policy  # every placeholder was filled
    world["store"]["today"] = "2027-01-02"
    world["store"]["vat"]["rates"]["FR"] = 21
    changed = render_policy(world["store"])
    assert "**Today's date is 2027-01-02.**" in changed and "FR 21 %" in changed


def test_the_policy_names_every_tool_it_tells_the_agent_to_use(world: World) -> None:
    policy = render_policy(world["store"])
    for tool in (
        "get_order_details",
        "get_vat_settings",
        "issue_invoice",
        "refund_order_credit",
        "apply_coupon_to_order",
        "assign_coupon_to_customer",
        "approve_return",
        "cancel_order",
    ):
        assert f"`{tool}`" in policy


def test_render_returns_every_file(world: World) -> None:
    files = cli.render(cli.DEFAULT_SEED, 10)
    assert list(files) == FILES
    assert all(text.endswith("\n") and "\r" not in text for text in files.values())
    assert json.loads(files["db.json"]) == world["store"]
    assert json.loads(files["user_db.json"]) == world["app"]
    assert files["policy.md"] == render_policy(world["store"])
    tasks = json.loads(files["tasks.json"])
    assert len(tasks) == 10
    assert json.loads(files["split_tasks.json"])["base"] == [task["id"] for task in tasks]
    assert files == cli.render(cli.DEFAULT_SEED, 10)


def test_summarise_counts_what_was_generated() -> None:
    summary = cli.summarise(generate(cli.DEFAULT_SEED, 10), cli.DEFAULT_SEED)
    assert summary["domain"] == "ecommerce4"
    assert (summary["seed"], summary["today"], summary["tasks"]) == (20261205, "2026-11-16", 10)
    assert summary["tasks_per_difficulty"] == {"1": 2, "2": 2, "3": 2, "4": 2, "5": 2}
    assert summary["longest_task"] == 5
    calls = summary["reference_tool_calls"]
    assert isinstance(calls, dict)
    assert calls["total"] == calls["by_agent"] + calls["by_customer"] > 0
    per_issue = summary["tasks_per_issue"]
    assert isinstance(per_issue, dict)
    assert sum(per_issue.values()) == 2 * (1 + 2 + 3 + 4 + 5)
    assert summary["customer_tools"] == [
        "apply_coupon_in_cart",
        "open_return_portal",
        "pay_vat_difference",
        "remove_coupon_from_cart",
        "scan_receipt",
        "view_cart",
        "view_coupon_wallet",
        "view_my_orders",
    ]
    assert cli.summarise(generate(cli.DEFAULT_SEED, 0), cli.DEFAULT_SEED)["longest_task"] == 0


def test_main_writes_the_files_and_check_accepts_them(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "nested" / "data"
    arguments = ["--out", str(out), "--seed", "7", "--count", "8"]
    assert cli.main(arguments) == 0
    assert capsys.readouterr().out == f"Wrote 8 verified tasks and 5 other files to {out}.\n"
    assert sorted(path.name for path in out.iterdir()) == sorted(FILES)
    assert b"\r" not in (out / "tasks.json").read_bytes()
    assert len(json.loads((out / "tasks.json").read_text(encoding="utf-8"))) == 8
    assert cli.main([*arguments, "--check"]) == 0
    assert capsys.readouterr().out == f"Current: 6 files in {out} match seed 7, 8 tasks.\n"


def test_check_names_stale_and_missing_files_and_ignores_line_endings(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    arguments = ["--out", str(tmp_path), "--seed", "7", "--count", "8"]
    assert cli.main(arguments) == 0
    policy = tmp_path / "policy.md"
    policy.write_bytes(policy.read_bytes().replace(b"\n", b"\r\n"))  # a Windows checkout
    assert cli.main([*arguments, "--check"]) == 0
    policy.write_text(policy.read_text(encoding="utf-8") + "extra\n", encoding="utf-8")
    (tmp_path / "tasks.json").unlink()
    capsys.readouterr()
    assert cli.main([*arguments, "--check"]) == 1
    assert capsys.readouterr().out == f"STALE in {tmp_path}: policy.md, tasks.json\n"
    assert cli.main([*arguments, "--check", "--count", "9"]) == 1  # another count, other files
    assert not (tmp_path / "tasks.json").exists()  # --check never writes


# ── the committed domain files ──────────────────────────────────────────────


def test_the_committed_domain_files_are_current() -> None:
    """The files under tau2-bench/poc/ecommerce4/data are exactly what the generator writes."""
    assert cli.DEFAULT_OUT.parts[-4:] == ("tau2-bench", "poc", "ecommerce4", "data")
    assert cli.stale(cli.DEFAULT_OUT, cli.render(cli.DEFAULT_SEED, cli.DEFAULT_COUNT)) == []


def test_the_committed_tasks_meet_the_decision_memo_floor() -> None:
    """Condition 1: at least 100 generated tasks, each verified solvable."""
    data = cli.DEFAULT_OUT
    generation = json.loads((data / "generation.json").read_text(encoding="utf-8"))
    tasks = json.loads((data / "tasks.json").read_text(encoding="utf-8"))
    assert generation["tasks"] == len(tasks) >= 100
    assert generation["tasks_per_difficulty"] == {"1": 14, "2": 27, "3": 27, "4": 26, "5": 26}
    assert all(count > 0 for count in generation["tasks_per_issue"].values())
    assert set(generation["customer_tools"]) >= {
        "apply_coupon_in_cart",
        "pay_vat_difference",
        "scan_receipt",
        "open_return_portal",
    }
    base = build_world(generation["seed"])
    assert json.loads((data / "db.json").read_text(encoding="utf-8")) == base["store"]
    assert json.loads((data / "user_db.json").read_text(encoding="utf-8")) == base["app"]
    for task in tasks:
        verify_task(base, task)
    used = {action["name"] for task in tasks for action in task["evaluation_criteria"]["actions"]}
    assert used >= {
        "apply_coupon_in_cart",
        "pay_vat_difference",
        "scan_receipt",
        "open_return_portal",
    }
    with_customer = [
        task
        for task in tasks
        if any(a["requestor"] == "user" for a in task["evaluation_criteria"]["actions"])
    ]
    assert len(with_customer) >= 100  # dual control is the rule, not the exception
