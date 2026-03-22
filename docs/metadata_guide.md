# Metadata 维护指南

## 真源文件

| 文件 | 用途 |
|------|------|
| `conf/domain_registry.yaml` | 管理 `domain/source/stg/mart/is_core` 注册信息 |
| `conf/field_dictionary.yaml` | 管理字段字典与中英文映射最小字段集 |

运行时快照表：

- `meta.meta_field_dictionary`
- `meta.meta_coverage_summary`
- `meta.meta_missing_fields`

只读派生产物目录：

- `generated/metadata/validate_latest.json`
- `generated/metadata/validate_latest.txt`
- `generated/metadata/doctor_latest.json`
- `generated/metadata/doctor_latest.txt`
- `generated/metadata/sync_dbt_docs_latest.json`
- `generated/metadata/refresh_analysis_views_latest.json`
- `generated/metadata/export_assets_latest.json`
- `generated/metadata/exports/`

配置读取分层：

- `config_loader`：只负责读取 YAML
- `metadata_loader`：统一聚合 `runtime / sources / export / quality_rules / domain_registry / field_dictionary / dbt models`
- `metadata_validator`：负责跨文件一致性与 metadata 校验

## CLI 入口

推荐优先使用 `make`：

```bash
make metadata-validate
make metadata-doctor
make metadata-sync-dbt-docs
make metadata-refresh-analysis
make metadata-export-assets
```

如需机器可消费或更细粒度参数，再直接调用 CLI：

```bash
# 校验 + 刷新快照表
.venv/bin/python ops/metadata_cli.py validate

# 只做健康巡检
.venv/bin/python ops/metadata_cli.py doctor

# 机器可消费输出
.venv/bin/python ops/metadata_cli.py validate --json
.venv/bin/python ops/metadata_cli.py doctor --json

# 新 source 骨架
.venv/bin/python ops/metadata_cli.py scaffold-source --source new_source --domain new_source --raw-table raw_new_source

# 仅补已有 dbt yml 的空 description
.venv/bin/python ops/metadata_cli.py sync-dbt-docs

# 生成并刷新核心中文分析视图
.venv/bin/python ops/metadata_cli.py refresh-analysis-views

# 仅生成 SQL，不执行 dbt build
.venv/bin/python ops/metadata_cli.py refresh-analysis-views --skip-dbt-build

# 导出字段字典、domain 清单与核心对象说明书
.venv/bin/python ops/metadata_cli.py export-assets
.venv/bin/python ops/metadata_cli.py export-assets --core-only
.venv/bin/python ops/metadata_cli.py export-assets --domain orders
```

导出列头配置示例：

```yaml
exports:
  - name: contract_tracking_csv
    enabled: true
    source_model: mart_contract_tracking
    source_schema: marts
    format: csv
    header_mode: en_zh
    output_path: exports/csv/
    file_name_pattern: contract_tracking_{run_date}.csv
```

## 固定维护流程

### 新增 source

1. 修改 `conf/sources.yaml`
2. 执行 `metadata_cli scaffold-source`
3. 补全 `conf/field_dictionary.yaml`
4. 执行 `metadata_cli validate`
5. 验证导出 `header_mode`

### 新增字段

1. 先执行 `metadata_cli doctor` 或 `metadata_cli validate`
2. 查看 `meta.meta_missing_fields` 或 CLI 待补清单
3. 手工补全 `conf/field_dictionary.yaml`
4. 再执行 `metadata_cli validate`
5. 如该字段涉及导出，补做导出验证

### 新增导出

1. 修改 `conf/export.yaml`
2. 指定 `header_mode: en | zh | en_zh`
3. 执行 `metadata_cli doctor`
4. 若存在中文映射缺失，先补字典再导出

### 补 dbt 文档

1. 先维护 `conf/field_dictionary.yaml`
2. 执行 `metadata_cli sync-dbt-docs`
3. 若仍有 warnings，按提示处理冲突字段
4. 再执行 `make dbt-docs` 或 `python -m dbt.cli.main docs generate --profiles-dir dbt_project/profiles --project-dir dbt_project`

