# PaperOrchestra tools for a Hermes-style agent runner.
#
# Self-contained snippet: splice the three blocks below into your agent's
# runner. It was extracted from ~/workspace/hermes-vm-runner/hermes_run.py
# (2026-11-30) and generalized so /home/hatch/workspace is now the
# WORKSPACE variable defined in Block 1.
#
#   Block 1 — constants:      paste near your other path constants, next
#                              to WORKSPACE / MEMORY_FILE / RUNS_DIR
#                              (hermes_run.py lines ~61-65).
#   Block 2 — tool defs:      paste inside the function that returns the
#                              tool list, after the last existing tool
#                              entry (hermes_run.py lines ~131-155, right
#                              after the "delegate" tool). It uses the
#                              runner's existing t(...) and s(...) helpers
#                              for building tool definitions.
#   Block 3 — execute_tool:   paste inside execute_tool(), before its
#                              final `return f"Error: unknown tool {name}"`
#                              (hermes_run.py lines ~223-335).
#
# Requirements on the runner side:
#   - `subprocess`, `json`, `datetime`, `os`, `pathlib.Path` imported.
#   - An exec timeout shorter than a full run: the tool launches detached
#     (Popen + start_new_session) and returns at once; the agent polls
#     with paper_orchestra_status. Never wait on the run synchronously.
#   - PO_DIR must be a checkout built by setup.sh (run_po.py + .venv).
#     The launcher resolves the model key from DEEPSEEK_API_KEY /
#     OPENAI_API_KEY in the environment (or a Muse surrogate on a Muse
#     VM); the runner never handles a raw key.
#
# LESSON (seen live 2026-11-30, job 20261130-213130): launch with
# PYTHONUNBUFFERED=1. Without it the child's stdout sits in a 4 KB
# block buffer and run.log stays empty for minutes, so
# paper_orchestra_status shows nothing and the agent cannot tell the
# run started. The env is set on the Popen call in Block 3.

# ---------------------------------------------------------------- Block 1
# Constants (paste next to WORKSPACE / MEMORY_FILE / RUNS_DIR).

# PaperOrchestra integration: DeepSeek/OpenAI-backed paper-writing
# pipeline, run via its run_po.py launcher.
WORKSPACE = Path.home() / "workspace"  # <-- ADAPT: your workspace root
PO_DIR = WORKSPACE / "paper-orchestra"
PO_VENV_PY = PO_DIR / ".venv" / "bin" / "python"
PO_RUN = PO_DIR / "run_po.py"
PO_JOBS_DIR = WORKSPACE / "paper-orchestra-jobs"
PO_ROOT = WORKSPACE

# ---------------------------------------------------------------- Block 2
# Tool definitions (paste into the tool-list function, after "delegate").

        t("paper_orchestra", "Write a research paper with PaperOrchestra "
           "(Google multi-agent pipeline: outline, literature review, "
           "section writing, refinement) from raw materials. LAUNCHES the "
           "run detached and returns a job id at once — a full run takes "
           "tens of minutes, so NEVER wait on it; poll with "
           "paper_orchestra_status. Raw materials dir must contain "
           "idea_sparse.md + experimental_log.md. Output is LaTeX + "
           "final_paper.pdf in output_dir. Model must be a DeepSeek or "
           "OpenAI model (default deepseek-flash); Gemini is unavailable. "
           "Pass plotting=true to generate figures with the matplotlib "
           "plotting agent (charts drawn from the numbers in the raw "
           "materials; no invented data).",
          {"raw_materials_dir": s("dir with idea_sparse.md + experimental_log.md, under the workspace root"),
           "template": s("cvpr2025 or iclr2025, or a template dir path under the workspace root"),
           "output_dir": s("output dir under the workspace root"),
           "model": s("DeepSeek or OpenAI model, default deepseek-flash"),
           "mode": s("full (default) or outline — outline runs step 1 only, fast"),
           "plotting": s("true to generate figures with the matplotlib plotting agent, default false")},
          ["raw_materials_dir", "output_dir"]),
        t("paper_orchestra_status", "Check a PaperOrchestra job started by "
           "paper_orchestra: last log lines, whether outline.json / "
           "final_paper.pdf exist yet, and whether the process is still "
           "running.",
          {"job_id": s("job id returned by paper_orchestra"),
           "output_dir": s("same output_dir passed to paper_orchestra")},
          ["job_id", "output_dir"]),

