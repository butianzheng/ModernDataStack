"""串行 smoke 校验入口"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ops.healthcheck import run_healthcheck
from ops.run_pipeline import run_pipeline


def _emit_summary(results: dict):
    print("\n=== Smoke Summary ===")
    for step_name, result in results.items():
        if step_name == "pipeline":
            passed = result.get("status") == "completed"
            print(f"{step_name}: {'PASS' if passed else 'FAIL'} ({result.get('status')})")
        else:
            passed = result.get("passed", False)
            print(f"{step_name}: {'PASS' if passed else 'FAIL'}")


def main():
    parser = argparse.ArgumentParser(description="离线数据平台 Smoke 校验")
    parser.add_argument("--job", default="smoke", help="pipeline job 名称")
    parser.add_argument("--skip-export", action="store_true", help="pipeline 跳过导出")
    parser.add_argument("--skip-quality", action="store_true", help="pipeline 跳过质量检查")
    parser.add_argument("--json", action="store_true", help="输出 JSON 摘要")
    args = parser.parse_args()

    results = {}

    results["healthcheck"] = run_healthcheck()
    if not results["healthcheck"]["passed"]:
        _emit_summary(results)
        if args.json:
            print(json.dumps(results, ensure_ascii=False, indent=2, default=str))
        return 1

    pipeline_result = run_pipeline(
        job=args.job,
        skip_export=args.skip_export,
        skip_quality=args.skip_quality,
    )
    pipeline_steps = pipeline_result.get("steps", {})

    if "dbt_build" in pipeline_steps:
        results["dbt_build"] = pipeline_steps["dbt_build"]
    if "dbt_test" in pipeline_steps:
        results["dbt_test"] = pipeline_steps["dbt_test"]
    results["pipeline"] = pipeline_result

    _emit_summary(results)
    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=2, default=str))

    return 0 if results["pipeline"]["status"] == "completed" else 1


if __name__ == "__main__":
    sys.exit(main())
