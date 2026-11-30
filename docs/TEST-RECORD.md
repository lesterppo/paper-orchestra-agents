# Test record — verified runs

All runs used the patched checkout (upstream commit
`d9bae997e793a015ed38bb1605be9eb58c00284f`), DeepSeek `deepseek-flash`
for writer and reflection, the `cvpr2025` template, and no plotting.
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

## What was NOT verified

- Plotting (`--use_plotting`): Gemini-only, unpatched, rejected by
  the launcher. No run has produced a figure.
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
