#!/bin/bash
# paper-orchestra-agents setup: build a working PaperOrchestra checkout
# with the agent-integration patches applied.
#
# Usage:
#   ./setup.sh [--with-tinytex] [target_dir]
#   target_dir defaults to "paper-orchestra" beside this repo
#   (i.e. <parent-of-this-repo>/paper-orchestra).
#
# What it does:
#   1. Clones google-research/paper-orchestra at the pinned commit.
#   2. Creates .venv and installs requirements.txt.
#   3. Applies patches/paper-orchestra-agents.patch (idempotent:
#      re-running skips the patch if it is already applied).
#   4. Copies run_po.py / run_po.sh / live_test_outline.py / watchdog.sh
#      into the checkout.
#   5. With --with-tinytex: installs TinyTeX in ~/.TinyTeX plus the
#      extra LaTeX packages the bundled templates need.
#
# It does NOT export any API key. Set DEEPSEEK_API_KEY (default backend)
# and/or OPENAI_API_KEY before running (see the next-steps printout).
set -eu

UPSTREAM_URL="https://github.com/google-research/paper-orchestra"
# Pinned upstream commit the patch was generated against (2026-11-30).
UPSTREAM_COMMIT="d9bae997e793a015ed38bb1605be9eb58c00284f"
PATCH_FILE="$(cd "$(dirname "$0")/patches" && pwd)/paper-orchestra-agents.patch"

WITH_TINYTEX=0
if [ "${1:-}" = "--with-tinytex" ]; then WITH_TINYTEX=1; shift; fi

REPO_DIR="$(cd "$(dirname "$0")" && pwd)"
TARGET="${1:-$(dirname "$REPO_DIR")/paper-orchestra}"

command -v git >/dev/null || { echo "ERROR: git not found." >&2; exit 1; }
command -v python3 >/dev/null || { echo "ERROR: python3 not found." >&2; exit 1; }
[ -f "$PATCH_FILE" ] || { echo "ERROR: patch not found: $PATCH_FILE" >&2; exit 1; }

# 1. Clone at the pinned commit.
if [ -d "$TARGET/.git" ]; then
  echo "Checkout already exists at $TARGET — verifying commit..."
  HEAD="$(git -C "$TARGET" rev-parse HEAD)"
  if [ "$HEAD" != "$UPSTREAM_COMMIT" ]; then
    echo "ERROR: existing checkout is at $HEAD, not the pinned commit" >&2
    echo "  $UPSTREAM_COMMIT — remove it or pass a different target dir." >&2
    exit 1
  fi
else
  if [ -e "$TARGET" ]; then
    echo "ERROR: $TARGET exists but is not a git checkout." >&2
    exit 1
  fi
  echo "Cloning $UPSTREAM_URL ..."
  git clone --depth 1 "$UPSTREAM_URL" "$TARGET"
  cd "$TARGET"
  # Fetch the pinned commit (shallow first; fall back to a full fetch —
  # some servers refuse fetching an arbitrary SHA shallowly).
  if ! git fetch --depth 1 origin "$UPSTREAM_COMMIT" 2>/dev/null; then
    git fetch origin
  fi
  git checkout "$UPSTREAM_COMMIT"
fi

cd "$TARGET"

# 2. Virtualenv + requirements.
if [ ! -x ".venv/bin/python" ]; then
  echo "Creating .venv ..."
  python3 -m venv .venv
fi
echo "Installing requirements.txt ..."
.venv/bin/pip install -q -r requirements.txt

# 3. Apply the patch (skip if already applied).
if git apply --check --reverse "$PATCH_FILE" >/dev/null 2>&1; then
  echo "Patch already applied — skipping."
elif git apply --check "$PATCH_FILE" >/dev/null 2>&1; then
  echo "Applying patches/paper-orchestra-agents.patch ..."
  git apply "$PATCH_FILE"
else
  echo "ERROR: patch does not apply cleanly to this checkout." >&2
  echo "  Expected upstream commit $UPSTREAM_COMMIT." >&2
  exit 1
fi

# 4. Launcher + watchdog.
echo "Copying launcher and watchdog ..."
cp "$REPO_DIR/run_po.py" "$REPO_DIR/run_po.sh" \
   "$REPO_DIR/live_test_outline.py" "$REPO_DIR/watchdog.sh" .
chmod +x run_po.sh watchdog.sh

# 5. Optional TinyTeX (home-dir TeX that survives VM replacement).
if [ "$WITH_TINYTEX" -eq 1 ]; then
  if [ -x "$HOME/.TinyTeX/bin/x86_64-linux/pdflatex" ]; then
    echo "TinyTeX already installed at ~/.TinyTeX — skipping."
  else
    echo "Installing TinyTeX (official installer) ..."
    # /tmp is a 512 MB tmpfs on some VMs; keep installer temp files
    # beside this repo instead. TAR_OPTIONS avoids a tar ownership
    # failure ("Cannot change ownership to uid 501") seen on some hosts.
    TMP_WORK="$(dirname "$REPO_DIR")/.tmp-tinytex"
    mkdir -p "$TMP_WORK"
    trap 'rm -rf "$TMP_WORK"' EXIT
    export TMPDIR="$TMP_WORK" TAR_OPTIONS=--no-same-owner
    curl -fsSL https://yihui.org/tinytex/install-unx.sh | sh
    unset TMPDIR TAR_OPTIONS
    trap - EXIT
    rm -rf "$TMP_WORK"
    echo "Installing extra LaTeX packages for the bundled templates ..."
    # NOTE: tlmgr sometimes prints "An error has occurred" even when
    # every named package lands — trust the files on disk, not that line.
    "$HOME/.TinyTeX/bin/x86_64-linux/tlmgr" install silence cleveref \
      caption subcaption enumitem lineno backref microtype footmisc \
      multirow tabularx fancyhdr setspace titlesec parskip ragged2e \
      needspace grfext courier urw-base35
  fi
fi

echo
echo "Done. Checkout: $TARGET (upstream $UPSTREAM_COMMIT, patched)."
echo "Next steps:"
echo "  cd $TARGET"
echo "  export DEEPSEEK_API_KEY=<your key>   # default backend"
echo "  # export OPENAI_API_KEY=<your key>   # alternate backend"
echo "  ./run_po.sh check"
echo "  ./run_po.sh outline --raw_materials_dir ../paper-orchestra-agents/test_materials \\"
echo "      --latex_template_dir templates/cvpr2025 --output_dir /tmp/po-outline-test"
echo "  # Full run (detached; tens of minutes — see agents/muse.md):"
echo "  PYTHONUNBUFFERED=1 nohup ./run_po.sh \\"
echo "      --raw_materials_dir <raw> --latex_template_dir templates/cvpr2025 \\"
echo "      --output_dir <out> --research_cutoff 2026-11 > run.log 2>&1 &"
echo "  # Watchdog against VM replacement: see cron/paper-orchestra-watchdog.md"
