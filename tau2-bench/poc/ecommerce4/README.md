# `ecommerce4`: a generated, dual-control store domain for τ²-bench

Harness pin: tau2-bench **v2.0.0 @ `cc1df47`** (the lane's audit pin). Built 2026-12-05.

> **Who built this.** Version 1 of the task generator and of the customer-side
> tools was written on 2026-12-05 by an AI workflow (Claude Fable 5.2 through
> Claude Code) at the repository owner's request. `AI_USAGE.md` (row 17 and
> section 3) records it. Nobody may present it as hand-written by the team.
>
> **What has not been done.** No model has been run on this domain. Its
> difficulty is not calibrated, the discrimination pilot (`DECISION.md`
> Condition 4) and the human audit of the simulated customer (Condition 5) are
> open. Everything below is offline evidence: the tasks are well-formed and
> solvable, not that they are hard.

## What is where

| Path | What it is |
|---|---|
| `taskgen/` (repository root) | The whole domain as plain Python with no harness import: rules, the agent's tools, the customer's tools, the issue catalogue, the generator and its solvability check. Linted, type-checked and covered at 100 % line and branch by the repository gate. |
| `tau2-bench/poc/ecommerce4/data_model.py`, `tools.py`, `environment.py` | The harness adapter. It wraps `taskgen` as two tau2 toolkits over two databases and adds no rule of its own. |
| `tau2-bench/poc/ecommerce4/data/` | The generated files: `db.json` (store), `user_db.json` (shopping app), `policy.md`, `tasks.json` (120 tasks), `split_tasks.json`, `generation.json`. |
| `tau2-bench/poc/load_ecommerce4.py` | Registers the domain and runs the offline validation with the harness's own classes. |
| `tests/test_taskgen_*.py` | The gate's tests for `taskgen`. |

## The domain

An online store established in Germany that sells to consumers and businesses
in DE, FR, IT, NL and AT. Two databases, as the dual-control contract asks:

- **the store** (`db.json`), behind the support agent's 11 tools: 5 look-ups
  and `assign_coupon_to_customer`, `apply_coupon_to_order`, `issue_invoice`,
  `refund_order_credit`, `approve_return`, `cancel_order`;
- **the shopping app** (`user_db.json`), behind the customer's 8 tools: 3 views
  and `apply_coupon_in_cart`, `remove_coupon_from_cart`, `pay_vat_difference`,
  `scan_receipt`, `open_return_portal`. The app's wallet and order list mirror
  what the store holds for that customer; the cart and the paper receipt exist
  only on the customer's side.

The agent has no tool for the customer-side actions and cannot see the cart. A
task that needs one of them is solved only if the agent talks the customer
through it. 113 of the 120 tasks need at least one customer-side action.

Rules the policy states and `taskgen/rules.py` implements:

- **VAT.** Business in another EU country: reverse charge, 0 %, VAT ID printed.
  Business in Germany: German rate, VAT ID printed. Consumer: German rate at
  home; abroad the destination country's rate if the order was placed on or
  after the day the store crossed the EU distance-selling threshold, otherwise
  the German rate. `issue_invoice` prints whatever treatment the agent asks
  for, so choosing it is the agent's job. A corrected invoice never moves
  money: a higher total leaves a balance only the customer can pay, a lower
  one a credit the agent refunds.
- **Coupons.** Wallet only, expiry against the store's date, minimum subtotal,
  stackable coupons combine and a non-stackable one stands alone. The best
  combination for a cart is the valid one with the largest discount.
- **Returns.** 30 days, no final-sale items. The customer opens the return in
  the portal, the agent approves it. A guest purchase has to be added to the
  account first, by scanning its paper receipt.
- **Today's date** is a field of the store database. The policy prints it and
  every tool reads it; nothing reads the clock. This is the structural fix for
  the date-anchor bug recorded in `tau2-bench/RESULTS.md` (Finding 3).

## The generator

An issue is the paper's atomic subtask `({f_init}, {f_sol}, {f_assert})`: setup
calls, the tool calls that resolve it, and assertions on the final state.
Issues come in groups of mutually exclusive variants, one group per thing a
customer has. A task is one customer plus at most one issue per group, and the
number of issues is its difficulty.

| Group | Issue | Reference solution (A = agent, C = customer) |
|---|---|---|
| order | `order_coupon` | A apply coupon to the paid pending order, A refund the credit |
| order | `order_cancel` | A cancel |
| vat | `vat_destination` | A re-issue at the destination rate, C pay the VAT difference |
| vat | `vat_origin` | A re-issue at the German rate, A refund the credit |
| vat | `vat_reverse_charge` | A re-issue at 0 % with the VAT ID, A refund the credit |
| vat | `vat_domestic_business` | A re-issue with the VAT ID at the unchanged rate |
| return | `return_item` | C open the return for one item, A approve |
| return | `return_except_final_sale` | C open the return for all but the final-sale item, A approve |
| receipt | `receipt_link` | C scan the receipt |
| receipt | `receipt_return` | C scan the receipt, C open the return, A approve |
| cart | `cart_stack` | C apply the second stackable coupon |
| cart | `cart_swap_exclusive` | C remove the applied coupon, C apply the better exclusive one |
| cart | `cart_expired_alternative` | C apply the best valid coupon instead of the expired one |
| cart | `cart_goodwill` | A assign the promised coupon, C apply it |

14 issues in 5 groups give 674 combinations (14, 76, 200, 256 and 128 with one
to five issues). The committed set takes 120 of them, spread 14 / 27 / 27 / 26
/ 26 over the five difficulty levels, across all 12 customers and the three
personas (none, easy, hard). `split_tasks.json` has `base` and one split per
difficulty.

