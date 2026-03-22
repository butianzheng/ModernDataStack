# DuckDB 离线数据平台（融合方案）完整工程级设计文档

版本：v1.0
定位：全新项目开发蓝图（Offline Modern Data Stack / 工程实施版）

技术核心： Python Ingestion + DuckDB + dbt + Lightweight Ops

目标：

- 完全离线运行
- 单机数据库
- 自动化数据接入
- SQL 建模标准化
- 可维护配置体系
- 可扩展质量与运维体系
- 便于 Claude Code / Codex 分模块开发

本文档用于：

- 作为项目级 `ARCHITECTURE.md`
- 作为 Claude Code / Codex 开发蓝图
- 作为工程实施设计说明
- 作为后续 README / docs/architecture 基础文档

---

# 0 设计目标与边界

## 0.1 项目目标

在完全离线、单机运行的前提下，构建一套具备现代数据平台核心能力的数据系统，支持：

- DB2 / CSV / Excel / 本地文件接入
- DuckDB 单文件分析存储
- dbt 分层建模
- 轻量编排与日志
- 数据质量检查
- 导出、对账、分析

目标不是做一个“脚本集合”，而是建立一个**结构清晰、职责分离、可持续扩展**的本地数据平台。

## 0.2 非目标

以下能力不作为首期目标：

- 多用户并发写入事务系统
- Web UI 运维平台
- 实时流式处理
- 分布式调度系统
- 复杂权限管理
- 在线服务化 API 网关

## 0.3 设计原则

1. 自动化优先，减少重复手工维护
2. SQL 为中心，业务逻辑尽量集中在 dbt 模型层
3. 配置最小化，防止 YAML 膨胀
4. 单机可运行，避免重型依赖
5. 模块解耦，便于 agent 分包开发
6. 可验证优先，任何链路都要能对账与回归

---

# 1 总体架构（Overall Architecture）

系统整体主线：

```text
数据源
(DB2 / CSV / Excel / API导出文件)
        │
        ▼
Python Ingestion Layer
        │
        ▼
DuckDB Storage Layer
        │
        ▼
dbt Modeling Layer
        │
        ▼
Ops Pipeline Layer
        │
        ▼
Export / BI / Analysis
```

## 1.1 总体架构图（TXT）

