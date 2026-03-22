# 架构说明

## 总体架构

离线单机数据平台，技术栈：Python + DuckDB + dbt-duckdb。

```
┌─────────────┐    ┌──────────────┐    ┌─────────────┐    ┌──────────────┐
│  数据源层    │───▶│  Ingestion   │───▶│  DuckDB     │───▶│  dbt 建模    │
│ DB2/CSV/Excel│    │  接入层      │    │  存储层     │    │  转换层      │
└─────────────┘    └──────────────┘    └─────────────┘    └──────┬───────┘
                                                                 │
                   ┌──────────────┐    ┌─────────────┐           │
                   │  导出层      │◀───│  Marts      │◀──────────┘
                   │ CSV/Excel    │    │  主题表     │
                   └──────────────┘    └─────────────┘
```

## 目录结构

```
Modern Data Stack/
├── conf/                    # 配置文件
│   ├── runtime.yaml         # 运行时配置
│   ├── sources.yaml         # 数据源定义
│   ├── export.yaml          # 导出配置
│   ├── quality_rules.yaml   # 质量规则
│   └── db2.yaml             # DB2 连接（不入库）
├── ingestion/               # 数据接入层
│   ├── base/                # 抽象基类
│   │   ├── source_base.py   # SourceBase ABC
│   │   ├── loader_base.py   # LoaderBase ABC
│   │   ├── raw_loader.py    # RawDuckDBLoader
│   │   └── schema_sync.py   # SchemaSync 自动建表/补列
│   ├── db2/                 # DB2 数据源
│   │   ├── db2_client.py    # ibm_db 连接管理
│   │   ├── db2_extractor.py # DB2Source
│   │   └── db2_mock.py      # DB2MockSource（CSV 模拟）
│   ├── files/               # 文件数据源
│   │   ├── csv_loader.py    # CSVSource
│   │   └── excel_loader.py  # ExcelSource
│   └── jobs/                # 调度入口
│       ├── run_all_sources.py
│       ├── load_orders.py
│       ├── load_process.py
│       ├── load_materials.py
│       └── load_capacity.py
├── storage/                 # 存储层
│   ├── bootstrap.sql        # DDL 初始化脚本
│   ├── init_db.py           # DuckDB 初始化
│   └── warehouse.duckdb     # 数据库文件
├── dbt_project/             # dbt 建模层
│   ├── models/
│   │   ├── sources/         # source 定义
│   │   ├── staging/         # stg_ 视图
│   │   ├── intermediate/    # int_ 视图
│   │   └── marts/           # mart_ 物理表
│   ├── snapshots/           # SCD2 快照
│   ├── macros/              # 自定义宏
│   └── profiles/            # dbt 连接配置
├── ops/                     # 编排层
│   ├── run_pipeline.py      # 7 步 pipeline 主控
│   ├── healthcheck.py       # Step1 预检查
│   ├── run_ingestion.py     # Step2 数据接入
│   ├── run_dbt.py           # Step3+4 dbt build/test
│   ├── run_quality.py       # Step5 质量检查
│   ├── run_export.py        # Step6 导出
│   ├── reconciliation.py    # 对账
│   ├── config_loader.py     # 配置加载
│   ├── config_validator.py  # 配置校验
│   ├── db_connector.py      # DuckDB 连接
│   └── logger_setup.py      # 日志配置
├── exports/                 # 导出文件
│   ├── csv/
│   ├── excel/
│   └── archive/             # 按日期归档
├── data/                    # 模拟测试数据
└── logs/                    # 日志
    ├── app/
    └── batch/
```

## Schema 设计

| Schema | 用途 | 表 |
|--------|------|-----|
| raw | 原始数据 | raw_db2_orders, raw_db2_process, raw_db2_materials, raw_file_capacity |
| marts | 主题表 | mart_contract_tracking, mart_process_summary |
| ops | 运维日志 | ops_batch, ops_ingestion_log, ops_export_log, ops_quality_log |

## dbt 模型分层

- **staging**（view）：字段重命名、类型转换、基础清洗
- **intermediate**（view）：跨表 JOIN、聚合计算
- **marts**（table）：面向业务的主题宽表，供导出使用

## 数据加载模式

- **full_refresh**：每次全量替换 raw 表
- **timestamp_incremental**：基于时间戳增量追加
- **upsert**：按主键删旧插新
