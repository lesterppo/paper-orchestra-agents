#!/usr/bin/env python3
"""Offline tests for Patch 13 (matplotlib plotting agent) — NO API calls.

The LLM is mocked: ``methods.agents.matplotlib_plotting_agent.
call_llm_with_contents`` is replaced with a stub that returns a fixed
valid matplotlib script (bar chart of the PSVD AUROC values, which ARE
in the fixture) for code prompts and a fixed caption for caption
prompts. The agent runs against the PSVD outline (the live run's
``test_output_psvd_muse/outline.json`` when present, else the bundled
``tests/fixtures/psvd_outline.json`` — the same 7-figure plan) and the
PSVD materials (``test_materials_psvd/`` when present, else the bundled
``tests/fixtures/psvd_materials/``), writing into a temp dir. The
matplotlib subprocess, PNG verification, fix rounds and the SKIP
protocol are all exercised for real — only the LLM is fake.

Scenarios:
  A agent on the real PSVD plan: 6/7 PNGs render and open with PIL;
    ``plotting_results.json`` is valid JSON with image_path + caption;
    no image bytes inside the JSON.
  B SKIP: the mock answers SKIP for the subgroup forest figure (its
    numbers are not tabulated in the materials) — no PNG is produced
    for it and its result entry carries skipped=True, no image_path.
  C fix round: the mock returns a broken script on the first code call
    for the ablation figure and a valid one on the fix round — the PNG
    still lands, and both script tries are kept under .scripts/.
  D writer helper: ``_write_figures_info_from_results`` copies only
    entries with a real image_path into latex_writeup/figures and
    writes info.json as [{"name", "caption"}]; skipped/missing entries
    are dropped; re-running is idempotent.
  E blocklist: forbidden constructs are detected, clean code passes.

Run: .venv/bin/python tests/test_matplotlib_plotting.py
"""
import json
import os
import re
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.realpath(__file__))))

from PIL import Image  # noqa: E402

import methods.agents.matplotlib_plotting_agent as mpa  # noqa: E402
import methods.paper_writer as pw  # noqa: E402

HERE = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
# Prefer the live run's outline/materials when present (the original
# test setup); fall back to the bundled fixtures so the test is
# self-contained in a fresh checkout (the repo ships no live-run
# output dirs, and setup.sh leaves the fixtures in the repo tree).
_LIVE_OUTLINE = os.path.join(HERE, "test_output_psvd_muse", "outline.json")
OUTLINE = _LIVE_OUTLINE if os.path.exists(_LIVE_OUTLINE) else os.path.join(
    HERE, "tests", "fixtures", "psvd_outline.json")
_LIVE_MATERIALS = os.path.join(HERE, "test_materials_psvd")
MATERIALS = _LIVE_MATERIALS if os.path.isdir(_LIVE_MATERIALS) else os.path.join(
    HERE, "tests", "fixtures", "psvd_materials")

# Fixed valid script (AUROC values are verbatim from the PSVD fixture:
# SPLEN-PSVD 0.89, SSM 0.81, LSM 0.62, FIB-4 0.58). {path} is filled
# from the prompt's "Save the PNG to exactly this path:" line.
VALID_SCRIPT = '''import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

labels = ["SPLEN-PSVD", "SSM", "LSM", "FIB-4"]
values = [0.89, 0.81, 0.62, 0.58]
fig, ax = plt.subplots(figsize=(10, 5.6))
ax.barh(labels, values, color="#4472C4")
ax.set_xlim(0, 1.0)
ax.set_xlabel("AUROC")
ax.set_title("Primary AUROC comparison")
for i, v in enumerate(values):
    ax.text(v + 0.02, i, f"{v:.2f}", va="center")
plt.savefig(r"{path}", dpi=150, bbox_inches="tight")
'''

BROKEN_SCRIPT = '''```python
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
plt.bar(
```'''

_code_calls = {}


def _figure_title(prompt):
    m = re.search(r'figure "([^"]+)"', prompt)
    if m:
        return m.group(1)
    m = re.search(r"^Figure: (.+)$", prompt, re.MULTILINE)
    return m.group(1).strip() if m else "?"


def _mock_call_llm(contents, model_name, **kwargs):
    prompt = contents[0] if contents else ""
    assert model_name == "deepseek-flash", f"unexpected model: {model_name}"
    if "figure caption" in prompt:
        title = _figure_title(prompt)
        text = f"Mock caption for {title}."
        return {"parsed_response": text, "raw_response": text}
    # Code prompt (initial or fix round).
    title = _figure_title(prompt)
    if "Subgroup" in title:
        # Simulated LLM verdict: the subgroup AUROCs are not tabulated
        # in the raw materials, so the figure must be skipped, not
        # plotted from invented numbers.
        text = "SKIP: subgroup AUROCs are not tabulated in the raw materials"
        return {"parsed_response": text, "raw_response": text}
    n = _code_calls.get(title, 0)
    _code_calls[title] = n + 1
    if "Ablation" in title and n == 0:
        # First attempt returns a broken script; the fix round must
        # recover it (scenario C).
        return {"parsed_response": BROKEN_SCRIPT, "raw_response": BROKEN_SCRIPT}
    m = re.search(r"Save the PNG to exactly this path: (\S+)", prompt)
    assert m, "mock could not find the output path in the code prompt"
    out_path = m.group(1).rstrip(".")
    # NOTE: .replace, not .format — the script contains f-string braces
    # ({v:.2f}) that .format would try to interpolate.
    code = "```python\n" + VALID_SCRIPT.replace("{path}", out_path) + "\n```"
    return {"parsed_response": code, "raw_response": code}


