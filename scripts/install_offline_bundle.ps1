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

$bundleDir = (Resolve-Path $PSScriptRoot).Path
$projectDir = Join-Path $bundleDir "project"
$wheelhouseDir = Join-Path $bundleDir "wheelhouse"

if (-not (Test-Path -LiteralPath $projectDir -PathType Container)) {
    throw "未找到 project 目录: $projectDir"
}

if (-not (Test-Path -LiteralPath $wheelhouseDir -PathType Container)) {
    throw "未找到 wheelhouse 目录: $wheelhouseDir"
}

Push-Location $projectDir
try {
    if ((-not (Test-Path -LiteralPath "conf\db2.yaml")) -and (Test-Path -LiteralPath "conf\db2.yaml.example")) {
        Copy-Item -LiteralPath "conf\db2.yaml.example" -Destination "conf\db2.yaml" -Force
    }

    $env:WHEELHOUSE_DIR = $wheelhouseDir
    & (Join-Path $projectDir "scripts\bootstrap_env.ps1")

    $pythonBin = Join-Path $projectDir ".venv\Scripts\python.exe"
    Invoke-Checked @($pythonBin, "storage\init_db.py")
}
finally {
    Pop-Location
}

Write-Host ""
Write-Host "离线安装完成。"
Write-Host ""
Write-Host "后续建议："
Write-Host "  Set-Location `"$projectDir`""
Write-Host "  `$env:DBT_COMMAND = `"$projectDir\.venv\Scripts\dbt.exe`""
Write-Host "  & `"$projectDir\.venv\Scripts\python.exe`" `"storage\migrate.py`""
Write-Host "  & `"$projectDir\.venv\Scripts\python.exe`" `"ops\run_smoke.py`" --job smoke --skip-export"
Write-Host ""
Write-Host "详细使用说明："
Write-Host "  $projectDir\docs\windows_offline_bundle_usage_guide.md"
