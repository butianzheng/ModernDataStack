"""构建 Windows 离线发布包"""
import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.build_offline_bundle import (
    build_archive,
    copy_project,
    write_manifest,
)

DEFAULT_OUTPUT_DIR = PROJECT_ROOT / "dist" / "offline_bundle_windows"
DEFAULT_TARGET_PLATFORM = "win_amd64"
DEFAULT_TARGET_PYTHON_VERSION = "3.12"
DEFAULT_TARGET_IMPLEMENTATION = "cp"
WINDOWS_INSTALL_SCRIPT_NAME = "install_offline_bundle.bat"
WINDOWS_POWERSHELL_INSTALL_SCRIPT_NAME = "install_offline_bundle.ps1"
WINDOWS_PYTHON_INSTALL_SCRIPT_NAME = "install_offline_bundle.py"
DEFAULT_WINDOWS_REQUIREMENTS_FILE = PROJECT_ROOT / "scripts" / "requirements_windows_py312.txt"


def _normalize_python_version(version: str) -> tuple[str, str]:
    raw = str(version).strip()
    if not raw:
        raise ValueError("target_python_version 不能为空")

    raw = raw.replace("_", ".")
    if raw.isdigit():
        if len(raw) == 2:
            normalized = f"{raw[0]}.{raw[1]}"
        elif len(raw) == 3:
            normalized = f"{raw[0]}.{raw[1:]}"
        else:
            raise ValueError(f"无法识别的 Python 版本: {version}")
    else:
        parts = raw.split(".")
        if len(parts) < 2:
            raise ValueError(f"无法识别的 Python 版本: {version}")
        normalized = ".".join(parts[:2])

    major, minor = normalized.split(".", 1)
    abi = f"cp{major}{minor}"
    return normalized, abi


def build_windows_wheelhouse(
    wheelhouse_dir: Path,
    target_platform: str,
    target_python_version: str,
    target_implementation: str = DEFAULT_TARGET_IMPLEMENTATION,
    requirements_file: Path | None = None,
):
    python_version, abi = _normalize_python_version(target_python_version)
    requirements_path = requirements_file or DEFAULT_WINDOWS_REQUIREMENTS_FILE
    wheelhouse_dir.mkdir(parents=True, exist_ok=True)
    cmd = [
        sys.executable,
        "-m",
        "pip",
        "download",
        "--only-binary=:all:",
        "--platform",
        target_platform,
        "--python-version",
        python_version,
        "--implementation",
        target_implementation,
        "--abi",
        abi,
        "-r",
        str(requirements_path),
        "-d",
        str(wheelhouse_dir),
    ]
    subprocess.run(cmd, check=True, cwd=str(PROJECT_ROOT))
    return cmd


