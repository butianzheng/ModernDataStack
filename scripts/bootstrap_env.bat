@echo off
setlocal

set "ROOT_DIR=%~dp0.."
for %%I in ("%ROOT_DIR%") do set "ROOT_DIR=%%~fI"
set "VENV_DIR=%ROOT_DIR%\.venv"

if not defined PYTHON_BIN set "PYTHON_BIN=python"

echo [1/3] 创建虚拟环境: %VENV_DIR%
"%PYTHON_BIN%" -m venv "%VENV_DIR%"
if errorlevel 1 goto :error

if defined WHEELHOUSE_DIR (
  echo [2/3] 离线模式跳过 pip 升级
) else (
  echo [2/3] 升级 pip
  "%VENV_DIR%\Scripts\python.exe" -m pip install --upgrade pip
  if errorlevel 1 goto :error
)

if defined WHEELHOUSE_DIR (
  if not exist "%WHEELHOUSE_DIR%" (
    echo 离线 wheelhouse 不存在: %WHEELHOUSE_DIR%
    exit /b 1
  )
  echo [3/3] 从离线 wheelhouse 安装项目依赖
  "%VENV_DIR%\Scripts\pip.exe" install --no-index --find-links "%WHEELHOUSE_DIR%" -r "%ROOT_DIR%\requirements.txt"
  if errorlevel 1 goto :error
) else (
  echo [3/3] 安装项目依赖
  "%VENV_DIR%\Scripts\pip.exe" install -r "%ROOT_DIR%\requirements.txt"
  if errorlevel 1 goto :error
)

echo.
echo 环境初始化完成。
echo.
echo 推荐后续命令：
echo   set "DBT_COMMAND=%VENV_DIR%\Scripts\dbt.exe"
echo   "%VENV_DIR%\Scripts\python.exe" ops\run_smoke.py --job smoke --skip-export
echo.
echo 离线安装时可设置：
echo   set "WHEELHOUSE_DIR=C:\path\to\wheelhouse" ^&^& call scripts\bootstrap_env.bat
exit /b 0

:error
echo Windows 虚拟环境初始化失败。
exit /b 1
