#!/bin/sh
# PaperOrchestra launcher — thin shell wrapper around run_po.py.
# Usage: ./run_po.sh check | outline ... | <paper_writing_cli.py args...>
exec "$(dirname "$0")/.venv/bin/python" "$(dirname "$0")/run_po.py" "$@"
