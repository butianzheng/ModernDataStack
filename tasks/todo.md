# 任务：补齐设计文档差距

日期：2026-03-19
目标：根据上一轮评估结果，补齐项目与《Offline Modern Data Stack设计文档.md》之间的关键差距，并给出下一步建议。

## 计划

- [x] 新增统一命令入口（Makefile）
- [x] 新增最小 CI workflow，执行 bootstrap + smoke
- [x] 更新运维文档，补充 Makefile/CI 用法
- [x] 做本地 dry-run 级验证并更新审查结论

## 审查结论

### 审查状态

### 已完成项

- 新增 [Makefile](/Users/butianzheng/Documents/trae_projects/ModernDataStack/Makefile)
  - 统一 `bootstrap/init-db/mock-data/healthcheck/dbt-build/dbt-test/smoke/pipeline/clean`
  - 默认走项目内 `.venv`
  - 默认导出 `DBT_COMMAND=.venv/bin/dbt`
- 新增 CI workflow [smoke.yml](/Users/butianzheng/Documents/trae_projects/ModernDataStack/.github/workflows/smoke.yml)
  - `push(main/master)` 与 `pull_request` 触发
  - 执行 `make bootstrap -> make init-db -> make smoke`
- 更新 [operating_guide.md](/Users/butianzheng/Documents/trae_projects/ModernDataStack/docs/operating_guide.md)
  - 补充 `make` 用法
  - 补充 CI smoke 位置
  - 保留 `.venv` 与 `DBT_COMMAND` 说明

### 本地验证

- `make help`：通过
- workflow YAML 解析检查：通过
- `make smoke`：通过
  - 最新 smoke 批次：`20260319_010501`
  - 状态：`completed`
- 之前已验证：
  - `.venv/bin/python ops/run_smoke.py --job smoke --skip-export` 通过
  - 最新独立环境 smoke 批次：`20260319_005831`

### 结论

- 项目现在既有独立环境入口，也有统一命令入口。
- 本地快速回归可以直接用 `make smoke`。
- 仓库已具备最小 CI smoke 机制，后续只需提交并在远端触发即可。

---

# 任务：离线发布前框架对标评估

日期：2026-03-19
目标：在离线发布版之前，从框架定位、实现功能、工程成熟度、规划落地度等维度，将当前项目与 dlt、dbt、Dagster 对照，判断是否符合预期。

## 计划

- [x] 复核设计文档与仓库真实实现入口
- [x] 核对 dlt / dbt / Dagster 官方能力边界
- [x] 形成多维对比结论与发布前判断

## 审查结论

### 多维对比

| 维度 | 当前项目 | dlt | dbt | Dagster |
|---|---|---|---|---|
| 定位 | 面向离线单机的数据平台工程 | 抽取/加载框架 | SQL 建模与测试体系 | 资产编排平台 |
| 抽取/加载 | Python 自定义接入，支持 DB2/CSV/Excel/mock | 强，标准 connector/state/destination 更成熟 | 非核心 | 非核心 |
| 转换/建模 | 直接集成 dbt 分层建模 | 弱 | 强项 | 可编排但非核心强项 |
| 编排/调度 | 轻量 CLI pipeline，无 UI | 轻 | 非 orchestrator | 强，assets/schedules/sensors/UI |
| 质量/测试 | healthcheck + dbt tests + 业务质量 + 对账 | 偏 load 可靠性 | tests/snapshots/docs/lineage 强 | asset checks/observability 强 |
| 观测/治理 | 有 batch/log/ops 表，无统一资产元数据层 | 有 runtime/state | artifacts/docs 强 | 平台化治理强 |
| 离线单机适配 | 最贴当前目标 | 可用 | 可用 | 成本偏高 |
| 扩展生态 | 业务贴合，生态弱 | 生态强 | 生态成熟 | 平台生态成熟 |

### 已确认事实

- 当前项目主栈仍是 `Python Ingestion + DuckDB + dbt + Lightweight Ops`，与设计文档定位一致。
- 当前项目已经具备：
  - 多源接入与统一调度
  - DuckDB 单机存储
  - dbt 分层建模、tests、snapshots
  - 轻量 pipeline 编排
  - 质量检查、对账、导出、归档
- 当前项目不具备：
  - 类 Dagster 的资产编排 UI / asset graph / sensors / schedules
  - 类 dlt 的标准化 connector 生态与统一 state/runtime 框架层
  - 类 dbt docs 的完整文档站点与 catalog 输出接入

### 本地验证依据

- `.venv/bin/python` 运行 `healthcheck`：通过
- DuckDB 最近 5 个 batch：均为 `completed`
- `dbt_project/target/manifest.json` 与 `run_results.json` 已存在
- `dbt_project/target/index.html` 与 `catalog.json` 当前不存在

### 结论

- 如果预期是“做一个可离线、可单机、可维护的本地现代数据平台工程”，当前项目基本符合预期。
- 如果预期是“成为 dlt / dbt / Dagster 任一框架级替代品”，当前项目明显还不是。
- 当前项目更准确的定位，是把 dlt 的部分 ingestion 思路、dbt 的建模体系、Dagster 的少量编排思想，裁剪成面向离线单机场景的工程化实现。

---

# 任务：工程化 v1 差距评估

日期：2026-03-19
目标：从测试、发布、配置、文档、真实生产链路、版本迁移等角度，评估当前项目距离“工程化 v1”还差哪些开发内容。

## 审查结论

### 建议作为 v1 必补项

- 补自动化测试体系：当前无 `tests/`、无 Python 单测/集成测试，只有 smoke 与 dbt tests。
- 补离线发布封装：当前仅有 `bootstrap_env.sh` 在线安装依赖，尚无离线 bundle / wheelhouse / 一键启动包。
- 补真实 DB2 链路验证：当前 smoke 主要验证 mock/文件链路，真实 `db2` 接入未见自动化验证闭环。
- 补配置模板与密钥分层：当前只有 `conf/db2.yaml` 本地文件，无 `example` 模板、无环境变量覆盖机制。
- 补数据库迁移/version 管理：当前仅有 `storage/bootstrap.sql`，无 migration 目录、无 schema_version 机制。
- 修正文档与实现不一致：如运维文档写了 `python ops/run_export.py`，但导出模块当前没有 CLI 入口。

### 建议作为 v1 应补项

- 补完整 dbt docs 产物：当前有 `manifest.json`、`run_results.json`，但无 `catalog.json`、无文档站点产物。
- 补更严格的配置校验：当前校验偏结构级，缺路径存在性、字段互斥/依赖、SQL 合法性等校验。
- 补发布与运维文档：缺根 README、发布说明、升级/回滚/备份恢复说明。
- 补 CI 深度：当前只有一条 smoke workflow，缺测试分层、失败场景、真实发布前校验。

### 代码层已发现的一致性问题

- `SchemaSync` 只支持新增列，不处理类型演化。
- `RawDuckDBLoader` 支持 `upsert`，但配置校验未放行 `upsert`。
- `ops_batch.job_name` 当前写死为 `daily`，未真正使用 pipeline 入参中的 `job`。

---

# 任务：按优先级补齐工程化 P0 缺口

日期：2026-03-19
目标：先把多维对比补入 todo，再按优先级补工程化 P0 缺口；按要求暂时跳过真实 DB2 验证。

## 计划

- [x] 将当前项目 vs dlt / dbt / Dagster 多维对比补入 todo
- [x] 补离线发布封装
- [x] 补 Python 自动化测试与 CI
- [x] 补 migration / schema_version 机制
- [x] 补配置模板、环境变量覆盖与命令入口一致性
- [x] 做本地验证并记录结果

## 审查结论

### 已完成项

- 在“离线发布前框架对标评估”中补充了多维对比表，便于直接对照当前项目与 dlt / dbt / Dagster 差异。
- 扩展 [Makefile](/Users/butianzheng/Documents/trae_projects/ModernDataStack/Makefile)
  - 新增 `migrate/test/export/offline-bundle`
- 增强 [config_loader.py](/Users/butianzheng/Documents/trae_projects/ModernDataStack/ops/config_loader.py)
  - 支持 `OFFLINE_MDS_CONF_DIR`
  - 支持 `DB2_*` 环境变量覆盖