def build_windows_bundle(
    output_dir=None,
    force: bool = False,
    skip_wheels: bool = False,
    target_platform: str = DEFAULT_TARGET_PLATFORM,
    target_python_version: str = DEFAULT_TARGET_PYTHON_VERSION,
    requirements_file: str | None = None,
):
    from shutil import rmtree

    output_dir = Path(output_dir or DEFAULT_OUTPUT_DIR)
    archive_path = output_dir.parent / f"{output_dir.name}.zip"
    requirements_path = Path(requirements_file) if requirements_file else DEFAULT_WINDOWS_REQUIREMENTS_FILE

    if output_dir.exists():
        if not force:
            raise FileExistsError(f"输出目录已存在: {output_dir}，如需覆盖请加 --force")
        rmtree(output_dir)
    if force and archive_path.exists():
        archive_path.unlink()

    project_output_dir = output_dir / "project"
    wheelhouse_dir = output_dir / "wheelhouse"
    copied_items = copy_project(
        project_output_dir,
        install_script_src=PROJECT_ROOT / "scripts" / WINDOWS_INSTALL_SCRIPT_NAME,
        install_script_name=WINDOWS_INSTALL_SCRIPT_NAME,
    )
    shutil.copy2(
        PROJECT_ROOT / "scripts" / WINDOWS_POWERSHELL_INSTALL_SCRIPT_NAME,
        output_dir / WINDOWS_POWERSHELL_INSTALL_SCRIPT_NAME,
    )
    shutil.copy2(
        PROJECT_ROOT / "scripts" / WINDOWS_PYTHON_INSTALL_SCRIPT_NAME,
        output_dir / WINDOWS_PYTHON_INSTALL_SCRIPT_NAME,
    )

    wheelhouse_built = False
    wheel_cmd = None
    if not skip_wheels:
        wheel_cmd = build_windows_wheelhouse(
            wheelhouse_dir=wheelhouse_dir,
            target_platform=target_platform,
            target_python_version=target_python_version,
            requirements_file=requirements_path,
        )
        wheelhouse_built = True
    else:
        wheelhouse_dir.mkdir(parents=True, exist_ok=True)

    manifest_path = write_manifest(
        output_dir,
        copied_items,
        wheelhouse_built,
        extra_fields={
            "target_os": "windows",
            "target_platform": target_platform,
            "target_python_version": target_python_version,
            "install_entry": WINDOWS_INSTALL_SCRIPT_NAME,
            "install_entry_powershell": WINDOWS_POWERSHELL_INSTALL_SCRIPT_NAME,
            "install_entry_python": WINDOWS_PYTHON_INSTALL_SCRIPT_NAME,
            "requirements_file": str(requirements_path),
        },
    )
    archive_path = build_archive(output_dir)
    return {
        "output_dir": str(output_dir),
        "archive": str(archive_path),
        "project_dir": str(project_output_dir),
        "wheelhouse_dir": str(wheelhouse_dir),
        "wheelhouse_built": wheelhouse_built,
        "wheel_cmd": wheel_cmd,
        "manifest": str(manifest_path),
        "target_os": "windows",
        "target_platform": target_platform,
        "target_python_version": target_python_version,
        "install_entry_powershell": WINDOWS_POWERSHELL_INSTALL_SCRIPT_NAME,
        "install_entry_python": WINDOWS_PYTHON_INSTALL_SCRIPT_NAME,
        "requirements_file": str(requirements_path),
    }


def main():
    parser = argparse.ArgumentParser(description="构建 Windows 离线发布包")
    parser.add_argument("--output-dir", help="输出目录，默认 dist/offline_bundle_windows")
    parser.add_argument("--force", action="store_true", help="覆盖已有输出目录")
    parser.add_argument("--skip-wheels", action="store_true", help="跳过 wheelhouse 下载，仅生成包结构")
    parser.add_argument("--target-platform", default=DEFAULT_TARGET_PLATFORM, help="目标平台，默认 win_amd64")
    parser.add_argument("--target-python-version", default=DEFAULT_TARGET_PYTHON_VERSION, help="目标 Python 版本，默认 3.12")
    parser.add_argument("--requirements-file", help="依赖清单，默认 scripts/requirements_windows_py312.txt")
    parser.add_argument("--json", action="store_true", help="输出 JSON 摘要")
    args = parser.parse_args()

    result = build_windows_bundle(
        output_dir=args.output_dir,
        force=args.force,
        skip_wheels=args.skip_wheels,
        target_platform=args.target_platform,
        target_python_version=args.target_python_version,
        requirements_file=args.requirements_file,
    )

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print("=== Windows Offline Bundle Summary ===")
        print(f"output_dir: {result['output_dir']}")
        print(f"archive: {result['archive']}")
        print(f"project_dir: {result['project_dir']}")
        print(f"wheelhouse_dir: {result['wheelhouse_dir']}")
        print(f"wheelhouse_built: {result['wheelhouse_built']}")
        print(f"target_platform: {result['target_platform']}")
        print(f"target_python_version: {result['target_python_version']}")
        print(f"requirements_file: {result['requirements_file']}")
        print(f"manifest: {result['manifest']}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
