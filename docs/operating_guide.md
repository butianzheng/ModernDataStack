# 运维指南

## 环境准备

```bash
bash scripts/bootstrap_env.sh
source .venv/bin/activate
export DBT_COMMAND="$PWD/.venv/bin/dbt"
python storage/init_db.py          # 初始化 DuckDB
python data/generate_mock_data.py  # 生成模拟数据
```

如果你偏好统一命令入口：

```bash
make bootstrap
make init-db
make migrate
make test
make smoke
make dbt-docs
```

验证 dbt：
```bash
python ops/run_smoke.py --job smoke --skip-export
```

如果你不想激活虚拟环境，也可以直接使用：

```bash
DBT_COMMAND="$PWD/.venv/bin/dbt" .venv/bin/python ops/run_smoke.py --job smoke --skip-export
```

## 日常运行

### 全流程 Pipeline（推荐）

```bash
python ops/run_pipeline.py --job daily
```

或：

```bash
make pipeline
```

7 步流程：预检查 → 数据接入 → dbt build → dbt test → 质量检查 → 导出 → 汇总

可选参数：
- `--skip-export`：跳过导出步骤
- `--skip-quality`：跳过质量检查

### 单独执行各步骤

```bash
# 数据接入（全部数据源）
python ingestion/jobs/run_all_sources.py

# 数据接入（指定数据源）
python ingestion/jobs/run_all_sources.py --source orders
python ingestion/jobs/load_orders.py
python ingestion/jobs/load_process.py
python ingestion/jobs/load_materials.py
python ingestion/jobs/load_capacity.py

# dbt 构建
python -m dbt.cli.main build --profiles-dir dbt_project/profiles --project-dir dbt_project

# 串行 smoke 校验
python ops/run_smoke.py --job smoke

# 生成 dbt docs
python -m dbt.cli.main docs generate --profiles-dir dbt_project/profiles --project-dir dbt_project

# 单独导出
python ops/run_export.py
python ops/run_export.py --json

# Makefile 入口
make migrate
make test
make healthcheck
make dbt-build
make dbt-test
make dbt-docs
make smoke
make export
make offline-bundle
```

## 配置管理

| 文件 | 用途 |
|------|------|
| conf/runtime.yaml | DuckDB 路径、日志目录、导出目录、pipeline 参数 |
| conf/sources.yaml | 数据源定义（类型、表名、加载模式） |
| conf/export.yaml | 导出任务（格式、输出路径、文件名模式） |
| conf/quality_rules.yaml | 质量规则（行数检查、指标检查） |
| conf/domain_registry.yaml | domain/source/stg/mart/core 注册真源 |
| conf/field_dictionary.yaml | 字段字典与中英文映射真源 |
| conf/db2.yaml | DB2 连接参数（不入 git） |

敏感配置建议：

- 先复制 `conf/db2.yaml.example` 为 `conf/db2.yaml`
- 或直接使用 `DB2_HOST / DB2_PORT / DB2_DATABASE / DB2_USER / DB2_PASSWORD / DB2_SCHEMA`
- 如需把配置放到仓库外，可设置 `OFFLINE_MDS_CONF_DIR=/path/to/conf`
- `conf/runtime.yaml` 中可用 `schema_sync.on_type_change=promote|warn|fail` 控制类型变更处理策略

### Metadata 管理

- 字段字典与核心对象注册请参考 [metadata_guide.md](/Users/butianzheng/Documents/trae_projects/ModernDataStack/docs/metadata_guide.md)
- 运行模块统一通过 `metadata_loader` 聚合配置，不再各自分散读取 YAML
- 常用命令：

```bash
make metadata-doctor
make metadata-validate
make metadata-sync-dbt-docs
make metadata-refresh-analysis
make metadata-export-assets

.venv/bin/python ops/metadata_cli.py doctor
.venv/bin/python ops/metadata_cli.py validate
.venv/bin/python ops/metadata_cli.py validate --json
.venv/bin/python ops/metadata_cli.py sync-dbt-docs
.venv/bin/python ops/metadata_cli.py refresh-analysis-views
.venv/bin/python ops/metadata_cli.py export-assets --core-only
```

