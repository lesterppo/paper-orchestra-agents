#!/usr/bin/env python3
"""Patch 9 resume tests — mocked agents, no API calls, no LaTeX.

Scenarios:
  A fresh resume=False            -> all 4 agents called, PDF produced
  B resume=True, final exists     -> zero agents called, returns True
  C resume=True, outline+lit+draft done, refined missing -> only Refine called
  D resume=True, outline ok, lit incomplete -> Outline skipped, Lit+Section+Refine called
  E resume=True, corrupt outline.json -> Outline re-run
  F resume=False on completed dir -> all 4 called again (old behaviour)
Run: .venv/bin/python test_resume_patch9.py
"""
import json
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import methods.paper_writer as pw

CALLS = []


class FakeOutline:
    def __init__(self, *a, **k):
        pass

    def run(self, idea_file, experimental_log_file, latex_template_file,
            conference_guidelines_file, output_filepath):
        CALLS.append("outline")
        with open(output_filepath, "w") as f:
            json.dump({"title": "t", "sections": []}, f)


class FakeLit:
    def __init__(self, *a, **k):
        self.output_dir = k.get("output_dir")

    def run(self, outline_path, cutoff_date=None):
        CALLS.append("lit")
        os.makedirs(self.output_dir, exist_ok=True)
        with open(os.path.join(self.output_dir, "outline_v1.json"), "w") as f:
            json.dump({"title": "t", "sections": []}, f)
        with open(os.path.join(self.output_dir, "updated_template.tex"), "w") as f:
            f.write("\\documentclass{article}\n\\begin{document}\nhello\n\\end{document}\n" * 20)
        with open(os.path.join(self.output_dir, "references.bib"), "w") as f:
            f.write("@article{x, title={y}}\n")
        with open(os.path.join(self.output_dir, "citation_map.json"), "w") as f:
            json.dump({"x": {}}, f)


class FakeSection:
    def __init__(self, *a, **k):
        pass

    def run(self, output_path):
        CALLS.append("section")
        with open(output_path, "w") as f:
            f.write("\\documentclass{article}\n\\begin{document}\n" + "body\n" * 200 + "\\end{document}\n")


class FakeRefine:
    def __init__(self, *a, **k):
        self.work_dir = k.get("work_dir")

    def run(self, texfile_path):
        CALLS.append("refine")
        out = os.path.join(self.work_dir, "final_refined_paper.pdf")
        with open(out, "wb") as f:
            f.write(b"%PDF-1.4 fake\n" + b"x" * 2000)
        return out


pw.OutlineAgent = FakeOutline
pw.HybridLiteratureAgent = FakeLit
pw.SectionWritingAgent = FakeSection
pw.ContentRefinementAgent = FakeRefine


def setup_base(root):
    base = os.path.join(root, "out")
    raw = os.path.join(base, "raw_materials")
    os.makedirs(raw, exist_ok=True)
    open(os.path.join(raw, "idea_sparse.md"), "w").write("# idea\n")
    open(os.path.join(raw, "experimental_log.md"), "w").write("# log\n")
    tmpl = os.path.join(root, "tmpl")
    os.makedirs(tmpl, exist_ok=True)
    open(os.path.join(tmpl, "template.tex"), "w").write(
        "\\documentclass{article}\n\\begin{document}\n\\end{document}\n")
    open(os.path.join(tmpl, "guidelines.md"), "w").write("# guidelines\n")
    return base, tmpl


def check(name, got, want):
    ok = got == want
    print(f"{'PASS' if ok else 'FAIL'} {name}: calls={got} want={want}")
    return ok


def main():
    all_ok = True
    root = tempfile.mkdtemp(prefix="po-resume-test-")
    base, tmpl = setup_base(root)

    # A: fresh
    CALLS.clear()
    assert pw.write_single_paper(base, tmpl, idea_filename="idea_sparse.md", resume=False) is True
    all_ok &= check("A fresh", list(CALLS), ["outline", "lit", "section", "refine"])
    assert os.path.exists(os.path.join(base, "final_paper.pdf"))

    # B: resume, final exists -> no calls
    CALLS.clear()
    assert pw.write_single_paper(base, tmpl, idea_filename="idea_sparse.md", resume=True) is True
    all_ok &= check("B resume done", list(CALLS), [])

    # C: resume, final + refined removed, outline/lit/draft kept -> only refine
    os.remove(os.path.join(base, "final_paper.pdf"))
    refined = os.path.join(base, "content_refinement_workdir", "final_refined_paper.pdf")
    if os.path.exists(refined):
        os.remove(refined)
    CALLS.clear()
    assert pw.write_single_paper(base, tmpl, idea_filename="idea_sparse.md", resume=True) is True
    all_ok &= check("C resume draft-done", list(CALLS), ["refine"])

    # D: resume, lit incomplete (keep only outline_v1.json), draft removed
    os.remove(os.path.join(base, "final_paper.pdf"))
    if os.path.exists(refined):
        os.remove(refined)
    litdir = os.path.join(base, "literature_agent_output")
    for fn in ("updated_template.tex", "references.bib", "citation_map.json"):
        p = os.path.join(litdir, fn)
        if os.path.exists(p):
            os.remove(p)
    draft = os.path.join(base, "latex_writeup", "raw_draft_paper.tex")
    if os.path.exists(draft):
        os.remove(draft)
    CALLS.clear()
    assert pw.write_single_paper(base, tmpl, idea_filename="idea_sparse.md", resume=True) is True
    all_ok &= check("D resume lit-incomplete", list(CALLS), ["lit", "section", "refine"])

    # E: resume, corrupt outline.json -> outline re-run (lit still complete
    # after D, draft complete, so only outline + refine)
    os.remove(os.path.join(base, "final_paper.pdf"))
    if os.path.exists(refined):
        os.remove(refined)
    with open(os.path.join(base, "outline.json"), "w") as f:
        f.write("{not json")
    # outline_v1 copy in step 2 would overwrite the corrupt outline.json
    # with the good v1 — so to test outline re-run, also break lit:
    for fn in ("updated_template.tex", "references.bib", "citation_map.json", "outline_v1.json"):
        p = os.path.join(litdir, fn)
        if os.path.exists(p):
            os.remove(p)
    if os.path.exists(draft):
        os.remove(draft)
    CALLS.clear()
    assert pw.write_single_paper(base, tmpl, idea_filename="idea_sparse.md", resume=True) is True
    all_ok &= check("E resume corrupt outline", list(CALLS),
                    ["outline", "lit", "section", "refine"])

    # F: resume=False on completed dir -> everything re-runs
    CALLS.clear()
    assert pw.write_single_paper(base, tmpl, idea_filename="idea_sparse.md", resume=False) is True
    all_ok &= check("F no-resume reruns all", list(CALLS),
                    ["outline", "lit", "section", "refine"])

    shutil.rmtree(root, ignore_errors=True)
    print("ALL PASS" if all_ok else "SOME FAILED")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
