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
    "tests/err_undef_const.cfg",
    "tests/err_bad_name.cfg",
    "tests/err_bad_octal.cfg",
    "tests/err_no_semicolon.cfg",
    "tests/err_unclosed_comment.cfg",
    "tests/err_array_syntax.cfg",
    "tests/err_postfix_stack.cfg",
    "tests/err_type_mismatch.cfg"
)

$failed = 0
foreach ($case in $cases) {
    $name = [System.IO.Path]::GetFileNameWithoutExtension($case)
    $target = "output\$name.json"
    Write-Host "--- Ожидается ошибка: $case ---"

    $errFile = [System.IO.Path]::GetTempFileName()
    $previous = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    Get-Content -Raw -Encoding UTF8 $case | & $python src/main.py -o $target 2> $errFile
    $code = $LASTEXITCODE
    $ErrorActionPreference = $previous
    $stderrText = Get-Content -Raw -Encoding UTF8 $errFile
    Remove-Item $errFile -Force

    if ($code -eq 0) {
        Write-Host "ОШИБКА: ожидался ненулевой код возврата"
        $failed++
        continue
    }
    if ([string]::IsNullOrWhiteSpace($stderrText)) {
        Write-Host "ОШИБКА: пустая диагностика в stderr"
        $failed++
        continue
    }
    if (-not $stderrText.Contains("Строка")) {
        Write-Host "ОШИБКА: в диагностике нет номера строки"
        $failed++
        continue
    }
    if (Test-Path $target) {
        Write-Host "ОШИБКА: при ошибке создан файл результата"
        Remove-Item $target -Force
        $failed++
        continue
    }
    $headline = ($stderrText -split "`r?`n")[0].Trim()
    $headline = $headline -replace '^(python|python\.exe)\s*:\s*', ''
    Write-Host "OK: код $code, диагностика: $headline"
}

if ($failed -gt 0) {
    Write-Host "Провалено проверок: $failed"
    exit 1
}
Write-Host "Все тесты диагностики пройдены."
exit 0
