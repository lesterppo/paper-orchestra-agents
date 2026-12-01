# Patches to google-research/paper-orchestra (2026-11-30 – 2026-12-01)

Upstream: https://github.com/google-research/paper-orchestra (Apache-2.0),
pinned commit `d9bae997e793a015ed38bb1605be9eb58c00284f`. The patches
live in this repo as one diff, `patches/paper-orchestra-agents.patch`
(9 modified + 5 new files), applied by `setup.sh`, which verifies it applies
cleanly before continuing. They were developed and verified on a Muse
VM in 2026-11-30 – 2026-12-01 (see `docs/TEST-RECORD.md`); the
integration generalizes the credential handling so any agent can use
them — API keys come from the environment (`DEEPSEEK_API_KEY` /
`OPENAI_API_KEY`), with the Muse secure-vault surrogates as an
alternative on a Muse VM (see `run_po.py`).

## Why patches were needed

Upstream is effectively Gemini-only in practice, even though
`utils/llm_backend_utils.py` has a unified OpenAI/Gemini router:

- The outline, literature-review and content-refinement agents call Gemini
  helpers directly (`call_gemini_with_contents`, `call_gemini_with_images`).
  Only the section-writing agent uses the unified router.
- Literature discovery uses Gemini + Google Search grounding
  (`tools=[GoogleSearch()]`, hardcoded `gemini-3-flash-preview`), which has
  no OpenAI equivalent in the codebase.
- Gemini is not wired into this integration: there is no Gemini
  backend in the launcher, and the plotting agent is Gemini-only
  (Patch 5). The working backends are DeepSeek (default) and OpenAI,
  via `DEEPSEEK_API_KEY` / `OPENAI_API_KEY` in the environment (on a
  Muse VM, the launcher can instead fetch the connected vault
  surrogates). Verified: DeepSeek `/models` lists `deepseek-flash`
  and `deepseek-v4-pro`; OpenAI `/v1/models` lists 103 models
  including gpt-5-mini.

## Patch 1 — unified multi-part call (`utils/llm_backend_utils.py`)

Added `is_openai_model()` (the upstream gpt/o1/o3 routing rule, factored
out) and `call_llm_with_contents(contents, model_name, ...)` — the contents
analogue of the existing `call_llm_with_text_prompt`:

- OpenAI: text parts are joined into one prompt; `system_instruction`
  becomes the system prompt; Gemini-only keys (`tools`, `temperature`) are
  dropped; PDF-bytes parts are text-extracted with PyMuPDF first (same
  approach as the existing `call_llm_with_pdf`).
- Gemini: passes through to `call_gemini_with_contents` unchanged (str
  parts wrapped as genai text Parts). Gemini behaviour is unaltered.

## Patch 2 — route the agents through it

- `methods/agents/outline_agent.py`: `call_gemini_with_contents` →
  `call_llm_with_contents` (same args).
- `methods/agents/literature_review_agent.py`: `_synthesize_content` routed
  the same way; `_discover_candidates` gains an OpenAI branch (below).
- `methods/agents/content_refinement_agent.py`: formatting review
  (`call_gemini_with_images` → `call_llm_with_images`), refinement call and
  formatting-fix call (`call_gemini_with_contents` →
  `call_llm_with_contents`).
- `autoraters/agent_review.py`: the three `call_gemini_with_text_prompt`
  calls → `call_llm_with_text_prompt` (unified helper already existed).

## Patch 3 — Semantic Scholar discovery (`utils/scholar_utils.py`,
`methods/agents/literature_review_agent.py`)

Added `s2_keyword_search(query, limit, cutoff_date)` (Semantic Scholar
graph API keyword search, cutoff-filtered, no key required). When the writer
model is an OpenAI model, `_discover_candidates` uses it instead of Gemini
+ Google Search grounding (targeted tasks: top 1; exploration: top 10).
Candidates still go through the existing enrichment step, which verifies
each title/year against the S2 index before it can enter the citation
registry — so no model-invented citation can enter the .bib.

## Patch 4 — refinement-loop crash fix (`content_refinement_agent.py`)

Upstream bug, backend-independent: the refinement loop did
`parsed = json.loads(response_dict["parsed_response"])`, but the parser
(`parse_gemini_json_latex_response`) already returns a dict, so `json.loads`
raised TypeError on iteration 1 of every run and the `except` broke out of
the loop — the refinement loop could never run. Now accepts a dict or a
JSON string. This fix also benefits Gemini runs.

## Patch 5 — DeepSeek backend (2026-11-30, per the user's direction)

Default model is now `deepseek-flash` (DeepSeek V4.1 Flash). The DeepSeek
API is OpenAI-compatible, so it rides the same path as OpenAI with two
differences:

- `utils/openai_utils.py`: `get_openai_client(model_name)` is now
  model-aware — deepseek* models get a client with
  `base_url="https://api.deepseek.com"` and `DEEPSEEK_API_KEY`, while
  gpt/o1/o3 models keep the default api.openai.com client. The two keys
  are different credentials, so the clients are separate singletons.
  `call_openai_models_with_content` passes its model name through.
- `utils/llm_backend_utils.py`: `is_openai_model()` (the routing
  predicate used by all four unified callers and by the literature
  agent's Semantic Scholar branch) now also matches `deepseek`, so a
  deepseek model takes the OpenAI-compatible path everywhere, including
  discovery via S2 keyword search. `get_llm_parser` therefore gives
  deepseek models the OpenAI JSON parser.
- `run_po.py`: resolves the `DEEPSEEK_API_KEY` / `OPENAI_API_KEY`
  from the environment (or the Muse surrogates for connectors
  `custom.deepseek` / `custom.openai` on a Muse VM) when a requested
  model needs that backend; `check` verifies both backends.
  `live_test_outline.py` default is `deepseek-flash`.

Verified: DeepSeek `/models` lists `deepseek-flash`, `deepseek-v4-pro`;
one-call smoke test through the patched SDK path returned parseable JSON
in ~3 s. The gpt-5-mini outline live test (1m18s, 7 sections) remains the
OpenAI baseline; the deepseek-flash outline live test is the live test
of record from here on.

- `methods/agents/plotting_agent.py` + `utils/paper_banana_utils.py`:
  plotting (PaperBanana) is Gemini-only end to end. `--use_plotting true`
  is rejected by the launcher. Run without plotting and supply figures in
  `raw_materials/figures/`.
- `utils/content_parsing_utils.py`, `autoraters/sxs_paper_quality.py`,
  `autoraters/sxs_lit_review_quality.py`: autorater-only helpers, not in
  the main pipeline; still Gemini-only.
- `methods/prompts/*`: untouched.

## Verification

- All patched modules import cleanly in `.venv`; routing helper asserts
  pass (gpt-5-mini/o3 → OpenAI, gemini-3.1-pro-preview → Gemini).
- Live test (outline-only, gpt-5-mini): see `live_test_outline.py` and
  `README-PO.md`.
- Deep test (full CLI, no plotting, gpt-5-mini): see `README-PO.md`.

## Patch 6 — arXiv discovery + S2 DOI enrichment (2026-11-30)

The first deep run exposed that Patch 3's Semantic Scholar discovery was
dead on arrival: the S2 *search* endpoint returns HTTP 429 for every
request from this VM's shared egress IP (verified with single requests,
minutes after the run stopped), so the literature agent enriched **0
papers** and the draft had no real citations. Two more facts shaped the
fix, both verified live:

- The S2 *paper-lookup* endpoint still answers 200, including for arXiv
  DOIs (`DOI:10.48550/arXiv.2106.09685` → the LoRA paper, 26,643
  citations).
- OpenAlex anonymous search is also rate-limited from this IP, even with
  a mailto param; Crossref `query.bibliographic` answers 200 but ranks
  poorly. The arXiv API answers 200 with good relevance.

Changes:

- `utils/scholar_utils.py`: `s2_keyword_search` is now backed by
  `arxiv_keyword_search` — targeted tasks (a parenthesized title, or a
  quoted name) search by title (`ti:"..."`); exploration tasks AND the 3
  most distinctive terms (hyphenated technical terms score highest).
  A module-level lock enforces arXiv's 1 request / 3 s limit across the
  agent's threads. Returned records carry title/year/authors/abstract/
  arxiv_id/DOI (version suffix stripped — `2106.09685v2` 404s on S2, the
  bare DOI resolves). New `s2_doi_lookup` verifies by DOI.
- `methods/agents/literature_review_agent.py`: `CandidatePaper` carries
  doi/authors/abstract/arxiv_id; enrichment tries S2 DOI lookup first,
  then S2 title search, then falls back to the candidate's own arXiv
  record (citation count 0, venue "arXiv") — so a paper can enter the
  registry even if S2 is fully unreachable.
- Verified: targeted query finds the exact LoRA paper (2021); an
  exploration query returns 3 relevant PEFT papers; DOI lookup returns
  26,643 citations.

Better long-term route (not yet done): a free Semantic Scholar API key
(signup at semanticscholar.org) would restore the native S2 search path
— upstream already reads `SEMANTIC_SCHOLAR_API_KEY`. Needs the user's
key via secure entry; the arXiv route makes the pipeline work without it.

## Patch 7 — TeX toolchain (2026-11-30)