### 刷新中文分析视图

1. 先执行 `metadata_cli validate`
2. 执行 `metadata_cli refresh-analysis-views`
3. 在 DBeaver 中查询 `analysis_zh.analysis_zh_*`
4. 如只想更新 SQL 文件，可加 `--skip-dbt-build`

## P2 校验范围

- `sources.yaml` 中 `source.name` 必须在 `domain_registry.yaml` 中注册
- `domain_registry.yaml` 中 `source_name / stg_model / mart_models` 必须与仓库配置一致
- `export.yaml.source_model` 必须在 `dbt_project/models/**/*.sql` 中存在
- 开启 `header_mode: zh | en_zh` 的导出对象必须能关联到 owner domain
- 若导出对象已落地到 DuckDB，会校验实际列是否具备中文映射
- 核心 domain 必须存在字段字典，且 `zh_name + description` 双覆盖率必须为 `100%`
- 同一 domain 内 `canonical_name` 不允许重复
- 同一 domain 内非空 `zh_name` 不允许重复
- `required_level` 只允许 `required | optional`

## P3 使用增强范围

- `sync-dbt-docs` 只补已有模型列的空 `description`
- 非空 `description` 一律不覆盖
- 若同名字段在多个 domain 存在冲突，优先按模型 owner domain 解析；仍无法确定时继续跳过并提示
- `refresh-analysis-views` 只面向核心 mart 生成 `analysis_zh_*` 便利视图
- 中文分析视图是便利层，不是正式建模层
- 双语展示默认格式统一为 `中文名(canonical_name)`
- `export-assets` 会生成字段字典、domain 清单、覆盖率、缺失字段、优先级清单与核心对象说明书
- `export-assets` 会额外生成 `delivery_manifest.* / delivery_readme.txt / metadata_assets.xlsx`

## 巡检口径

覆盖率按 `domain` 统计：

- `field_total`
- `zh_name_filled`
- `description_filled`
- `full_coverage_count`
- `zh_name_coverage_pct`
- `description_coverage_pct`
- `full_coverage_pct`

其中：

- `full_coverage` = `zh_name` 与 `description` 都已维护
- 核心/非核心覆盖率使用加权字段总数口径

raw 新字段探测规则：

- 只检查 DuckDB 中已落地的 `raw.*` 表
- 系统列如 `_loaded_at` 自动忽略
- 核心 domain 发现未登记新字段时记为阻断
- 非核心 domain 发现未登记新字段时记为告警
- raw 表尚未落地时只给提示，不阻断

`validate / doctor` 执行后，除了终端输出，也会刷新 `generated/metadata/` 缓存，便于后续运维或二次消费。

`validate / doctor` 在刷新 DuckDB `meta.*` 快照时会对短暂锁冲突做有限重试；如果仍失败，优先检查是否有其他 `metadata/dbt/python` 进程占用同一个 DuckDB 文件。

`doctor` 的优先级口径：

- `P1`：核心 domain 的缺字典、覆盖率不足或发现未登记 raw 字段
- `P2`：非核心 domain 发现未登记 raw 字段
- `P3`：非核心 domain 的字典未开始维护或覆盖率不足

P3 命令执行后还会产出：

- `generated/metadata/sync_dbt_docs_latest.*`
- `generated/metadata/refresh_analysis_views_latest.*`
- `generated/metadata/export_assets_latest.*`
- `generated/metadata/exports/*.csv`
- `generated/metadata/exports/*.xlsx`
- `generated/metadata/exports/delivery_readme.txt`

推荐交付阅读顺序：

1. `metadata_assets.xlsx`
2. `delivery_manifest.*`
3. `priority_items.*`
4. `coverage_summary.*`
5. `missing_fields.*`
6. `field_dictionary.*`
7. `core_domain_handbooks/*`
