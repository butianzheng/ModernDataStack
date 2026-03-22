"""dbt 工具函数：命令发现、执行与环境检查"""
import os
import shlex
import shutil
import site
import subprocess
import sys

from ops.config_loader import get_project_root

PROJECT_ROOT = get_project_root()
DBT_PROJECT_DIR = os.path.join(PROJECT_ROOT, "dbt_project")
PROFILES_DIR = os.path.join(DBT_PROJECT_DIR, "profiles")
PROFILES_FILE = os.path.join(PROFILES_DIR, "profiles.yml")
PACKAGES_FILE = os.path.join(DBT_PROJECT_DIR, "packages.yml")
TARGET_DIR = os.path.join(DBT_PROJECT_DIR, "target")
DOC_ARTIFACTS = {
    "manifest": "manifest.json",
    "catalog": "catalog.json",
    "index": "index.html",
}


def _candidate_dbt_commands():
    candidates = []

    env_cmd = os.getenv("DBT_COMMAND", "").strip()
    if env_cmd:
        try:
            candidates.append(("env:DBT_COMMAND", shlex.split(env_cmd)))
        except ValueError:
            pass

    if os.name == "nt":
        local_paths = [
            os.path.join(PROJECT_ROOT, ".venv", "Scripts", "dbt.exe"),
            os.path.join(PROJECT_ROOT, "venv", "Scripts", "dbt.exe"),
            os.path.join(site.USER_BASE, "Python", f"{sys.version_info.major}{sys.version_info.minor}", "Scripts", "dbt.exe"),
        ]
    else:
        local_paths = [
            os.path.join(PROJECT_ROOT, ".venv", "bin", "dbt"),
            os.path.join(PROJECT_ROOT, "venv", "bin", "dbt"),
            os.path.join(site.USER_BASE, "bin", "dbt"),
        ]

    for path in local_paths:
        if os.path.isfile(path):
            candidates.append((f"path:{path}", [path]))

    path_dbt = shutil.which("dbt")
    if path_dbt:
        candidates.append(("PATH", [path_dbt]))
    else:
        candidates.append(("PATH", ["dbt"]))

    candidates.append(("python_module", [sys.executable, "-m", "dbt.cli.main"]))

    seen = set()
    unique_candidates = []
    for source, command in candidates:
        key = tuple(command)
        if key in seen:
            continue
        seen.add(key)
        unique_candidates.append((source, command))
    return unique_candidates


def resolve_dbt_command():
    """返回第一个可用的 dbt 命令"""
    last_error = "未找到可用的 dbt 命令"
    tried = []

    for source, command in _candidate_dbt_commands():
        tried.append(" ".join(command))
        try:
            result = subprocess.run(
                command + ["--version"],
                capture_output=True,
                text=True,
                cwd=DBT_PROJECT_DIR,
                timeout=20,
            )
        except FileNotFoundError as exc:
            last_error = str(exc)
            continue
        except subprocess.TimeoutExpired:
            last_error = f"{source} 执行 dbt --version 超时"
            continue

        output = (result.stdout + result.stderr).strip()
        if result.returncode == 0:
            return {
                "passed": True,
                "source": source,
                "command": command,
                "output": output,
            }

        last_error = output or f"{source} 返回非零状态码: {result.returncode}"

    return {
        "passed": False,
        "error": last_error,
        "tried": tried,
    }


def parse_dbt_stats(output: str) -> dict:
    stats = {}
    for line in output.split("\n"):
        if "Done." in line and "PASS=" in line:
            for part in line.split():
                if "=" not in part:
                    continue
                key, val = part.split("=", 1)
                try:
                    stats[key] = int(val)
                except ValueError:
                    continue
    return stats


def run_dbt_command(args: list, timeout: int = 300) -> dict:
    """执行 dbt 子命令"""
    resolved = resolve_dbt_command()
    if not resolved["passed"]:
        message = resolved["error"]
        if resolved.get("tried"):
            message = f"{message}; 已尝试: {', '.join(resolved['tried'])}"
        return {
            "success": False,
            "output": message,
            "stats": {},
            "command": None,
            "source": None,
        }

    full_cmd = resolved["command"] + args + ["--profiles-dir", PROFILES_DIR]
    result = subprocess.run(
        full_cmd,
        capture_output=True,
        text=True,
        cwd=DBT_PROJECT_DIR,
        timeout=timeout,
    )
    output = result.stdout + result.stderr
    return {
        "success": result.returncode == 0,
        "output": output,
        "stats": parse_dbt_stats(output),
        "command": full_cmd,
        "source": resolved["source"],
    }


def run_dbt_debug(timeout: int = 60) -> dict:
    return run_dbt_command(["debug"], timeout=timeout)


def has_dbt_packages() -> bool:
    return os.path.isfile(PACKAGES_FILE)


def collect_dbt_docs_artifacts(target_dir: str = None) -> dict:
    target_dir = target_dir or TARGET_DIR
    return {
        name: os.path.join(target_dir, filename)
        for name, filename in DOC_ARTIFACTS.items()
    }


def validate_dbt_docs_artifacts(target_dir: str = None) -> dict:
    artifacts = collect_dbt_docs_artifacts(target_dir=target_dir)
    missing = [name for name, path in artifacts.items() if not os.path.isfile(path)]
    return {
        "passed": not missing,
        "artifacts": artifacts,
        "missing_artifacts": missing,
    }
