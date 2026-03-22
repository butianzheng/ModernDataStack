#!/usr/bin/env bash
set -euo pipefail

BUNDLE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="${BUNDLE_DIR}/project"
WHEELHOUSE_DIR="${BUNDLE_DIR}/wheelhouse"

if [[ ! -d "${PROJECT_DIR}" ]]; then
  echo "未找到 project 目录: ${PROJECT_DIR}" >&2
  exit 1
fi

if [[ ! -d "${WHEELHOUSE_DIR}" ]]; then
  echo "未找到 wheelhouse 目录: ${WHEELHOUSE_DIR}" >&2
  exit 1
fi

cd "${PROJECT_DIR}"

if [[ ! -f "conf/db2.yaml" && -f "conf/db2.yaml.example" ]]; then
  cp "conf/db2.yaml.example" "conf/db2.yaml"
fi

WHEELHOUSE_DIR="${WHEELHOUSE_DIR}" bash scripts/bootstrap_env.sh
"${PROJECT_DIR}/.venv/bin/python" storage/init_db.py

cat <<EOF

离线安装完成。

后续建议：
  cd "${PROJECT_DIR}"
  source .venv/bin/activate
  export DBT_COMMAND="$PWD/.venv/bin/dbt"
  make migrate
  make smoke

详细使用说明：
  ${PROJECT_DIR}/docs/offline_bundle_usage_guide.md

EOF