```text
┌───────────────────────────────────────────────────────────────────────┐
│                   DuckDB 离线数据平台（新融合方案）                   │
│                                                                       │
│           Python Ingestion + DuckDB + dbt + Lightweight Ops           │
└───────────────────────────────────────────────────────────────────────┘

外部数据源
┌───────────────┬───────────────┬───────────────┬───────────────┐
│ DB2 数据库    │ CSV 文件      │ Excel 文件    │ API / 导出文件 │
│ 业务系统      │ 手工补充数据  │ 计划数据      │ 中间系统数据   │
└──────┬────────┴──────┬────────┴──────┬────────┴──────┬────────┘
       │               │               │               │
       ▼               ▼               ▼               ▼

┌───────────────────────────────────────────────────────────────────────┐
│                          Ingestion 接入层                             │
│-----------------------------------------------------------------------│
│ Source Registry                                                       │
│  - sources.yaml                                                       │
│                                                                       │
│ Extractors                                                            │
│  - DB2 Extractor                                                      │
│  - CSV Loader                                                         │
│  - Excel Loader                                                       │
│                                                                       │
│ Schema Manager                                                        │
│  - 自动建表                                                           │
│  - 自动补列                                                           │
│  - 类型检查                                                           │
│                                                                       │
│ Raw Loader                                                            │
│  - 写入 DuckDB                                                        │
│  - 记录 ingestion log                                                 │
└──────────────────────────────┬────────────────────────────────────────┘
                               │
                               ▼

┌───────────────────────────────────────────────────────────────────────┐
│                           DuckDB 存储层                               │
│-----------------------------------------------------------------------│
│ raw schema                                                            │
│   - raw_db2_orders                                                    │
│   - raw_db2_process                                                   │
│   - raw_db2_materials                                                 │
│   - raw_file_capacity                                                 │
│                                                                       │
│ marts schema                                                          │
│   - mart_contract_tracking                                            │
│   - mart_material_tracking                                            │
│   - mart_process_summary                                              │
│                                                                       │
│ ops schema                                                            │
│   - ops_batch                                                         │
│   - ops_ingestion_log                                                 │
│   - ops_export_log                                                    │
│   - ops_quality_log                                                   │
└──────────────────────────────┬────────────────────────────────────────┘
                               │
                               ▼

┌───────────────────────────────────────────────────────────────────────┐
│                              dbt 建模层                               │
│-----------------------------------------------------------------------│
│ sources                                                               │
│ staging                                                               │
│ intermediate                                                          │
│ marts                                                                 │
│                                                                       │
│ tests                                                                 │
│ snapshots                                                             │
│ macros                                                                │
└──────────────────────────────┬────────────────────────────────────────┘
                               │
                               ▼

┌───────────────────────────────────────────────────────────────────────┐
│                         轻量编排层（Ops CLI）                         │
│-----------------------------------------------------------------------│
│ run_pipeline.py                                                       │
│                                                                       │
│ Step1 precheck                                                        │
│ Step2 ingestion                                                       │
│ Step3 dbt build                                                       │
│ Step4 dbt test                                                        │
│ Step5 quality                                                         │
│ Step6 export                                                          │
│ Step7 summary                                                         │
└──────────────────────────────┬────────────────────────────────────────┘
                               │
                               ▼

┌───────────────────────────────────────────────────────────────────────┐
│                                输出层                                 │
│-----------------------------------------------------------------------│
│ CSV / Excel 导出                                                      │
│ DBeaver 查询                                                          │
│ BI / Tableau                                                          │
│ 数据分析 / 对账 / 报表                                                │
└───────────────────────────────────────────────────────────────────────┘
```

## 1.2 架构分层职责

### Config Layer

负责运行参数、数据源、导出规则、业务特有质量规则。

### Ingestion Layer

负责数据抽取、schema 对齐、raw 装载、接入日志。

### Storage Layer

负责 DuckDB 数据库存储 raw、mart、ops 数据。

### Modeling Layer

负责 dbt source、staging、intermediate、marts、tests、snapshots。

### Ops Layer

负责 pipeline 编排、批次控制、执行日志、对账、导出调度。

### Output Layer

负责 CSV / Excel / BI 使用与下游消费。

---

# 2 模块架构（Module Architecture）

系统分为六层：

```text
Config Layer
Ingestion Layer
Storage Layer
Modeling Layer
Ops Layer
Output Layer
```

## 2.1 模块架构图（TXT）

```text
┌─────────────────────────────────────┐
│             Config Layer            │
│-------------------------------------│
│ runtime.yaml                        │
│ sources.yaml                        │
│ export.yaml                         │
│ quality_rules.yaml                  │
└─────────────────────────────────────┘

┌─────────────────────────────────────┐
│           Ingestion Layer           │
│-------------------------------------│
│ source_base                         │
│ loader_base                         │
│ schema_sync                         │
│ db2_extractor                       │
│ csv_loader                          │
│ excel_loader                        │
│ raw_loader                          │
└─────────────────────────────────────┘

┌─────────────────────────────────────┐
│            Storage Layer            │
│-------------------------------------│
│ DuckDB                              │
│ raw tables                          │
│ marts tables                        │
│ ops tables                          │
└─────────────────────────────────────┘

┌─────────────────────────────────────┐
│           Modeling Layer            │
│-------------------------------------│
│ dbt sources                         │
│ staging models                      │
│ intermediate models                 │
│ marts models                        │
│ dbt tests                           │
│ dbt snapshots                       │
│ dbt macros                          │
└─────────────────────────────────────┘

┌─────────────────────────────────────┐
│             Ops Layer               │
│-------------------------------------│
│ run_pipeline                        │
│ run_ingestion                       │
│ run_dbt                             │
│ run_export                          │
│ run_quality                         │
│ reconciliation                      │
│ healthcheck                         │
└─────────────────────────────────────┘

┌─────────────────────────────────────┐
│            Output Layer             │
│-------------------------------------│
│ CSV export                          │
│ Excel export                        │
│ BI                                  │
│ Analysis                            │
│ Reconciliation files                │
└─────────────────────────────────────┘
```

