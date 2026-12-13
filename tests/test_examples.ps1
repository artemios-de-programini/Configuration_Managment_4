$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$OutputEncoding = New-Object System.Text.UTF8Encoding $false
$env:PYTHONIOENCODING = "utf-8"

Set-Location (Split-Path -Parent $PSScriptRoot)

$python = "python"
if (Test-Path ".\.venv\Scripts\python.exe") {
    $python = ".\.venv\Scripts\python.exe"
}

New-Item -ItemType Directory -Force -Path "output" | Out-Null

$cases = @(
    @{ File = "tests/unix_permissions.cfg"; Title = "права POSIX"; Index = @(0, 2); Value = 493 },
    @{ File = "tests/plc_registers.cfg"; Title = "регистры ПЛК"; Index = @(0, 3); Value = 192 },
    @{ File = "tests/warehouse_routing.cfg"; Title = "склад"; Index = @(1, 1); Value = 800 }
)

$failed = 0
foreach ($item in $cases) {
    $name = [System.IO.Path]::GetFileNameWithoutExtension($item.File)
    $target = "output\$name.json"
    Write-Host "=== $($item.Title): $($item.File) ==="

    $errFile = [System.IO.Path]::GetTempFileName()
    Get-Content -Raw -Encoding UTF8 $item.File | & $python src/main.py -o $target 2> $errFile
    $code = $LASTEXITCODE
    $stderrText = Get-Content -Raw -Encoding UTF8 $errFile
    Remove-Item $errFile -Force

    if ($code -ne 0) {
        Write-Host "ОШИБКА: код возврата $code"
        Write-Host $stderrText
        $failed++
        continue
    }
    if (-not (Test-Path $target)) {
        Write-Host "ОШИБКА: файл результата не создан"
        $failed++
        continue
    }
    try {
        $document = Get-Content -Raw -Encoding UTF8 $target | ConvertFrom-Json
    } catch {
        Write-Host "ОШИБКА: результат не является корректным JSON"
        $failed++
        continue
    }
    $actual = $document
    foreach ($position in $item.Index) {
        $actual = $actual[$position]
    }
    if ($actual -ne $item.Value) {
        Write-Host "ОШИБКА: значение $actual вместо $($item.Value)"
        $failed++
        continue
    }
    Write-Host "OK: JSON корректен, проверенное значение $actual"
}

if ($failed -gt 0) {
    Write-Host "Провалено проверок: $failed"
    exit 1
}
Write-Host "Все предметные примеры проверены."
exit 0
