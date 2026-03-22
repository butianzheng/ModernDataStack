"""构建离线发布包"""
import argparse
import json
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT_DIR = PROJECT_ROOT / "dist" / "offline_bundle"
PROJECT_COPY_ITEMS = [
    "Makefile",
    "README.md",
    "requirements.txt",
    "Offline Modern Data Stack设计文档.md",
    "conf",
    "data",
    "dbt_project",
    "docs",
    "ingestion",
    "ops",
    "scripts",
    "storage",
    "tests",
]
IGNORED_NAMES = {
    ".git",
    ".venv",
    "__pycache__",
    "logs",
    "exports",
    "target",
    "dbt_packages",
}
IGNORED_RELATIVE_PATHS = {
    "conf/db2.yaml",
    "storage/warehouse.duckdb",
    "dbt_project/logs",
    "scripts/install_offline_bundle.sh",
    ".DS_Store",
}


def _ignore_items(src_dir, names):
    ignored = set()
    current_dir = Path(src_dir)
    for name in names:
        rel_path = (current_dir / name).resolve().relative_to(PROJECT_ROOT.resolve()).as_posix()
        if name in IGNORED_NAMES or rel_path in IGNORED_RELATIVE_PATHS:
            ignored.add(name)
    return ignored


def copy_project(
    project_output_dir: Path,
    install_script_src: Path | None = None,
    install_script_name: str = "install_offline_bundle.sh",
):
    project_output_dir.mkdir(parents=True, exist_ok=True)

    copied = []
    for rel_path in PROJECT_COPY_ITEMS:
        src = PROJECT_ROOT / rel_path
        dst = project_output_dir / rel_path
        if not src.exists():
            continue
        if src.is_dir():
            shutil.copytree(src, dst, dirs_exist_ok=True, ignore=_ignore_items)
        else:
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
        copied.append(rel_path)

    install_script_src = install_script_src or (PROJECT_ROOT / "scripts" / install_script_name)
    install_script_dst = project_output_dir.parent / install_script_name
    shutil.copy2(install_script_src, install_script_dst)
    if install_script_dst.suffix == ".sh":
        install_script_dst.chmod(0o755)

    return copied


def build_wheelhouse(wheelhouse_dir: Path):
    wheelhouse_dir.mkdir(parents=True, exist_ok=True)
    cmd = [
        sys.executable,
        "-m",
        "pip",
        "download",
        "-r",
        str(PROJECT_ROOT / "requirements.txt"),
        "-d",
        str(wheelhouse_dir),
    ]
    subprocess.run(cmd, check=True, cwd=str(PROJECT_ROOT))
    return cmd


def write_manifest(output_dir: Path, copied_items, wheelhouse_built: bool, extra_fields: dict | None = None):
    manifest = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "project_root": str(PROJECT_ROOT),
        "bundle_dir": str(output_dir),
        "copied_items": copied_items,
        "wheelhouse_built": wheelhouse_built,
    }
    if extra_fields:
        manifest.update(extra_fields)
    manifest_path = output_dir / "bundle_manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest_path


def build_archive(output_dir: Path):
    archive_base = output_dir.parent / output_dir.name
    archive_path = Path(
        shutil.make_archive(
            str(archive_base),
            "zip",
            root_dir=str(output_dir.parent),
            base_dir=output_dir.name,
        )
    )
    return archive_path


def build_bundle(output_dir=None, force=False, skip_wheels=False):
    output_dir = Path(output_dir or DEFAULT_OUTPUT_DIR)
    archive_path = output_dir.parent / f"{output_dir.name}.zip"

    if output_dir.exists():
        if not force:
            raise FileExistsError(f"输出目录已存在: {output_dir}，如需覆盖请加 --force")
        shutil.rmtree(output_dir)
    if force and archive_path.exists():
        archive_path.unlink()

    project_output_dir = output_dir / "project"
    wheelhouse_dir = output_dir / "wheelhouse"

    copied_items = copy_project(project_output_dir)
    wheelhouse_built = False
    wheel_cmd = None

    if not skip_wheels:
        wheel_cmd = build_wheelhouse(wheelhouse_dir)
        wheelhouse_built = True
    else:
        wheelhouse_dir.mkdir(parents=True, exist_ok=True)

    manifest_path = write_manifest(output_dir, copied_items, wheelhouse_built)
    archive_path = build_archive(output_dir)
    return {
        "output_dir": str(output_dir),
        "archive": str(archive_path),
        "project_dir": str(project_output_dir),
        "wheelhouse_dir": str(wheelhouse_dir),
        "wheelhouse_built": wheelhouse_built,
        "wheel_cmd": wheel_cmd,
        "manifest": str(manifest_path),
    }


def main():
    parser = argparse.ArgumentParser(description="构建离线发布包")
    parser.add_argument("--output-dir", help="输出目录，默认 dist/offline_bundle")
    parser.add_argument("--force", action="store_true", help="覆盖已有输出目录")
    parser.add_argument("--skip-wheels", action="store_true", help="跳过 wheelhouse 下载，仅生成包结构")
    parser.add_argument("--json", action="store_true", help="输出 JSON 摘要")
    args = parser.parse_args()

    result = build_bundle(
        output_dir=args.output_dir,
        force=args.force,
        skip_wheels=args.skip_wheels,
    )

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print("=== Offline Bundle Summary ===")
        print(f"output_dir: {result['output_dir']}")
        print(f"archive: {result['archive']}")
        print(f"project_dir: {result['project_dir']}")
        print(f"wheelhouse_dir: {result['wheelhouse_dir']}")
        print(f"wheelhouse_built: {result['wheelhouse_built']}")
        print(f"manifest: {result['manifest']}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