def _check_png(path):
    assert os.path.isfile(path), f"missing PNG: {path}"
    assert os.path.getsize(path) > 1024, f"PNG too small: {path}"
    with Image.open(path) as img:
        img.verify()


def test_agent_on_psvd_plan():
    print("== A/B/C: agent on the real PSVD outline (mocked LLM) ==")
    mpa.call_llm_with_contents = _mock_call_llm
    tmp = tempfile.mkdtemp(prefix="po_plot_test_")
    out_json = os.path.join(tmp, "plotting_results.json")
    agent = mpa.MatplotlibPlottingAgent(
        model_name="deepseek-flash", max_critic_rounds=3
    )
    results = agent.run(
        outline_json_path=OUTLINE,
        raw_materials_dir=MATERIALS,
        output_filepath=out_json,
    )
    assert len(results) == 7, f"expected 7 results, got {len(results)}"
    with open(out_json, "r", encoding="utf-8") as f:
        on_disk = json.load(f)
    assert on_disk == results, "plotting_results.json does not match returned results"
    assert "base64" not in json.dumps(on_disk), "image bytes leaked into results JSON"
    by_id = {r["figure_id"]: r for r in results}
    rendered = [r for r in results if r.get("image_path")]
    assert len(rendered) == 6, f"expected 6 rendered, got {len(rendered)}"
    for r in rendered:
        assert r.get("caption"), f"empty caption for {r['figure_id']}"
        _check_png(os.path.join(tmp, r["image_path"]))
    # B: subgroup forest skipped, no image anywhere.
    sub = by_id["fig_subgroup_sensitivity_forest"]
    assert sub.get("skipped") is True, "subgroup figure was not skipped"
    assert "image_path" not in sub, "skipped figure must not carry image_path"
    assert not os.path.exists(
        os.path.join(tmp, "figures", "fig_subgroup_sensitivity_forest.png")
    ), "skipped figure produced a PNG"
    assert "not tabulated" in sub.get("skip_reason", ""), "skip reason not recorded"
    # C: ablation figure recovered on the fix round; both tries kept.
    abl = by_id["fig_ablation_component_auroc"]
    assert abl.get("image_path"), "ablation figure has no image after fix round"
    scripts = os.path.join(tmp, "figures", ".scripts")
    assert os.path.isfile(
        os.path.join(scripts, "fig_ablation_component_auroc_try0.py")
    ), "try0 script missing"
    assert os.path.isfile(
        os.path.join(scripts, "fig_ablation_component_auroc_try1.py")
    ), "try1 (fix round) script missing"
    print("   PASS: 6/7 rendered, 1 skipped, fix round recovered, JSON clean")


def test_writer_helper():
    print("== D: _write_figures_info_from_results ==")
    tmp = tempfile.mkdtemp(prefix="po_plot_writer_")
    base_figs = os.path.join(tmp, "figures")
    os.makedirs(base_figs)
    png = os.path.join(base_figs, "fig_a.png")
    with Image.new("RGB", (10, 10), "white") as img:
        img.save(png)
    figs_dir = os.path.join(tmp, "latex_writeup", "figures")
    results = [
        {"figure_id": "fig_a", "image_path": "figures/fig_a.png",
         "caption": "Caption A."},
        {"figure_id": "fig_b", "skipped": True,
         "skip_reason": "data missing"},  # no image_path
        {"figure_id": "fig_c", "image_path": "figures/fig_c.png",
         "caption": "Caption C."},  # image file does not exist
    ]
    info = pw._write_figures_info_from_results(tmp, figs_dir, results)
    assert info == [{"name": "fig_a.png", "caption": "Caption A."}], f"info wrong: {info}"
    with open(os.path.join(figs_dir, "info.json"), "r", encoding="utf-8") as f:
        assert json.load(f) == info
    assert os.path.isfile(os.path.join(figs_dir, "fig_a.png")), "PNG not copied"
    info2 = pw._write_figures_info_from_results(tmp, figs_dir, results)
    assert info2 == info, "helper is not idempotent"
    print("   PASS: only the real image listed, copy + info.json idempotent")


def test_blocklist():
    print("== E: code blocklist ==")
    assert mpa._check_code_blocklist("import subprocess\nx=1") == "subprocess"
    assert mpa._check_code_blocklist("os.system('ls')") == "os.system"
    assert mpa._check_code_blocklist("import urllib.request") == "urllib"
    assert mpa._check_code_blocklist("eval('1+1')") == "eval("
    assert mpa._check_code_blocklist(VALID_SCRIPT) is None
    print("   PASS: forbidden constructs caught, clean code passes")


def main():
    test_agent_on_psvd_plan()
    test_writer_helper()
    test_blocklist()
    print("ALL PLOTTING TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
