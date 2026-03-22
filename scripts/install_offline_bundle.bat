@echo off
setlocal

set "BUNDLE_DIR=%~dp0"
for %%I in ("%BUNDLE_DIR%") do set "BUNDLE_DIR=%%~fI"
set "PROJECT_DIR=%BUNDLE_DIR%\project"
set "WHEELHOUSE_DIR=%BUNDLE_DIR%\wheelhouse"

if not exist "%PROJECT_DIR%" (
  echo 未找到 project 目录: %PROJECT_DIR%
  exit /b 1
)

if not exist "%WHEELHOUSE_DIR%" (
  echo 未找到 wheelhouse 目录: %WHEELHOUSE_DIR%
  exit /b 1
)

pushd "%PROJECT_DIR%"

if not exist "conf\db2.yaml" if exist "conf\db2.yaml.example" (
  copy /Y "conf\db2.yaml.example" "conf\db2.yaml" >nul
)

set "WHEELHOUSE_DIR=%WHEELHOUSE_DIR%"
call scripts\bootstrap_env.bat
if errorlevel 1 (
  popd
  exit /b 1
)

".venv\Scripts\python.exe" storage\init_db.py
if errorlevel 1 (
  popd
  exit /b 1
)

popd

echo.
echo 离线安装完成。
echo.
echo 后续建议：
echo   cd /d "%PROJECT_DIR%"
echo   set "DBT_COMMAND=%PROJECT_DIR%\.venv\Scripts\dbt.exe"
echo   "%PROJECT_DIR%\.venv\Scripts\python.exe" storage\migrate.py
echo   "%PROJECT_DIR%\.venv\Scripts\python.exe" ops\run_smoke.py --job smoke --skip-export
echo.
echo 详细使用说明：
echo   %PROJECT_DIR%\docs\windows_offline_bundle_usage_guide.md
exit /b 0
