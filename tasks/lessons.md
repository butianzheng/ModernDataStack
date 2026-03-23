# 经验教训

## dbt 相关

- **generate_schema_name 宏**：dbt 默认会拼接 `target_schema + custom_schema`，必须自定义宏让 `+schema: marts` 直接写入 `marts` schema 而非 `main_marts`。
- **profiles.yml 位置**：放在 `dbt_project/profiles/` 下，运行时需要 `--profiles-dir profiles/`。
- **DuckDB + dbt**：profiles.yml 中 path 用相对路径 `../storage/warehouse.duckdb`，需要从 dbt_project 目录运行。
- **用户级安装的 dbt**：`pip install --user` 会把脚本放到 `~/Library/Python/<version>/bin`，常常不在 PATH；代码里需要兼容该路径，终端使用时最好设置 `DBT_COMMAND` 或激活 `.venv`。
- **`python -m dbt` 不可靠**：当前环境需要走 `python -m dbt.cli.main`，不能假设 `dbt.__main__` 存在。

## Ingestion 相关

- **增量模式需要传 last_value**：timestamp_incremental 模式下，必须查询 raw 表中增量字段的 MAX 值作为起点传给 extract()，否则每次都会全量追加导致数据翻倍。
- **upsert 实现**：采用 delete-then-insert 策略（按主键删除已有行再插入），比 MERGE 语法更简单且 DuckDB 兼容性好。
- **SchemaSync 自动补列**：新增列用 ALTER TABLE ADD COLUMN，不处理类型变更（需人工介入）。
- **mock 数据 ID 格式**：生成的 ORDER_ID 格式是 `ORD-00001`（5位补零），测试时注意匹配。

## DuckDB 相关

- **DataFrame 写入**：用 `conn.register("_tmp_df", df)` 注册临时视图再 INSERT，比 `INSERT INTO ... VALUES` 快得多。
- **_loaded_at 列**：raw 表自动添加 `_loaded_at TIMESTAMP DEFAULT current_timestamp`，INSERT 时排除此列让数据库自动填充。

## Python 环境相关

- **pandas 2.0.3 需要限制 numpy 主版本**：在新建 `.venv` 时如果不显式约束，`pip` 会安装 `numpy 2.x`，导致 `ValueError: numpy.dtype size changed`。当前项目需要在 `requirements.txt` 中固定 `numpy<2`。
- **离线包 wheelhouse 验证依赖真实网络**：`build_offline_bundle.py --force --json` 在受限沙箱里可能因为无法访问包源而失败，需区分环境网络问题和项目构建逻辑问题；发布前至少做一次可联网环境下的完整验证。
- **离线安装不要做在线 pip 升级**：只要进入 `WHEELHOUSE_DIR` 离线模式，就应避免任何额外联网动作；哪怕最终未失败，也会制造伪离线行为和噪音日志。
- **Windows Python 3.12 不能直接复用当前 requirements.txt**：`pandas==2.0.3` 没有 `cp312 win_amd64` wheel，Windows 离线包要单独维护 [requirements_windows_py312.txt](/Users/butianzheng/Documents/trae_projects/ModernDataStack/scripts/requirements_windows_py312.txt)。
- **脚本直跑要验证真实入口**：像 `python3 scripts/build_windows_offline_bundle.py` 这类发布命令，不能只测模块导入；必须补一个直接执行脚本的回归测试，避免 `sys.path`/包导入问题漏掉。
- **Windows 离线安装要优先提供 PowerShell 入口**：仅给 `.bat` 在部分受限或策略化环境下体验较差；发布包至少同时提供 `install_offline_bundle.ps1` 和 `bootstrap_env.ps1`，文档默认指向 PowerShell。
- **PowerShell 提示文案不要堆叠转义双引号**：像 `Write-Host "...\`"` 这种写法很容易在文案调整后触发解析错误；路径提示更稳的方式是单引号常量加变量拼接，必要时配合 `Join-Path`。
- **Windows 离线安装最稳的主入口是 Python**：当目标机已具备 Python 3.12 时，`install_offline_bundle.py` 比 `.ps1/.bat` 更不受执行策略、编码和 shell 差异影响；shell 脚本应退化成薄封装。

## Pipeline 相关

- **单源失败不阻塞**：ingestion 阶段单个数据源失败不影响其他源，但 dbt build 失败会跳过后续步骤。
- **dbt 调用方式**：用 `subprocess.run()` 而非 Python API，更稳定可控，便于捕获输出。
- **smoke 必须对空库成立**：如果 smoke 要作为 CI 和离线安装后的通用验收命令，就不能先跑 `dbt build/test` 再做 ingestion；应以 `pipeline` 为主链路，再从 pipeline 结果回填摘要。

## 配置相关

- **db2.yaml 独立管理**：DB2 连接参数单独文件，加入 .gitignore 防止泄露。
- **sources.yaml enabled 字段**：可以临时禁用某个数据源而不删除配置。

## Metadata 相关

- **P0 元数据层先做最小闭环**：优先完成“字段字典 -> 校验 -> DuckDB 快照 -> 导出列头映射”，不要在 P0 扩展成完整治理平台，也不要把强校验直接塞进主 pipeline。
- **P1 新字段探测先收敛到 raw 层**：优先对已落地 `raw.*` 表做差异探测和覆盖率统计，不扫 SQL AST，不反推 stg/mart 字段全集，先把长期维护入口做稳。
- **P2 配置入口必须收敛**：运行模块不要再各自偷偷读 YAML，统一走 `metadata_loader` 聚合上下文；只读派生产物统一落到 `generated/`，避免与手工真源混放。
- **P3 文档补缺只补空不覆盖**：dbt yml 的自动增强只补空 `description`，非空内容继续保留人工维护；中文分析视图只做核心 mart 的便利层，不替代正式建模层。
- **DuckDB metadata 命令要考虑并发锁**：`validate / doctor` 都会刷新 `meta.*` 快照，短时间并发执行时要做有限重试，避免把临时文件锁误判成真实功能失败。
- **冲突映射先用 owner domain 收敛**：`canonical_name` 在多个 domain 重名时，不要直接全局匹配；优先结合模型 owner domain 解析，仍有歧义再跳过，减少误写和人工收尾。
- **doctor 结果要结构化，不只给文案**：优先级建议如果只是一串字符串，很难复用到导出或二次展示；应保留 `priority_items` 这类结构化字段，再由 CLI/导出层各自格式化。
- **交付产物要有入口页和阅读顺序**：只有原始 CSV/XLSX 不够友好；至少提供 `delivery_manifest`、`delivery_readme` 和 workbook 首页，降低业务与 BI 的接收成本。