- 增强 [config_validator.py](/Users/butianzheng/Documents/trae_projects/ModernDataStack/ops/config_validator.py)
  - 放行 `upsert`
  - 校验输入文件存在性
  - 校验 `metric_sql` 以 `SELECT` 开头
- 修正 [run_pipeline.py](/Users/butianzheng/Documents/trae_projects/ModernDataStack/ops/run_pipeline.py)
  - `ops_batch.job_name` 改为真实写入传入的 `job`
- 补齐 [run_export.py](/Users/butianzheng/Documents/trae_projects/ModernDataStack/ops/run_export.py)
  - 增加 CLI 入口与 JSON 摘要输出
- 补齐数据库版本管理
  - 新增 [migrate.py](/Users/butianzheng/Documents/trae_projects/ModernDataStack/storage/migrate.py)
  - 新增 [001_add_ops_indexes.sql](/Users/butianzheng/Documents/trae_projects/ModernDataStack/storage/migrations/001_add_ops_indexes.sql)
  - 更新 [bootstrap.sql](/Users/butianzheng/Documents/trae_projects/ModernDataStack/storage/bootstrap.sql)
    - 增加 `ops.schema_version`
    - 增加常用 ops 索引
- 补齐离线发布封装
  - 新增 [build_offline_bundle.py](/Users/butianzheng/Documents/trae_projects/ModernDataStack/scripts/build_offline_bundle.py)
  - 新增 [install_offline_bundle.sh](/Users/butianzheng/Documents/trae_projects/ModernDataStack/scripts/install_offline_bundle.sh)
  - 新增 [db2.yaml.example](/Users/butianzheng/Documents/trae_projects/ModernDataStack/conf/db2.yaml.example)
  - 增强 [bootstrap_env.sh](/Users/butianzheng/Documents/trae_projects/ModernDataStack/scripts/bootstrap_env.sh)
    - 支持 `WHEELHOUSE_DIR`
- 补齐工程化文档
  - 新增 [README.md](/Users/butianzheng/Documents/trae_projects/ModernDataStack/README.md)
  - 新增 [release_guide.md](/Users/butianzheng/Documents/trae_projects/ModernDataStack/docs/release_guide.md)
  - 更新 [operating_guide.md](/Users/butianzheng/Documents/trae_projects/ModernDataStack/docs/operating_guide.md)
  - 更新 [migration.md](/Users/butianzheng/Documents/trae_projects/ModernDataStack/docs/migration.md)
- 补齐自动化测试与 CI
  - 新增 `tests/`
  - 更新 [smoke.yml](/Users/butianzheng/Documents/trae_projects/ModernDataStack/.github/workflows/smoke.yml)
    - 改为 `bootstrap -> init-db -> migrate -> test -> smoke`

### 暂缓项

- 真实 `db2` 链路验证：按要求暂时跳过，后续单独推进。

### 本地验证

- `make help`：通过
- `make test`：通过
  - 共 `6` 个测试
- `make init-db`：通过
  - `ops.schema_version` 已创建
- `make migrate`：通过
  - 当前版本：`1`
- `make smoke`：通过
  - 最新批次：`20260319_013906`
  - `job_name`：`smoke`
  - 状态：`completed`
- `.venv/bin/python ops/run_export.py --json`：通过
- `.venv/bin/python scripts/build_offline_bundle.py --force --skip-wheels --json`：通过
  - 已生成离线包骨架
  - 轮子下载阶段本次未执行

### 剩余缺口

- 真实 DB2 接入验证与回归标准
- 完整 `dbt docs generate` / `catalog.json` / 文档站点产物
- 更深入的集成测试与失败场景测试
- `SchemaSync` 类型演化仍需人工处理

---

# 任务：继续推进工程化 P1 能力

日期：2026-03-19
目标：继续推进下一档建议，补齐 `dbt docs` 产物接入与更完整的自动化测试，不涉及真实 DB2 验证。

## 计划

- [x] 补 `dbt docs` 命令入口与产物校验
- [x] 将 `dbt docs` 接入 CI 与文档
- [x] 扩展自动化测试覆盖到离线包构建与 docs 产物校验
- [x] 做本地验证并更新结果

## 审查结论

### 已完成项

- 扩展 [Makefile](/Users/butianzheng/Documents/trae_projects/ModernDataStack/Makefile)
  - 新增 `make dbt-docs`
- 增强 [dbt_utils.py](/Users/butianzheng/Documents/trae_projects/ModernDataStack/ops/dbt_utils.py)
  - 增加 docs 产物路径收集与校验
  - 产物覆盖 `manifest.json` / `catalog.json` / `index.html`
- 增强 [run_dbt.py](/Users/butianzheng/Documents/trae_projects/ModernDataStack/ops/run_dbt.py)
  - 新增 `run_dbt_docs()`
  - 生成后自动校验 docs 产物完整性
- 更新 [smoke.yml](/Users/butianzheng/Documents/trae_projects/ModernDataStack/.github/workflows/smoke.yml)
  - smoke 后新增 `make dbt-docs`
- 更新工程文档
  - [README.md](/Users/butianzheng/Documents/trae_projects/ModernDataStack/README.md)
  - [operating_guide.md](/Users/butianzheng/Documents/trae_projects/ModernDataStack/docs/operating_guide.md)
  - [release_guide.md](/Users/butianzheng/Documents/trae_projects/ModernDataStack/docs/release_guide.md)
- 扩展自动化测试
  - 新增 [test_build_offline_bundle.py](/Users/butianzheng/Documents/trae_projects/ModernDataStack/tests/test_build_offline_bundle.py)
  - 新增 [test_dbt_utils.py](/Users/butianzheng/Documents/trae_projects/ModernDataStack/tests/test_dbt_utils.py)

### 本地验证

- `make test`：通过
  - 共 `9` 个测试
- `make dbt-docs`：通过
  - 已确认产物：
    - `dbt_project/target/manifest.json`
    - `dbt_project/target/catalog.json`
    - `dbt_project/target/index.html`

### 更新后的剩余缺口

- 真实 DB2 接入验证与回归标准
- 更深入的集成测试与失败场景测试
- `SchemaSync` 类型演化仍需人工处理

---

# 任务：继续推进失败场景测试与类型演化

日期：2026-03-19
目标：继续推进剩余两项，补更深入的集成/失败场景测试，并为 `SchemaSync` 增加可配置的类型演化处理策略。

## 计划

- [x] 为 `SchemaSync` 增加类型变更策略
- [x] 修正接入层 `upsert` 实际执行路径
- [x] 补失败场景与集成测试
- [x] 同步文档与配置说明
- [x] 做本地验证并更新结果

## 审查结论

### 已完成项

- 更新 [runtime.yaml](/Users/butianzheng/Documents/trae_projects/ModernDataStack/conf/runtime.yaml)
  - 新增 `schema_sync.on_type_change`
  - 当前默认值：`promote`
- 增强 [schema_sync.py](/Users/butianzheng/Documents/trae_projects/ModernDataStack/ingestion/base/schema_sync.py)
  - 增加真实类型比对
  - 支持 `promote / warn / fail`
  - `promote` 策略优先数值扩宽，不兼容时回退到 `VARCHAR`
- 增强 [raw_loader.py](/Users/butianzheng/Documents/trae_projects/ModernDataStack/ingestion/base/raw_loader.py)
  - 读取 runtime 中的 `schema_sync` 策略
- 修正 [run_all_sources.py](/Users/butianzheng/Documents/trae_projects/ModernDataStack/ingestion/jobs/run_all_sources.py)
  - `upsert` 配置现在真正映射到 `RawDuckDBLoader.upsert`
- 增强配置校验 [config_validator.py](/Users/butianzheng/Documents/trae_projects/ModernDataStack/ops/config_validator.py)
  - 校验 `schema_sync.on_type_change`
- 新增类型演化测试 [test_schema_sync.py](/Users/butianzheng/Documents/trae_projects/ModernDataStack/tests/test_schema_sync.py)
  - 覆盖自动升型
  - 覆盖严格失败
- 新增集成测试 [test_integration_ops.py](/Users/butianzheng/Documents/trae_projects/ModernDataStack/tests/test_integration_ops.py)
  - 单源失败不阻塞其他源
  - `upsert` 行为验证
  - 导出目标缺失失败验证
