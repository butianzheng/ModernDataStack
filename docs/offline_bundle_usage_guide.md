# 离线发布版使用说明

## 适用范围

本文面向离线发布包的最终使用方，覆盖以下完整流程：

- 解压交付包
- 执行离线安装
- 完成首次验收
- 配置真实数据源
- 执行日常运行
- 导出结果与查看文档
- 处理常见问题

如果你负责打包发布，请先看 `docs/release_guide.md`。

## 交付包结构

标准交付目录如下：

```text
offline_bundle/
├── bundle_manifest.json
├── install_offline_bundle.sh
├── project/
└── wheelhouse/
```

关键文件说明：

- `install_offline_bundle.sh`：离线安装入口
- `bundle_manifest.json`：交付清单
- `project/conf/db2.yaml.example`：DB2 配置模板
- `project/docs/release_guide.md`：发布与打包说明
- `project/docs/offline_bundle_usage_guide.md`：本文

## 1. 解压与目录检查

建议将交付包放在独立目录，例如：

```bash
mkdir -p ~/offline_mds
cd ~/offline_mds
unzip offline_bundle.zip
cd offline_bundle
```

先确认以下文件存在：

```bash
ls install_offline_bundle.sh
ls bundle_manifest.json
ls project
ls wheelhouse
```

如果交付的是目录而不是压缩包，直接进入 `offline_bundle/` 即可。

## 2. 执行离线安装

在 `offline_bundle/` 根目录执行：

```bash
bash install_offline_bundle.sh
```

安装脚本会自动完成：

- 创建 `project/.venv`
- 从 `wheelhouse/` 离线安装依赖
- 复制 `conf/db2.yaml.example -> conf/db2.yaml`
- 初始化 DuckDB

安装完成后进入项目目录：

```bash
cd project
source .venv/bin/activate
export DBT_COMMAND="$PWD/.venv/bin/dbt"
```

## 3. 首次验收流程

首次安装完成后，建议严格按以下顺序执行：

### 3.1 执行数据库迁移

```bash
make migrate
```

### 3.2 执行环境健康检查

```bash
make healthcheck
```

预期结果：

- 配置文件检查通过
- DuckDB 文件存在
- dbt profile 可用
- Python 依赖可用

### 3.3 执行元数据校验

```bash
make metadata-validate
make metadata-doctor
```

预期结果：

- `blocking_errors=0`
- 如有 `warnings` 或 `suggestions`，先阅读再决定是否继续

### 3.4 执行 smoke 验收

```bash
make smoke
```

或输出 JSON 摘要：

```bash
make smoke-json
```

`smoke` 会自动执行：

- 预检查
- ingestion
- dbt build
- dbt test
- quality
- reconciliation
- hist archive

预期结果：

- `pipeline: PASS (completed)`

### 3.5 生成 dbt 文档

```bash
make dbt-docs
```

预期产物：

- `dbt_project/target/manifest.json`
- `dbt_project/target/catalog.json`
- `dbt_project/target/index.html`

### 3.6 验证导出

```bash
make export
```

导出结果默认位于：

- `exports/csv/`
- `exports/excel/`
- `exports/archive/`

## 4. 两种使用模式

### 模式 A：演示 / 本地验收模式

直接使用项目内现有 mock、CSV、Excel 配置：

```bash
make smoke
make export
```

适用于：

- 演示环境
- 交付验收
- 培训与试运行

### 模式 B：真实数据源运行模式

如需接入真实 DB2，请编辑：

```text
conf/db2.yaml
```

建议先从模板复制并填写：

```bash
cp conf/db2.yaml.example conf/db2.yaml
```

然后检查以下配置：

- `conf/db2.yaml`
- `conf/sources.yaml`
- `conf/runtime.yaml`
- `conf/export.yaml`

配置完成后执行：

```bash
make healthcheck
make metadata-validate
make pipeline
```

## 5. 日常运行命令

常用命令如下：

```bash
make healthcheck
make metadata-validate
make metadata-doctor
make smoke
make pipeline
make export
make dbt-docs
```

推荐日常顺序：

1. `make healthcheck`
2. `make metadata-validate`
3. `make pipeline`
4. `make export`

如只做快速回归：

```bash
make smoke
```

## 6. 元数据与中文列头使用

本项目已支持字段字典、元数据校验和中文列头导出。

常用命令：

```bash
make metadata-validate
make metadata-doctor
make metadata-sync-dbt-docs
make metadata-refresh-analysis
make metadata-export-assets
```

适用场景：

- 校验字段字典是否完整
- 查看核心对象映射覆盖率
- 导出字段字典与说明书
- 刷新中文分析视图

详细说明见：

- `docs/metadata_guide.md`

## 7. 导出与交付产物查看

### CSV / Excel 导出

```bash
make export
```

查看目录：

```bash
ls exports/csv
ls exports/excel
ls exports/archive
```

### metadata 交付产物

```bash
make metadata-export-assets
```

查看目录：

```bash
ls generated/metadata_delivery
```

### 中文分析视图

如需中文便利视图：

```bash
make metadata-refresh-analysis
```

生成后可在 DuckDB / DBeaver 中查看：

- `analysis_zh.analysis_zh_contract_tracking`
- `analysis_zh.analysis_zh_process_summary`

## 8. 升级、回滚与备份

升级前先备份数据库：

```bash
cp storage/warehouse.duckdb storage/warehouse.backup.$(date +%Y%m%d_%H%M%S).duckdb
```

升级后执行：

```bash
make migrate
make smoke
```

如需回滚：

1. 停止当前操作
2. 恢复备份库文件
3. 再执行 `make smoke`

## 9. 常见问题

### 9.1 安装时提示 wheelhouse 不存在

说明交付包不完整，应检查：

- `wheelhouse/` 是否被遗漏
- `bundle_manifest.json` 是否与交付内容一致

### 9.2 安装后 dbt 命令不可用

确认已激活虚拟环境并设置：

```bash
source .venv/bin/activate
export DBT_COMMAND="$PWD/.venv/bin/dbt"
```

### 9.3 smoke 失败

优先执行：

```bash
make healthcheck
make metadata-validate
make smoke-json
```

重点检查：

- `conf/` 配置是否完整
- `storage/warehouse.duckdb` 是否存在
- `logs/` 下是否有报错
- DB2 配置是否正确

### 9.4 只想做配置校验，不想运行主链路

可执行：

```bash
make healthcheck
make metadata-validate
make metadata-doctor
```

## 10. 推荐阅读顺序

建议按以下顺序阅读文档：

1. `README.md`
2. `docs/offline_bundle_usage_guide.md`
3. `docs/operating_guide.md`
4. `docs/metadata_guide.md`
5. `docs/release_guide.md`
