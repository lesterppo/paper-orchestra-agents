#!/usr/bin/env python3
"""PaperOrchestra launcher (generic, agent-facing).

Why this wrapper exists: PaperOrchestra reads its model key from the
environment (OPENAI_API_KEY / GEMINI_API_KEY in a .env file). This launcher
resolves the key for exactly the backends the requested models need and
exports it for the child process only. It never prints a key and never
writes one to a file.

Credentials, in priority order, per backend:
  1. Environment: DEEPSEEK_API_KEY for deepseek* models,
     OPENAI_API_KEY for gpt/o1/o3 models. Export them before running.
  2. Muse secure-vault surrogates: if the Muse helper exists at
     /opt/muse/skills/custom-connector-setup/bin/dynamic_credentials.py,
     the launcher fetches a surrogate key for connector
     ``custom.deepseek`` / ``custom.openai`` instead. This is the
     option used on the original Muse VM; on any other machine the
     environment keys above are the way in.
  3. Otherwise the run fails with a clear message telling you which
     variable to export. No other credential source is consulted.

Backends (default is DeepSeek):
- DeepSeek (default): models deepseek-flash / deepseek-v4-pro,
  base_url https://api.deepseek.com (OpenAI-compatible API).
- OpenAI: gpt/o1/o3 models, api.openai.com.

Gemini is NOT supported by this integration: no Gemini backend is wired
in, and the upstream plotting agent (PaperBanana) is Gemini-only, so this
launcher rejects Gemini model names with a clear error instead of failing
deep inside a run. Plotting (--use_plotting) works for DeepSeek/OpenAI
models via the matplotlib plotting agent (Patch 13): the LLM writes a
matplotlib script per figure, it is executed locally, and the PNG is
verified with PIL. --use_plotting with a Gemini plotting model is
rejected.

Usage:
  python3 run_po.py check
      Verify the venv, the configured backends, and the TeX toolchain.
  python3 run_po.py --raw_materials_dir DIR --latex_template_dir DIR \
      --output_dir DIR [--writer_model_name deepseek-flash] \
      [--reflection_model_name deepseek-flash] [--research_cutoff 2026-11]
      Run paper_writing_cli.py; all other CLI flags pass through unchanged.
      Add --resume to skip phases whose outputs already exist in
      --output_dir (Patch 9: survives VM replacement; see PATCHES.md).
  python3 run_po.py outline --raw_materials_dir DIR \
      --latex_template_dir DIR --output_dir DIR [--writer_model_name ...]
      Live-test shortcut: outline agent only, writes outline.json.
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
VENV_PY = os.path.join(HERE, ".venv", "bin", "python")
CLI = os.path.join(HERE, "paper_writing_cli.py")
DEFAULT_MODEL = "deepseek-flash"

# Muse secure-vault helper (optional; env keys take priority).
MUSE_HELPER = "/opt/muse/skills/custom-connector-setup/bin/dynamic_credentials.py"


def _is_deepseek_model(name: str) -> bool:
    return "deepseek" in (name or "").lower()


def _is_openai_model(name: str) -> bool:
    name = (name or "").lower()
    return "gpt" in name or "o1" in name or "o3" in name


def _is_supported_model(name: str) -> bool:
    return _is_deepseek_model(name) or _is_openai_model(name)


def _requested_models(args) -> list:
    models = []
    for flag in ("--writer_model_name", "--reflection_model_name",
                 "--plotting_model_name", "--image_model_name"):
        if flag in args:
            models.append(args[args.index(flag) + 1])
    return models or [DEFAULT_MODEL]


def _tex_bin_dir() -> str | None:
    """Home-dir TeX Live (TinyTeX) bin, if installed (Patch 10).

    A system texlive in /usr does not survive VM replacement on
    ephemeral VMs, so a compile can fail with 'pdflatex: No such file or
    directory' after the VM is recycled. TinyTeX lives in ~/.TinyTeX
    (home persists) and is prepended to PATH for the child.
    """
    d = os.path.join(os.path.expanduser("~"), ".TinyTeX", "bin",
                     "x86_64-linux")
    return d if os.path.isfile(os.path.join(d, "pdflatex")) else None


def _muse_surrogate(connector: str) -> str | None:
    """Fetch a Muse surrogate key, or None if the helper is absent."""
    helper_dir = os.path.dirname(MUSE_HELPER)
    if not os.path.isfile(MUSE_HELPER):
        return None
    if helper_dir not in sys.path:
        sys.path.insert(0, helper_dir)
    from dynamic_credentials import dynamic_credential_entry  # noqa: E402
    return dynamic_credential_entry(connector)["surrogate"]


def _resolve_key(label: str, connector: str, env_var: str) -> str:
    """Resolve one backend key: env var first, Muse surrogate second.

    Raises SystemExit with a clear message when neither is available.
    The key value is never printed.
    """
    key = os.environ.get(env_var)
    if key:
        return key
    key = _muse_surrogate(connector)
    if key:
        return key
    print(
        f"ERROR: no {label} credential configured.\n"
        f"  Export {env_var}=<your key> before running, or run on a Muse\n"
        f"  VM where the {connector} connector is connected (the launcher\n"
        f"  then fetches its surrogate automatically)."
    )
    raise SystemExit(2)


def model_env(args) -> dict:
    """Env for the child: keys for exactly the backends requested."""
    models = _requested_models(args)
    env = dict(os.environ)
    env.pop("GEMINI_API_KEY", None)
    tex = _tex_bin_dir()
    if tex:
        env["PATH"] = tex + os.pathsep + env.get("PATH", "")
    if any(_is_deepseek_model(m) for m in models):
        env["DEEPSEEK_API_KEY"] = _resolve_key(
            "DeepSeek", "custom.deepseek", "DEEPSEEK_API_KEY")
    if any(_is_openai_model(m) for m in models):
        env["OPENAI_API_KEY"] = _resolve_key(
            "OpenAI", "custom.openai", "OPENAI_API_KEY")
    return env


def check() -> int:
    import json
    import urllib.request

    if not os.path.exists(VENV_PY):
        print("MISSING venv: run ./setup.sh first (see README.md).")
        return 1
    r = subprocess.run(
        [VENV_PY, "-c", "import openai, google.genai, fitz; print('venv imports ok')"],
        capture_output=True, text=True,
    )
    print(r.stdout.strip() or r.stderr.strip())
    if r.returncode != 0:
        return r.returncode
    any_backend = False
    for label, connector, host, key_env in (
        ("DeepSeek", "custom.deepseek", "api.deepseek.com", "DEEPSEEK_API_KEY"),
        ("OpenAI", "custom.openai", "api.openai.com", "OPENAI_API_KEY"),
    ):
        key = os.environ.get(key_env)
        source = f"env {key_env}" if key else None
        if not key:
            key = _muse_surrogate(connector)
            source = f"Muse surrogate ({connector})" if key else None
        if not key:
            print(f"{label}: NOT CONFIGURED — export {key_env} (or connect "
                  f"{connector} on a Muse VM).")
            continue
        any_backend = True
        try:
            req = urllib.request.Request(
                f"https://{host}/v1/models" if "openai" in host else f"https://{host}/models",
                headers={"Authorization": "Bearer " + key},
            )
            with urllib.request.urlopen(req, timeout=30) as resp:
                models = [m["id"] for m in json.load(resp).get("data", [])]
            print(f"{label} models visible via {source}: {len(models)}: {models}")
        except Exception as e:  # noqa: BLE001 - report, don't crash the check
            print(f"{label} check FAILED ({source}): {e}")
    print(f"default model {DEFAULT_MODEL} (DeepSeek V4.1 Flash)")
    tex = _tex_bin_dir()
    if tex:
        print(f"TeX (TinyTeX, survives VM replacement): {tex}")
    else:
        print("TeX: NO pdflatex in ~/.TinyTeX — compiles will fail; "
              "install TinyTeX (./setup.sh --with-tinytex or see README.md).")
    if not any_backend:
        print("No backend configured — export DEEPSEEK_API_KEY and/or "
              "OPENAI_API_KEY before running.")
        return 1
    return 0


def _reject_unsupported_models(args) -> int:
    for flag in ("--writer_model_name", "--reflection_model_name",
                 "--plotting_model_name", "--image_model_name"):
        if flag in args:
            val = args[args.index(flag) + 1]
            if not _is_supported_model(val):
                print(
                    f"ERROR: {flag}={val} is not a supported model here. "
                    "Gemini is not wired into this integration (no Gemini "
                    "backend; the plotting agent is Gemini-only). Use a "
                    "DeepSeek model (deepseek-flash, deepseek-v4-pro) or "
                    "an OpenAI model (e.g. gpt-5-mini)."
                )
                return 2
    if "--use_plotting" in args:
        val = args[args.index("--use_plotting") + 1].lower()
        if val in ("true", "1", "yes"):
            # Patch 13: plotting is allowed when every requested model
            # is DeepSeek/OpenAI (matplotlib agent). A Gemini model
            # anywhere in the request is already rejected by the loop
            # above; re-check explicitly so the error names plotting.
            for m in _requested_models(args):
                if not _is_supported_model(m):
                    print(
                        "ERROR: --use_plotting true needs DeepSeek/OpenAI "
                        f"models; {m} is a Gemini model and the Gemini "
                        "plotting agent (PaperBanana) is not supported by "
                        "this integration. Use deepseek-flash (default) or "
                        "an OpenAI model for "
                        "--writer/--reflection/--plotting_model_name."
                    )
                    return 2
    return 0


def main(argv) -> int:
    if argv and argv[0] == "check":
        return check()
    if argv and argv[0] == "outline":
        args = list(argv[1:])
        err = _reject_unsupported_models(args)
        if err:
            return err
        env = model_env(args)
        script = os.path.join(HERE, "live_test_outline.py")
        return subprocess.run([VENV_PY, script] + args, env=env).returncode
    err = _reject_unsupported_models(argv)
    if err:
        return err
    args = list(argv)
    for flag in ("--writer_model_name", "--reflection_model_name"):
        if flag not in args:
            args += [flag, DEFAULT_MODEL]
    # Patch 13: --use_plotting defaults the plotting model to the
    # writer model (deepseek-flash unless --writer_model_name says
    # otherwise) so callers need not repeat the flag.
    if "--use_plotting" in args:
        val = args[args.index("--use_plotting") + 1].lower()
        if val in ("true", "1", "yes") and "--plotting_model_name" not in args:
            writer = (
                args[args.index("--writer_model_name") + 1]
                if "--writer_model_name" in args
                else DEFAULT_MODEL
            )
            args += ["--plotting_model_name", writer]
    env = model_env(args)
    return subprocess.run([VENV_PY, CLI] + args, env=env).returncode


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
