# Offline Modern Data Stack

离线单机数据平台，技术栈为 `Python Ingestion + DuckDB + dbt + Lightweight Ops`。

## 快速开始

```bash
make bootstrap
make init-db
make migrate
make test
make smoke
make dbt-docs
```

默认推荐走项目内 `.venv`：

```bash
source .venv/bin/activate
export DBT_COMMAND="$PWD/.venv/bin/dbt"
```

## 主要能力

- 多源接入：DB2 / CSV / Excel / mock
- DuckDB 单机存储
- dbt 分层建模、tests、snapshots
- dbt docs 产物生成
- 轻量 pipeline 编排
- 质量检查、对账、导出、历史归档
- 离线发布包构建

## 常用命令

```bash
make help
make test
make smoke
make dbt-docs
make pipeline
make export
make offline-bundle
```

## 配置说明

- 常规配置位于 `conf/`
- 敏感 DB2 配置请使用 `conf/db2.yaml`，可从 `conf/db2.yaml.example` 复制
- 也支持 `DB2_HOST / DB2_PORT / DB2_DATABASE / DB2_USER / DB2_PASSWORD / DB2_SCHEMA` 环境变量覆盖
- 可通过 `OFFLINE_MDS_CONF_DIR` 指向外部配置目录
- `runtime.yaml -> schema_sync.on_type_change` 支持 `promote / warn / fail`

## 文档

- 架构说明：[docs/architecture.md](/Users/butianzheng/Documents/trae_projects/ModernDataStack/docs/architecture.md)
- 离线版使用说明：[docs/offline_bundle_usage_guide.md](/Users/butianzheng/Documents/trae_projects/ModernDataStack/docs/offline_bundle_usage_guide.md)
- Windows 离线版使用说明：[docs/windows_offline_bundle_usage_guide.md](/Users/butianzheng/Documents/trae_projects/ModernDataStack/docs/windows_offline_bundle_usage_guide.md)
- 运维指南：[docs/operating_guide.md](/Users/butianzheng/Documents/trae_projects/ModernDataStack/docs/operating_guide.md)
- 迁移指南：[docs/migration.md](/Users/butianzheng/Documents/trae_projects/ModernDataStack/docs/migration.md)
- 发布指南：[docs/release_guide.md](/Users/butianzheng/Documents/trae_projects/ModernDataStack/docs/release_guide.md)