## 2.2 模块职责细化

### 2.2.1 Config Layer

#### runtime.yaml

负责：

- DuckDB 文件路径
- 日志路径
- 导出目录
- 默认运行环境
- 默认 batch 参数

#### sources.yaml

负责：

- 数据源定义
- 源表注册
- 增量策略
- 主键 / 业务键
- source → raw 映射

#### export.yaml

负责：

- 导出对象
- 导出格式
- 文件路径
- 命名规则
- 过滤条件

#### quality\_rules.yaml

只保留业务特有质量规则：

- 波动阈值
- 对账规则
- 特定业务异常规则

### 2.2.2 Ingestion Layer

负责：

- 从 DB2 / CSV / Excel 抽取数据
- 判断 load mode
- 自动建表 / 自动补列
- 写入 raw 表
- 写入接入日志

### 2.2.3 Storage Layer

使用 DuckDB 单文件数据库，建议逻辑分区：

- raw：原始镜像表
- mart：主题输出表
- ops：日志与批次表
- hist：可选历史表

### 2.2.4 Modeling Layer

采用 dbt 模型分层：

- source：raw 入口定义
- staging：标准化、命名、类型统一
- intermediate：多表 join 与复用业务逻辑
- marts：主题结果表 / 导出表

### 2.2.5 Ops Layer

负责：

- 执行 pipeline
- 串联 ingestion → dbt → export
- 记录批次状态
- 做业务对账与质量检查
- 输出运行摘要

### 2.2.6 Output Layer

负责：

- CSV / Excel 文件导出
- DBeaver / BI 查询
- 本地分析结果消费

---

# 3 数据流（Data Flow）

## 3.1 主数据流图（TXT）

```text
DB2 / CSV / Excel
        │
        ▼
Extractor
        │
        ▼
Source Normalization
        │
        ▼
Schema Sync
        │
        ▼
Raw Loader
        │
        ▼
DuckDB raw tables
        │
        ▼
dbt sources
        │
        ▼
dbt staging
        │
        ▼
dbt intermediate
        │
        ▼
dbt marts
        │
        ▼
Export / BI / Analysis
```

## 3.2 详细数据流图（TXT）

```text
[DB2 业务表] -------------------------┐
                                     │
[CSV 补充文件] ----------------------┼------> [Ingestion Extract]
                                     │
[Excel 计划文件] --------------------┘
                                              │
                                              ▼
                                    [Source Normalization]
                                    - 统一表注册
                                    - 识别增量模式
                                    - 识别主键/业务键
                                              │
                                              ▼
                                       [Schema Sync]
                                    - 目标表不存在 → 自动建表
                                    - 发现新字段   → 自动补列
                                    - 类型变化     → 检查/告警
                                              │
                                              ▼
                                       [Raw Load to DuckDB]
                                    - raw_db2_orders
                                    - raw_db2_process
                                    - raw_db2_materials
                                    - raw_file_capacity
                                              │
                                              ▼
                                     [dbt source 定义层]
                                    - 声明 raw source
                                    - 作为模型入口
                                              │
                                              ▼
                                       [dbt staging]
                                    - 字段重命名
                                    - 类型转换
                                    - 基础清洗
                                              │
                                              ▼
                                     [dbt intermediate]
                                    - 多表 join
                                    - 业务规则组合
                                    - 公共逻辑复用
                                              │
                                              ▼
                                         [dbt marts]
                                    - mart_contract_tracking
                                    - mart_material_tracking
                                    - mart_process_summary
                                              │
                   ┌──────────────────────────┼──────────────────────────┐
                   │                          │                          │
                   ▼                          ▼                          ▼
          [CSV / Excel 导出]         [DBeaver 查询]             [本地 BI / Tableau]
                   │                          │                          │
                   └──────────────┬───────────┴──────────────┬───────────┘
                                  ▼                          ▼
                           [业务使用 / 对账]           [分析 / 汇报 / 看板]
```