- 更新文档
  - [migration.md](/Users/butianzheng/Documents/trae_projects/ModernDataStack/docs/migration.md)
  - [operating_guide.md](/Users/butianzheng/Documents/trae_projects/ModernDataStack/docs/operating_guide.md)
  - [README.md](/Users/butianzheng/Documents/trae_projects/ModernDataStack/README.md)

### 本地验证

- `make test`：通过
  - 共 `14` 个测试
- `make smoke`：通过
  - 最新批次：`20260319_014933`
  - 状态：`completed`
- `make dbt-docs`：通过
- 额外确认：
  - `upsert` 集成测试通过
  - `SchemaSync` 数值升型测试通过
  - `SchemaSync` 严格失败测试通过

### 收敛后的剩余缺口

- 真实 DB2 接入验证与回归标准
- 更丰富的业务级失败场景回归样例可继续补充，但当前已不再是 P0/P1 阻塞项

---

# 任务：实现元数据增强层 P0 最小闭环

日期：2026-03-19
目标：只完成“字段字典 -> 校验 -> DuckDB 元数据快照 -> 导出中文列头”这条最小闭环，不扩展为完整治理平台，不影响现有 pipeline。

## 计划

- [x] 新增 `domain_registry.yaml` 与 `field_dictionary.yaml` 真源
- [x] 实现 `metadata_loader` 与 `metadata_validator`
- [x] 增加 `meta.meta_field_dictionary` 初始化与迁移
- [x] 实现 `metadata_cli validate` 与 `scaffold-source`
- [x] 增强导出 `header_mode`
- [x] 补测试并完成本地验证

## 审查结论

### 已完成项

- 新增元数据真源
  - [domain_registry.yaml](/Users/butianzheng/Documents/trae_projects/ModernDataStack/conf/domain_registry.yaml)
  - [field_dictionary.yaml](/Users/butianzheng/Documents/trae_projects/ModernDataStack/conf/field_dictionary.yaml)
- 新增元数据能力
  - [metadata_loader.py](/Users/butianzheng/Documents/trae_projects/ModernDataStack/ops/metadata_loader.py)
  - [metadata_validator.py](/Users/butianzheng/Documents/trae_projects/ModernDataStack/ops/metadata_validator.py)
  - 支持 `validate()` 与 `refresh_metadata()` 分离
- 新增 CLI
  - [metadata_cli.py](/Users/butianzheng/Documents/trae_projects/ModernDataStack/ops/metadata_cli.py)
  - 支持 `validate`
  - 支持 `scaffold-source`
- 增强 DuckDB 初始化与迁移
  - 更新 [bootstrap.sql](/Users/butianzheng/Documents/trae_projects/ModernDataStack/storage/bootstrap.sql)
  - 新增 [002_create_meta_field_dictionary.sql](/Users/butianzheng/Documents/trae_projects/ModernDataStack/storage/migrations/002_create_meta_field_dictionary.sql)
- 增强导出
  - 更新 [run_export.py](/Users/butianzheng/Documents/trae_projects/ModernDataStack/ops/run_export.py)
  - 更新 [export.yaml](/Users/butianzheng/Documents/trae_projects/ModernDataStack/conf/export.yaml)
  - 更新 [config_validator.py](/Users/butianzheng/Documents/trae_projects/ModernDataStack/ops/config_validator.py)
- 补测试
  - 新增 [test_metadata_validator.py](/Users/butianzheng/Documents/trae_projects/ModernDataStack/tests/test_metadata_validator.py)
  - 新增 [test_metadata_cli.py](/Users/butianzheng/Documents/trae_projects/ModernDataStack/tests/test_metadata_cli.py)
  - 增强 [test_integration_ops.py](/Users/butianzheng/Documents/trae_projects/ModernDataStack/tests/test_integration_ops.py)

### 本地验证

- `./.venv/bin/python -m unittest tests.test_metadata_validator tests.test_metadata_cli tests.test_integration_ops tests.test_config_validator`：通过
- `./.venv/bin/python -m unittest discover -s tests -p 'test_*.py'`：通过
  - 共 `23` 个测试

### 范围外保留项

- analysis 中文视图
- dbt yml 全量派生
- SQL AST 扫描与字段反推
- metadata 强制接入主 pipeline

---

# 任务：实现元数据增强层 P1 运维闭环

日期：2026-03-19
目标：在 P0 基础上补齐覆盖率统计、raw 新字段探测、固定维护入口和 `doctor` 健康巡检，不扩展为完整治理平台。

## 计划

- [x] 增加 metadata 覆盖率统计与 DuckDB 汇总表
- [x] 增加已落地 raw 表的新字段探测与待补清单
- [x] 增加 `metadata_cli doctor` 巡检入口
- [x] 固化 metadata 手工维护流程文档
- [x] 将 P0/P1 状态同步至 `tasks/todo.md`
- [x] 补测试并完成本地验证

## 审查结论

### 已完成项

- 增强 [metadata_loader.py](/Users/butianzheng/Documents/trae_projects/ModernDataStack/ops/metadata_loader.py)
  - 合并 `sources.yaml` 上下文
  - 补充 `source_name -> raw_table` 映射
- 增强 [metadata_validator.py](/Users/butianzheng/Documents/trae_projects/ModernDataStack/ops/metadata_validator.py)
  - 新增覆盖率统计
  - 新增已落地 `raw.*` 表的新字段探测
  - 新增优先处理建议生成
  - 新增 `meta.meta_coverage_summary`
  - 新增 `meta.meta_missing_fields`
- 增强 [metadata_cli.py](/Users/butianzheng/Documents/trae_projects/ModernDataStack/ops/metadata_cli.py)
  - `validate` 支持刷新字典快照、覆盖率快照、缺失字段快照
  - 新增 `doctor`
  - `validate/doctor` 支持 `--json`
- 增强存储初始化与迁移
  - 更新 [bootstrap.sql](/Users/butianzheng/Documents/trae_projects/ModernDataStack/storage/bootstrap.sql)
  - 新增 [003_create_metadata_runtime_tables.sql](/Users/butianzheng/Documents/trae_projects/ModernDataStack/storage/migrations/003_create_metadata_runtime_tables.sql)
- 固化维护流程
  - 新增 [metadata_guide.md](/Users/butianzheng/Documents/trae_projects/ModernDataStack/docs/metadata_guide.md)
  - 更新 [operating_guide.md](/Users/butianzheng/Documents/trae_projects/ModernDataStack/docs/operating_guide.md)
- 扩展自动化测试
  - 增强 [test_metadata_validator.py](/Users/butianzheng/Documents/trae_projects/ModernDataStack/tests/test_metadata_validator.py)
  - 增强 [test_metadata_cli.py](/Users/butianzheng/Documents/trae_projects/ModernDataStack/tests/test_metadata_cli.py)

### 本地验证

- `./.venv/bin/python -m unittest tests.test_metadata_validator tests.test_metadata_cli`：通过
- `./.venv/bin/python -m unittest discover -s tests -p 'test_*.py'`：通过
  - 共 `27` 个测试

### 当前达到的 P1 状态

- 可以查看每个 `domain` 的映射覆盖率与核心/非核心双覆盖率
- 已落地 raw 表出现未登记字段时，核心对象会阻断，非核心对象会告警
- 元数据维护入口固定为 `domain_registry.yaml`、`field_dictionary.yaml` 与 `metadata_cli`
- `doctor` 可以输出覆盖率摘要、阻断项、告警项、待补字段与建议优先处理对象

### 范围外保留项

- stg/mart 字段全集反推
- SQL AST 扫描
- metadata 强制接入主 pipeline
- GUI 管理界面

---

# 任务：实现元数据增强层 P2 配置一致性与统一入口

日期：2026-03-20
目标：建立统一 metadata/config loader、补齐跨文件一致性校验、增加轻量 schema 校验与 `generated/` 只读派生产物目录，让配置错误尽量在 validate 阶段暴露。

## 计划

- [x] 将 P0/P1 能力与 P2 计划同步到统一 `todo`
- [x] 建立轻量 schema 体系并接入 `config_validator`
- [x] 建立统一 `metadata_loader` 聚合入口，统一加载 runtime/sources/export/quality/metadata/dbt models
- [x] 增强 `metadata_validator` 跨文件一致性校验
- [x] 将核心运行模块切换到统一 loader，不再各自直接读 YAML
- [x] 建立 `generated/metadata` 只读派生产物缓存
- [x] 补测试、文档与本地验证