Nothing is emitted before it has been replayed and has passed five checks. The
first three are the check in the harness's own telecom generator
(`src/tau2/domains/telecom/tasks/manager.py`, `verify_task`); the last two are
stricter:

1. **broken before**: after setup, the assertions do not all hold;
2. **no prefix fix**: they do not all hold before any later reference step;
3. **fixed after**: they all hold after the last step;
4. **no spare step**: with any single step left out, the task stays unsolved;
5. **every issue present**: each issue on its own is unsettled after setup.

Generation is a pure function of the seed and the count (SHA-256 picks, no
random numbers, no clock). The committed files are seed 20261205, 120 tasks:

```bash
python -m taskgen --check     # are the committed files what the generator writes?
python -m taskgen             # rewrite them
python -m taskgen --seed 7 --count 300 --out /tmp/another-set
```

## Receipts

Both runs are from 2026-12-05, on Linux.

**1. Repository gate, Python 3.15** (`bash scripts/verify`, exit 0):

```
All checks passed!                                   (ruff check)
0 errors, 0 warnings, 0 notes                        (basedpyright)
Required test coverage of 100.0% reached. Total coverage: 100.00%
213 passed
```

Of the 213 tests, 184 are for `taskgen` (869 statements, 218 branches, all
covered). The same 184 also pass on Python 3.12.3 and 3.13.18, the versions the
harness supports.

**2. Harness validation, Python 3.12.3, tau2 v2.0.0 @ `cc1df47`**
(`repo/.venv/bin/python poc/load_ecommerce4.py` from the lane root, exit 0, no
model call):

```
PASS 1. domain and task set registered in tau2.registry
PASS 2. at least 100 generated tasks load via the registry loader, ids unique — loaded 120 tasks (Task.model_validate on each)
PASS 3. 'base' covers every task id; the difficulty splits partition it
PASS 4. environment exposes the agent tools and the customer tools, all described — 11 agent tools, 8 customer tools
PASS 5. data files on disk equal a fresh generation under this interpreter — python 3.12.3, seed 20261205, 120 tasks; stale files: none
PASS 6. every catalogue issue and each named customer-side tool is exercised
PASS 7. date anchor: the policy states the database's today; expiry follows it
PASS 8. negative control: a wrong VAT treatment the tool accepts scores 0.0 — 83 tasks with an invoice correction; rewards with the wrong treatment: [0.0]
PER TASK: 720/720 checks passed on 120 tasks (6 per task: setup, solvability, evaluator 1.0, empty 0.0, engine parity, orchestrated run)
SET: 120 tasks, 671 reference tool calls (359 by the agent, 312 by the customer), 701 assertions; 113 tasks need the customer to act; 2048 messages in the orchestrated runs

ALL PASS (728/728 checks)
```

(Lines 1, 3, 4, 6 and 7 are shortened here; the script prints the details.)

The six per-task checks, all with the harness's own classes:

- **a.** the setup runs clean through `Environment.set_state`;
- **b.** broken before, no prefix fix, fixed after, with `run_env_assertion`;
- **c.** `EnvironmentEvaluator` scores the reference trajectory 1.0: both
  database hashes match and every assertion is met;
- **d.** the empty trajectory scores 0.0;
- **e.** the harness's final databases equal the plain `taskgen` replay of the
  same task, so the adapter adds nothing and loses nothing;
- **f.** the harness's `Orchestrator` plays the reference solution end to end
  with two scripted participants (no model): each side's calls reach its own
  toolkit, the customer ends the chat, and `evaluate_simulation` returns 1.0.

## Reproduce

```bash
# from the lane root (tau2-bench/); Linux or WSL
git clone https://github.com/sierra-research/tau2-bench repo
git -C repo checkout cc1df47baa1544a34bb8c8e5c4ca72ad223b96a2
(cd repo && UV_PYTHON=3.12 uv sync --frozen --no-dev)   # with Python 3.13, `import tau2` failed here on `audioop`
repo/.venv/bin/python poc/load_ecommerce4.py
```

## Run it against a model

Not done yet; it needs model keys. The domain registers like `ecommerce3`:

```python
from poc.load_ecommerce4 import register
register()   # then run `ecommerce4` with tau2.runner.batch.run_tasks, as sweep2.py does
```

## Limits

- **Not calibrated.** No model run, so no pass rate, no confidence interval and
  no claim that the tasks discriminate between models.
- **No human audit** of the simulated customer on this domain.
- **Disjoint records.** The issues of one task touch different records of one
  customer. A return on the very order whose invoice is being corrected is not
  composed yet. Amounts depend only on the final facts, never on the route
  taken (`tests/test_taskgen_generator.py` checks this), which is what such a
  composition would need.
- **No refusal issues.** The tools enforce coupon terms and return eligibility,
  so the agent's judgment is tested on the VAT treatment, the best coupon
  combination, which items go back, and on steering the customer.
- **Nothing is graded on wording.** `communicate_info` is empty and the reward
  basis is `["DB", "ENV_ASSERTION"]`, on purpose: on the hand-written domain,
  13 of 14 failing runs failed only the substring check on the agent's wording
  (`tau2-bench/RESULTS.md` section 3; finding F1 in the presentation).
- **Reference solutions list state-changing calls only**; look-ups are left to
  the agent.
- **A teaching model of EU VAT**, not tax advice: one threshold date, five
  countries, standard rates only.
- **Rule provenance.** The return, coupon and VAT rule families come from the
  lane's `ecommerce2`/`ecommerce3` policy (derived from the team's own
  momentstudio code, `DECISION.md` section 6). Place of supply by threshold
  date, reverse charge, stackable coupons, promised coupons and the customer
  side were added in this version by the AI workflow.