The first deep run also failed at its first compile because `pdflatex`
was not installed yet (apt was still running) — the pipeline retried the
whole writeup. And the cvpr2025 template needs `silence.sty`, which lives
in `texlive-latex-extra`, not the base set. Installed: `texlive-latex-base`,
`texlive-latex-recommended`, `texlive-fonts-recommended`,
`texlive-latex-extra` (pdfTeX 3.141592653, TeX Live 2023/Debian).
Template test-compile now succeeds (TEX_EXIT=0, 43,484-byte PDF).

## Patch 8 — fit the run inside a VM window (2026-11-30)

Three full runs died to the environment, not the code: the VM is replaced
roughly every 30–60 minutes (observed boots ~20:14, ~21:14, ~21:42), and a
full run took longer than the short windows. The biggest single time sink
was Phase 1b enrichment in `literature_review_agent.py`: the candidate
list can exceed 200 papers and the upstream loop sleeps 1 s per candidate
plus a lookup each — 6–10 minutes of pure waiting. Run #3 reached 116
enriched papers before the ~21:42 replacement killed it mid-enrichment.

- `_execute_tasks_in_parallel`: cap the enrichment list at the first 80
  candidates (still far more than a related-work section cites) and
  shorten the inter-request sleep 1.0 s → 0.25 s. The DOI-lookup endpoint
  is not the rate-limited search endpoint, so the shorter sleep is safe;
  the arXiv fallback needs no sleep at all.
- `utils/openai_utils.py`: both clients now pass `timeout=120`, so one
  hung model call fails fast and retries instead of silently stalling
  the run for the SDK's 10-minute default (run #2 stalled with no output
  for ~30 min before its VM was replaced).
- `hermes_run.py` paper_orchestra tool: launches with
  `PYTHONUNBUFFERED=1` so run.log shows progress immediately instead of
  staying empty behind Python's 4 KB block buffer (seen live on Hermes
  job 20261130-213130).

## Patch 9 — resume + auto-relaunch watchdog (2026-11-30, user-ordered)

Run #4 was still alive when this was built (Muse pid 2883, Hermes pid
2901, both in literature discovery), so nothing running was touched:
editing the pipeline files on disk does not affect already-imported
modules in the live processes. The next relaunch after a VM replacement
uses the new code.

Problem: `write_single_paper` had no phase resume — it deleted
`latex_writeup/` up front and re-ran outline → literature → writing →
refinement from scratch, and the pre-run-#4 `rm -rf test_output_deepseek`
wiped run #3's 116 enriched papers. A full run (~30–45 min) is longer
than a short VM window (~30–60 min), so every run died mid-way with
nothing reusable.

Changes:

- `methods/paper_writer.py`: `write_single_paper(..., resume=False)`.
  With `resume=True`, each phase is skipped when its outputs already
  exist and validate: outline = `outline.json` parses as JSON;
  literature = all four of `literature_agent_output/{outline_v1.json
  (JSON), updated_template.tex, references.bib, citation_map.json
  (JSON)}`, else the whole literature phase re-runs (it writes its
  outputs atomically at the end, so partial enrichment is not trusted);
  section = `latex_writeup/raw_draft_paper.tex` is >500 B and contains
  `\end{document}` (a kill mid-write leaves a truncated file, which is
  re-run, not trusted); refinement = `content_refinement_workdir/
  final_refined_paper.pdf` exists, in which case it is just copied to
  `final_paper.pdf`. A `final_paper.pdf` already present returns True
  immediately. The template re-copy inside the retry loop no longer
  overwrites a literature-updated `template.tex`. Each completed phase
  writes `resume_state.json` (atomic tmp+rename). Without resume the
  original behaviour is byte-for-byte preserved (delete + full re-run).
  The 3-try loop also benefits: a retry skips phases completed on an
  earlier try.
- `paper_writing_cli.py`: `--resume` flag, passed through to
  `write_single_paper`. `run_po.py` forwards it unchanged (no code
  change needed beyond a usage note). The plotting path
  (`paper_writer_with_plotting.py`) is NOT patched — resume covers the
  non-plotting path only.
- `watchdog.sh`: checks both live output dirs and relaunches only ones
  that are neither DONE (`final_paper.pdf` ≥1 KB) nor RUNNING (a
  `paper_writing_cli.py` process mentions the dir). Relaunch is
  `run_po.sh ... --research_cutoff 2026-11 --resume` (same cutoff as
  the original runs — resume must keep it), detached via nohup, logged
  to `watchdog-<name>.log`. Guards: per-dir `flock`, attempt counter
  in `.watchdog/attempts-<name>` (persists across VM replacement),
  max 8 relaunches then BLOCKED, exit 2 on BLOCKED. `--dry-run`
  prints decisions without launching.