## 审查结论

### 已完成项

- 新增轻量 schema 体系
  - 新增 [config_schema.py](/Users/butianzheng/Documents/trae_projects/ModernDataStack/ops/config_schema.py)
  - 支持必填、类型、枚举、默认值补齐
- 收敛单文件校验入口
  - 重构 [config_validator.py](/Users/butianzheng/Documents/trae_projects/ModernDataStack/ops/config_validator.py)
  - 新增 `validate_domain_registry`
  - 新增 `validate_field_dictionary`
  - 新增 `normalize_config`
- 建立统一项目上下文
  - 重构 [metadata_loader.py](/Users/butianzheng/Documents/trae_projects/ModernDataStack/ops/metadata_loader.py)
  - 统一聚合 `runtime / sources / export / quality_rules / domain_registry / field_dictionary / dbt models`
  - 增加 `generated_dir` 与 `generated_metadata_dir`
- 增强跨文件一致性校验
  - 重构 [metadata_validator.py](/Users/butianzheng/Documents/trae_projects/ModernDataStack/ops/metadata_validator.py)
  - 新增 `sources.yaml` orphan source 校验
  - 新增 `domain_registry.yaml` 中 `source_name/stg_model/mart_models` 一致性校验
  - 新增 `export.yaml.source_model` 存在性校验
  - 新增中文列头导出 owner domain 与实际列映射校验
  - 新增核心 domain 字段字典完整覆盖阻断
  - 新增同 domain 内 `zh_name` 唯一校验
- 收敛运行模块读取入口
  - 更新 [run_export.py](/Users/butianzheng/Documents/trae_projects/ModernDataStack/ops/run_export.py)
  - 更新 [run_pipeline.py](/Users/butianzheng/Documents/trae_projects/ModernDataStack/ops/run_pipeline.py)
  - 更新 [run_quality.py](/Users/butianzheng/Documents/trae_projects/ModernDataStack/ops/run_quality.py)
  - 更新 [healthcheck.py](/Users/butianzheng/Documents/trae_projects/ModernDataStack/ops/healthcheck.py)
  - 更新 [logger_setup.py](/Users/butianzheng/Documents/trae_projects/ModernDataStack/ops/logger_setup.py)
  - 更新 [run_all_sources.py](/Users/butianzheng/Documents/trae_projects/ModernDataStack/ingestion/jobs/run_all_sources.py)
  - 更新 [raw_loader.py](/Users/butianzheng/Documents/trae_projects/ModernDataStack/ingestion/base/raw_loader.py)
  - 更新 [db_connector.py](/Users/butianzheng/Documents/trae_projects/ModernDataStack/ops/db_connector.py)
- 建立只读派生产物目录
  - 更新 [metadata_cli.py](/Users/butianzheng/Documents/trae_projects/ModernDataStack/ops/metadata_cli.py)
  - 输出 `generated/metadata/validate_latest.*`
  - 输出 `generated/metadata/doctor_latest.*`
- 调整真源与文档
  - 更新 [field_dictionary.yaml](/Users/butianzheng/Documents/trae_projects/ModernDataStack/conf/field_dictionary.yaml)
    - 消除 `orders` domain 内重复 `zh_name`
  - 更新 [metadata_guide.md](/Users/butianzheng/Documents/trae_projects/ModernDataStack/docs/metadata_guide.md)
  - 更新 [operating_guide.md](/Users/butianzheng/Documents/trae_projects/ModernDataStack/docs/operating_guide.md)
  - 更新 [lessons.md](/Users/butianzheng/Documents/trae_projects/ModernDataStack/tasks/lessons.md)
  - 更新 [.gitignore](/Users/butianzheng/Documents/trae_projects/ModernDataStack/.gitignore)
- 扩展自动化测试
  - 新增 [test_metadata_loader.py](/Users/butianzheng/Documents/trae_projects/ModernDataStack/tests/test_metadata_loader.py)
  - 增强 [test_config_validator.py](/Users/butianzheng/Documents/trae_projects/ModernDataStack/tests/test_config_validator.py)
  - 增强 [test_metadata_validator.py](/Users/butianzheng/Documents/trae_projects/ModernDataStack/tests/test_metadata_validator.py)
  - 增强 [test_metadata_cli.py](/Users/butianzheng/Documents/trae_projects/ModernDataStack/tests/test_metadata_cli.py)
  - 增强 [test_integration_ops.py](/Users/butianzheng/Documents/trae_projects/ModernDataStack/tests/test_integration_ops.py)

### 本地验证

- `./.venv/bin/python -m unittest tests.test_metadata_cli tests.test_metadata_loader tests.test_metadata_validator`：通过
- `./.venv/bin/python -m unittest discover -s tests -p 'test_*.py'`：通过
  - 共 `35` 个测试
- `./.venv/bin/python ops/metadata_cli.py validate --json`：通过
  - 当前真实配置 `blocking_errors=0`
  - 核心/非核心字段字典双覆盖率均为 `100%`
  - 已生成：
    - `generated/metadata/validate_latest.json`
    - `generated/metadata/validate_latest.txt`
    - `generated/metadata/doctor_latest.json`
    - `generated/metadata/doctor_latest.txt`

### 当前达到的 P2 状态

- 配置读取入口已统一收敛到 `metadata_loader`
- schema 错误与跨文件不一致可以在 validate 阶段提前暴露
- 开启中文列头的导出对象会在 validate 阶段检查 owner domain 与实际列映射
- 自动派生产物已与手工真源分离到 `generated/`

### 范围外保留项

- `dbt yml` 全量派生
- SQL AST 扫描与字段全集反推
- metadata 强制接入主 pipeline
- GUI 管理界面

---

# 任务：实现元数据增强层 P3 使用体验增强

日期：2026-03-20
目标：让中英文映射不仅可用于导出，也可统一服务于 `dbt docs`、核心中文分析视图、metadata 交付产物与双语展示。

## 计划

- [x] 将 P3 计划同步到 `tasks/todo.md`
- [x] 新增 `metadata_cli sync-dbt-docs`，仅补已有 dbt yml 的空 description
- [x] 新增核心 mart 中文分析视图生成与刷新能力
- [x] 新增 metadata 导出产物与过滤参数
- [x] 统一双语展示格式到 docs / analysis views / metadata 导出
- [x] 补测试、文档、真实产物与本地验证

## 审查结论

### 已完成项

- 新增 P3 helper 能力
  - 新增 [metadata_p3.py](/Users/butianzheng/Documents/trae_projects/ModernDataStack/ops/metadata_p3.py)
  - 收敛双语字段格式、dbt docs 补缺、中文分析视图生成、metadata 导出
- 增强 CLI 入口
  - 更新 [metadata_cli.py](/Users/butianzheng/Documents/trae_projects/ModernDataStack/ops/metadata_cli.py)
  - 新增 `sync-dbt-docs`
  - 新增 `refresh-analysis-views`
  - 新增 `export-assets`
- 完成 dbt docs 补缺
  - 更新 [dbt_project/models/staging/_staging.yml](/Users/butianzheng/Documents/trae_projects/ModernDataStack/dbt_project/models/staging/_staging.yml)
  - 更新 [dbt_project/models/intermediate/_intermediate.yml](/Users/butianzheng/Documents/trae_projects/ModernDataStack/dbt_project/models/intermediate/_intermediate.yml)
  - 更新 [dbt_project/models/marts/_marts.yml](/Users/butianzheng/Documents/trae_projects/ModernDataStack/dbt_project/models/marts/_marts.yml)
  - 实际补齐 `22` 个空列 description
  - 保留 `1` 个冲突列未自动补齐：`int_contract_process.order_id`
- 完成核心中文分析视图
  - 新增 [analysis_zh_contract_tracking.sql](/Users/butianzheng/Documents/trae_projects/ModernDataStack/dbt_project/models/analysis_zh/analysis_zh_contract_tracking.sql)
  - 新增 [analysis_zh_process_summary.sql](/Users/butianzheng/Documents/trae_projects/ModernDataStack/dbt_project/models/analysis_zh/analysis_zh_process_summary.sql)
  - 已刷新 DuckDB 中：
    - `analysis_zh.analysis_zh_contract_tracking`
    - `analysis_zh.analysis_zh_process_summary`
