# paper-orchestra-agents

Run Google's [PaperOrchestra](https://github.com/google-research/paper-orchestra)
multi-agent paper writer on a **non-Gemini backend** (DeepSeek by default,
OpenAI as alternate), from **any AI agent** — a Muse-style agent with a
shell, or a Hermes-style tool-calling runner — and **survive VM
replacement** while a run is in flight.

Upstream is effectively Gemini-only in practice: its agents call Gemini
helpers directly and its literature discovery uses Gemini + Google Search
grounding. This repo is the integration layer that makes it work without
Gemini: a launcher, a set of patches, agent skills and tools, and a
resume + watchdog system built for ephemeral VMs.

## Who this is for

An AI agent that needs to turn raw materials (`idea_sparse.md` +
`experimental_log.md`) into a full LaTeX manuscript + PDF, on a machine
where a run takes tens of minutes and the VM may be replaced underneath
it. If you only need PaperOrchestra on Gemini, use upstream directly —
this repo is for everyone else.

## Quickstart

```bash
git clone <this-repo> paper-orchestra-agents
cd paper-orchestra-agents
./setup.sh                      # builds ../paper-orchestra (pinned upstream + patches)
# ./setup.sh --with-tinytex     # also install TinyTeX (recommended: survives VM replacement)
cd ../paper-orchestra
export DEEPSEEK_API_KEY=<your key>   # default backend; or OPENAI_API_KEY
./run_po.sh check
./run_po.sh outline --raw_materials_dir ../paper-orchestra-agents/test_materials \
  --latex_template_dir templates/cvpr2025 --output_dir /tmp/po-outline-test
PYTHONUNBUFFERED=1 nohup ./run_po.sh \
  --raw_materials_dir <raw> --latex_template_dir templates/cvpr2025 \
  --output_dir <out> --research_cutoff 2026-11 > run.log 2>&1 &
```

Then set up the watchdog **before** the run gets far
(`cron/paper-orchestra-watchdog.md`) — on an ephemeral VM it is what
gets the run to completion. Agent playbooks: `agents/muse.md` (shell
agent) and `agents/hermes.md` (tool-calling runner); the skill is
`skills/paper-orchestra/SKILL.md`.

## Backend matrix

| Backend | Models | Key | Status |
|---|---|---|---|
| DeepSeek (default) | `deepseek-flash`, `deepseek-v4-pro` | `DEEPSEEK_API_KEY` | Verified (all deep tests) |
| OpenAI (alternate) | `gpt-5-mini`, `gpt-*`, `o1`, `o3` | `OPENAI_API_KEY` | Outline verified; no full run yet |
| Gemini | any `gemini-*` | — | Not supported (launcher rejects it) |

Keys come from the environment. On a Muse VM the launcher can instead
pick up the connected DeepSeek/OpenAI credentials automatically.
Literature discovery: arXiv keyword search + Semantic Scholar
DOI-lookup enrichment, with a PubMed fallback for clinical topics
(Patch 11). Upstream already reads `SEMANTIC_SCHOLAR_API_KEY` — a
free key would restore native S2 search, which is rate-limited (HTTP
429) from some shared egress IPs.

## Hard limits

- **Plotting works on DeepSeek/OpenAI (Patch 13).** `--use_plotting
  true` renders each planned figure with the matplotlib agent: the model
  writes a matplotlib script per figure, it runs locally, and the PNG is
  verified with PIL. Figures use only numbers from the raw materials —
  a figure whose data is absent is skipped, never plotted from invented
  numbers. The upstream PaperBanana agent is Gemini-only and still
  unavailable. No visual critic; diagrams are schematic matplotlib
  drawings. Patch 14: every figure uses a shared style block (one
  font, one palette, fixed sizes) and forest plots use a fixed
  three-panel layout (labels | forest | values), so text columns
  cannot overlap; legends/footnotes go below the axes, never inside
  the plot. A per-trial RR/CI may be computed from per-arm counts in
  the materials (log-Woolf); pooled estimates are never computed.
  Without plotting, supply figures in
  `raw_materials/figures/`.
- **First draft only.** It writes up finished work; it does not design
  or run experiments. Verify every number against the experimental log
  and every citation against its source before submitting anything.
- **Long runs die to VM replacement.** A full run is 60–70 LLM calls,
  35–50 minutes. Use `--resume` (Patch 9) and the watchdog
  (`watchdog.sh`, max 8 relaunches per output dir) — never delete an
  output dir mid-run, it holds the completed phases.
- **Synthetic fixtures.** The two bundled test fixtures
  (`test_materials/`, `test_materials_psvd/`) are invented data,
  labeled as such in the files. Their PDFs prove the pipeline works;
  they are not real research.

## Repo map

```
README.md                  this file
LICENSE                    Apache-2.0 (copy of upstream's)
NOTICE                     attribution
setup.sh                   clone pinned upstream + venv + patch + launcher
run_po.py / run_po.sh      launcher (keys, model routing, TinyTeX PATH)
live_test_outline.py       outline-only live test (used by `run_po.py outline`)
watchdog.sh                resume watchdog (DONE/RUNNING/RELAUNCHED/BLOCKED)
patches/paper-orchestra-agents.patch   the 14 local patches, as one diff
PATCHES.md                 patch-by-patch narrative (incl. Patch 14)
skills/paper-orchestra/SKILL.md       agent skill
agents/muse.md             playbook: shell agent
agents/hermes.md           playbook: tool-calling runner
hermes/paper_orchestra_tools.py       splice-in tools for a Hermes-style runner
cron/paper-orchestra-watchdog.md      watchdog job definition (crontab + Muse routes)
cron/setup-watchdog.sh     installs the crontab line (idempotent)
test_materials/            synthetic RoLoRA fixture (idea + experimental log)
test_materials_psvd/       synthetic PSVD fixture (idea + experimental log)
tests/test_resume_patch9.py  resume unit tests (6/6, mocked agents)
tests/test_matplotlib_plotting.py  plotting unit tests (mocked LLM, 5/5)
tests/fixtures/  self-contained PSVD outline plan + materials for the plotting test
docs/TEST-RECORD.md        verified runs with exact numbers
```

## Test record (summary)

- **RoLoRA deep test, 2026-11-30:** Muse 9 pp / 71 papers / 189,643 B;
  Hermes 10 pp / 74 papers / 252,357 B. 5 watchdog relaunches each
  (VM replacements + a missing `pdflatex` fixed by TinyTeX).
- **PSVD deep test, 2026-12-01:** Muse 11 pp / 56 papers / 206,281 B;
  Hermes 12 pp / 63 papers / 219,936 B. Zero relaunches.
- Full numbers and caveats: `docs/TEST-RECORD.md`.

## Upstream

PaperOrchestra is Google Cloud AI Research, Apache-2.0,
[google-research/paper-orchestra](https://github.com/google-research/paper-orchestra)
(arXiv 2604.05018). The pinned upstream commit is
`d9bae997e793a015ed38bb1605be9eb58c00284f` (2026-11-30); the patch in
`patches/` applies against exactly that commit — `setup.sh` verifies
it. This repo holds only the integration layer and the patches; the
upstream code itself is fetched at setup time, never vendored. See
`NOTICE`.
