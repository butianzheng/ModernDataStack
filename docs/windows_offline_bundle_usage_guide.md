# Windows 离线发布版使用说明

## 适用环境

- Windows 10 x64
- Python 3.12.x
- 无外网环境

本文面向 Windows 离线电脑的最终使用方，覆盖：

- 解压交付包
- 执行 Windows 离线安装
- 首次验收
- 日常运行
- 真实 DB2 配置
- 常见问题

## 交付物

标准 Windows 交付包：

```text
offline_bundle_windows.zip
```

解压后目录结构如下：

```text
offline_bundle_windows/
├── bundle_manifest.json
├── install_offline_bundle.py
├── install_offline_bundle.bat
├── install_offline_bundle.ps1
├── project/
└── wheelhouse/
```

关键文件：

- `install_offline_bundle.py`：推荐的 Python 主安装入口
- `install_offline_bundle.ps1`：PowerShell 薄封装入口
- `install_offline_bundle.bat`：cmd 薄封装入口
- `bundle_manifest.json`：交付清单
- `project\conf\db2.yaml.example`：DB2 配置模板
- `project\docs\windows_offline_bundle_usage_guide.md`：本文

## 1. 解压交付包

建议先复制到本地磁盘，例如：

```bat
mkdir C:\offline_mds_test
```

然后把 `offline_bundle_windows.zip` 解压到：

```text
C:\offline_mds_test\offline_bundle_windows
```

不要直接在 U 盘中运行。

## 2. 执行离线安装

推荐打开 `PowerShell`，进入发布包根目录：

```powershell
Set-Location C:\offline_mds_test\offline_bundle_windows
```

执行：

```powershell
python .\install_offline_bundle.py
```

安装脚本会自动完成：

- 创建 `project\.venv`
- 从 `wheelhouse\` 离线安装依赖
- 复制 `conf\db2.yaml.example` 为 `conf\db2.yaml`
- 初始化 DuckDB

如需兼容入口，也可以执行：

```powershell
powershell -ExecutionPolicy Bypass -File .\install_offline_bundle.ps1
```

或：

```bat
cd /d C:\offline_mds_test\offline_bundle_windows
install_offline_bundle.bat
```

## 3. 首次验收

进入项目目录：

```powershell
Set-Location C:\offline_mds_test\offline_bundle_windows\project
$env:DBT_COMMAND = "$PWD\.venv\Scripts\dbt.exe"
```

### 3.1 数据库迁移

```powershell
.\.venv\Scripts\python.exe storage\migrate.py
```

### 3.2 健康检查

```powershell
.\.venv\Scripts\python.exe -c "from ops.healthcheck import run_healthcheck; import json; print(json.dumps(run_healthcheck(), ensure_ascii=False, indent=2))"
```

### 3.3 元数据校验

```powershell
.\.venv\Scripts\python.exe ops\metadata_cli.py validate
.\.venv\Scripts\python.exe ops\metadata_cli.py doctor
```

### 3.4 smoke 验收

```powershell
.\.venv\Scripts\python.exe ops\run_smoke.py --job smoke --skip-export
```

如需 JSON 摘要：

```powershell
.\.venv\Scripts\python.exe ops\run_smoke.py --job smoke --skip-export --json
```

预期结果：

- `healthcheck: PASS`
- `pipeline: PASS (completed)`

### 3.5 dbt 文档

```powershell
.\.venv\Scripts\python.exe -c "from ops.run_dbt import run_dbt_docs; import json; r = run_dbt_docs(); print(json.dumps({'passed': r['passed'], 'artifacts': r['artifacts'], 'missing': r['missing_artifacts']}, ensure_ascii=False, indent=2)); raise SystemExit(0 if r['passed'] else 1)"
```

### 3.6 导出验证

```powershell
.\.venv\Scripts\python.exe ops\run_export.py
```

## 4. 日常运行命令

每次打开新的 `PowerShell` 后，建议先执行：

```powershell
Set-Location C:\offline_mds_test\offline_bundle_windows\project
$env:DBT_COMMAND = "$PWD\.venv\Scripts\dbt.exe"
```

常用命令：

```powershell
.\.venv\Scripts\python.exe ops\run_smoke.py --job smoke --skip-export
.\.venv\Scripts\python.exe ops\run_pipeline.py --job daily
.\.venv\Scripts\python.exe ops\run_export.py
.\.venv\Scripts\python.exe ops\metadata_cli.py validate
.\.venv\Scripts\python.exe ops\metadata_cli.py doctor
```

## 5. 真实 DB2 配置

如需接入真实 DB2：

1. 编辑：

```text
conf\db2.yaml
```

2. 按实际环境填写：

```yaml
db2:
  host: your-db2-host
  port: 50000
  database: YOUR_DB
  user: your_user
  password: your_password
  schema: YOUR_SCHEMA
```

3. 修改 `conf\sources.yaml`，把要测试的源改成 `source_type: db2`

4. 再执行：

```powershell
.\.venv\Scripts\python.exe -c "from ops.healthcheck import run_healthcheck; import json; print(json.dumps(run_healthcheck(), ensure_ascii=False, indent=2))"
.\.venv\Scripts\python.exe ops\run_pipeline.py --job daily
```

## 6. 常见问题

### 6.1 提示找不到 `python`

说明离线电脑没有把 Python 3.12 加入 PATH。  
请先确认以下命令可执行：

```powershell
python --version
```

### 6.2 提示找不到 `wheelhouse`

说明交付包不完整。  
检查是否缺少：

- `offline_bundle_windows\wheelhouse\`
- `offline_bundle_windows\bundle_manifest.json`

### 6.3 提示 `dbt` 不可用

先执行：

```powershell
$env:DBT_COMMAND = "$PWD\.venv\Scripts\dbt.exe"
```

### 6.4 PowerShell 提示脚本执行被禁止

请改为显式绕过当前会话执行策略：

```powershell
powershell -ExecutionPolicy Bypass -File .\install_offline_bundle.ps1
```

### 6.5 真实 DB2 无法跑通

先确认：

- 本机可通过 DBeaver 连接 DB2
- `conf\db2.yaml` 与 DBeaver 一致
- `conf\sources.yaml` 已改成 `source_type: db2`
- DB2 表名、主键、增量字段真实存在
