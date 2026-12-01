# PaperOrchestra paper writing

Use this skill when the user asks to write a research paper from raw
materials (idea + experimental log), or to run PaperOrchestra, on a
machine where this integration is installed.

## What it is

PaperOrchestra (Google Cloud AI Research, Apache-2.0, arXiv 2604.05018) is
a five-agent pipeline — Outline, Literature Review, Section Writing,
Content Refinement, Plotting — that turns an idea summary and an
experimental log plus a LaTeX template into a full manuscript with
literature synthesis and verified citations. Integration repo:
`paper-orchestra-agents` (see its README.md for setup, backend limits
and the test record; local code patches: `PATCHES.md`).

The checkout path is `$PO_HOME` — the PaperOrchestra checkout built by
`setup.sh`, default `~/paper-orchestra`. All commands below run from
there unless stated otherwise.

## Credentials

Never call `paper_writing_cli.py` directly and never put an API key in
`.env`. Use the launcher (`run_po.py` / `run_po.sh`); it resolves the
key for exactly the backends the requested models need and exports it for
the child process only.

- **Environment keys (the normal route):** export `DEEPSEEK_API_KEY`
  (default backend) and/or `OPENAI_API_KEY` before running.
- **Muse VMs (option):** if the Muse secure-vault helper is present,
  the launcher instead fetches the `custom.deepseek` / `custom.openai`
  surrogate automatically. Never read, print or store the raw key.

## How to run it

- Health check: `cd $PO_HOME && ./run_po.sh check`
- Outline only (cheap live test):
  `./run_po.sh outline --raw_materials_dir <raw> --latex_template_dir templates/cvpr2025 --output_dir <out>`
- Full run (60–70 LLM calls, tens of minutes — run detached and poll):
  `PYTHONUNBUFFERED=1 nohup ./run_po.sh --raw_materials_dir <raw> --latex_template_dir templates/cvpr2025 --output_dir <out> --research_cutoff 2026-11 > run.log 2>&1 &`
  then poll the log. Default models are `deepseek-flash` for both
  writer and reflection; pass `--writer_model_name gpt-5-mini
  --reflection_model_name gpt-5-mini` to use OpenAI instead.
- Resume after an interruption (VM replacement, crash): re-run the same
  command with `--resume` added — completed phases are skipped
  (Patch 9). Or hand the output dir to `watchdog.sh` (see
  `cron/paper-orchestra-watchdog.md`); it relaunches automatically.

Inputs: raw materials dir with `idea_sparse.md` + `experimental_log.md`
(override with `--idea_filename` / `--experimental_log_filename`).
Templates: `templates/cvpr2025`, `templates/iclr2025`. Outputs in
`<out>/`: `outline.json`, `literature_agent_output/`, `latex_writeup/`,
`content_refinement_workdir/`, `final_paper.pdf`.

## Hard limits

- **DeepSeek by default, OpenAI as alternate.** Default model:
  `deepseek-flash` (DeepSeek V4.1 Flash). OpenAI (`gpt-5-mini` etc.)
  still works; pass both model flags to use it. Gemini is unavailable
  in this integration (no Gemini backend is wired in); the launcher
  rejects Gemini model names.
- **Plotting works on DeepSeek/OpenAI.** `--use_plotting` renders each
  planned figure with the matplotlib agent (Patch 13): the model writes
  a matplotlib script, it is executed locally and the PNG is verified
  with PIL; the plotting model defaults to the writer model
  (`deepseek-flash`). A `plot` figure whose data is absent from the raw
  materials is skipped, never plotted from invented numbers. The
  upstream PaperBanana plotting agent is Gemini-only and still
  unavailable, so `--use_plotting` with a Gemini plotting model is
  rejected. No visual critic: fix rounds are code-level (traceback-
  driven), and diagrams are schematic matplotlib drawings, not
  AI-generated art. Patch 14: figures share one style block (same
  font, sizes, palette) and forest plots use a fixed three-panel
  layout (labels | forest | values), so text columns cannot overlap;
  legends/footnotes go below the axes, never inside the plot. A
  per-trial RR/CI may be computed from per-arm counts in the materials
  (log-Woolf); pooled estimates are never computed. If a watchdog
  relaunches a plotting run, set
  `PO_USE_PLOTTING=true` so the relaunch keeps `--use_plotting`.
- **First draft only.** It writes up finished work; it does not design or
  run experiments. Verify every number against the experimental log and
  every citation against its source before the user submits anything.
  Citations pass a Semantic Scholar verification step, so no
  model-invented citation can enter the `.bib`, but the prose can still
  overstate the results it was given.
- **VM replacement kills long runs.** A full run takes tens of minutes;
  on an ephemeral VM (replaced every 30–60 minutes) always run detached
  and set up the watchdog (`cron/paper-orchestra-watchdog.md`) — it
  relaunches with `--resume` until `final_paper.pdf` exists, max 8
  attempts per output dir.