## 3.3 数据对象流转规则

### raw 层

- 保留源表原始语义
- 不做复杂业务逻辑
- 允许自动补列
- 不自动删除列

### staging 层

- 只做标准化与字段清洗
- 不承载复杂业务分支
- 作为统一语义入口

### intermediate 层

- 承载公共 join / 复用计算
- 不直接给下游导出使用

### marts 层

- 面向主题分析与导出
- 字段语义稳定
- 允许业务直接消费

---

# 4 运行流（Pipeline Flow）

## 4.1 总体运行流图（TXT）

```text
python run_pipeline.py
        │
        ▼
Step1 Precheck
 - 检查配置
 - 检查 DuckDB
 - 检查 dbt 环境
        │
        ▼
Step2 Ingestion
 - 抽取 DB2
 - 抽取 CSV
 - 抽取 Excel
 - schema sync
 - raw load
        │
        ▼
Step3 dbt build
 - staging
 - intermediate
 - marts
        │
        ▼
Step4 dbt test
 - not_null
 - unique
 - relationships
 - accepted_values
        │
        ▼
Step5 Quality Check
 - 行数检查
 - 波动检查
 - 对账检查
        │
        ▼
Step6 Export
 - CSV
 - Excel
        │
        ▼
Step7 Summary
 - batch log
 - 执行摘要
```

## 4.2 运行步骤详细说明

### Step1 Precheck

检查：

- 配置文件是否存在
- DuckDB 文件 / 路径是否可用
- 日志目录是否存在
- dbt profile 是否可用
- Python 依赖是否齐全

### Step2 Ingestion

执行：

- 遍历已启用 source
- 读取 load mode
- 进行 extract
- 执行 schema sync
- 写入 raw 表
- 写入 ops\_ingestion\_log

### Step3 dbt build

执行：

- dbt deps
- dbt build
- 生成 staging / intermediate / marts
- 失败立即中止

### Step4 dbt test

执行基础测试：

- not\_null
- unique
- relationships
- accepted\_values

### Step5 Quality Check

执行业务层质量检查：

- 行数波动阈值
- 关键指标波动
- 与历史均值比较
- 新旧对账（若有）

### Step6 Export

执行：

- 按 export.yaml 导出 mart
- CSV / Excel 文件生成
- 写入 ops\_export\_log

### Step7 Summary

执行：

- 更新 ops\_batch 状态
- 汇总成功 / 失败 step
- 输出命令行摘要

---

# 5 目录映射（Directory Mapping）

## 5.1 目录结构图（TXT）

```text
project/
│
├─ conf/
│   ├─ runtime.yaml
│   ├─ sources.yaml
│   ├─ export.yaml
│   └─ quality_rules.yaml
│
├─ ingestion/
│   ├─ base/
│   │   ├─ source_base.py
│   │   ├─ loader_base.py
│   │   └─ schema_sync.py
│   │
│   ├─ db2/
│   │   ├─ db2_client.py
│   │   ├─ db2_extractor.py
│   │   └─ db2_loader.py
│   │
│   ├─ files/
│   │   ├─ csv_loader.py
│   │   ├─ excel_loader.py
│   │   └─ file_utils.py
│   │
│   └─ jobs/
│       ├─ load_orders.py
│       ├─ load_process.py
│       └─ load_materials.py
│
├─ storage/
│   ├─ warehouse.duckdb
│   └─ bootstrap.sql
│
├─ dbt/
│   ├─ dbt_project.yml
│   ├─ profiles/
│   │   └─ profiles.yml
│   ├─ models/
│   │   ├─ sources/
│   │   ├─ staging/
│   │   ├─ intermediate/
│   │   └─ marts/
│   ├─ tests/
│   ├─ snapshots/
│   ├─ macros/
│   └─ seeds/
│
├─ ops/
│   ├─ run_pipeline.py
│   ├─ run_ingestion.py
│   ├─ run_dbt.py
│   ├─ run_export.py
│   ├─ run_quality.py
│   ├─ reconciliation.py
│   └─ healthcheck.py
│
├─ exports/
│   ├─ csv/
│   ├─ excel/
│   └─ archive/
│
├─ logs/
│   ├─ app/
│   ├─ batch/
│   └─ sql/
│
└─ docs/
    ├─ architecture/
    ├─ migration/
    └─ operating_guide/
```

