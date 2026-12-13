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
    "tests/comments_octals.cfg",
    "tests/arrays_nested.cfg",
    "tests/constants_postfix.cfg"
)

$failed = 0
foreach ($case in $cases) {
    $name = [System.IO.Path]::GetFileNameWithoutExtension($case)
    $target = "output\$name.json"
    Write-Host "--- $case -> $target ---"

    $errFile = [System.IO.Path]::GetTempFileName()
    Get-Content -Raw -Encoding UTF8 $case | & $python src/main.py -o $target 2> $errFile
    $code = $LASTEXITCODE
    $stderrText = Get-Content -Raw -Encoding UTF8 $errFile
    Remove-Item $errFile -Force

    if ($code -ne 0) {
        Write-Host "ОШИБКА: код возврата $code, ожидался 0"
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
    if ($null -eq $document) {
        Write-Host "ОШИБКА: JSON пуст"
        $failed++
        continue
    }
    Write-Host "OK: JSON корректен"
}

if ($failed -gt 0) {
    Write-Host "Провалено проверок: $failed"
    exit 1
}
Write-Host "Все конструкционные тесты пройдены."
exit 0
