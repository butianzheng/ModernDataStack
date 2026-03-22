# 数据迁移指南

## 从 Mock 数据迁移到真实 DB2

### 1. 配置 DB2 连接

先复制模板：

```bash
cp conf/db2.yaml.example conf/db2.yaml
```

再编辑 `conf/db2.yaml`：

```yaml
db2:
  host: your-db2-host
  port: 50000
  database: YOUR_DB
  user: your_user
  password: your_password
```

### 2. 修改数据源配置

编辑 `conf/sources.yaml`，将需要切换的数据源 `source_type` 从 `db2_mock` 改为 `db2`，并删除 `mock_file` 字段：

```yaml
# 修改前
- name: orders
  source_type: db2_mock
  mock_file: data/mock_orders.csv
  source_table: ORDERS
  ...

# 修改后
- name: orders
  source_type: db2
  source_table: ORDERS
  ...
```

### 3. 验证连接

```bash
python -c "
from ops.config_loader import load_db2_config
from ingestion.db2.db2_client import DB2Client
cfg = load_db2_config()
client = DB2Client(cfg)
conn = client.connect()
print('DB2 连接成功')
client.close()
"
```

### 4. 逐源切换

建议逐个数据源切换，每切一个跑一次 pipeline 验证：

```bash
# 切换 orders 后验证
python ingestion/jobs/load_orders.py
cd dbt_project && dbt build --profiles-dir profiles/
```

### 5. 全流程验证

全部切换后运行完整 pipeline：

```bash
make migrate
python ops/run_pipeline.py --job daily
```

检查要点：
- ops_ingestion_log 全部 success
- dbt build + test 全部 PASS
- 对账结果偏差在合理范围内
- 导出文件数据正确

---

## 新增数据源

### 1. 定义数据源

在 `conf/sources.yaml` 添加：

```yaml
- name: new_source
  enabled: true
  source_type: csv          # csv / excel / db2 / db2_mock
  file_path: data/new_data.csv
  raw_table: raw_new_source
  load_mode: full_refresh   # full_refresh / timestamp_incremental
  primary_key: ID
```

### 2. 声明 dbt source

在 `dbt_project/models/sources/_sources.yml` 添加：

```yaml
- name: raw_new_source
  description: "新数据源"
  columns:
    - name: ID
      tests:
        - not_null
        - unique
```

### 3. 创建 dbt 模型

```
models/staging/stg_new_source.sql        # 清洗标准化
models/intermediate/int_xxx.sql          # 关联聚合（如需要）
models/marts/mart_xxx.sql               # 主题表（如需要）
```

### 4. 配置导出（可选）

在 `conf/export.yaml` 添加导出任务。

### 5. 更新 hist 归档（可选）

在 `ops/hist_archive.py` 的 `HIST_TABLES` 字典中添加新的 mart 表映射。

---

## DuckDB 数据库重建

如需完全重建数据库：

```bash
# 删除旧数据库
rm storage/warehouse.duckdb

# 重新初始化
python storage/init_db.py
python storage/migrate.py

# 重新生成模拟数据（如使用 mock）
python data/generate_mock_data.py

# 运行完整 pipeline
python ops/run_pipeline.py --job daily
```

---

## Schema 变更处理

### 源表新增列

SchemaSync 会自动检测并执行 `ALTER TABLE ADD COLUMN`，无需手动干预。ingestion_log 中 `schema_changed_flag` 会标记为 true。

### 源表列类型变更

当前 `SchemaSync` 支持通过 `runtime.yaml -> schema_sync.on_type_change` 控制类型变化策略：

```yaml
schema_sync:
  on_type_change: promote   # promote / warn / fail
```

- `promote`：自动升型，优先数值扩宽，不兼容时回退到 `VARCHAR`
- `warn`：仅记录告警，不自动改表
- `fail`：检测到类型变化即中断当前 source

建议：

1. 日常离线场景使用 `promote`
2. 对字段类型稳定性要求高的场景使用 `fail`
3. 对接新源或排查阶段可临时用 `warn`

### 新增 mart 表

1. 创建 dbt 模型文件
2. 在 `_marts.yml` 添加 tests
3. 在 `ops/hist_archive.py` 的 `HIST_TABLES` 添加映射
4. 在 `conf/export.yaml` 添加导出配置（如需要）

---

## 数据库迁移机制

当前项目已提供 `storage/migrations/` 与 `storage/migrate.py`。

执行方式：

```bash
make migrate
```

建议流程：

1. 修改 `storage/bootstrap.sql`，保持新库初始化为最新结构
2. 为已有数据库补一份增量 SQL 到 `storage/migrations/`
3. 运行 `make migrate`
4. 运行 `make smoke` 验证