- 完成 metadata 导出产物
  - 生成 `generated/metadata/exports/field_dictionary.*`
  - 生成 `generated/metadata/exports/domain_registry.*`
  - 生成 `generated/metadata/exports/coverage_summary.*`
  - 生成 `generated/metadata/exports/missing_fields.*`
  - 生成 `generated/metadata/exports/metadata_assets.xlsx`
  - 生成核心对象说明书：
    - `generated/metadata/exports/core_domain_handbooks/orders.*`
    - `generated/metadata/exports/core_domain_handbooks/capacity_plan.*`
- 更新文档与经验
  - 更新 [metadata_guide.md](/Users/butianzheng/Documents/trae_projects/ModernDataStack/docs/metadata_guide.md)
  - 更新 [operating_guide.md](/Users/butianzheng/Documents/trae_projects/ModernDataStack/docs/operating_guide.md)
  - 更新 [lessons.md](/Users/butianzheng/Documents/trae_projects/ModernDataStack/tasks/lessons.md)
- 扩展自动化测试
  - 新增 [test_metadata_p3.py](/Users/butianzheng/Documents/trae_projects/ModernDataStack/tests/test_metadata_p3.py)
  - 增强 [test_metadata_cli.py](/Users/butianzheng/Documents/trae_projects/ModernDataStack/tests/test_metadata_cli.py)

### 本地验证

- `./.venv/bin/python -m unittest tests.test_metadata_p3 tests.test_metadata_cli tests.test_metadata_loader tests.test_metadata_validator`：通过
- `./.venv/bin/python -m unittest discover -s tests -p 'test_*.py'`：通过
  - 共 `39` 个测试
- `./.venv/bin/python ops/metadata_cli.py sync-dbt-docs --json`：通过
  - `updated_count=22`
  - `skipped_columns=1`
- `./.venv/bin/python ops/metadata_cli.py refresh-analysis-views --json`：通过
  - 生成 `2` 个核心中文分析视图
  - dbt build `PASS=2`
- `./.venv/bin/python ops/metadata_cli.py export-assets --json`：通过
  - 导出文件 `13` 个
  - 核心对象说明书 `2` 份
- `make dbt-docs`：通过
  - `manifest.json / catalog.json / index.html` 均存在
- `./.venv/bin/python ops/metadata_cli.py validate --json`：通过
  - `blocking_errors=0`
  - `warnings=0`

### 当前达到的 P3 状态

- 中英文映射已同时服务于导出、dbt docs、核心中文分析视图和 metadata 交付产物
- DBeaver 可直接查询 `analysis_zh.analysis_zh_*` 中文列视图
- dbt docs 可逐步通过 `sync-dbt-docs` 做“补缺式”完善，不覆盖人工说明
- 字段字典、domain 清单、核心对象说明书可直接用于 BI 交付、字段解释和对账说明

### 范围外保留项

- dbt yml 全量派生
- intermediate 模型 owner 自动推断
- GUI 检索与在线搜索
- metadata 强制接入主 pipeline

---

# 任务：缺陷收敛与使用体验优化

日期：2026-03-20
目标：在不扩大功能边界的前提下，优先收敛已知缺陷、降低日常维护门槛、提升 CLI 与文档使用体验，让当前 P0-P3 能力更稳、更易用。

## 计划

- [x] 收敛 DuckDB 元数据命令并发锁问题
- [x] 收敛 `canonical_name` 冲突场景下的映射解析与提示
- [x] 增强 `metadata` 常用命令入口与输出可读性
- [x] 补齐中文导出 / 中文视图 / 字段维护流程的操作示例
- [x] 补测试并完成一轮回归验证

## 建议范围

### 缺陷收敛

- 为 `metadata_cli validate/doctor` 的 DuckDB 刷新增加轻量串行化或有限重试，避免并发执行时出现文件锁冲突
- 优化 `sync-dbt-docs` 的字段匹配策略
  - 优先按 `model owner domain -> canonical_name` 定位
  - 仅在仍有歧义时保守跳过并给出明确提示
- 将“冲突映射 / 锁冲突 / 缺失映射”提示统一成更容易处理的文案

### 使用体验优化

- 为 Makefile 增加常用 metadata 快捷入口
  - `make metadata-validate`
  - `make metadata-doctor`
  - `make metadata-sync-dbt-docs`
  - `make metadata-refresh-analysis`
  - `make metadata-export-assets`
- 优化 CLI 文本摘要
  - 更清晰区分 `blocking / warning / suggestion`
  - 补充“下一步该做什么”的简短提示
- 补文档示例
  - `export.yaml` 中 `header_mode: zh | en_zh` 的推荐写法
  - 新增字段/新增 source/新增中文导出的固定操作流程
  - 中文分析视图与 metadata 导出产物的使用入口

## 非目标

- 不新增 GUI
- 不扩展字段字典 schema
- 不把 metadata 强制接入主 pipeline
- 不做 dbt yml 全量自动派生
- 不自动覆盖已有 stg SQL / dbt yml

## 审查结论

### 已完成项

- 收敛 DuckDB 元数据刷新锁冲突
  - 更新 [metadata_cli.py](/Users/butianzheng/Documents/trae_projects/ModernDataStack/ops/metadata_cli.py)
  - 为 `validate / doctor` 增加 DuckDB 锁冲突有限重试
  - 文本摘要补充“下一步”提示
- 收敛冲突映射解析
  - 更新 [metadata_loader.py](/Users/butianzheng/Documents/trae_projects/ModernDataStack/ops/metadata_loader.py)
  - 为 dbt 模型补充最小 `ref` 继承关系，自动推断 intermediate/analysis 模型 owner domains
  - 更新 [metadata_p3.py](/Users/butianzheng/Documents/trae_projects/ModernDataStack/ops/metadata_p3.py)
  - `sync-dbt-docs` 在同名字段冲突时优先按 owner domain 解析，仍无法确定才跳过
- 增强常用命令入口
  - 更新 [Makefile](/Users/butianzheng/Documents/trae_projects/ModernDataStack/Makefile)
  - 新增 `metadata-validate / metadata-doctor / metadata-sync-dbt-docs / metadata-refresh-analysis / metadata-export-assets`
- 补齐文档与示例
  - 更新 [metadata_guide.md](/Users/butianzheng/Documents/trae_projects/ModernDataStack/docs/metadata_guide.md)
  - 更新 [operating_guide.md](/Users/butianzheng/Documents/trae_projects/ModernDataStack/docs/operating_guide.md)
  - 新增 `header_mode` 推荐配置示例与 `make` 快捷入口说明
- 扩展自动化测试
  - 增强 [test_metadata_loader.py](/Users/butianzheng/Documents/trae_projects/ModernDataStack/tests/test_metadata_loader.py)
  - 增强 [test_metadata_p3.py](/Users/butianzheng/Documents/trae_projects/ModernDataStack/tests/test_metadata_p3.py)
  - 增强 [test_metadata_cli.py](/Users/butianzheng/Documents/trae_projects/ModernDataStack/tests/test_metadata_cli.py)

### 本地验证

- `./.venv/bin/python -m unittest discover -s tests -p 'test_*.py'`：通过
  - 共 `42` 个测试
- `make help`：通过
  - 新增 metadata 快捷入口可见
- `make metadata-validate`：通过
- `make metadata-doctor`：通过
- 并行触发 `metadata-validate + metadata-doctor`：通过
  - DuckDB 锁冲突未再导致命令失败
- `make metadata-sync-dbt-docs`：通过
  - 当前已幂等，`updated_count=0`
- `make dbt-docs`：通过
  - `manifest.json / catalog.json / index.html` 均存在
- `make smoke-json`：通过
  - `dbt build PASS=53`
  - `dbt test PASS=40`
  - pipeline 最终状态 `completed`

### 当前达到的状态

- metadata 常用命令在日常并发使用场景下更稳，不再因短暂 DuckDB 文件锁直接失败
- `sync-dbt-docs` 已能自动补齐 `int_contract_process.order_id`，此前遗留冲突项已收敛
- 团队可直接通过 `make metadata-*` 使用 metadata 能力，使用门槛更低
- 文档已补充导出列头示例、固定维护流程与排障口径

