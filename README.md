# TSIS Agent Evaluation — Multi-Model Benchmark + Failure Taxonomy Study

![tsis-ci](https://github.com/Prekzursil/tsis-agent-evaluation/actions/workflows/ci.yml/badge.svg) ![quality](https://github.com/Prekzursil/tsis-agent-evaluation/actions/workflows/quality.yml/badge.svg) ![CodeQL](https://github.com/Prekzursil/tsis-agent-evaluation/actions/workflows/codeql.yml/badge.svg)

Course project for **TSIS (Topici Speciale în Inginerie Software)**, FMI Master IS, 2026-2027.

## Three evaluation lanes, one decision

| Lane | Paper | Verdict | Key result |
|------|-------|---------|-----------|
| **τ²-bench** (winner) | [arXiv:2506.07982](https://arxiv.org/abs/2506.07982) | **GO** | 2,852-sim grok-4.7 + 2,104-sim GLM-5.3 full-domain sweep; custom 14-task e-commerce domain (mean 0.786); 56-sim nemotron third-agent-model pilot on the same domain (`tau2-bench/RESULTS.md` §9); upstream docs errata filed as [issue #635](https://github.com/sierra-research/tau2-bench/issues/635) |
| MASTscope (supporting) | [arXiv:2503.13657](https://arxiv.org/abs/2503.13657) | NO-GO (solo) | 33,889-session MAST-14 annotation (100% of dedup corpus); AdaMAST self-rejected (κ=0.315) |
| TRAIL (supporting) | [arXiv:2505.08638](https://arxiv.org/abs/2505.08638) | NO-GO (solo) | 148/148 gold-set agreement (wF1 0.368); 7,011-session corpus annotation; sensitivity verdict at full N (2026-11-01): **STILL UNSTABLE** — 5/5 top-5 class + 3/3 impact shares outside the full-N bootstrap CI (`trail/RESULTS.md:135`, restating `trail/fullrun/sensitivity.md`, which is not in the public repo) |

**The semester project is 3-in-1.** All three lanes are combined in one study and one presentation, anchored on τ²-bench (owner decision, `DECISION.md` §11): τ²-bench carries the graded build, TRAIL the judge-validity part and MAST-14 the failure-taxonomy part. "NO-GO (solo)" means a lane was rejected as a standalone project, not that it was dropped.

## Key artifacts

- **`presentation/`** — the 30-slide course-format presentation (`presentation.pptx`, built by `build_presentation.py`): Part 1 (slides 3-14) presents the paper, Part 2 (slides 15-29) the contribution; **`TSIS_Project_101`** (DOCX + PDF), a four-page briefing for the team; `TSIS_Project_Documentation` (DOCX + PDF), the slide-by-slide companion
- **`report/`** — the course report (`TSIS_Report.docx` + PDF): paper summary, method, results with tables, strengths/weaknesses, limitations, conclusions — every figure names its source file
- **`DECISION.md`** — council verdict, 14-week plan, conditions, xlsx-ready registration lines
- **`taskgen/`** + **`tau2-bench/poc/ecommerce4/`** — version 1 of the semester's two builds (2026-12-05, AI-built at the owner's request, `AI_USAGE.md` row 17): a compositional `{f_init, f_sol, f_assert}` task generator for a new dual-control store domain, and the customer-side shopping-app tools (apply coupon in cart, pay VAT difference, scan receipt, open return portal). 120 generated tasks; 728/728 offline checks with the harness's own evaluators and orchestrator (`tau2-bench/poc/ecommerce4/README.md`). **No model has been run on it yet**: difficulty calibration, the discrimination pilot and the human audit are open
- **`corpus/CROSS_TAXONOMY.md`** — MAST-14 × TRAIL-20 cross-taxonomy study (unpublished; both-flag 60.3%; MAST mode 1.5 × Resource Abuse at lift 3.21, i.e. 3.21× above independence)
- **`mastscope/fullrun/adamast_comparison.md`** — AdaMAST vs fixed MAST-14 (Jaccard 0.150; AdaMAST's own agreement gate rejected its induced taxonomy)
- **`tau2-bench/UPSTREAM_DOCS_ERRATA.md`** + `ISSUE_DRAFT.md` — documentation errors found and filed upstream
- **`INTEGRITY.md`** — zero-corruption audit of all 124,327 corpus records
- Per-lane `RESULTS.md` + `research-sota.md` — full-scale results, SOTA dossiers

## Corpus

124,327 session files across both drives (C:+D:), 41,877 unique content hashes, ~45 runtimes (Claude, Codex, ZCode, Gemini, Grok, Cursor, OpenCode, Antigravity, etc.), deduplicated by sha256, zero-loss (sources untouched).

## Tooling

Each lane has verify scripts (`verify*.py`) that validate results offline. The corpus builder (`corpus/build_corpus.py`) is incremental and re-runnable. `python -m taskgen --check` tells whether the committed `ecommerce4` files are what the generator writes; `python -m taskgen` rewrites them.
