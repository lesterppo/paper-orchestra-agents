#!/usr/bin/env python3
"""Live-test shortcut: run only PaperOrchestra's OutlineAgent (step 1) with a
real model and write outline.json. Used by `run_po.py outline`.

Args (same names as paper_writing_cli.py):
  --raw_materials_dir DIR (required)
  --latex_template_dir DIR (required)
  --output_dir DIR (required)
  --writer_model_name NAME (default gpt-5-mini)
  --idea_filename NAME (default idea_sparse.md)
  --experimental_log_filename NAME (default experimental_log.md)
  --research_cutoff YYYY-MM (default current month)
"""
import argparse
import os
import sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))

from methods.agents.outline_agent import OutlineAgent  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description="PaperOrchestra outline-only live test")
    ap.add_argument("--raw_materials_dir", required=True)
    ap.add_argument("--latex_template_dir", required=True)
    ap.add_argument("--output_dir", required=True)
    ap.add_argument("--writer_model_name", default="deepseek-flash")
    ap.add_argument("--idea_filename", default="idea_sparse.md")
    ap.add_argument("--experimental_log_filename", default="experimental_log.md")
    ap.add_argument("--research_cutoff", default=None)
    args = ap.parse_args()

    cutoff = args.research_cutoff or datetime.now().strftime("%Y-%m")
    os.makedirs(args.output_dir, exist_ok=True)
    out = os.path.join(args.output_dir, "outline.json")
    agent = OutlineAgent(model_name=args.writer_model_name, cutoff_date=cutoff)
    result = agent.run(
        idea_file=os.path.join(args.raw_materials_dir, args.idea_filename),
        experimental_log_file=os.path.join(
            args.raw_materials_dir, args.experimental_log_filename
        ),
        latex_template_file=os.path.join(args.latex_template_dir, "template.tex"),
        conference_guidelines_file=os.path.join(
            args.latex_template_dir, "guidelines.md"
        ),
        output_filepath=out,
    )
    sections = [s.get("section_title") for s in result.get("section_plan", [])]
    print(f"outline written: {out}")
    print(f"sections ({len(sections)}): {sections}")
    print(f"figure plan items: {len(result.get('visualization_plan', {}).get('figures', []) or [])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
