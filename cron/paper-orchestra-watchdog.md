# PaperOrchestra resume watchdog — scheduled job definition

A full PaperOrchestra run takes 35–50 minutes. On an ephemeral VM
(replaced every 30–60 minutes) the run will be killed before it
finishes. The watchdog does not keep a process alive; instead it runs
every 15 minutes, checks each output dir, and relaunches only the ones
that are neither DONE nor RUNNING, with `--resume` so completed phases
are skipped. It is the mechanism that got the verified runs in
`docs/TEST-RECORD.md` to completion across VM replacements.

## Semantics (per output dir, per invocation)

| State | Meaning |
|---|---|
| `DONE` | `final_paper.pdf` exists and is ≥ 1 KB. Attempt counter reset. |
| `RUNNING` | A `paper_writing_cli.py` process mentions this output dir. Nothing launched. |
| `RELAUNCHED` | No process, no PDF: `run_po.sh ... --resume` launched detached via nohup, logged to `watchdog-<name>.log`. Attempt counter +1. |
| `BLOCKED` | 8 relaunches already tried, still no PDF. Nothing launched; exit code 2. |

Rules: never launch a second copy of a running dir (per-dir `flock`
plus a re-check under the lock); never relaunch without `--resume`;
never delete an output dir; attempt counters live in
`.watchdog/attempts-<name>` under the checkout, so they survive VM
replacement. The relaunch inherits the run's materials and cutoff from
`PO_RAW_MATERIALS_DIR` (default `test_materials`) and
`PO_RESEARCH_CUTOFF` (default `2026-11`) — set them in the job's
environment when resuming a run that did not use the defaults (Patch 12).
For a run launched with `--use_plotting`, also set `PO_USE_PLOTTING=true`
(`PO_PLOTTING_MODEL`, default `deepseek-flash`) so the relaunch keeps
generating figures (Patch 13 addendum); without it a resumed run would
silently skip the plotting phase if it had not completed yet.

## When the job is finished

- Both PDFs exist: the work is DONE. Disable the job so it stops
  firing, and send one completion report (PDF paths, sizes, page
  counts).
- Any dir BLOCKED: report once (which dir, how many relaunches, the
  last lines of `watchdog-<name>.log`), then disable the job; the
  user decides the next step. Do not raise the attempt cap without
  understanding why 8 relaunches failed.
- Otherwise (RUNNING and/or RELAUNCHED, no PDF yet): stay silent.

## Route A — plain crontab (any agent, any Unix host)

One line per output dir (or one line listing several dirs that share
the same materials and cutoff):

```cron
*/15 * * * * cd /home/you/paper-orchestra && PO_RAW_MATERIALS_DIR=test_materials_psvd PO_RESEARCH_CUTOFF=2026-11 ./watchdog.sh test_output_psvd_muse >> watchdog-cron.log 2>&1
```

`cd` first: `watchdog.sh` resolves paths relative to the checkout.
`cron/setup-watchdog.sh` installs this line idempotently (no
duplicates) — run it instead of editing the crontab by hand:

```bash
PO_RAW_MATERIALS_DIR=test_materials_psvd PO_RESEARCH_CUTOFF=2026-11 \
  ./cron/setup-watchdog.sh ~/paper-orchestra test_output_psvd_muse test_output_psvd_hermes
```

Remove the line with `crontab -e` when both PDFs exist (or when a dir
is BLOCKED and reported).

## Route B — Muse scheduled job (`cron.add`)

If the agent runs on Muse, create a scheduled job instead of a
crontab line:

- **id:** `paper-orchestra-watchdog-<name>` (e.g. `paper-orchestra-watchdog-psvd`)
- **schedule:** every 15 minutes, timezone of the user
- **body:** run `bash $PO_HOME/watchdog.sh <out1> <out2>` (with
  `PO_RAW_MATERIALS_DIR` / `PO_RESEARCH_CUTOFF` exported when the run
  did not use the defaults, and `PO_USE_PLOTTING=true` when the run
  was launched with `--use_plotting`), then verify ground truth yourself:
  check whether `<out>/final_paper.pdf` exists (≥ 1 KB) for each dir.
  Both PDFs exist → disable this job (`cron.update`, enabled false)
  and send ONE completion message with sizes and paths. Any dir
  BLOCKED (script exit 2, or attempts file at 8 with no PDF) → send
  ONE message with the dir, the attempt count and the last lines of
  `watchdog-<name>.log`, then disable the job. Otherwise stay silent.
  Never `rm -rf` an output dir, never relaunch without `--resume`,
  never launch a run outside `watchdog.sh`.

The two routes are alternatives — pick one. Do not run both against
the same output dir (the `flock` guard prevents double launches, but
the duplicate job is noise).