- Cron `paper-orchestra-watchdog` (every 15 min, first run ~22:06 HKT
  2026-11-30 on the original VM): runs `watchdog.sh`, verifies both PDFs
  itself, stays silent on RUNNING/RELAUNCHED, reports once + disables
  itself when both PDFs exist or a dir is BLOCKED. The generic job
  definition (crontab route + Muse route) is
  `cron/paper-orchestra-watchdog.md`. A watchdog relaunch bypasses
  the Hermes `paper_orchestra` tool, so that tool's `job.json` pid
  goes stale after a relaunch — the watchdog log and the output dir
  are the source of truth from then on.

Verified (no API calls, mocked agents — `test_resume_patch9.py`,
6/6 PASS): fresh run calls all 4 agents; resume with final PDF calls
none; resume with outline+lit+draft done calls only refinement; resume
with incomplete literature skips outline, re-runs lit+section+refine;
corrupt `outline.json` is re-run; `resume=False` re-runs everything.
One real bug caught by the test: `_is_valid_json_file` required ≥10
bytes, so a tiny (9-byte) citation map counted as missing — threshold
lowered to 2 bytes, JSON validity is the check. Watchdog verified by
dry-run: both live dirs reported RUNNING with the correct pids (2883,
2901) and nothing launched; a fake DONE dir reported DONE; a fake
empty dir reported WOULD-RELAUNCH 1/8; attempts=8 reported BLOCKED
with exit 2.

## Patch 10 — TeX that survives VM replacement (2026-11-30)

The apt texlive (`texlive-latex-base/recommended/extra`, installed 2026-11-30
~20:22) lives in /usr and is wiped on every VM replacement. Every run that
reached the compile step in a later VM failed the same way:

  SYSTEM ERROR: [Errno 2] No such file or directory: 'pdflatex'

Run #4 and Hermes #2 both wrote complete drafts and then failed all 3
refinement tries on this. The watchdog's 22:21 resume relaunch (attempt 1
for both) proved resume works — it skipped outline/literature/writing and
went straight to refinement — but burned both attempts on the same missing
binary. TeX Live 2023 (apt) vs 2026 (TinyTeX) also differ; the template
test-compile must be re-verified under TinyTeX.

