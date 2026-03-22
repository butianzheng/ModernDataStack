#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VENV_DIR="${ROOT_DIR}/.venv"
PYTHON_BIN="${PYTHON_BIN:-python3}"
WHEELHOUSE_DIR="${WHEELHOUSE_DIR:-}"

echo "[1/3] 创建虚拟环境: ${VENV_DIR}"
"${PYTHON_BIN}" -m venv "${VENV_DIR}"

if [[ -n "${WHEELHOUSE_DIR}" ]]; then
  echo "[2/3] 离线模式跳过 pip 升级"
else
  echo "[2/3] 升级 pip"
  "${VENV_DIR}/bin/python" -m pip install --upgrade pip
fi

if [[ -n "${WHEELHOUSE_DIR}" ]]; then
  if [[ ! -d "${WHEELHOUSE_DIR}" ]]; then
    echo "离线 wheelhouse 不存在: ${WHEELHOUSE_DIR}" >&2
    exit 1
  fi
  echo "[3/3] 从离线 wheelhouse 安装项目依赖"
  "${VENV_DIR}/bin/pip" install --no-index --find-links "${WHEELHOUSE_DIR}" -r "${ROOT_DIR}/requirements.txt"
else
  echo "[3/3] 安装项目依赖"
  "${VENV_DIR}/bin/pip" install -r "${ROOT_DIR}/requirements.txt"
fi

cat <<EOF

环境初始化完成。

推荐后续命令：
  source "${VENV_DIR}/bin/activate"
  export DBT_COMMAND="${VENV_DIR}/bin/dbt"
  python ops/run_smoke.py --job smoke

如果不激活虚拟环境，也可以直接执行：
  "${VENV_DIR}/bin/python" ops/run_smoke.py --job smoke

离线安装时可设置：
  WHEELHOUSE_DIR="/path/to/wheelhouse" bash scripts/bootstrap_env.sh
EOF
