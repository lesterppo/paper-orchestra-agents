# PaperOrchestra for a Hermes-style agent (tool-calling runner)

You are an agent with a tool-calling loop and a short exec timeout
(the reference runner allows 60 seconds per exec). A full PaperOrchestra
run takes tens of minutes, so you never run it synchronously: you
launch it detached with a tool, then poll its status.

## 1. Install the tools

Splice `hermes/paper_orchestra_tools.py` into your runner — its header
comment gives the exact splice points (constants, tool definitions,
`execute_tool` branches). Set `WORKSPACE` in Block 1 to your workspace
root, and make sure `$PO_HOME` (`WORKSPACE/paper-orchestra`) is a
checkout built by `setup.sh` with `DEEPSEEK_API_KEY` (or
`OPENAI_API_KEY`) exported in the runner's environment. The runner
never handles a raw key.

You get two tools:

- `paper_orchestra` — launches a run detached and returns a job id at
  once. Arguments: `raw_materials_dir`, `output_dir` (both under the
  workspace root), `template` (`cvpr2025` / `iclr2025`, default
  `cvpr2025`), `model` (default `deepseek-flash`), `mode` (`full` /
  `outline`), `plotting` (`true` to generate figures with the
  matplotlib agent, Patch 13; full mode only, default false). The
  tool passes `--resume` (Patch 14), so relaunching the same output
  dir picks up completed phases instead of starting over.
- `paper_orchestra_status` — last log lines, whether `outline.json` /
  `final_paper.pdf` exist, and whether the process is still running.
  Arguments: `job_id`, `output_dir`.

## 2. Launch

Ask for (or confirm) the raw materials dir — it must contain
`idea_sparse.md` + `experimental_log.md` — and the output dir, then
call `paper_orchestra` once. Do not wait on it; the tool returns
immediately with the job id, the pid and the log path. A full run is
60–70 LLM calls, roughly 35–50 minutes.

For a cheap first check, launch with `mode: outline` — it writes
`outline.json` in ~2 minutes and exercises the model, the template
and the materials.

## 3. Poll until DONE

Call `paper_orchestra_status` with the job id and output dir,
repeatedly, until `final_paper.pdf: True`. Expect progress in this
order: `outline.json` appears first, then the log shows literature
discovery (enriched paper count), then section writing, then
refinement compiles, then the final PDF. Do not call the launch tool
again for the same output dir while a run is live — the status tool
tells you whether the pid is still running.

The log is unbuffered (`PYTHONUNBUFFERED=1` is set on launch), so the
tail you see is current. If the tail is empty for several minutes, the
run is still in its first model call — wait, do not relaunch.

## 4. VM replacement

If your VM is replaced mid-run, the process dies but the output dir
survives. Set up the watchdog (`cron/paper-orchestra-watchdog.md`)
before launching: it relaunches with `--resume` every 15 minutes until
`final_paper.pdf` exists (max 8 attempts per dir). Note: a watchdog
relaunch bypasses the `paper_orchestra` tool, so the `job.json` pid
for that output dir goes stale — after a relaunch, the watchdog log
and the output dir itself are the source of truth, not the job file.
`paper_orchestra_status` will then report NOT RUNNING even while the
resumed run is alive; check the log tail in the output dir instead.

## 5. Verify and report

When `final_paper.pdf` exists, report the job id, the PDF path, its
size and page count, and the citation count
(`literature_agent_output/citation_map.json`). Verified runs produced
11–12 pages and 56–63 citations on the PSVD fixture, 9–10 pages and
71–74 on the RoLoRA fixture. Then read the PDF: the output is a first
draft — numbers must be checked against the experimental log and
citations against their sources before any real use. If the run
reports NOT RUNNING with no PDF, read the log tail for the failure
(missing key, missing TeX, bad materials) and fix the cause before
relaunching with `--resume`; do not delete the output dir.