- 只读派生产物：
  - `generated/metadata/validate_latest.json`
  - `generated/metadata/validate_latest.txt`
  - `generated/metadata/doctor_latest.json`
  - `generated/metadata/doctor_latest.txt`
  - `generated/metadata/sync_dbt_docs_latest.json`
  - `generated/metadata/refresh_analysis_views_latest.json`
  - `generated/metadata/export_assets_latest.json`
  - `generated/metadata/exports/`
- `metadata_cli validate` 会执行：
  - 单文件 schema 校验
  - metadata 跨文件一致性校验
  - 覆盖率统计
  - raw 新字段探测
  - DuckDB `meta.*` 快照刷新
  - 刷新阶段遇到短暂 DuckDB 锁冲突时会自动有限重试
- `metadata_cli sync-dbt-docs`：
  - 仅补已有 dbt yml 中为空的列级 `description`
  - 不覆盖已有说明
  - 冲突字段优先按模型 owner domain 解析，仍无法确定时才跳过
- `metadata_cli refresh-analysis-views`：
  - 生成核心 mart 的 `analysis_zh.analysis_zh_*` 中文便利视图
  - 默认会执行 dbt build 刷新视图
- `metadata_cli export-assets`：
  - 导出字段字典、domain 清单、覆盖率、缺失字段、优先级清单与核心对象说明书
  - 额外生成 `delivery_manifest.* / delivery_readme.txt / metadata_assets.xlsx`
  - 推荐先看 `metadata_assets.xlsx` 和 `delivery_manifest.*`

### 新增数据源

1. 在 `conf/sources.yaml` 添加数据源配置
2. 准备数据文件或配置 DB2 连接
3. 在 `dbt_project/models/sources/_sources.yml` 添加 source 声明
4. 创建对应的 staging/intermediate/marts 模型
5. 运行 `python ops/run_pipeline.py --job daily` 验证

### 切换真实 DB2

1. 复制 `conf/db2.yaml.example` 为 `conf/db2.yaml`，或直接设置 `DB2_*` 环境变量
2. 修改 `conf/sources.yaml` 中对应数据源的 `source_type` 从 `db2_mock` 改为 `db2`
3. 删除 `mock_file` 字段，确认 `source_table` 正确

## 日志与排查

- 应用日志：`logs/app/`
- 批次日志：`logs/batch/batch_{batch_id}.log`
- ops 表查询：

```sql
-- 查看最近批次
SELECT * FROM ops.ops_batch ORDER BY started_at DESC LIMIT 5;

-- 查看接入日志
SELECT * FROM ops.ops_ingestion_log WHERE batch_id = 'xxx';

-- 查看失败记录
SELECT * FROM ops.ops_ingestion_log WHERE status = 'failed';

-- 查看质量检查结果
SELECT * FROM ops.ops_quality_log WHERE batch_id = 'xxx';

-- 查看导出日志
SELECT * FROM ops.ops_export_log WHERE batch_id = 'xxx';
```

## 导出文件

- CSV 导出：`exports/csv/`
- Excel 导出：`exports/excel/`
- 历史归档：`exports/archive/{YYYY-MM-DD}/`

## 常见问题

**Q: 终端里找不到 dbt 命令**
优先使用项目 `.venv`。执行 `source .venv/bin/activate`，或者设置 `DBT_COMMAND="$PWD/.venv/bin/dbt"`。

**Q: 本地改动后想快速回归**
先执行 `make test`，再执行 `make smoke`。如需确认文档产物也正常，再补执行 `make dbt-docs`。

**Q: CI 在哪里执行 smoke**
已提供 [smoke.yml](/Users/butianzheng/Documents/trae_projects/ModernDataStack/.github/workflows/smoke.yml)，默认在 push / pull request 时跑 `make bootstrap -> make init-db -> make migrate -> make test -> make smoke`。

**Q: dbt build 报 schema 错误**
检查 `dbt_project/macros/generate_schema_name.sql` 宏是否存在，确保 marts 模型配置了 `+schema: marts`。

**Q: 增量接入行数为 0**
正常现象，说明源数据没有新增。检查 `UPDATE_TIME` 列的最大值是否超过上次接入的增量起点。

**Q: DuckDB 文件损坏**
重新初始化：`python storage/init_db.py`，然后重新运行 pipeline。

**Q: 如何构建离线发布包**
执行 `make offline-bundle`。仅检查包结构可用 `.venv/bin/python scripts/build_offline_bundle.py --force --skip-wheels`。
