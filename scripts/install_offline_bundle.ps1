$ErrorActionPreference = "Stop"

$bundleDir = (Resolve-Path $PSScriptRoot).Path
$installer = Join-Path $bundleDir "install_offline_bundle.py"

if (-not (Test-Path -LiteralPath $installer -PathType Leaf)) {
    throw "未找到 Python 安装器: $installer"
}

$pythonBin = $env:PYTHON_BIN
if (-not $pythonBin) {
    $pythonCommand = Get-Command python -ErrorAction SilentlyContinue
    if ($pythonCommand) {
        $pythonBin = $pythonCommand.Source
    }
}
if (-not $pythonBin) {
    $pyCommand = Get-Command py -ErrorAction SilentlyContinue
    if ($pyCommand) {
        $pythonBin = $pyCommand.Source
    }
}
if (-not $pythonBin) {
    throw "未找到可用 Python，请先安装 Python 3.12 或设置 PYTHON_BIN"
}

if ((Split-Path $pythonBin -Leaf).ToLowerInvariant() -eq "py.exe") {
    & $pythonBin -3 $installer
} elseif ((Split-Path $pythonBin -Leaf).ToLowerInvariant() -eq "py") {
    & $pythonBin -3 $installer
} else {
    & $pythonBin $installer
}

if ($LASTEXITCODE -ne 0) {
    throw "Python 安装器执行失败，退出码: $LASTEXITCODE"
}