- TinyTeX installed in home: `~/.TinyTeX` (TeX Live 2026, pdfTeX
  3.141592653-2.6-1.40.29). Installed with the official installer
  (`https://yihui.org/tinytex/install-unx.sh` → `install-base.sh`);
  the first attempt failed on tar ownership (`Cannot change ownership to
  uid 501`) — fixed with `TAR_OPTIONS=--no-same-owner`. The two
  hand-tried tarball URLs 404 (`yihui.org/tinytex/TinyTeX-1.tar.gz`,
  `github.com/rstudio/tinytex-releases/.../daily/TinyTeX-1.tar.gz`).
  TMPDIR pointed at `~/workspace/.tmp-tinytex` because /tmp is a 512 MB
  tmpfs. After the base install, the cvpr.sty packages missing from the
  TinyTeX default list were added in one call: `tlmgr install silence
  cleveref caption subcaption enumitem lineno`. Whack-a-mole then found
  three more, one compile at a time: `backref` (hyperref pagebackref),
  `grfext`, and `courier` + `urw-base35` (pcrr7t.tfm — the `times`
  package's \texttt font). Full extra-install list: silence cleveref
  caption subcaption enumitem lineno backref microtype footmisc
  multirow tabularx fancyhdr setspace titlesec parskip ragged2e
  needspace grfext courier urw-base35. (tlmgr prints "An error has
  occurred" on some batch installs even when every named package
  lands — trust the files on disk, not that line.)
- Verified 2026-11-30 ~22:43: the real `initial_draft.tex` in both
  refinement workdirs compiles clean under TinyTeX — Muse draft:
  pdflatex+bibtex+pdflatex×2 all exit 0, 193,334-byte 9-page PDF.
  Hermes draft: PDF produced (249,916 bytes, 10 pages) but passes 2–3
  exit 1 on Cyrillic characters (U+041E/U+0411/U+0430) in one reference
  — a content defect in the draft, not a TeX gap; pdfLaTeX skips the
  characters and still writes the PDF, so the pipeline's existence
  check passes.
- Diagnosis note: `pgrep -f tlmgr` self-matches (the polling shell's
  own cmdline contains the string) — "STILL_RUNNING" readings during
  the install were false; always confirm with `ps`.
- `run_po.py`: `model_env()` prepends `~/.TinyTeX/bin/x86_64-linux`
  to PATH when pdflatex exists there, so every launch — watchdog
  resume, Hermes tool, manual — uses the home TeX. `run_po.py check`
  reports TeX status.

## Patch 11 — PubMed fallback for clinical topics (2026-12-01)

The arXiv-backed discovery (Patch 3) returns nothing for clinical topics:
portal sinusoidal vascular disease barely exists on arXiv, so a PSVD run
would enrich ~0 papers and write a related-work section with no real
citations. PubMed (NCBI E-utilities, no key) is the discovery source for
such topics.

- `utils/scholar_utils.py`: `s2_keyword_search` now tries arXiv first and
  falls back to `pubmed_keyword_search` when arXiv returns nothing, so ML
  topics are unaffected. `pubmed_keyword_search` does esearch (relevance
  sort) + one efetch for the PMIDs and returns the same record shape as
  arXiv plus `pmid`/`venue` (journal title); the existing enrichment
  chain (S2 DOI lookup → S2 title search → candidate's own record) works
  unchanged. Calls are spaced ≥0.4 s (anonymous NCBI limit is 3 req/s).
- Query parsing: a quoted `"..."[Title]` phrase search returns [] on
  PubMed when the title has punctuation — verified live on the VALDIG
  paper (De Gottardi 2019, PMID 30957754) — so targeted queries pass the
  title verbatim, unquoted (Automatic Term Mapping ANDs the words).
  Exploration terms get `[Title/Abstract]`, which removed the MeSH /
  affiliation junk hits the bare AND returned.
- `CandidatePaper` gains `pmid`/`venue`; the enrichment fallback uses the
  candidate's venue instead of hardcoding "arXiv".
- Bug caught in live test: `" ".join("".join(t.itertext()).split())` —
  `split()` returns a list, so the abstract join raised TypeError and
  the whole search returned 0 hits. Fixed to join per-AbstractText
  strings. Verified live 2026-12-01: targeted VALDIG paper found with
  DOI + abstract (1,471 chars); exploration query returns 5/5 on-topic
  PSVD papers.

## Patch 12 — watchdog relaunch must keep the run's materials and cutoff (2026-12-01)

Latent bug in `watchdog.sh` (Patch 9): the relaunch hardcoded
`--raw_materials_dir test_materials` and `--research_cutoff 2026-11`
— the values the original RoLoRA runs used. A watchdog relaunch of a
run on *other* materials (e.g. the PSVD fixture in
`test_materials_psvd`) would resume against the WRONG materials while
trusting the output dir's completed phases — silently producing a
paper from the wrong study.

- `watchdog.sh`: the relaunch now uses
  `"${PO_RAW_MATERIALS_DIR:-test_materials}"` and
  `"${PO_RESEARCH_CUTOFF:-2026-11}"`, documented in the header
  comment. Set the variables in the invoking cron's environment when
  resuming a non-default run (`cron/paper-orchestra-watchdog.md` and
  `cron/setup-watchdog.sh` both do this). The same fix was applied to
  the local checkout's `watchdog.sh` so local and repo do not diverge.
- Known limitation, same class: the template dir is still hardcoded
  to `templates/cvpr2025` on relaunch. If your run used another
  template, edit the nohup line in `watchdog.sh` (or generalize it
  the same way, with a `PO_TEMPLATE_DIR` variable).
- Verified 2026-12-01: `bash -n` clean; `--dry-run` on the two
  completed PSVD dirs reports DONE for both (no launch).

## Patch 13 — matplotlib plotting for DeepSeek/OpenAI (2026-12-01)

Upstream plotting is PaperBanana (`methods/agents/plotting_agent.py` +
`utils/paper_banana_utils.py`): a Gemini image model draws each figure
and a Gemini critic revises it visually. Gemini is not supported by this
integration (no Gemini backend is wired in — on a Muse VM the
`custom.gemini` surrogate is refused with 403), so `--use_plotting` was
rejected outright. This patch adds a matplotlib plotting path for
DeepSeek/OpenAI models; the Gemini path is untouched
(`paper_writer_with_plotting.py`, `paper_banana_utils.py` unmodified).

### New agent — `methods/agents/matplotlib_plotting_agent.py`

`MatplotlibPlottingAgent(model_name, max_critic_rounds=3).run(
outline_json_path, raw_materials_dir, output_filepath)` mirrors the
upstream `PlottingAgent.run` interface: it reads `plotting_plan` from
the outline (`figure_id`, `title`, `plot_type`, `data_source`,
`objective`, `aspect_ratio`), renders each figure in parallel
(`ThreadPoolExecutor(max_workers=3)`), and returns a list of dicts
with `figure_id`, `title`, `task_name`, `description`, `caption`,
`aspect_ratio` and, on success, `image_path` (`figures/<id>.png`).
PNGs go to `<dirname(output_filepath)>/figures/<id>.png` and
`plotting_results.json` is written beside them — with NO image bytes
inside (upstream carries base64 until save time).

Per figure, the agent asks the LLM (via `call_llm_with_contents`
with `identity_parse`, so the reply stays verbatim code) to write ONE
self-contained matplotlib script: `matplotlib.use("Agg")` first, save
to the exact PNG path, no `plt.show()`, no network. The script runs
as a subprocess (`sys.executable`, cwd = figures dir,
`MPLBACKEND=Agg`, 120 s timeout); the PNG is verified (exists, >1 KB,
opens with PIL). On failure the traceback goes back to the LLM for a
fix, up to `max_critic_rounds` rounds. Every attempt's script is kept
under `<figures_dir>/.scripts/<id>_try<N>.py`. The caption is one more
text call from the figure description + raw content (no image input).

### No-invented-data rule (the point of this agent)

The script may ONLY use numbers that appear verbatim in the raw
materials. For a `plot` figure whose data is absent, the LLM must
reply with exactly `SKIP: <reason>` instead of code, and the figure is
skipped (result carries `skipped: True` + `skip_reason`, no
`image_path`) rather than plotted from guessed values. `diagram`
figures are schematics drawn with matplotlib patches/annotations from
the plan description, with no numeric claims beyond the raw materials.

### Code-execution trust note

Model-generated matplotlib code is executed locally in a subprocess.
It is screened against a blocklist before it runs (no `subprocess`,
`os.system`, `socket`, `urllib`, `requests`, `__import__`, `eval`,
`exec`); a hit counts as a failed attempt and the fix prompt names
the forbidden construct. This is the same trust level as the
pipeline's LaTeX execution (model-written .tex is compiled by
pdflatex). The 120 s timeout bounds a hung script.

### Writer phase — `methods/paper_writer.py` Step 2.5

`write_single_paper(..., use_plotting=False,
plotting_model_name="deepseek-flash")`. When `use_plotting`, a new
phase runs between literature and section writing: if
`is_openai_model(plotting_model_name)` the matplotlib agent runs with
`output_filepath=<base_dir>/plotting_results.json`; its PNGs are
copied into `latex_writeup/figures/` and `figures/info.json` is
written as `[{"name", "caption"}]` — the exact shape the section
agent reads (`_format_figures_context` / the `figures_list` prompt
input; verified by reading `section_writing_agent.py`). A Gemini
plotting model raises a clear error pointing at
`paper_writer_with_plotting.py`. Resume: if `plotting_results.json`
is valid JSON and every listed `image_path` exists as a >1 KB PNG,
the agent is skipped but `info.json` is still (re)written, so a kill
between the agent and the write recovers; a missing/empty results
file with a non-empty plan re-runs the agent. Checkpoint
`"plotting"` is written to `resume_state.json`. With
`use_plotting=False` nothing changes.

### CLI + launcher

- `paper_writing_cli.py`: `--use_plotting` now routes by model.
  DeepSeek/OpenAI `--plotting_model_name` → `paper_writer.py` with
  `use_plotting=True` (banner "WITH PLOTTING (matplotlib)");
  Gemini → the existing `paper_writer_with_plotting` call,
  byte-for-byte unchanged. Footgun: the CLI's upstream default
  `--plotting_model_name` is Gemini, so calling the CLI directly
  with `--use_plotting` and no plotting-model flag routes to the
  Gemini path — always go through `run_po.py` (which injects the
  writer model) or pass `--plotting_model_name` explicitly.
- `run_po.py`: `--use_plotting true` is allowed when all requested
  models are DeepSeek/OpenAI, still rejected for Gemini models, and
  when `--plotting_model_name` is absent it is injected as the writer
  model (`deepseek-flash` by default). The plotting model's key is
  already resolved by `_requested_models` (it lists the flag).

### Known limits

- **No visual critic.** Fix rounds are code-level (traceback-driven);
  the agent never looks at the PNG it produced. A visual critic is
  possible in principle — the content-refinement formatting review
  already sends page images to DeepSeek and gets usable feedback (the
  PSVD Muse log shows `[VLM] Found formatting issues` from a
  deepseek-flash call), which proves DeepSeek accepts image input on
  this path — but it is not wired into this agent.
- **Diagrams are schematic matplotlib drawings**, not AI-generated
  art: boxes, arrows and annotations from the plan description.
- **Supplied figures are not listed in `info.json`.** When
  `use_plotting` is on, `info.json` lists only generated figures —
  the same as the Gemini path. User-supplied figures in
  `raw_materials/figures/` are still copied into `latex_writeup/figures/`
  but the section agent is not told about them (pre-existing upstream
  behaviour, unchanged).

### Verification

- Offline (2026-12-01): `tests/test_matplotlib_plotting.py`
  (mocked LLM, real PSVD outline + materials) passes 5/5 assertions
  — 6/7 PNGs render and open with PIL, SKIP works, fix round
  recovers, writer helper is idempotent, blocklist holds — plus
  `py_compile` on all touched files and routing checks for the
  CLI/launcher. The test is self-contained: `tests/fixtures/` bundles
  the PSVD outline plan and materials, so it runs in a fresh checkout
  without the live-run output dirs.
- Live (2026-12-01, GI meta-analysis, real data from the author's own
  vonoprazan dual vs bismuth quadruple H. pylori meta-analysis,
  DeepSeek `deepseek-flash`, cvpr2025): Muse run — 586,267 bytes, 16
  pages, 5 figures embedded (ITT forest, adverse-event forest,
  duration subgroup, sensitivity forest, study-selection flow);
  Hermes run — 796,007 bytes, 14 pages, 7 figures embedded (incl. a
  funnel plot and a GRADE summary figure). Key numbers verbatim in
  both PDFs (pooled RR 1.036 [0.997–1.076], p = 0.068; AE RR 0.447
  [0.378–0.53]). Both finished on the first attempt, zero relaunches.
  The GI materials are NOT shipped in this repo (unpublished data) —
  see `docs/TEST-RECORD.md`.

## Patch 13 addendum — watchdog + Hermes tool keep plotting on (2026-12-01)

Two follow-ups found while live-testing Patch 13 on the GI runs:

- `watchdog.sh`: a relaunch did not pass `--use_plotting`, so a run
  killed before the plotting phase would resume and silently produce
  a figure-less paper (the resume skip only fires if plotting already
  completed). The relaunch now adds `--use_plotting true
  --plotting_model_name ${PO_PLOTTING_MODEL:-deepseek-flash}` when
  `PO_USE_PLOTTING=true` is set in the caller's environment. Set it
  in the watchdog cron alongside `PO_RAW_MATERIALS_DIR` /
  `PO_RESEARCH_CUTOFF` for any run launched with `--use_plotting`
  (see `cron/paper-orchestra-watchdog.md`).
- Hermes tool (`hermes/paper_orchestra_tools.py`, `paper_orchestra`):
  gained an optional `plotting` argument (default false); when true
  (full mode only) it appends `--use_plotting true
  --plotting_model_name <model>` to the launch command. The GI Hermes
  run used it and produced 7 figures.

## Patch 14 — structural fix for overlapping text + inconsistent figure style (2026-12-01)

### Audit findings (visual audit of all 12 GI figures, by the agent)
Text overlapped in 5 of 12 figures; style was inconsistent across the set:
- Muse primary ITT forest: pooled-row "1,128/1,259" printed on top of its label; bottom annotation over the x-axis ticks; trial n/N values run into trial names ("(14 d)94/102").
- Muse AE forest: header "Events, VA dual/BQT" collides with "RR (95% CI)"; every row's events and RR collide ("30/158 / 68/1580.44"); pooled row "154/717 / 352/0.1847".
- Muse sensitivity forest: RR values collide with the I² column ("1.006 (0.965–1.049)0%"); "favours" labels overlap x-axis tick numbers; huge empty middle gap.
- Hermes funnel plot: Egger's annotation box overlaps the legend box, text runs through each other and is clipped.
- Hermes sensitivity forest: legend overlaps the TITLE. Hermes subgroup forest: "Overall (random effects)9" — the count collides with the label. Hermes AE forest: x-label "Risk ratio (log scale)" collides with the footnote.
- Style: title centered vs left-aligned, different sizes, subtitles present/absent, at least three different trial blues, pooled markers red vs dark slate, GRADE figure introduces orange, legend inside plot vs below axes.
- Clean (do not break): both study-selection flow diagrams, the GRADE summary, Muse duration-subgroup interval plot.

### Root cause
The agent let the model place text columns at absolute data coordinates inside a single axes. Nothing guaranteed columns do not collide, and each figure invented its own style. A prompt tweak cannot fix this; the layout must be structural.

### Fix (`methods/agents/matplotlib_plotting_agent.py` only)
- **Mandatory STYLE BLOCK** prepended verbatim by the agent to every script before it runs (`_style_block_code`, sentinel `# PATCH 14 STYLE BLOCK`): shared rcParams — DejaVu Sans, title 13 bold, axis labels 10, tick labels 9, footnote 8, dpi=200 — plus palette constants (`TRIAL_BLUE #2E6EA6`, `POOLED_RED #B03A2E`, `REF_GREY`, `GRID_GREY`, `VA_BLUE`, `BQT_AMBER`) and `FIGSIZE` from a fixed aspect-ratio table (16:9 → 10×5.6, 5:4 → 8.5×6.8, 4:3 → 8×6, 3:4 → 6×8, 1:1 → 7×7, default 8×6). The model must use FIGSIZE and the palette constants and must not set rcParams or its own figsize. Diagrams use the block too.
- **FOREST-PLOT TEMPLATE** (`_FOREST_TEMPLATE`, detected by `_is_forest_figure` — "forest" in figure id/title/objective): three-panel GridSpec sharing one y-axis — labels | forest | values (width ratios 2.2/1.6/2.2). Text columns live in their own axes (axis off) and physically cannot collide with the forest or each other. The model fills only the marked DATA sections (rows, pooled row, headers, x-limits, log flag, reference, footnote); it must not place row text with `ax.text` at data coordinates in the forest axes and must not put a legend inside the plot area. Header row at y = n, pooled row at y = −1.0 with a separator at −0.5, footnote as `fig.text` in the reserved bottom band. Two template details caught by visual inspection of the test render: forest y-tick labels are suppressed (row positions are not data) and log minor-tick labels are suppressed (a lone "9 × 10⁻¹" minor label otherwise leaks onto the axis); log major ticks use a plain ScalarFormatter.
- **Anti-overlap rules** (hard rules in the prompt for non-forest figures): title via `fig.suptitle` only, never `ax.set_title`; legends only BELOW the axes (`fig.legend(loc="lower center", bbox_to_anchor=(0.5, -0.02))`) or not at all, never `ax.legend()` inside the plot; annotations/footnotes as `fig.text` below the axes only, ≥0.35 in clear of the x-axis label; no two text elements share the same y in the same x-range; legend and footnote stack in separate bands when both are needed; every script ends with `tight_layout(rect=[0, 0.04, 1, 0.95])` then `savefig(..., dpi=200, bbox_inches="tight")`.
- Unchanged: no-invented-data rule, SKIP behavior, blocklist, fix-round loop, PIL verification, `plotting_results.json`/`info.json` contract. `paper_writer.py`, `paper_writing_cli.py`, `run_po.py`, `watchdog.sh` untouched.

### Verification (offline only, mocked LLM)
- `tests/test_matplotlib_plotting.py`: **ALL PLOTTING TESTS PASSED** (venv python, ~15 s). New scenarios: (F) style block present in all 6 scripts written in the PSVD run, forest prompts carry the template while non-forest prompts do not; (G) a template-shaped subgroup-forest script (real GI numbers: 14-day 1.06 [1.012–1.11], 10-day 0.997 [0.952–1.044], pooled 1.036 [0.997–1.076]) renders a real PNG. Prior scenarios A–E still pass (6/7 rendered, 1 skipped, fix round recovers, writer helper idempotent, blocklist holds). `py_compile` clean on both touched files.
- The test forest PNG was **looked at, not just verified to exist**: no overlaps, no stray tick labels, footnote clear of the x-label, pooled diamond + separator correct.
- `tight_layout` prints a harmless UserWarning ("Axes that are not compatible with tight_layout") on the shared-y GridSpec figures; layout is still correct and the run succeeds — left as-is.

### Honest limit
The model still cannot see its own output, so this fix makes collisions structurally unlikely, not impossible — the visual re-audit after regenerating the GI papers remains the gate.

### Patch 14 addendum (2026-12-01) — derivation rule
First regeneration attempt exposed a gap: the model SKIPPED three forest plots (Muse AE forest; Hermes ITT primary + AE forests) because the materials' "do not re-derive any number" line made it treat computing a per-trial RR from given n/N counts as forbidden fabrication. That is wrong: computing a per-trial RR/CI from given counts is exact arithmetic, and the first run's figures did it correctly (independently verified: all 9 ITT and 5 AE log-Woolf values match the run-1 figures to two decimals). Fix, in two places: (1) `_code_prompt` plot data rule now authorizes computing per-trial RRs/CIs from given counts via the log-Woolf formula (RR = (a/n1)/(c/n2); SE(log RR) = sqrt(1/a - 1/n1 + 1/c - 1/n2); 95% CI = exp(log RR ± 1.96·SE)), while still forbidding computing pooled estimates or inventing counts; the fix prompt carries the same allowance. (2) The GI materials (not shipped — unpublished data) gained the per-trial RR/CI tables computed that way, and their "do not re-derive" line was narrowed to "do not re-pool". Both regen runs were killed mid-plotting and relaunched with the fix; the previously skipped figures rendered on the second attempt.

### Patch 14 addendum — Hermes tool passes `--resume` (2026-12-01)
The `paper_orchestra` tool (`hermes/paper_orchestra_tools.py`) now appends `--resume` to the launch command. Resume is a no-op on a fresh output dir and lets a relaunch of the same dir pick up completed phases instead of starting over — the GI Hermes regeneration used it.
