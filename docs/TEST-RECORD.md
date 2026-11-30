# Test record — verified runs

All runs used the patched checkout (upstream commit
`d9bae997e793a015ed38bb1605be9eb58c00284f`), DeepSeek `deepseek-flash`
for writer and reflection, and the `cvpr2025` template. The first two
runs used no plotting; Deep test 3 used `--use_plotting` (Patch 13).
Both fixtures are **synthetic and labeled invented in the files
themselves** — the numbers below are pipeline-verification numbers,
not real research results. Every output is a first draft; numbers and
citations were not verified against real sources.

## Outline live tests (2026-11-30, RoLoRA fixture)

| Model | Time | Sections | Output |
|---|---|---|---|
| gpt-5-mini | 1m18s | 7 | `/tmp/po-outline-test/outline.json` |
| deepseek-flash | 1m48s | 5 | `/tmp/po-outline-ds-test/outline.json` |

## Deep test 1 — RoLoRA (2026-11-30)

Fixture: `test_materials/` — "RoLoRA: Rank-Stabilized LoRA by
Orthogonal Gradient Projection" (Qwen3-4B, LoRA vs RoLoRA; synthetic).

| Run | PDF | Pages | Enriched papers | Finished (HKT) |
|---|---|---|---|---|
| Muse (`test_output_deepseek`) | 189,643 bytes | 9 | 71 | 23:35 |
| Hermes (`test_output_hermes`) | 252,357 bytes | 10 | 74 | 23:43 |

Both runs needed 5 watchdog relaunches: the VM was replaced 4 times
mid-run, and the first relaunch burned an attempt on a missing
`pdflatex` (apt texlive is wiped on VM replacement; TinyTeX in
`~/.TinyTeX`, Patch 10, fixed the compile step from attempt 3 on).
The Hermes draft's PDF compiled with a content defect (Cyrillic
characters in one reference that pdfLaTeX skips) — a draft defect, not
a TeX gap.

## Deep test 2 — PSVD (2026-12-01)

Fixture: `test_materials_psvd/` — "SPLEN-PSVD: A Non-Invasive
Spleen-Stiffness Score for the Diagnosis of Porto-Sinusoidal Vascular
Disease" (retrospective two-centre cohort, n=142; synthetic). This run
exercised the PubMed fallback (Patch 11): arXiv returns almost
nothing on this clinical topic, so discovery ran mainly on PubMed.

| Run | PDF | Pages | Enriched papers | Finished (HKT) |
|---|---|---|---|---|
| Muse (`test_output_psvd_muse`) | 206,281 bytes | 11 | 56 | ~03:14 |
| Hermes (`test_output_psvd_hermes`) | 219,936 bytes | 12 | 63 | ~03:22 |

Both runs finished on the first attempt with **zero relaunches** —
no VM replacement hit either run. The watchdog was disabled after
completion.

## Deep test 3 — GI meta-analysis (2026-12-01)

Materials: the author's own vonoprazan–amoxicillin dual vs bismuth
quadruple first-line H. pylori meta-analysis (9 primary RCTs, 2,542
patients; REAL data, not a fixture) — the materials are NOT shipped in
this repo (unpublished). This run exercised the matplotlib plotting
agent (Patch 13): every figure is drawn from the numbers in the
materials. Key results, verbatim in both PDFs: pooled ITT RR 1.036
(95% CI 0.997–1.076, p = 0.068); adverse-event RR 0.447 (95% CI
0.378–0.53).

| Run | PDF | Pages | Figures | Finished (HKT) |
|---|---|---|---|---|
| Muse | 586,267 bytes | 16 | 5 | ~06:51 |
| Hermes | 796,007 bytes | 14 | 7 | ~07:02 |

Muse's 5 figures: ITT forest, adverse-event forest, duration subgroup,
sensitivity forest, study-selection flow. Hermes's 7 figures add a
funnel plot (Egger p = 0.889) and a GRADE summary figure. Both runs
finished on the first attempt, zero relaunches. Cutoff note: the Muse
run used `--research_cutoff 2026-11`; the Hermes run used `2026-12`
(a one-month difference set by the Hermes agent) — the literature
searched is effectively the same.

## What was NOT verified

- Plotting (`--use_plotting`): verified by Deep test 3 (Patch 13
  matplotlib agent) — 5 and 7 figures embedded in the two GI PDFs.
  The upstream Gemini-only PaperBanana agent is still unpatched and
  unusable from a Muse VM sandbox.
- Gemini backend: not wired in; no run has used a Gemini model.
- OpenAI full run: outline-only was verified (gpt-5-mini, 1m18s);
  no full run has been done on an OpenAI model.
- Semantic Scholar keyword search from the verification VM's egress
  IP: returns HTTP 429 on every request (verified live). The runs
  above used arXiv discovery + S2 DOI-lookup enrichment, with PubMed
  fallback for clinical topics. A free Semantic Scholar API key
  (upstream already reads `SEMANTIC_SCHOLAR_API_KEY`) would restore
  the native S2 search path; it was not tested.
- Citation correctness beyond the S2 verification step: the pipeline
  verifies each title/year against the S2 index before it can enter
  the `.bib`, but the prose was not fact-checked.
