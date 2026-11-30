"""Isolated subprocess runner for participant TeamAgent code."""

import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Tuple

SAFE_FILENAME_RE = re.compile(r"^[a-zA-Z0-9_]+\.py$")

HARNESS_CODE = '''
import builtins
import io
import json
import os
import sys
import traceback
from contextlib import redirect_stdout

# Ensure the temporary agent directory (cwd) is importable even under python -I
sys.path.insert(0, os.getcwd())

BLOCKED_MODULES = {
    "os", "sys", "subprocess", "socket", "pathlib", "shutil",
    "urllib", "http", "ctypes", "multiprocessing", "threading",
    "pickle", "tempfile", "glob", "pty", "fcntl", "signal",
    "importlib", "builtins", "inspect", "gc",
}

_orig_import = builtins.__import__

def _safe_import(name, globals=None, locals=None, fromlist=(), level=0):
    root = name.split(".")[0]
    if root in BLOCKED_MODULES:
        raise ImportError(f"Module '{root}' is blocked in Agent Wars runtime")
    return _orig_import(name, globals, locals, fromlist, level)

# Restrict dangerous builtins while keeping standard Python usable
_safe_builtins = dict(vars(builtins))
for _banned in ("open", "exec", "eval", "compile", "__import__", "input", "breakpoint", "exit", "quit"):
    _safe_builtins.pop(_banned, None)
_safe_builtins["__import__"] = _safe_import
builtins.__dict__.update(_safe_builtins)

def main():
    payload = json.loads(sys.stdin.read())
    obs = payload["observation"]
    stdout_buf = io.StringIO()
    errors = []
    actions = []
    try:
        with redirect_stdout(stdout_buf):
            import agent as user_agent
            if hasattr(user_agent, "TeamAgent"):
                instance = user_agent.TeamAgent()
                if not hasattr(instance, "decide"):
                    raise AttributeError("TeamAgent class must define a decide(self, observation) method")
                actions = instance.decide(obs)
            elif hasattr(user_agent, "decide"):
                actions = user_agent.decide(obs)
            else:
                raise AttributeError("agent.py must define either TeamAgent.decide(self, observation) or decide(observation)")
    except Exception as exc:
        errors.append(f"{type(exc).__name__}: {exc}")
        tb = traceback.format_exc(limit=4)
        errors.append(tb.strip())

    logs = [line for line in stdout_buf.getvalue().splitlines() if line.strip()]
    sys.__stdout__.write(json.dumps({"actions": actions, "logs": logs, "errors": errors}))

if __name__ == "__main__":
    main()
'''


def _sanitize_files(files: Dict[str, str]) -> Dict[str, str]:
    """Accept agent.py and any safe optional participant .py modules."""
    clean: Dict[str, str] = {}
    for name, content in files.items():
        if SAFE_FILENAME_RE.match(name) and isinstance(content, str):
            clean[name] = content
    return clean


def execute_agent(
    files: Dict[str, str],
    observation: Dict[str, Any],
    timeout_seconds: float = 0.75,
) -> Tuple[Any, List[str], List[str]]:
    """Execute participant TeamAgent in an isolated subprocess with timeout."""
    clean_files = _sanitize_files(files)
    if "agent.py" not in clean_files:
        return [], [], ["Missing required 'agent.py' file."]

    with tempfile.TemporaryDirectory(prefix="agy_agent_") as tmpdir:
        tmp_path = Path(tmpdir)
        for fname, code in clean_files.items():
            (tmp_path / fname).write_text(code, encoding="utf-8")
        harness_path = tmp_path / "__harness__.py"
        harness_path.write_text(HARNESS_CODE, encoding="utf-8")

        # Minimal isolated environment: no host secrets, no HOME/USERPROFILE,
        # no site-packages, and PYTHONPATH strictly scoped to tmp_path.
        env = {
            "PYTHONNOUSERSITE": "1",
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONPATH": str(tmp_path),
            "SYSTEMROOT": os.environ.get("SYSTEMROOT", r"C:\Windows"),
        }

        preexec_fn = None
        if os.name == "posix":
            def _limit_resources():
                try:
                    import resource
                    # Cap address space at 256MB and CPU time at 2s on POSIX
                    resource.setrlimit(resource.RLIMIT_AS, (256 * 1024 * 1024, 256 * 1024 * 1024))
                    resource.setrlimit(resource.RLIMIT_CPU, (2, 2))
                except Exception:
                    pass
            preexec_fn = _limit_resources

        try:
            proc = subprocess.run(
                [sys.executable, "-I", str(harness_path)],
                input=json.dumps({"observation": observation}),
                text=True,
                capture_output=True,
                cwd=str(tmp_path),
                env=env,
                timeout=timeout_seconds,
                preexec_fn=preexec_fn,
            )
        except subprocess.TimeoutExpired:
            return [], [], [f"Agent execution timed out after {timeout_seconds:.2f}s."]
        except Exception as exc:
            return [], [], [f"Runtime launch error: {exc}"]

        if proc.returncode != 0 and not proc.stdout.strip():
            stderr = proc.stderr.strip() or f"Process exited with code {proc.returncode}"
            return [], [], [stderr]

        try:
            data = json.loads(proc.stdout.strip())
            return (
                data.get("actions", []),
                data.get("logs", []),
                data.get("errors", []),
            )
        except Exception:
            err = proc.stderr.strip() or proc.stdout.strip() or "Invalid runtime output"
            return [], [], [err]


def validate_agent(files: Dict[str, str]) -> Tuple[bool, List[str]]:
    """Validate syntax and run a smoke test against a minimal observation."""
    clean_files = _sanitize_files(files)
    if "agent.py" not in clean_files:
        return False, ["Missing required 'agent.py' file."]

    errors: List[str] = []
    for fname, code in clean_files.items():
        try:
            compile(code, fname, "exec")
        except SyntaxError as exc:
            errors.append(f"SyntaxError in {fname} line {exc.lineno}: {exc.msg}")
    if errors:
        return False, errors

    sample_obs = {
        "tick": 1,
        "max_ticks": 120,
        "team_id": "blue",
        "friendly_bots": [
            {
                "id": "blue_1",
                "variant": "bot_alpha",
                "position": [2, 4],
                "hp": 100,
                "max_hp": 100,
                "energy": 100,
                "max_energy": 100,
                "alive": True,
                "slowed_ticks": 0,
                "attack_cooldown": 0,
                "astra_available": True,
                "astra_used": None,
                "astra_cooldowns": {"agneyastra": 0, "varunastra": 0},
            },
            {
                "id": "blue_2",
                "variant": "bot_beta",
                "position": [2, 9],
                "hp": 100,
                "max_hp": 100,
                "energy": 100,
                "max_energy": 100,
                "alive": True,
                "slowed_ticks": 0,
                "attack_cooldown": 0,
                "astra_available": True,
                "astra_used": None,
                "astra_cooldowns": {"agneyastra": 0, "varunastra": 0},
            },
        ],
        "visible_enemies": [],
        "active_zones": [],
        "available_astras": [],
        "map": {"id": "open_arena", "width": 20, "height": 14, "obstacles": []},
        "rules": {"base_move_range": 2, "attack_range": 3, "vision_radius": 5},
    }

    actions, _, run_errors = execute_agent(clean_files, sample_obs, timeout_seconds=1.0)
    if run_errors:
        return False, run_errors
    if not isinstance(actions, list):
        return False, [f"decide() must return a list of actions, got {type(actions).__name__}"]
    return True, []