## 5.2 目录与职责映射表

| 目录       | 职责        |
| ---------- | ----------- |
| conf/      | 配置        |
| ingestion/ | 数据接入    |
| storage/   | DuckDB 存储 |
| dbt/       | SQL 建模    |
| ops/       | 运行控制    |
| exports/   | 导出文件    |
| logs/      | 日志        |
| docs/      | 文档        |

---

# 6 模块交互时序图（Module Interaction Sequence）

## 6.1 简版时序图（TXT）

```text
User
 │
 │ run_pipeline
 ▼
Ops Layer
 │
 │ 调用
 ▼
Ingestion Layer
 │
 │ 读取 sources.yaml
 ▼
Source Registry
 │
 ▼
Extractor
 │
 │ DB2 / CSV / Excel
 ▼
Schema Manager
 │
 │ 自动建表 / 补列
 ▼
Raw Loader
 │
 ▼
DuckDB
 │
 │ raw tables
 ▼
dbt Layer
 │
 │ dbt build
 ▼
Staging Models
 │
 ▼
Intermediate Models
 │
 ▼
Mart Models
 │
 ▼
Export Module
 │
 ▼
CSV / Excel Files
 │
 ▼
User / BI
```

## 6.2 完整模块交互时序图（TXT）

```text
User
 │
 │ 1. 执行 python ops/run_pipeline.py --job daily
 ▼
run_pipeline.py
 │
 │ 2. 读取 runtime.yaml / sources.yaml / export.yaml
 │ 3. 生成 batch_id
 │ 4. 写入 ops_batch(started)
 ▼
run_ingestion.py
 │
 │ 5. 遍历 enabled sources
 ▼
source_base / source registry
 │
 │ 6. 根据 source_type 路由
 ├──────────────┬──────────────┬───────────────┐
 ▼              ▼              ▼               ▼
DB2 Extractor   CSV Loader     Excel Loader    Other Loader
 │              │              │
 │ 7. 抽取数据   │ 7. 读取文件   │ 7. 读取文件
 ▼              ▼              ▼
Schema Sync Manager
 │
 │ 8. 检查 raw 表是否存在
 │ 9. 不存在则自动建表
 │10. 存在则比对字段
 │11. 发现新字段则自动补列
 │12. 类型冲突则告警或中止
 ▼
Raw Loader
 │
 │13. 写入 raw_xxx 表
 │14. 写入 ops_ingestion_log
 ▼
DuckDB
 │
 │15. raw 数据准备完毕
 ▼
run_dbt.py
 │
 │16. 执行 dbt deps
 │17. 执行 dbt build
 ▼
dbt source
 │
 │18. source 指向 raw 表
 ▼
staging models
 │
 │19. 字段标准化 / 类型转换 / 清洗
 ▼
intermediate models
 │
 │20. 多表 join / 业务逻辑组合
 ▼
mart models
 │
 │21. 生成主题结果表
 ▼
dbt tests
 │
 │22. 执行 not_null / unique / relationships / accepted_values
 │23. 失败则回传错误
 ▼
run_quality.py
 │
 │24. 执行业务波动检查
 │25. 执行核心指标对账
 │26. 写入 ops_quality_log
 ▼
run_export.py
 │
 │27. 读取 export.yaml
 │28. 定位 source_model
 │29. 导出 CSV / Excel
 │30. 写入 ops_export_log
 ▼
exports/
 │
 │31. 文件输出完成
 ▼
run_pipeline.py
 │
 │32. 更新 ops_batch(completed/failed)
 │33. 输出 summary
 ▼
User / BI / DBeaver
```

## 6.3 异常路径时序图（TXT）

