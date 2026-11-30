#!/bin/bash
# PaperOrchestra resume watchdog (Patch 9, 2026-11-30; Patch 12, 2026-12-01; Patch 13 addendum, 2026-12-01).
#
# VM replacement kills long runs; this script does NOT keep a process alive.
# Instead, every invocation checks each output dir and relaunches only the
# ones that are neither DONE nor RUNNING, with --resume so completed phases
# are skipped. It is meant to be run by a runtime cron every 15 minutes
# (crons survive VM replacement; nohup processes do not).
#
# Usage:
#   ./watchdog.sh [--dry-run] <output_dir> [<output_dir> ...]
#   At least one output dir is required (no default: the local
#   integration's RoLoRA defaults are not meaningful here).
#   --dry-run prints what it would do and launches nothing.
#   Set PO_RAW_MATERIALS_DIR / PO_RESEARCH_CUTOFF in the caller's
#   environment when resuming a run that did not use the defaults
#   (test_materials / 2026-11).
#   Set PO_USE_PLOTTING=true (+ PO_PLOTTING_MODEL, default deepseek-flash)
#   when the run was launched with --use_plotting, so a relaunch keeps
#   generating figures (Patch 13 addendum); without it a resumed run would
#   silently skip the plotting phase if it had not completed yet.
#
# Per output dir, one of:
#   DONE       final_paper.pdf exists (>=1KB) -> attempt counter reset
#   RUNNING    a paper_writing_cli.py process mentions this output dir
#   RELAUNCHED no process, no PDF -> nohup run_po.sh ... --resume launched
#   BLOCKED    >= MAX_ATTEMPTS relaunches already, still no PDF -> no launch
# Exit 0 unless any dir is BLOCKED (exit 2), so a cron caller can tell.
#
# Notes:
# - The relaunch uses --research_cutoff ${PO_RESEARCH_CUTOFF:-2026-11}
#   and --raw_materials_dir ${PO_RAW_MATERIALS_DIR:-test_materials}.
#   Resume must keep the same cutoff AND the same materials as the run it
#   continues. (Patch 12: both were hardcoded before, so a run on other
#   materials would resume against the WRONG materials. Set the env vars
#   in the cron that invokes this script when resuming a non-default run.)
# - The template dir is still hardcoded to templates/cvpr2025 on relaunch
#   (same limitation — if your run used another template, pass the dir
#   explicitly by editing the nohup line below).
# - A watchdog relaunch bypasses the Hermes paper_orchestra tool, so the
#   Hermes job.json pid for that output dir goes stale; the watchdog log
#   and the output dir itself are the source of truth after a relaunch.
# - Attempt counter lives in .watchdog/attempts-<name>; it is NOT reset by
#   a VM replacement (it is under ~/workspace, which persists).
set -u
PO_DIR="$(cd "$(dirname "$0")" && pwd)"
MAX_ATTEMPTS=8
DRY_RUN=0
if [ "${1:-}" = "--dry-run" ]; then DRY_RUN=1; shift; fi

DIRS=("$@")
if [ "${#DIRS[@]}" -eq 0 ]; then
  echo "Usage: $0 [--dry-run] <output_dir> [<output_dir> ...]" >&2
  echo "Example: $0 test_output_mine" >&2
  exit 1
fi

STATE_DIR="$PO_DIR/.watchdog"
mkdir -p "$STATE_DIR"
LOG="$PO_DIR/watchdog.log"
now() { date '+%Y-%m-%d %H:%M:%S %Z'; }
log() { echo "$(now) $*" | tee -a "$LOG"; }

overall=0
for out in "${DIRS[@]}"; do
  case "$out" in
    /*) out_abs="$out" ;;
    *)  out_abs="$PO_DIR/$out" ;;
  esac
  name="$(basename "$out_abs")"
  pdf="$out_abs/final_paper.pdf"
  attempts_file="$STATE_DIR/attempts-$name"
  lock_file="$STATE_DIR/lock-$name"

  # DONE: final PDF exists and is non-trivial.
  if [ -f "$pdf" ] && [ "$(stat -c%s "$pdf" 2>/dev/null || echo 0)" -ge 1000 ]; then
    rm -f "$attempts_file"
    echo "DONE $name final_paper.pdf exists ($(stat -c%s "$pdf") bytes)"
    log "DONE $name"
    continue
  fi

  # RUNNING: the worker CLI mentions this output dir on its command line.
  # (pgrep -f matches cmdlines, not this script's own text: this script's
  # cmdline is just "bash watchdog.sh", so no self-match.)
  if pgrep -f "paper_writing_cli.py.*$name" >/dev/null 2>&1; then
    pid="$(pgrep -f "paper_writing_cli.py.*$name" | head -n 1)"
    echo "RUNNING $name pid=$pid"
    continue
  fi

  # Not done, not running: relaunch (unless out of attempts), under a lock
  # so two watchdog invocations cannot launch the same dir twice.
  exec 9>"$lock_file"
  if ! flock -n 9; then
    echo "RUNNING $name (watchdog lock held by another invocation)"
    exec 9>&-
    continue
  fi
  # Re-check under the lock: a run may have started between the checks.
  if pgrep -f "paper_writing_cli.py.*$name" >/dev/null 2>&1; then
    echo "RUNNING $name pid=$(pgrep -f "paper_writing_cli.py.*$name" | head -n 1)"
    exec 9>&-
    continue
  fi
  attempts=0
  [ -f "$attempts_file" ] && attempts="$(cat "$attempts_file" 2>/dev/null || echo 0)"
  if [ "$attempts" -ge "$MAX_ATTEMPTS" ]; then
    echo "BLOCKED $name $attempts relaunches already, still no final_paper.pdf — not relaunching"
    log "BLOCKED $name attempts=$attempts"
    overall=2
    exec 9>&-
    continue
  fi
  attempts=$((attempts + 1))
  if [ "$DRY_RUN" -eq 1 ]; then
    echo "WOULD-RELAUNCH $name attempt $attempts/$MAX_ATTEMPTS (dry-run, not launched)"
    exec 9>&-
    continue
  fi
  echo "$attempts" > "$attempts_file"
  run_log="$PO_DIR/watchdog-$name.log"
  cd "$PO_DIR" || exit 2
  plot_args=()
  if [ "${PO_USE_PLOTTING:-false}" = "true" ]; then
    plot_args=(--use_plotting true --plotting_model_name "${PO_PLOTTING_MODEL:-deepseek-flash}")
  fi
  PYTHONUNBUFFERED=1 nohup ./run_po.sh \
    --raw_materials_dir "${PO_RAW_MATERIALS_DIR:-test_materials}" \
    --latex_template_dir templates/cvpr2025 \
    --output_dir "$out_abs" \
    --research_cutoff "${PO_RESEARCH_CUTOFF:-2026-11}" --resume \
    "${plot_args[@]}" \
    >> "$run_log" 2>&1 &
  new_pid=$!
  echo "RELAUNCHED $name attempt $attempts/$MAX_ATTEMPTS pid=$new_pid log=$run_log"
  log "RELAUNCHED $name attempt=$attempts pid=$new_pid"
  exec 9>&-
done
exit "$overall"