---

# 任务：低风险体验增强

日期：2026-03-20
目标：在不改动主链路和校验边界的前提下，增强 `doctor` 的优先级排序表达，以及 `export-assets` 的交付索引与说明模板，让运维和交付更直观。

## 计划

- [x] 增强 doctor 的结构化优先级排序输出
- [x] 增强 export-assets 的交付索引与说明模板
- [x] 更新文档与命令说明
- [x] 补测试并完成回归验证

## 范围

- `doctor` 增加更明确的“优先处理对象”排序与理由
- `export-assets` 增加交付索引、说明文件和更清晰的工作簿入口页
- 不修改 metadata 校验边界
- 不改变现有导出真源与主 pipeline 行为

## 审查结论

### 已完成项

- 增强 `doctor` 优先级输出
  - 更新 [metadata_validator.py](/Users/butianzheng/Documents/trae_projects/ModernDataStack/ops/metadata_validator.py)
  - 新增结构化 `priority_items`
  - 将优先级分为 `P1 / P2 / P3`
  - 保留原有 `suggestions`，同时支持更清晰的排序与理由
- 增强 CLI 展示
  - 更新 [metadata_cli.py](/Users/butianzheng/Documents/trae_projects/ModernDataStack/ops/metadata_cli.py)
  - `doctor / validate` 文本报告新增“优先处理对象”区块
  - `export-assets` 文本摘要新增 `priority_item_count / template_file_count`
- 增强 metadata 交付模板
  - 更新 [metadata_p3.py](/Users/butianzheng/Documents/trae_projects/ModernDataStack/ops/metadata_p3.py)
  - 新增 `priority_items.*`
  - 新增 `delivery_manifest.*`
  - 新增 `delivery_readme.txt`
  - 增强 `metadata_assets.xlsx`
    - 新增 `delivery_index`
    - 新增 `usage_notes`
    - 新增 `priority_items`
  - 增强核心对象说明书 workbook
    - 新增 `overview` 入口页
- 更新文档
  - 更新 [metadata_guide.md](/Users/butianzheng/Documents/trae_projects/ModernDataStack/docs/metadata_guide.md)
  - 更新 [operating_guide.md](/Users/butianzheng/Documents/trae_projects/ModernDataStack/docs/operating_guide.md)
- 扩展自动化测试
  - 增强 [test_metadata_validator.py](/Users/butianzheng/Documents/trae_projects/ModernDataStack/tests/test_metadata_validator.py)
  - 增强 [test_metadata_cli.py](/Users/butianzheng/Documents/trae_projects/ModernDataStack/tests/test_metadata_cli.py)
  - 增强 [test_metadata_p3.py](/Users/butianzheng/Documents/trae_projects/ModernDataStack/tests/test_metadata_p3.py)

### 本地验证

- `./.venv/bin/python -m unittest tests.test_metadata_validator tests.test_metadata_cli tests.test_metadata_p3`：通过
- `./.venv/bin/python -m unittest tests.test_metadata_p3`：通过
- `./.venv/bin/python -m unittest discover -s tests -p 'test_*.py'`：通过
  - 共 `42` 个测试
- `./.venv/bin/python ops/metadata_cli.py doctor --json`：通过
  - 当前真实配置 `priority_items=0`
- `make metadata-doctor`：通过
  - 已输出“优先处理对象”区块
- `./.venv/bin/python ops/metadata_cli.py export-assets --json`：通过
  - 新增 `priority_items.*`
  - 新增 `delivery_manifest.*`
  - 新增 `delivery_readme.txt`
- `make metadata-export-assets`：通过

### 当前达到的状态

- `doctor` 不再只是“建议字符串”，而是具备可排序、可导出、可展示的结构化优先级清单
- `export-assets` 现在更像可交付包，接收方可以先看 `metadata_assets.xlsx` 和 `delivery_manifest.*`
- 核心对象说明书 workbook 增加了 `overview` 页，业务和 BI 更容易上手

---

# 任务：离线发布版前全面测试

日期：2026-03-20
目标：在封装离线发布版之前，完成一轮覆盖基础健康、metadata、dbt/docs、导出/烟测、离线包结构的全面测试，并记录结果与剩余风险。

## 计划

- [x] 复核离线发布相关命令入口与测试范围
- [x] 执行基础健康、metadata、dbt/docs、导出、smoke 全链路测试
- [x] 执行离线包构建与结构校验
- [x] 汇总结果、剩余风险并更新审查结论

## 审查结论

### 已完成项

- 完成离线发布前核心链路复核
  - 覆盖 `healthcheck / unittest / metadata validate / metadata doctor / export / dbt docs / smoke / offline bundle`
- 完成离线包双阶段校验
  - 先执行 `--skip-wheels` 验证结构化 bundle 骨架
  - 再执行完整 wheelhouse 构建，确认发布包可完整产出
- 完成结果回写与风险标注
  - 将发布前结论与环境注意事项同步到 `todo` 与 `lessons`

### 本地验证

- `make healthcheck`：通过
  - 配置文件、DuckDB、dbt profile、依赖、目录检查均 PASS
- `./.venv/bin/python -m unittest discover -s tests -p 'test_*.py'`：通过
  - 共 `42` 个测试，结果 `OK`
- `make metadata-validate`：通过
  - `blocking_errors=0`
  - `warnings=0`
  - 核心/非核心覆盖率均 `100%`
- `make metadata-doctor`：通过
  - `priority_items=0`
  - “优先处理对象”为空
- `./.venv/bin/python ops/run_export.py --json`：通过
  - `success_count=2`
  - `fail_count=0`
- `make dbt-docs`：通过
  - `manifest.json / catalog.json / index.html` 均存在
- `make smoke-json`：通过
  - `dbt build PASS=53`
  - `dbt test PASS=40`
  - pipeline 最终状态 `completed`
- `./.venv/bin/python scripts/build_offline_bundle.py --force --skip-wheels --json`：通过
  - 离线包骨架与清单生成成功
- `./.venv/bin/python scripts/build_offline_bundle.py --force --json`：通过
  - 完整 wheelhouse 构建成功
  - `wheelhouse_built=true`
  - `dist/offline_bundle/install_offline_bundle.sh` 可执行
  - `dist/offline_bundle/bundle_manifest.json` 存在且内容完整

### 发布前结论

- 当前项目已通过离线发布前所需的基础健康、自动化测试、metadata 闭环、导出、dbt docs、smoke 与离线包构建验证。
- 从本轮结果看，离线发布版具备打包与交付条件，没有发现阻断发布的功能性缺陷。

### 剩余风险与注意项

- wheelhouse 完整构建依赖外网访问 Python 包源；默认沙箱环境会因网络受限失败，这不属于项目逻辑缺陷。
- 正式发布机或打包环境需要具备外网访问能力，或提前准备可用 wheelhouse 缓存。

---

# 任务：封装离线发布版最终收口检查与交付清单确认

日期：2026-03-20
目标：在离线发布版正式交付前，确认 bundle 安装链路、smoke 可执行性、交付清单完整性，并收敛发布前最后一批低风险缺陷。

## 计划

- [x] 复核 bundle 结构、安装脚本与交付文档
- [x] 执行隔离目录离线安装验证
- [x] 收敛安装与 smoke 链路上的发布缺陷
- [x] 回写交付清单确认结论与剩余注意项

## 审查结论

### 已完成项

- 复核最终交付物结构
  - 确认 `install_offline_bundle.sh / bundle_manifest.json / wheelhouse / project/` 均已纳入 bundle
  - 在 [release_guide.md](/Users/butianzheng/Documents/trae_projects/ModernDataStack/docs/release_guide.md) 增加明确交付清单
- 收敛离线安装噪音
  - 更新 [bootstrap_env.sh](/Users/butianzheng/Documents/trae_projects/ModernDataStack/scripts/bootstrap_env.sh)
  - 离线模式下跳过 `pip` 在线升级，避免安装阶段额外访问外网
- 收敛 smoke 顺序缺陷
  - 更新 [run_smoke.py](/Users/butianzheng/Documents/trae_projects/ModernDataStack/ops/run_smoke.py)
  - `smoke` 改为“预检查 + pipeline 主链路”，不再在空库上先跑 `dbt build/test`