```text
run_pipeline.py
 │
 ├─ precheck 失败
 │    └─ 直接退出，batch 标记 failed
 │
 ├─ ingestion 失败
 │    └─ 记录 ops_ingestion_log + batch failed
 │
 ├─ dbt build 失败
 │    └─ 停止后续 test / export
 │
 ├─ dbt test 失败
 │    └─ 标记 failed，保留 mart 供排查
 │
 ├─ quality 失败
 │    └─ 可配置为 warning 或 failed
 │
 └─ export 失败
      └─ 原始建模结果保留，但 batch 记为 failed/warning
```

---

# 7 配置文件规范（Configuration Spec）

## 7.1 runtime.yaml 结构建议

```yaml
app:
  name: offline-data-platform
  env: dev
  timezone: Asia/Shanghai

paths:
  duckdb_file: storage/warehouse.duckdb
  log_dir: logs/
  export_dir: exports/

pipeline:
  default_job: daily
  stop_on_dbt_test_fail: true
  stop_on_quality_fail: false
```

## 7.2 sources.yaml 结构建议

```yaml
sources:
  - name: orders
    enabled: true
    source_type: db2
    source_table: ORDERS
    raw_table: raw_db2_orders
    load_mode: timestamp_incremental
    primary_key: ORDER_ID
    incremental_key: UPDATE_TIME

  - name: capacity_plan
    enabled: true
    source_type: excel
    file_path: data/capacity_plan.xlsx
    raw_table: raw_file_capacity
    load_mode: full_refresh
    primary_key: PLAN_ID
```

## 7.3 export.yaml 结构建议

```yaml
exports:
  - name: contract_tracking_csv
    enabled: true
    source_model: mart_contract_tracking
    format: csv
    output_path: exports/csv/
    file_name_pattern: contract_tracking_{run_date}.csv

  - name: process_summary_excel
    enabled: true
    source_model: mart_process_summary
    format: excel
    output_path: exports/excel/
    file_name_pattern: process_summary_{run_date}.xlsx
```

---

# 8 ingestion 插件架构设计

## 8.1 设计目标

让不同来源的接入逻辑可替换、可扩展、可复用。

## 8.2 插件架构图（TXT）

```text
source_base
   │
   ├─ DB2Source
   ├─ CSVSource
   ├─ ExcelSource
   └─ FutureSource

loader_base
   │
   ├─ RawDuckDBLoader
   └─ FutureLoader

schema_sync
   │
   ├─ create_table_if_not_exists
   ├─ add_missing_columns
   ├─ validate_type_changes
   └─ emit_schema_change_log
```

## 8.3 抽象接口建议

### SourceBase

- `extract()`
- `get_schema()`
- `get_primary_key()`
- `get_incremental_key()`

### LoaderBase

- `load_dataframe()`
- `replace_table()`
- `append_table()`
- `upsert_table()`（可选，首期可不做）

### SchemaSync

- `ensure_table_exists()`
- `compare_schema()`
- `apply_add_columns()`
- `check_type_change()`

---

# 9 dbt DAG 设计与命名规范

## 9.1 模型分层

### source

只声明 raw 表。

### staging

只做：

- 字段重命名
- 类型统一
- 基础清洗
- 简单空值处理

### intermediate

只做：

- 多表 join
- 公共中间逻辑
- 业务复用计算

### marts

只做：

- 主题结果表
- 导出源表
- BI 使用表

## 9.2 dbt DAG 示例图（TXT）

```text
raw_db2_orders  ───────┐
                       ├──> stg_orders ───────────────┐
raw_db2_process ───────┤                               ├──> int_contract_process ──┐
                       └──> stg_process ──────────────┘                            │
                                                                                   ├──> mart_contract_tracking
raw_db2_materials ─────────> stg_materials ───────> int_material_inventory ────────┘

raw_file_capacity ─────────> stg_capacity ────────> int_capacity_ready ───────────> mart_process_summary
```

## 9.3 命名规范