# ---------------------------------------------------------------- Block 3
# execute_tool branches (paste inside execute_tool(), before the final
# `return f"Error: unknown tool {name}"`).

    if name == "paper_orchestra":
        # PaperOrchestra launch. Runs detached: a full run takes tens of
        # minutes, past any agent exec timeout.
        raw = (args.get("raw_materials_dir") or "").strip()
        out = (args.get("output_dir") or "").strip()
        template = (args.get("template") or "cvpr2025").strip()
        model = (args.get("model") or "deepseek-flash").strip()
        mode = (args.get("mode") or "full").strip().lower()
        if not raw or not out:
            return "Error: raw_materials_dir and output_dir are required."
        if mode not in ("full", "outline"):
            return "Error: mode must be 'full' or 'outline'."
        try:
            raw_p, out_p = Path(raw).expanduser().resolve(), Path(out).expanduser().resolve()
        except Exception as e:
            return f"Error: bad path: {e}"
        if not (PO_ROOT in raw_p.parents and PO_ROOT in out_p.parents):
            return f"Error: raw_materials_dir and output_dir must be under {PO_ROOT}."
        if not raw_p.is_dir():
            return f"Error: raw materials dir not found: {raw}"
        if not (raw_p / "idea_sparse.md").exists() or not (raw_p / "experimental_log.md").exists():
            return ("Error: raw materials dir must contain idea_sparse.md and "
                    "experimental_log.md.")
        if template in ("cvpr2025", "iclr2025"):
            template_dir = PO_DIR / "templates" / template
        else:
            try:
                template_dir = Path(template).expanduser().resolve()
            except Exception as e:
                return f"Error: bad template path: {e}"
            if PO_ROOT not in template_dir.parents or not template_dir.is_dir():
                return "Error: template must be cvpr2025, iclr2025, or a dir under the workspace root."
        if not PO_RUN.exists() or not PO_VENV_PY.exists():
            return "Error: PaperOrchestra install missing (run_po.py / .venv not found)."
        job_id = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
        job_dir = PO_JOBS_DIR / job_id
        job_dir.mkdir(parents=True, exist_ok=True)
        log_path = job_dir / "run.log"
        cutoff = datetime.datetime.now().strftime("%Y-%m")
        cmd = [str(PO_VENV_PY), str(PO_RUN)]
        if mode == "outline":
            cmd.append("outline")
        cmd += ["--raw_materials_dir", str(raw_p),
                "--latex_template_dir", str(template_dir),
                "--output_dir", str(out_p),
                "--writer_model_name", model,
                "--reflection_model_name", model,
                "--research_cutoff", cutoff,
                "--resume"]  # Patch 14 (2026-12-01): resume is a no-op on a
        # fresh dir and lets a relaunch of the same dir pick up where a
        # killed run stopped.
        # Patch 13 (2026-12-01): matplotlib plotting for DeepSeek/OpenAI.
        plotting = (args.get("plotting") or "false").strip().lower() in ("true", "1", "yes")
        if plotting and mode == "full":
            cmd += ["--use_plotting", "true", "--plotting_model_name", model]
        try:
            with open(log_path, "wb") as lf:
                proc = subprocess.Popen(
                    cmd, stdout=lf, stderr=subprocess.STDOUT,
                    cwd=str(PO_DIR), start_new_session=True,
                    # Unbuffered: without this the child's stdout sits in a
                    # 4KB block buffer and run.log stays empty for minutes,
                    # so paper_orchestra_status shows nothing (seen live
                    # 2026-11-30 on job 20261130-213130).
                    env={**os.environ, "PYTHONUNBUFFERED": "1"})
            (job_dir / "job.json").write_text(json.dumps(
                {"job_id": job_id, "pid": proc.pid, "mode": mode, "model": model,
                 "raw_materials_dir": str(raw_p), "template": str(template_dir),
                 "output_dir": str(out_p), "log": str(log_path)}))
        except Exception as e:
            return f"Error: failed to launch PaperOrchestra: {e}"
        return (f"PaperOrchestra job {job_id} started ({mode}, model {model}, "
                f"pid {proc.pid}). Log: {log_path}. Output: {out_p}. Poll with "
                f"paper_orchestra_status job_id={job_id} output_dir={out_p}. "
                f"A full run takes tens of minutes; do not wait on it.")
    if name == "paper_orchestra_status":
        job_id = (args.get("job_id") or "").strip()
        out = (args.get("output_dir") or "").strip()
        if not job_id or not out:
            return "Error: job_id and output_dir are required."
        job_dir = PO_JOBS_DIR / job_id
        log_path = job_dir / "run.log"
        lines = []
        if log_path.exists():
            try:
                lines = log_path.read_text(errors="replace").splitlines()[-25:]
            except Exception as e:
                lines = [f"(could not read log: {e})"]
        else:
            lines = ["(no log yet)"]
        pid, running = None, None
        job_file = job_dir / "job.json"
        if job_file.exists():
            try:
                pid = json.loads(job_file.read_text()).get("pid")
            except Exception:
                pid = None
        if pid:
            try:
                os.kill(pid, 0)
                running = True
            except Exception:
                running = False
        out_p = Path(out).expanduser()
        pdf = (out_p / "final_paper.pdf").exists()
        outline = (out_p / "outline.json").exists()
        state = ("DONE — final_paper.pdf exists" if pdf else
                 "RUNNING" if running else
                 "NOT RUNNING (check log tail for a failure)" if lines else "UNKNOWN")
        return (f"job {job_id}: {state} | outline.json: {outline} | "
                f"final_paper.pdf: {pdf}\n--- log tail ---\n" + "\n".join(lines))