- 补充自动化测试
  - 更新 [test_build_offline_bundle.py](/Users/butianzheng/Documents/trae_projects/ModernDataStack/tests/test_build_offline_bundle.py)
  - 新增 [test_run_smoke.py](/Users/butianzheng/Documents/trae_projects/ModernDataStack/tests/test_run_smoke.py)

### 关键发现与修复

- 发现问题 1：离线安装脚本在 `WHEELHOUSE_DIR` 模式下仍尝试在线升级 `pip`
  - 影响：离线安装日志出现联网重试，存在伪离线行为
  - 处理：离线模式直接跳过 `pip` 升级
- 发现问题 2：`make smoke` 先跑 `dbt build/test`，再跑 `pipeline`
  - 影响：新安装空库执行 smoke 失败，发布指南中的“安装后 make smoke”不成立
  - 处理：改为先执行 `pipeline`，再从 pipeline 结果回填 smoke 摘要

### 本地验证

- `./.venv/bin/python -m unittest tests.test_run_smoke tests.test_build_offline_bundle`：通过
  - 共 `3` 个测试
- `make smoke-json`：通过
  - `dbt build PASS=53`
  - `dbt test PASS=40`
  - pipeline 状态 `completed`
- `./.venv/bin/python scripts/build_offline_bundle.py --force --json`：通过
  - `wheelhouse_built=true`
- 隔离目录离线安装验证：通过
  - 安装目录：`/tmp/mds_offline_bundle_final.6TPFjZ/offline_bundle`
  - 安装日志已确认 `离线模式跳过 pip 升级`
- 安装后 `make smoke-json`：通过
  - 首次空库安装即可完成 ingestion -> dbt build/test -> quality -> reconciliation -> hist archive
  - pipeline 状态 `completed`

### 交付清单确认

- 最终交付目录：`dist/offline_bundle/`
- 入口脚本：`dist/offline_bundle/install_offline_bundle.sh`
- 交付清单：`dist/offline_bundle/bundle_manifest.json`
- 离线依赖：`dist/offline_bundle/wheelhouse/`
- 项目本体：`dist/offline_bundle/project/`
- 配置模板：`dist/offline_bundle/project/conf/db2.yaml.example`
- 发布说明：`dist/offline_bundle/project/docs/release_guide.md`

### 当前结论

- 当前离线发布版已经完成“构建 -> 安装 -> 初始化 -> smoke”全链路闭环验证。
- 发布前最后一批低风险缺陷已收敛，交付清单明确，现阶段可以进入正式封装与交付。

---

# 任务：正式封装与交付，并补充全流程使用说明

日期：2026-03-20
目标：生成正式交付压缩包，并把最终用户可直接使用的全流程详细说明文档纳入离线发布版。

## 计划

- [x] 补充离线发布版全流程详细使用说明
- [x] 为说明文档补齐入口并接入安装提示
- [x] 生成正式压缩交付物
- [x] 验证说明文档已进入离线发布版并回写结论

## 审查结论

### 已完成项

- 新增详细使用文档
  - 新增 [offline_bundle_usage_guide.md](/Users/butianzheng/Documents/trae_projects/ModernDataStack/docs/offline_bundle_usage_guide.md)
  - 覆盖解压、安装、首次验收、真实源配置、日常运行、导出、metadata、升级回滚、排障
- 补齐文档入口
  - 更新 [release_guide.md](/Users/butianzheng/Documents/trae_projects/ModernDataStack/docs/release_guide.md)
  - 更新 [README.md](/Users/butianzheng/Documents/trae_projects/ModernDataStack/README.md)
  - 更新 [install_offline_bundle.sh](/Users/butianzheng/Documents/trae_projects/ModernDataStack/scripts/install_offline_bundle.sh)
  - 安装完成后会直接提示 `docs/offline_bundle_usage_guide.md`
- 完成正式封装
  - 更新 [build_offline_bundle.py](/Users/butianzheng/Documents/trae_projects/ModernDataStack/scripts/build_offline_bundle.py)
  - 构建时同时输出目录版 `dist/offline_bundle/` 与压缩包 `dist/offline_bundle.zip`
- 扩展验证
  - 更新 [test_build_offline_bundle.py](/Users/butianzheng/Documents/trae_projects/ModernDataStack/tests/test_build_offline_bundle.py)
  - 校验详细使用说明已被打入离线包

### 本地验证

- `./.venv/bin/python -m unittest tests.test_build_offline_bundle`：通过
- `./.venv/bin/python scripts/build_offline_bundle.py --force --json`：通过
  - 目录产物：`dist/offline_bundle/`
  - 压缩产物：`dist/offline_bundle.zip`
  - `wheelhouse_built=true`
- 压缩包核对：通过
  - `offline_bundle/install_offline_bundle.sh`
  - `offline_bundle/bundle_manifest.json`
  - `offline_bundle/project/docs/offline_bundle_usage_guide.md`
- 当前压缩包大小：约 `76M`

### 最终交付物

- 主要交付包：`dist/offline_bundle.zip`
- 展开目录：`dist/offline_bundle/`
- 使用说明入口：`dist/offline_bundle/project/docs/offline_bundle_usage_guide.md`
- 发布说明入口：`dist/offline_bundle/project/docs/release_guide.md`

### 当前结论

- 当前项目已完成正式封装，可直接以 `dist/offline_bundle.zip` 作为标准交付物。
- 详细使用说明已随包交付，接收方可按文档独立完成安装、验收和日常运行。

---

# 任务：补齐 Windows 离线发布版能力

日期：2026-03-23
目标：补齐面向 Windows 10 x64 + Python 3.12 的离线发布版能力，覆盖 Windows wheelhouse、Windows 安装入口、Windows 使用文档与正式交付物。

## 计划

- [x] 实现 Windows 专用离线打包脚本
- [x] 补齐 Windows 安装脚本与常用运行入口
- [x] 补齐 Windows 离线使用文档并接入发布说明
- [x] 完成本地构建验证并更新审查结论

## 审查结论

### 已完成项

- 新增 [build_windows_offline_bundle.py](/Users/butianzheng/Documents/trae_projects/ModernDataStack/scripts/build_windows_offline_bundle.py)
  - 支持构建 `win_amd64 + Python 3.12` 目标 wheelhouse
  - 默认使用 [requirements_windows_py312.txt](/Users/butianzheng/Documents/trae_projects/ModernDataStack/scripts/requirements_windows_py312.txt)
  - 输出 `dist/offline_bundle_windows/` 与 `dist/offline_bundle_windows.zip`
- 新增 Windows 安装与环境入口
  - [install_offline_bundle.bat](/Users/butianzheng/Documents/trae_projects/ModernDataStack/scripts/install_offline_bundle.bat)
  - [bootstrap_env.bat](/Users/butianzheng/Documents/trae_projects/ModernDataStack/scripts/bootstrap_env.bat)
- 新增 Windows 使用说明 [windows_offline_bundle_usage_guide.md](/Users/butianzheng/Documents/trae_projects/ModernDataStack/docs/windows_offline_bundle_usage_guide.md)
- 更新发布入口与说明
  - [Makefile](/Users/butianzheng/Documents/trae_projects/ModernDataStack/Makefile)
  - [README.md](/Users/butianzheng/Documents/trae_projects/ModernDataStack/README.md)
  - [release_guide.md](/Users/butianzheng/Documents/trae_projects/ModernDataStack/docs/release_guide.md)
- 补充并通过 Windows 打包回归测试 [test_build_windows_offline_bundle.py](/Users/butianzheng/Documents/trae_projects/ModernDataStack/tests/test_build_windows_offline_bundle.py)
  - 校验包结构
  - 校验 CLI 直接执行入口
  - 校验默认依赖清单选择

### 本地验证

- `./.venv/bin/python -m unittest tests.test_build_windows_offline_bundle tests.test_build_offline_bundle`：通过
  - 共 `4` 个测试
- `python3 scripts/build_windows_offline_bundle.py --force --json`：通过
  - 已成功下载 Windows `cp312 win_amd64` 轮子
  - 已生成 [offline_bundle_windows](/Users/butianzheng/Documents/trae_projects/ModernDataStack/dist/offline_bundle_windows) 与 [offline_bundle_windows.zip](/Users/butianzheng/Documents/trae_projects/ModernDataStack/dist/offline_bundle_windows.zip)
