SHELL := /bin/bash

ROOT_DIR := $(CURDIR)
VENV_DIR := $(ROOT_DIR)/.venv
PYTHON ?= $(VENV_DIR)/bin/python
DBT_COMMAND ?= $(VENV_DIR)/bin/dbt

export DBT_COMMAND

.PHONY: help bootstrap init-db migrate mock-data healthcheck test dbt-build dbt-test dbt-docs smoke smoke-json pipeline export offline-bundle offline-bundle-windows metadata-validate metadata-doctor metadata-sync-dbt-docs metadata-refresh-analysis metadata-export-assets clean

help:
	@echo "Available targets:"
	@echo "  make bootstrap    # 创建 .venv 并安装依赖"
	@echo "  make init-db      # 初始化 DuckDB"
	@echo "  make migrate      # 执行数据库迁移"
	@echo "  make mock-data    # 生成模拟数据"
	@echo "  make healthcheck  # 执行预检查"
	@echo "  make test         # 执行 Python 自动化测试"
	@echo "  make dbt-build    # 执行 dbt build"
	@echo "  make dbt-test     # 执行 dbt test"
	@echo "  make dbt-docs     # 生成 dbt docs 产物并校验"
	@echo "  make smoke        # 执行 smoke 校验（默认跳过导出）"
	@echo "  make smoke-json   # 输出 JSON 版 smoke 摘要"
	@echo "  make pipeline     # 执行完整 pipeline"
	@echo "  make export       # 单独执行导出"
	@echo "  make metadata-validate # 校验元数据并刷新快照"
	@echo "  make metadata-doctor   # 输出元数据健康摘要"
	@echo "  make metadata-sync-dbt-docs # 补齐空 description"
	@echo "  make metadata-refresh-analysis # 刷新中文分析视图"
	@echo "  make metadata-export-assets # 导出 metadata 交付产物"
	@echo "  make offline-bundle # 构建离线发布包"
	@echo "  make offline-bundle-windows # 构建 Windows 离线发布包"
	@echo "  make clean        # 清理本地运行产物"

bootstrap:
	bash scripts/bootstrap_env.sh

init-db:
	$(PYTHON) storage/init_db.py

migrate:
	$(PYTHON) storage/migrate.py

mock-data:
	$(PYTHON) data/generate_mock_data.py

healthcheck:
	$(PYTHON) -c 'from ops.healthcheck import run_healthcheck; import json; print(json.dumps(run_healthcheck(), ensure_ascii=False, indent=2))'

test:
	$(PYTHON) -m unittest discover -s tests -p 'test_*.py'

dbt-build:
	$(PYTHON) -c 'from ops.run_dbt import run_dbt_build; import json; r = run_dbt_build(); print(json.dumps({"passed": r["passed"], "stats": r["stats"]}, ensure_ascii=False, indent=2)); raise SystemExit(0 if r["passed"] else 1)'

dbt-test:
	$(PYTHON) -c 'from ops.run_dbt import run_dbt_test; import json; r = run_dbt_test(); print(json.dumps({"passed": r["passed"], "stats": r["stats"]}, ensure_ascii=False, indent=2)); raise SystemExit(0 if r["passed"] else 1)'

dbt-docs:
	$(PYTHON) -c 'from ops.run_dbt import run_dbt_docs; import json; r = run_dbt_docs(); print(json.dumps({"passed": r["passed"], "artifacts": r["artifacts"], "missing": r["missing_artifacts"]}, ensure_ascii=False, indent=2)); raise SystemExit(0 if r["passed"] else 1)'

smoke:
	$(PYTHON) ops/run_smoke.py --job smoke --skip-export

smoke-json:
	$(PYTHON) ops/run_smoke.py --job smoke --skip-export --json

pipeline:
	$(PYTHON) ops/run_pipeline.py --job daily

export:
	$(PYTHON) ops/run_export.py

metadata-validate:
	$(PYTHON) ops/metadata_cli.py validate

metadata-doctor:
	$(PYTHON) ops/metadata_cli.py doctor

metadata-sync-dbt-docs:
	$(PYTHON) ops/metadata_cli.py sync-dbt-docs

metadata-refresh-analysis:
	$(PYTHON) ops/metadata_cli.py refresh-analysis-views

metadata-export-assets:
	$(PYTHON) ops/metadata_cli.py export-assets

offline-bundle:
	$(PYTHON) scripts/build_offline_bundle.py

offline-bundle-windows:
	python3 scripts/build_windows_offline_bundle.py

clean:
	rm -rf $(VENV_DIR)
	rm -f storage/warehouse.duckdb storage/warehouse.duckdb.wal
	rm -rf dbt_project/target dbt_project/logs
	rm -rf exports/csv exports/excel exports/archive
	rm -rf logs/app logs/batch logs/sql
