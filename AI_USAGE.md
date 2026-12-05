# AI_USAGE — disclosure of AI involvement in this deep-dive

Written 2026-10-31 to satisfy DECISION.md Condition 5/7 (provenance pack before week 3).
Standard: tss/lab AI-usage disclosure. Every row below cites a receipt in this repo.

**Headline disclosure: the entire deep-dive in this repository — all three lanes
(tau2-bench, MASTscope, TRAIL), the corpus build, the council decision memo, the SOTA
dossiers, the verification/audit tooling and the reports — was produced by an AI
workflow.** The driving harness is ZCode's dynamic-workflow engine (driver agent plus
specialized subagents); the models involved are the ZCode/GLM lane (GLM-5.3 /
glm-5.3-flash, plus a v1 glm-4.5-flash batch), grok-4.7 (local bridge), and the NVIDIA
NIM nemotron family, with OpenRouter and one Gemini probe in minor supporting roles
(`provider-claims.json` is the per-provider ledger). The human owner launched and
supervised the runs, owns the private corpus, and is the only human author of record;
no human other than the owner contributed content to this tree.

## 1. Major AI uses, purpose, and validation method

| # | AI use (model / system) | Where | Purpose | Validation method (receipt) |
|---|---|---|---|---|
| 1 | ZCode dynamic-workflow orchestration (driver + subagents: topic council, critics, "Results integrity auditor", lane workers) | whole repo; drafts/runs in `.zcode/workflow-runs/`, audit trail in `_audit/audit_20261030/` | Plan and execute the 3-lane deep-dive: corpus build, benchmark sweeps, annotation runs, verdict memo | Independent post-hoc audit: INTEGRITY.md (auditor subagent re-ran every check with scripts preserved in `_audit/audit_20261030/`, incl. `recheck_new_root.py` re-proof at the final path); every claim in DECISION.md carries a file:line or command receipt (DECISION.md footer) |
| 2 | GLM-5.3 (full tier, agent under test) + glm-5.3-flash (user simulator + NL-assertion judge) — z.ai coding plan | `tau2-bench/RESULTS.md` §1 | τ²-bench full 8-domain sweep, harness v1.0.1, 2,344 sims | Offline verify gate: `python -I verify_fullrun.py` → exit 0, 93 PASS / 0 FAIL (RESULTS.md:100; receipt `results/verify_fullrun_output.txt`); metrics computed by the harness's own `pass_hat_k` estimator |
| 3 | grok-4.7 (xhigh agent + low user + judge) via local bridge | `tau2-bench/RESULTS.md` §7 | Second-model batch, harness v2.0.0, 2,852 sims (cross-model + evaluator-A/B leg) | Offline verify gate: exit 0, 176 PASS / 0 FAIL covering BOTH batches (RESULTS.md:189; receipt `results_v2_grok/verify_fullrun_output.txt`); 0 infra-error / 0 duplicate units audited by `repair_grok_gaps.py` (RESULTS.md §7) |
| 4 | nvidia/nemotron-3-ultra-550b-a55b (agent under test, NVIDIA NIM) + glm-5.3-flash (user simulator, unchanged from row 2) | `tau2-bench/RESULTS.md` §9 | Third-agent-model discrimination pilot (2026-10-21, harness v1.0.1, seed 300, k=4): ecommerce2 complete (56 sims, mean 0.7143, flat pass^k, 16/56 fails all communicate-substring, 0 failed action checks) + airline partial (77/200 sims, resumable) | No offline gate (this pilot was never enrolled in `verify_fullrun.py`); every §9 number recomputed directly from `results_secondmodel/*/results.json` + `pilot_summary.json` at write-up time (RESULTS.md §9.3); producing script `pilot_second_model.py` committed, result data untracked lane artifacts |
| 5 | GLM-5.3 (33 traces) then nvidia/nemotron-3-ultra-550b-a55b (115 traces) | `trail/RESULTS.md` §1 | TRAIL gold-set annotation, 148/148 released traces, paper's own prompt verbatim (`repo/benchmarking/run_eval.py:16-138`) | Offline verify gate: verify_fullrun.py exit 0 (56 checks after the 2026-11-01 regeneration; INTEGRITY.md §5b documents the 43→56 growth); repo-scorer crosscheck bit-exact ≤1e-9 PASS (RESULTS.md:42-43); single-model batches reported separately so the annotator-noise floor is visible (0.4419 vs 0.2064 location acc) |
| 6 | Multi-model corpus annotation: grok-4.7 (waves 3 + batch B), nvidia/nemotron-3-ultra / ultra:free / super-120b / 3.5-lightning, glm-5.3-flash, OpenRouter :free | `trail/RESULTS.md` (annotator batches table, lines 136-153) | TRAIL labels over the owner's private-journal corpus (24,777 sessions OK after the documented 2026-10-31 quarantine of 59 orphaned labels; INTEGRITY.md §5b.2) | Per-file model attribution in every label checkpoint (field `model`); cross-model agreement quantified on same-hash pairs (Jaccard / exact-set / κ, RESULTS.md:125-133); offline verify scripts |
| 7 | glm-5.3-flash (19,342 fresh) + 13,194 migrated v1 labels (v1 run was glm-4.5-flash — `mastscope/annotation/ANNOTATION_NOTES.md:8`) + 4 NVIDIA nemotron-3-super-120b failovers | `mastscope/RESULTS.md` §3 | MAST-14 annotation of 33,889 sessions (100% of the dedup corpus) | MAST released-pipeline contract kept (`repo/MAST/llm_judge_pipeline.ipynb`); verify gate 43 checks exit 0 (RESULTS.md:344-346); tier-agreement crosscheck glm-5.3 vs glm-5.3-flash on 49 pairs (86.9% mean mode agreement, RESULTS.md:231); failover receipts in `provider-claims.json` |
| 8 | nvidia/nemotron-3-ultra-550b (single model) | `mastscope/fullrun/adamast_comparison.md`, RESULTS.md §9 | AdaMAST head-to-head on a 520-session stratified sample | AdaMAST's OWN agreement gate (κ≥0.75) evaluated and reported: κ=0.315 → the induced taxonomy was **self-rejected** (review_required); overlap Jaccard 0.150 reported against their published 0.14 |
| 9 | AI-written statistics & verification code: per-lane `verify*.py`, `corpus/cross_taxonomy_join.py`, `_audit/**` scripts | `corpus/`, `_audit/`, lane dirs | Offline validation of every measured number | `corpus/cross_taxonomy_join.py` has a 29-test suite at 100% line+branch coverage enforced in CI (QZP_FINISH.md §4; `tests/test_cross_taxonomy_join.py`); CROSS_TAXONOMY.md headline numbers independently re-derived by a second minimal script, bit-for-bit agreement (CROSS_TAXONOMY.md header); 3 crash bugs the tests found were fixed (QZP_FINISH.md §4.2) |
| 10 | AI-authored research dossiers and reports (research-sota.md ×3, RESULTS.md generators, DECISION.md, SMOKE.md, errata) | all lane dirs | Literature/competitor scans, results write-ups, council memo, upstream errata (filed as sierra-research/tau2-bench#635) | Every number traces to a gate receipt or generated artifact; DECISION.md footer lists what was read vs re-run this session; upstream errata independently verifiable against the pinned commits named in `UPSTREAM_DOCS_ERRATA.md` |
| 11 | AI-driven corpus builder (deterministic script, no LLM calls in the builder itself) | `corpus/build_corpus.py`, `CORPUS.md` | Read-only inventory/dedup of the owner's 124,327-record (final refresh: 163,681) multi-runtime session corpus | Zero-corruption audit: read-only on every source (atomic writes, checkpointed state); INTEGRITY.md §1 re-parsed the full manifest (0 parse failures, hash/schema census, 10/10 spot-check PASS) |
| 12 | AI-authored presentation assets (slides: GLM-5.3 through ZCode, 2026-11-02; documentation companion: GLM-5.4 through ZCode, 2026-11-25) | `presentation/` | The 18-slide 3-in-1 presentation (`build_presentation.py`, `presentation.pptx`, `qa_presentation.py`) and the presenter's companion document (`TSIS_Project_Documentation.docx` and `.pdf`): plain-language glossary, slide-by-slide walkthrough, results table, demo plan, expected questions | Slide QA: `python presentation/qa_presentation.py` reports no issues. Figures: every figure quoted on the slides was searched for in the file it cites (2026-11-25); 94 of 99 were found there, and the other 5 are two wording or location differences plus three figures from a file not in the public repository, which DECISION.md and trail/RESULTS.md restate. The companion quotes only figures found in the repository's files. Neither asset changed a measured number |
| 13 | AI revision of the presentation: Claude Fable 5.2 (Anthropic) through Claude Code, 2026-12-05, at the owner's request | `presentation/build_presentation.py`, `presentation/qa_presentation.py`, `presentation/presentation.pptx`; `README.md` (cross-taxonomy line); name spelling in `presentation/TSIS_Project_Documentation.docx` and `.pdf` | (1) Portability: Arial + Courier New replace Segoe UI + Consolas, wrapping is measured from Arial's advance widths instead of estimated, titles are real title placeholders, shapes carry no theme shadow. (2) Corrections on nine slides (2, 4, 7, 8, 9, 11, 12, 13, 15) whose wording contradicted the file they cite — e.g. slide 11 read the MAST mode number 1.5 as a "1.5x" multiplier where the measured lift is 3.21 (`corpus/CROSS_TAXONOMY.md:132`); the same slip is fixed in `README.md`. (3) Companion: "Moraz" corrected to "Moroz" in 10 places, patched in place; its slide-by-slide text is otherwise unchanged and predates these slide edits | `python presentation/qa_presentation.py`, now a measured-geometry audit (text fit, card containment, collisions, table growth), reports no issues; all 18 slides rendered with LibreOffice and inspected; each corrected statement re-read in its cited file (line references in the slide notes). No measured number was changed in any results file |
| 14 | AI follow-up on the presentation and its companion: Claude Fable 5.2 (Anthropic) through Claude Code, 2026-12-05, at the owner's request | `presentation/build_presentation.py`, `presentation/presentation.pptx`; `presentation/TSIS_Project_Documentation.docx` and `.pdf` | (1) Slides 6 and 8 state the model's share of the judge lift as ~90% instead of ~93%: the three-row table gives (0.2065 - 0.0905) / (0.2190 - 0.0905) = 90.3%. `trail/fullrun_hierarchical_judge.md:125` and `DECISION.md` (Condition 11, F5) word that share as ~93% and are not edited; that figure matches the same split on a multiplicative scale (see row 15), and the speaker notes carry both. (2) Companion: 29 text edits bring its glossary, slide-by-slide notes, results table, demo plan, questions and findings table in line with the corrected slides (2, 4, 6-9, 11-13, 15). The PDF is re-exported from the DOCX with LibreOffice 24.2, so it embeds Carlito and Caladea, the metric-compatible stand-ins for Calibri and Cambria | `python presentation/qa_presentation.py` reports no issues; only slides 6 and 8 and their notes differ from the previous version, and both were rendered and inspected. DOCX: only `word/document.xml` differs, 563 paragraphs before and after, schema validation passes; all 21 PDF pages rendered and inspected. No measured number was changed; one derived share is recomputed from its table |
| 15 | AI follow-up at the owner's request: Claude Fable 5.2 (Anthropic) through Claude Code, 2026-12-05 | `presentation/presentation.pptx`, `presentation/build_presentation.py`, `presentation/qa_presentation.py` (renamed from `deck.pptx`, `build_deck.py`, `qa_deck.py`); `presentation/TSIS_Project_101.docx` and `.pdf` (new); `presentation/TSIS_Project_Documentation.docx` and `.pdf`; `README.md` | (1) Naming: the presentation is called a presentation, not a deck, in its file names, on the slides and in the companion; the frozen records (`DECISION.md`, `QZP_FINISH.md`) keep their wording. (2) A four-page team briefing, `TSIS_Project_101`: what the project is, where the existing work comes from, the three lanes, the eight findings, what happened and when, the semester plan, what is easy to get wrong, who presents what, where things are, and what only people can do. (3) The ~93% in the memo is explained rather than called irreproducible: on a multiplicative scale the model accounts for ln(0.2065/0.0905) / ln(0.2190/0.0905) = 93.3% of the judge lift, and for (0.2065 - 0.0905) / (0.2190 - 0.0905) = 90.3% of the plain difference, which is what slide 6 states. Row 14's edits had said the table did not reproduce 93%; the notes of slides 6 and 8 and the companion are corrected | `python presentation/qa_presentation.py` reports no issues; apart from the document properties, only slides 5, 8, 13, 16, 17 and the notes of slides 1, 6, 8 differ from the previous file, and each changed slide was rendered and inspected. `TSIS_Project_101`: every statement re-read in its source (`DECISION.md`, `AI_USAGE.md`, the lane `RESULTS.md` files, `HARNESS_INSIGHTS.md`, the slides); schema validation passes; all 4 pages rendered and inspected. Companion: 10 text edits, only `word/document.xml` differs, 563 paragraphs before and after. No measured number was changed |
| 16 | AI follow-up at the owner's request: Claude Fable 5.2 (Anthropic) through Claude Code, 2026-12-05 | `presentation/TSIS_Project_101.docx` and `.pdf`; `presentation/TSIS_Project_Documentation.docx` and `.pdf`; `README.md` | (1) The 3-in-1 scope is stated up front in all three: one study in three parts, anchored on tau2-bench, as `DECISION.md` §11 decided. (2) The professor's sign-off is recorded as done, on the owner's word (2026-12-05); `DECISION.md` still lists it as HUMAN-REQUIRED and is not edited. (3) The Project 101 says the repository requires Python 3.15, which is true since the 3.15-only switch was merged | Project 101: still 4 pages, schema validation passes, every page rendered and inspected. Companion: 4 text edits, only `word/document.xml` differs, 563 paragraphs before and after. No measured number was changed |
| 17 | AI-built task generator and customer-side tools: Claude Fable 5.2 (Anthropic) through Claude Code, 2026-12-05, at the owner's request | `taskgen/` (12 modules); `tests/test_taskgen_*.py`, `tests/conftest.py`; `tau2-bench/poc/ecommerce4/` (harness adapter, generated data, README); `tau2-bench/poc/load_ecommerce4.py`; scope wiring in `pyproject.toml`, `.gitignore`, `CONTRIBUTING.md`, `README.md`; status lines in `presentation/TSIS_Project_101.docx`/`.pdf` and `presentation/TSIS_Project_Documentation.docx`/`.pdf` | Version 1 of the two contributions the semester plan gives to the team (`DECISION.md` Condition 1 and weeks 5-8; section 3 below): a compositional {f_init, f_sol, f_assert} task generator for a new dual-control store domain (14 issues in 5 groups, 674 combinations, 120 tasks emitted), and the customer-side shopping-app tools (apply coupon in cart, pay VAT difference, scan receipt, open return portal) over a user database that mirrors customer-visible state. The AI designed the rule set and wrote the code, the tests and the documentation in one session. No human wrote or reviewed this code before it was proposed for merge. No model was run on the new domain | Gate (Python 3.15): `bash scripts/verify` exit 0, 213 tests, 100% line+branch on `taskgen/` (869 statements, 218 branches). Harness (Python 3.12.3, tau2 v2.0.0 @ cc1df47): `poc/load_ecommerce4.py` exit 0, 728/728 checks: for each of the 120 tasks the harness's `EnvironmentEvaluator` scores the reference trajectory 1.0 and the empty trajectory 0.0, the harness's `Orchestrator` plays the reference solution end to end with scripted participants, and the harness state equals the plain replay; negative control: a wrong VAT treatment scores 0.0 on all 83 tasks that have one. Receipts: `tau2-bench/poc/ecommerce4/README.md`. **Not validated:** difficulty, discrimination between models, simulated-customer quality (no model run, no human audit) |

Minor / attempted uses (ledger only): OpenRouter `nemotron-3.5-lightning:free` sustained
trail corpus load; one Gemini `gemini-3.5-flash` fallback attempt for 4 mastscope
targets, superseded by NVIDIA (`provider-claims.json` entries 1-2). The 2026-10-21
τ²-bench second-agent-model pilot (row 4) also probed and discarded: a Gemini fallback
(400 API_KEY_INVALID) and NIM `kimi-k2.6` / `mistral-large-2` (404 "Function not found
for account") before settling on nemotron-3-ultra
(`tau2-bench/fullrun/PILOT_PROGRESS.md`, untracked lane checkpoint).

## 2. What was NOT produced by AI

- **The corpus itself.** The 124,327-record (refresh: 163,681) corpus is the owner's
  real, historical agent-session data harvested read-only from their machines — it is
  *input* data, not generated content (CORPUS.md header; INTEGRITY.md §1).
- **The momentstudio codebase.** The custom e-commerce VAT/coupon rules derive from the
  team's own earlier momentstudio code (`tss/lab/pricing.py` overlap — DECISION.md:66,
  Condition 5); that is human/team prior work, disclosed as inherited estate in
  DECISION.md §6.
- **The evaluated papers and upstream code** (τ²-bench, MAST, TRAIL and their repos) —
  third-party artifacts, pinned by commit everywhere.

## 3. TEAM-new vs inherited AI estate (professor-visible scoping)

- **Inherited AI estate (pre-semester, owner-solo):** everything that was in this
  repository when this section was first written (2026-10-31) — lanes, corpus, tooling,
  results, this memo's underlying runs. The 14 hand-written custom τ² tasks and the
  momentstudio-derived rule set are part of this inherited estate and do **not** clear
  the novelty bar on their own (DECISION.md Condition 1).
- **AI-built during the semester (2026-12-05, at the owner's request; row 17):**
  version 1 of the Condition-1 compositional generator and of the dual-control shopper
  tools (`taskgen/`, `tau2-bench/poc/ecommerce4/`). Until that day both were listed
  below as TEAM-new work. They were written by the AI workflow, not by the students,
  and are to be presented that way. `DECISION.md` (Condition 1, §6, §7) still describes
  them as work the team builds; that memo is a dated record and is not edited.
- **TEAM-new work (semester plan):** the airline autopsy, same-version cross-model
  rerun with CIs, difficulty calibration of the generated tasks, discrimination pilot,
  judge A/B, human 2-annotator audit, and whatever the team adds to or changes in the
  generator and the shopper tools after version 1 — i.e., the rest of the §3 milestone
  plan of DECISION.md, executed by the 3-4 student team.
- **HUMAN-REQUIRED** (cannot be done or signed by AI): the professor-visible scoping
  confirmation of the split above, and the explicit "not presented in another course"
  check against the TSS-lab pricing/VAT module (Condition 5/7). The owner reports the
  professor's sign-off as done on 2026-12-05 (row 16). It was given **before** version 1
  of the generator and the shopper tools was built by AI and does not cover that
  change: the owner has to tell the professor.

## 4. Known limits of the AI-produced evidence

- The paper's exact judge models were never run (τ² paper uses gpt-4.1; MAST paper uses
  o1) — all annotation/agent results are model-substituted and labeled as such
  (DECISION.md §5.3 blockers; RESULTS.md "Paper anchor" caveat).
- Annotator-noise floor is measured, not eliminated: 2.1× spread on location accuracy
  between single-model gold batches (trail RESULTS.md §1); cross-model corpus agreement
  κ is negative for several classes (trail RESULTS.md:129-131).
- The MASTscope gate passed while derived private content leaked into a published
  artifact — a false pass caught only by human-directed audit (DECISION.md §5.3). Gates
  verify what they are told to verify; they are necessary, not sufficient.
- The generated `ecommerce4` domain (row 17) has offline evidence only. Its 120 tasks
  are well-formed and solvable under the harness's own evaluators; whether they are
  hard, whether they tell models apart and whether the simulated customer behaves well
  on them is unmeasured (no model run; Conditions 4 and 5 are open). The rule set is a
  teaching model of EU VAT designed by the AI, not reviewed by a tax or domain expert.
- **HUMAN-REQUIRED:** the first human-validated labels in this project (Condition 5:
  2-annotator user-simulator audit) — no lane currently has any.
