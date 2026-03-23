# 发布指南

## 发布前检查

```bash
make test
make init-db
make migrate
make smoke
make dbt-docs
```

建议同时确认：

- `conf/db2.yaml.example` 已更新
- `docs/operating_guide.md` 与命令入口一致
- `storage/migrations/` 中新增 schema 变更已登记
- `dbt_project/target/catalog.json` 与 `index.html` 可成功生成

## 构建离线发布包

```bash
make offline-bundle
```

默认输出到 `dist/offline_bundle/`，结构如下：

```text
offline_bundle/
├── install_offline_bundle.sh
├── wheelhouse/
└── project/
```

同时会额外生成压缩包：

```text
dist/offline_bundle.zip
```

交付前建议逐项核对：

- `dist/offline_bundle.zip`
- `dist/offline_bundle/install_offline_bundle.sh`
- `dist/offline_bundle/bundle_manifest.json`
- `dist/offline_bundle/wheelhouse/`
- `dist/offline_bundle/project/README.md`
- `dist/offline_bundle/project/conf/db2.yaml.example`
- `dist/offline_bundle/project/docs/release_guide.md`
- `dist/offline_bundle/project/docs/offline_bundle_usage_guide.md`
- `dist/offline_bundle/project/storage/migrations/`

如只想本地检查包结构，可执行：

```bash
.venv/bin/python scripts/build_offline_bundle.py --force --skip-wheels
```

如需正式交付，优先分发：

- `dist/offline_bundle.zip`

## 构建 Windows 离线发布包

如需面向 `Windows 10 x64 + Python 3.12` 交付，请执行：

```bash
make offline-bundle-windows
```

默认输出：

```text
dist/offline_bundle_windows/
dist/offline_bundle_windows.zip
```

Windows 包关键差异：

- 根目录主入口为 `install_offline_bundle.py`
- 同时提供 `install_offline_bundle.ps1` 与 `install_offline_bundle.bat` 兼容封装
- `wheelhouse/` 为 `win_amd64 + Python 3.12` 目标轮子
- 依赖锁定文件为 `scripts/requirements_windows_py312.txt`
- 使用说明入口为 `project/docs/windows_offline_bundle_usage_guide.md`

建议交付前核对：

- `dist/offline_bundle_windows.zip`
- `dist/offline_bundle_windows/install_offline_bundle.py`
- `dist/offline_bundle_windows/install_offline_bundle.ps1`
- `dist/offline_bundle_windows/install_offline_bundle.bat`
- `dist/offline_bundle_windows/bundle_manifest.json`
- `dist/offline_bundle_windows/project/docs/windows_offline_bundle_usage_guide.md`

## 离线安装

在发布包目录执行：

```bash
./install_offline_bundle.sh
```

安装脚本会：

- 用 `wheelhouse/` 离线安装依赖
- 离线模式下跳过 `pip` 在线升级，避免安装阶段额外访问外网
- 自动复制 `conf/db2.yaml.example` 为 `conf/db2.yaml`
- 初始化 DuckDB

安装后建议执行：

```bash
cd project
source .venv/bin/activate
export DBT_COMMAND="$PWD/.venv/bin/dbt"
make migrate
make smoke
```

详细交付与使用流程请参见：

- `project/docs/offline_bundle_usage_guide.md`

## 升级与回滚

升级前建议先备份数据库：

```bash
cp storage/warehouse.duckdb storage/warehouse.backup.$(date +%Y%m%d_%H%M%S).duckdb
```

升级后执行：

```bash
make migrate
make smoke
```

如需回滚，可恢复备份数据库文件，再重新执行 smoke 验证。
