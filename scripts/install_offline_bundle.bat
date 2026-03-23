@echo off
setlocal

set "BUNDLE_DIR=%~dp0"
for %%I in ("%BUNDLE_DIR%") do set "BUNDLE_DIR=%%~fI"
set "INSTALLER=%BUNDLE_DIR%\install_offline_bundle.py"

if not exist "%INSTALLER%" (
  echo 未找到 Python 安装器: %INSTALLER%
  exit /b 1
)

if defined PYTHON_BIN (
  "%PYTHON_BIN%" "%INSTALLER%"
  exit /b %ERRORLEVEL%
)

python "%INSTALLER%"
if not errorlevel 1 exit /b 0

py -3 "%INSTALLER%"
exit /b %ERRORLEVEL%