- staging：`stg_<subject>`
- intermediate：`int_<subject>_<purpose>`
- mart：`mart_<subject>_<purpose>`
- snapshot：`snap_<subject>`

---

# 10 数据质量体系设计

## 10.1 三层质量体系图（TXT）

```text
Layer 1: Ingestion Quality
 - source 是否读取成功
 - 行数是否为 0
 - schema 是否异常变化

Layer 2: Model Quality (dbt tests)
 - not_null
 - unique
 - relationships
 - accepted_values

Layer 3: Business Quality
 - 指标波动阈值
 - 对账差异
 - 历史均值偏移
```

## 10.2 质量规则分工

### ingestion 保证

- 抽取成功
- raw 表存在
- schema 对齐

### dbt 保证

- 基础结构质量
- 主键质量
- 引用完整性

### ops 保证

- 业务波动
- 与旧报表对账
- 输出文件质量

---

# 11 日志与运维体系设计

## 11.1 ops 表设计建议

### ops\_batch

字段建议：

- batch\_id
- job\_name
- started\_at
- ended\_at
- status
- summary

### ops\_ingestion\_log

字段建议：

- batch\_id
- source\_name
- raw\_table
- load\_mode
- rows\_extracted
- rows\_loaded
- schema\_changed\_flag
- status
- error\_message

### ops\_export\_log

字段建议：

- batch\_id
- export\_name
- source\_model
- output\_file
- row\_count
- status
- error\_message

### ops\_quality\_log

字段建议：

- batch\_id
- rule\_name
- target\_object
- actual\_value
- threshold
- status
- detail

## 11.2 运维原则

- 所有 step 都必须记录状态
- 失败必须能定位到对象级
- 输出文件必须有归档路径
- batch 必须可追踪

---

# 12 最小可运行闭环（MVP Pipeline）

## 12.1 MVP 目标

先打通最小闭环，不先追求全量。

## 12.2 MVP 图（TXT）

```text
1 张 DB2 核心表
        │
        ▼
1 个 ingestion job
        │
        ▼
1 张 raw 表
        │
        ▼
1 个 stg model
        │
        ▼
1 个 int model
        │
        ▼
1 个 mart model
        │
        ▼
1 个 export job
        │
        ▼
1 份 CSV / Excel 输出
        │
        ▼
1 组对账结果
```

## 12.3 MVP 验收标准

- raw 表可自动生成
- dbt build 可跑通
- dbt tests 可通过
- 导出文件可生成
- 日志表有完整记录

---

# 13 开发实施建议（给 Claude Code / Codex）

## 13.1 推荐开发顺序

### 第一阶段：骨架

- 建目录
- 建配置模板
- 初始化 DuckDB
- 初始化 dbt
- 建 ops 表

### 第二阶段：ingestion

- 实现 DB2 connector
- 实现 CSV / Excel loader
- 实现 schema sync
- 实现 raw load

### 第三阶段：dbt

- 定义 raw sources
- 建 1 套 staging / intermediate / mart
- 配 tests

### 第四阶段：ops

- run\_pipeline
- run\_ingestion
- run\_dbt
- run\_export
- run\_quality

### 第五阶段：对账与扩展

- 加对账
- 加业务质量规则
- 加导出归档
- 扩更多主题

## 13.2 拆包原则

不要给 agent 一个“做完整平台”的大任务。要拆成：

- A 包：骨架与配置
- B 包：ingestion
- C 包：dbt 模型
- D 包：ops pipeline
- E 包：导出与日志

---

# 14 最终判断

这套新融合方案的本质不是“几个工具的拼接”，而是一个适合离线单机场景的**本地现代数据平台内核**。

它的最佳价值不在于功能最全，而在于：

- 自动化覆盖关键高维护点
- DuckDB 单机部署简单
- dbt 提供成熟建模范式
- Python 保持接入层灵活性
- Ops 层足够轻，不引入重平台负担

如果后续继续扩展，建议优先增强：

1. 配置校验
2. 对账体系
3. 主题模型规范
4. 导出规则标准化
5. 历史快照策略

至此，该文档已经可以作为全新项目开发版的完整工程级设计基线。
