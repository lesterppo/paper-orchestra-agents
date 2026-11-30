# PaperOrchestra for a Muse-style agent (direct shell access)

You have a shell and the `paper-orchestra-agents` repo. `$PO_HOME` is the
PaperOrchestra checkout built by `setup.sh` (default `~/paper-orchestra`).
`$REPO` is this repo's root.

## 1. Health check

```bash
cd $PO_HOME
export DEEPSEEK_API_KEY=<your key>   # default backend; or OPENAI_API_KEY
./run_po.sh check
```

Expect: `venv imports ok`, the DeepSeek model list (`deepseek-flash`,
`deepseek-v4-pro`), and a TinyTeX path. On a Muse VM the keys can
instead come from the connected credentials automatically — no export
needed. If `check` reports no backend, stop: a run launched without a
key fails on its first model call.

## 2. Outline live test (cheap, ~2 minutes)

```bash
./run_po.sh outline --raw_materials_dir $REPO/test_materials \
  --latex_template_dir templates/cvpr2025 --output_dir /tmp/po-outline-test
```

Expect `outline.json` with 5–7 sections. This exercises the model, the
template and the materials parsing without paying for a full run. If it
fails, read the error — it is almost always a missing key, a bad
materials dir, or a missing template file.

## 3. Full run (tens of minutes — detached, then poll)

A full run is 60–70 LLM calls and takes roughly 35–50 minutes. Never
run it in the foreground of a blocking call, and never on a VM that may
be replaced without a watchdog (see §5).

```bash
PYTHONUNBUFFERED=1 nohup ./run_po.sh \
  --raw_materials_dir <raw> --latex_template_dir templates/cvpr2025 \
  --output_dir <out> --research_cutoff 2026-11 > run.log 2>&1 &
```

`PYTHONUNBUFFERED=1` matters: without it the log stays empty for
minutes behind Python's block buffer. Poll with `tail run.log` and by
checking the output dir: `outline.json` → literature phase (enriched
paper count in the log) → `latex_writeup/raw_draft_paper.tex` →
`content_refinement_workdir/` → `final_paper.pdf`.

Inputs: raw materials dir with `idea_sparse.md` + `experimental_log.md`.
To generate figures, pass `--use_plotting true` (Patch 13, matplotlib
agent; the plotting model defaults to the writer model). Without
plotting, put figures in `<raw>/figures/` or compilation may fail.
Templates: `templates/cvpr2025`, `templates/iclr2025`.

## 4. Resume after an interruption

If the VM is replaced or the process dies, re-run the exact same
command with `--resume` added. Completed phases are skipped (Patch 9):
outline is skipped when `outline.json` parses, literature when its four
outputs exist, section writing when the draft is complete, refinement
when its PDF exists. Keep the same `--research_cutoff` and the same
materials dir as the original run — resume trusts the outputs, not the
flags.

## 5. Watchdog (ephemeral VMs)

If your VM is replaced every 30–60 minutes, a single run will not
finish on its own. Set up the watchdog before launching — see
`cron/paper-orchestra-watchdog.md`. It checks every 15 minutes and
relaunches any output dir that is neither DONE nor RUNNING, with
`--resume`, up to 8 attempts per dir, then reports BLOCKED.

When resuming a run that did not use the defaults, export
`PO_RAW_MATERIALS_DIR` and `PO_RESEARCH_CUTOFF` in the watchdog's
environment (Patch 12) — otherwise the relaunch resumes against the
default materials/cutoff.

## 6. Verify the output

```bash
pdfinfo <out>/final_paper.pdf | grep Pages
python3 -c "import json; print(len(json.load(open('<out>/literature_agent_output/citation_map.json'))))"
```

Expect a PDF of 9–12 pages and a citation count in the tens (verified
runs: 56–74). Then read the PDF: check the numbers against the
experimental log and spot-check citations against their sources. The
output is a first draft — numbers and citations need verification
before any real use.

## 7. When BLOCKED

`watchdog.sh` exits 2 and stops relaunching after 8 attempts with no
PDF. Read the last lines of `watchdog-<name>.log` and the run log.
Common causes: no backend key (first model call fails), TeX missing
(`pdflatex: No such file or directory` — install TinyTeX, see
`setup.sh --with-tinytex`), or a materials dir that fails validation.
Fix the cause, then relaunch once with `--resume` by hand — do not
delete the output dir (it holds the completed phases) and do not raise
the attempt cap without understanding why 8 relaunches failed.
