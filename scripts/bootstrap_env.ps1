$ErrorActionPreference = "Stop"

function Invoke-Checked {
    param(
        [Parameter(Mandatory = $true)]
        [string[]]$Command
    )

    & $Command[0] $Command[1..($Command.Length - 1)]
    if ($LASTEXITCODE -ne 0) {
        throw "命令执行失败: $($Command -join ' ')"
    }
}

$rootDir = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$venvDir = Join-Path $rootDir ".venv"
$venvPython = Join-Path $venvDir "Scripts\python.exe"
$venvPip = Join-Path $venvDir "Scripts\pip.exe"
$pythonBin = if ($env:PYTHON_BIN) { $env:PYTHON_BIN } else { "python" }

Write-Host "[1/3] 创建虚拟环境: $venvDir"
Invoke-Checked @($pythonBin, "-m", "venv", $venvDir)

if ($env:WHEELHOUSE_DIR) {
    Write-Host "[2/3] 离线模式跳过 pip 升级"
} else {
    Write-Host "[2/3] 升级 pip"
    Invoke-Checked @($venvPython, "-m", "pip", "install", "--upgrade", "pip")
}

if ($env:WHEELHOUSE_DIR) {
    if (-not (Test-Path -LiteralPath $env:WHEELHOUSE_DIR -PathType Container)) {
        throw "离线 wheelhouse 不存在: $($env:WHEELHOUSE_DIR)"
    }
    Write-Host "[3/3] 从离线 wheelhouse 安装项目依赖"
    Invoke-Checked @(
        $venvPip,
        "install",
        "--no-index",
        "--find-links",
        $env:WHEELHOUSE_DIR,
        "-r",
        (Join-Path $rootDir "requirements.txt")
    )
} else {
    Write-Host "[3/3] 安装项目依赖"
    Invoke-Checked @(
        $venvPip,
        "install",
        "-r",
        (Join-Path $rootDir "requirements.txt")
    )
}

Write-Host ""
Write-Host "环境初始化完成。"
Write-Host ""
Write-Host "推荐后续命令："
Write-Host ('  $env:DBT_COMMAND = "' + (Join-Path $venvDir "Scripts\dbt.exe") + '"')
Write-Host ('  & "' + $venvPython + '" "ops\run_smoke.py" --job smoke --skip-export')
Write-Host ""
Write-Host "离线安装时可设置："
Write-Host '  $env:WHEELHOUSE_DIR = "C:\path\to\wheelhouse"; & .\scripts\bootstrap_env.ps1'
