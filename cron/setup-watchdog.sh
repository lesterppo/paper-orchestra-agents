#!/bin/bash
# Install the PaperOrchestra resume watchdog as a crontab line.
# Idempotent: running it twice does not duplicate the line.
#
# Usage:
#   PO_RAW_MATERIALS_DIR=<raw> PO_RESEARCH_CUTOFF=<YYYY-MM> \
#     PO_USE_PLOTTING=true \
#     ./cron/setup-watchdog.sh <po_home> <output_dir> [<output_dir> ...]
#
#   <po_home>    the PaperOrchestra checkout built by setup.sh
#   <output_dir> output dir(s) to watch, relative to <po_home> or absolute
#   PO_RAW_MATERIALS_DIR / PO_RESEARCH_CUTOFF default to test_materials /
#   2026-11 when not exported (Patch 12 — the relaunch must resume
#   against the SAME materials and cutoff as the original run).
#   PO_USE_PLOTTING defaults to false; set it to true when the run was
#   launched with --use_plotting, so a relaunch keeps generating figures
#   (Patch 13 addendum). PO_PLOTTING_MODEL defaults to deepseek-flash.
#
# The installed line runs watchdog.sh every 15 minutes:
#   */15 * * * * cd <po_home> && PO_RAW_MATERIALS_DIR=... \
#       PO_RESEARCH_CUTOFF=... ./watchdog.sh <dirs> >> watchdog-cron.log 2>&1
#
# Muse alternative (no crontab): create a scheduled job per
# cron/paper-orchestra-watchdog.md, Route B, and skip this script.
set -eu

if [ "$#" -lt 2 ]; then
  echo "Usage: $0 <po_home> <output_dir> [<output_dir> ...]" >&2
  echo "  Set PO_RAW_MATERIALS_DIR / PO_RESEARCH_CUTOFF in the environment" >&2
  echo "  when resuming a run that did not use the defaults." >&2
  exit 1
fi

PO_HOME="$(cd "$1" && pwd)"; shift
[ -x "$PO_HOME/watchdog.sh" ] || {
  echo "ERROR: no watchdog.sh in $PO_HOME — run setup.sh first." >&2
  exit 1
}

MATERIALS="${PO_RAW_MATERIALS_DIR:-test_materials}"
CUTOFF="${PO_RESEARCH_CUTOFF:-2026-11}"
PLOTTING="${PO_USE_PLOTTING:-false}"
PLOT_MODEL="${PO_PLOTTING_MODEL:-deepseek-flash}"

LINE="*/15 * * * * cd $PO_HOME && PO_RAW_MATERIALS_DIR=$MATERIALS PO_RESEARCH_CUTOFF=$CUTOFF PO_USE_PLOTTING=$PLOTTING PO_PLOTTING_MODEL=$PLOT_MODEL ./watchdog.sh $* >> watchdog-cron.log 2>&1"

EXISTING="$(crontab -l 2>/dev/null || true)"
if printf '%s\n' "$EXISTING" | grep -Fq "./watchdog.sh $*"; then
  echo "Watchdog crontab line already installed for: $*"
  echo "  $LINE"
  exit 0
fi

{ printf '%s\n' "$EXISTING"; printf '%s\n' "$LINE"; } | crontab -
echo "Installed:"
echo "  $LINE"
echo
echo "Verify with: crontab -l"
echo "Remove it (when both PDFs exist, or after a BLOCKED report) with: crontab -e"
echo "Muse alternative: see cron/paper-orchestra-watchdog.md, Route B."
