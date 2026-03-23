"""Windows 离线包 Python 安装入口"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path


def run_checked(cmd: list[str], cwd: Path | None = None, env: dict[str, str] | None = None) -> None:
    subprocess.run(cmd, check=True, cwd=str(cwd) if cwd else None, env=env)


def main() -> int:
    bundle_dir = Path(__file__).resolve().parent
    project_dir = bundle_dir / "project"
    wheelhouse_dir = bundle_dir / "wheelhouse"

    if not project_dir.is_dir():
        raise SystemExit(f"未找到 project 目录: {project_dir}")
    if not wheelhouse_dir.is_dir():
        raise SystemExit(f"未找到 wheelhouse 目录: {wheelhouse_dir}")

    db2_yaml = project_dir / "conf" / "db2.yaml"
    db2_example = project_dir / "conf" / "db2.yaml.example"
    if not db2_yaml.exists() and db2_example.exists():
        shutil.copy2(db2_example, db2_yaml)

    requirements_file = project_dir / "scripts" / "requirements_windows_py312.txt"
    if not requirements_file.exists():
        requirements_file = project_dir / "requirements.txt"

    venv_dir = project_dir / ".venv"
    venv_python = venv_dir / "Scripts" / "python.exe"
    venv_pip = venv_dir / "Scripts" / "pip.exe"
    python_bin = os.environ.get("PYTHON_BIN", "python")

    print(f"[1/4] 创建虚拟环境: {venv_dir}")
    run_checked([python_bin, "-m", "venv", str(venv_dir)])

    print("[2/4] 离线模式跳过 pip 升级")
    print("[3/4] 从离线 wheelhouse 安装项目依赖")
    run_checked(
        [
            str(venv_pip),
            "install",
            "--no-index",
            "--find-links",
            str(wheelhouse_dir),
            "-r",
            str(requirements_file),
        ]
    )

    print("[4/4] 初始化 DuckDB")
    run_checked([str(venv_python), "storage\\init_db.py"], cwd=project_dir)

    print()
    print("离线安装完成。")
    print()
    print("后续建议：")
    print(f'  cd /d "{project_dir}"')
    print(f'  set "DBT_COMMAND={project_dir}\\.venv\\Scripts\\dbt.exe"')
    print(f'  "{venv_python}" storage\\migrate.py')
    print(f'  "{venv_python}" ops\\run_smoke.py --job smoke --skip-export')
    print()
    print("详细使用说明：")
    print(f"  {project_dir / 'docs' / 'windows_offline_bundle_usage_guide.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