- 产物核对：通过
  - [bundle_manifest.json](/Users/butianzheng/Documents/trae_projects/ModernDataStack/dist/offline_bundle_windows/bundle_manifest.json)
  - [install_offline_bundle.bat](/Users/butianzheng/Documents/trae_projects/ModernDataStack/dist/offline_bundle_windows/install_offline_bundle.bat)
  - [windows_offline_bundle_usage_guide.md](/Users/butianzheng/Documents/trae_projects/ModernDataStack/dist/offline_bundle_windows/project/docs/windows_offline_bundle_usage_guide.md)

### 当前结论

- Windows 离线发布版已具备正式交付能力，目标环境为 `Windows 10 x64 + Python 3.12`。
- 当前标准交付物为 [offline_bundle_windows.zip](/Users/butianzheng/Documents/trae_projects/ModernDataStack/dist/offline_bundle_windows.zip)。
- 当前主机是 macOS，只完成了构建与产物核对，未在本机实际执行 `.bat` 安装流程；最终安装验收需在 Windows 离线电脑按文档再跑一遍。

---

# 任务：补充 Windows PowerShell 安装入口

日期：2026-03-23
目标：为 Windows 离线发布包补充 PowerShell 安装脚本，避免仅依赖 `cmd` 入口导致的执行不畅，并同步更新文档与回归验证。

## 计划

- [x] 新增 PowerShell 安装脚本并与现有 `.bat` 流程保持一致
- [x] 将 PowerShell 入口纳入 Windows 离线包构建产物
- [x] 更新 Windows 使用文档与发布说明
- [x] 补充测试并完成本地验证

## 审查结论

### 已完成项

- 新增 PowerShell 安装脚本
  - [install_offline_bundle.ps1](/Users/butianzheng/Documents/trae_projects/ModernDataStack/scripts/install_offline_bundle.ps1)
  - [bootstrap_env.ps1](/Users/butianzheng/Documents/trae_projects/ModernDataStack/scripts/bootstrap_env.ps1)
- 增强 [build_windows_offline_bundle.py](/Users/butianzheng/Documents/trae_projects/ModernDataStack/scripts/build_windows_offline_bundle.py)
  - Windows 包根目录同时输出 `.bat` 与 `.ps1`
  - manifest 新增 `install_entry_powershell`
- 更新文档
  - [windows_offline_bundle_usage_guide.md](/Users/butianzheng/Documents/trae_projects/ModernDataStack/docs/windows_offline_bundle_usage_guide.md) 改为 PowerShell 主入口
  - [release_guide.md](/Users/butianzheng/Documents/trae_projects/ModernDataStack/docs/release_guide.md) 补充 `.ps1` 交付项
- 补充 Windows 打包测试 [test_build_windows_offline_bundle.py](/Users/butianzheng/Documents/trae_projects/ModernDataStack/tests/test_build_windows_offline_bundle.py)
  - 校验 `install_offline_bundle.ps1`
  - 校验 `bootstrap_env.ps1`
  - 校验 manifest 中 PowerShell 入口字段

### 本地验证

- `./.venv/bin/python -m unittest tests.test_build_windows_offline_bundle tests.test_build_offline_bundle`：通过
  - 共 `5` 个测试
- `python3 scripts/build_windows_offline_bundle.py --force --json`：通过
  - 已重新生成正式 Windows 离线包
- 产物核对：通过
  - [install_offline_bundle.ps1](/Users/butianzheng/Documents/trae_projects/ModernDataStack/dist/offline_bundle_windows/install_offline_bundle.ps1)
  - [bootstrap_env.ps1](/Users/butianzheng/Documents/trae_projects/ModernDataStack/dist/offline_bundle_windows/project/scripts/bootstrap_env.ps1)
  - [bundle_manifest.json](/Users/butianzheng/Documents/trae_projects/ModernDataStack/dist/offline_bundle_windows/bundle_manifest.json)
  - [offline_bundle_windows.zip](/Users/butianzheng/Documents/trae_projects/ModernDataStack/dist/offline_bundle_windows.zip)

### 当前结论

- Windows 离线包现在提供 PowerShell 一等入口，推荐在离线电脑使用 `install_offline_bundle.ps1` 安装。
- 兼容入口 `install_offline_bundle.bat` 继续保留。
- 已修复 PowerShell 提示文案中的字符串转义问题，避免脚本在解析阶段报“字符串缺少终止符”。

---

# 任务：切换 Windows 离线安装主入口到 Python

日期：2026-03-23
目标：将 Windows 离线发布包的安装主入口切换为 `install_offline_bundle.py`，避免继续依赖 PowerShell/cmd 解析差异；`.ps1/.bat` 仅保留为薄封装。

## 计划

- [x] 新增 Python 安装器并覆盖现有安装闭环
- [x] 调整 `.ps1/.bat` 为调用 Python 安装器的薄封装
- [x] 更新测试、文档与发布说明
- [x] 重新生成正式 Windows 离线包并记录结果

## 审查结论

### 已完成项

- 新增 Windows Python 主安装器 [install_offline_bundle.py](/Users/butianzheng/Documents/trae_projects/ModernDataStack/scripts/install_offline_bundle.py)
  - 负责复制 `db2.yaml`
  - 创建 `.venv`
  - 从 `wheelhouse` 离线安装依赖
  - 初始化 DuckDB
- 调整 Windows 包根入口
  - [install_offline_bundle.ps1](/Users/butianzheng/Documents/trae_projects/ModernDataStack/scripts/install_offline_bundle.ps1) 改为 PowerShell 薄封装
  - [install_offline_bundle.bat](/Users/butianzheng/Documents/trae_projects/ModernDataStack/scripts/install_offline_bundle.bat) 改为 cmd 薄封装
- 增强 [build_windows_offline_bundle.py](/Users/butianzheng/Documents/trae_projects/ModernDataStack/scripts/build_windows_offline_bundle.py)
  - 发布包根目录新增 `install_offline_bundle.py`
  - manifest 新增 `install_entry_python`
- 更新文档
  - [windows_offline_bundle_usage_guide.md](/Users/butianzheng/Documents/trae_projects/ModernDataStack/docs/windows_offline_bundle_usage_guide.md) 改为默认使用 `python .\install_offline_bundle.py`
  - [release_guide.md](/Users/butianzheng/Documents/trae_projects/ModernDataStack/docs/release_guide.md) 补充 Python 主入口
- 扩展 Windows 打包测试 [test_build_windows_offline_bundle.py](/Users/butianzheng/Documents/trae_projects/ModernDataStack/tests/test_build_windows_offline_bundle.py)
  - 校验 `install_offline_bundle.py`
  - 校验 `.ps1/.bat` 薄封装
  - 校验 manifest 中 Python 入口字段

### 本地验证

- `./.venv/bin/python -m unittest tests.test_build_windows_offline_bundle tests.test_build_offline_bundle`：通过
  - 共 `6` 个测试
- `python3 scripts/build_windows_offline_bundle.py --force --json`：通过
  - 已重新生成正式 Windows 离线包
- 产物核对：通过
  - [install_offline_bundle.py](/Users/butianzheng/Documents/trae_projects/ModernDataStack/dist/offline_bundle_windows/install_offline_bundle.py)
  - [install_offline_bundle.ps1](/Users/butianzheng/Documents/trae_projects/ModernDataStack/dist/offline_bundle_windows/install_offline_bundle.ps1)
  - [install_offline_bundle.bat](/Users/butianzheng/Documents/trae_projects/ModernDataStack/dist/offline_bundle_windows/install_offline_bundle.bat)
  - [bundle_manifest.json](/Users/butianzheng/Documents/trae_projects/ModernDataStack/dist/offline_bundle_windows/bundle_manifest.json)
  - [offline_bundle_windows.zip](/Users/butianzheng/Documents/trae_projects/ModernDataStack/dist/offline_bundle_windows.zip)

### 当前结论

- Windows 离线安装主入口已切换为 Python，推荐在离线电脑执行 `python .\install_offline_bundle.py`。
- `PowerShell/cmd` 入口继续保留，但只负责调用 Python 安装器，不再承载安装逻辑。
