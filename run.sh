#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

pick_python() {
    for candidate in python3 python; do
        if command -v "$candidate" >/dev/null 2>&1; then
            if "$candidate" -c "import sys" >/dev/null 2>&1; then
                echo "$candidate"
                return 0
            fi
        fi
    done
    return 1
}

PYTHON=$(pick_python) || {
    echo "Python 3 не найден в PATH" >&2
    exit 1
}

mkdir -p output

echo "[1/2] Модульные тесты и авто-аудит"
"$PYTHON" -m unittest discover -s tests -v

echo "[2/2] Предметные примеры через stdin"
for cfg in tests/unix_permissions.cfg tests/plc_registers.cfg tests/warehouse_routing.cfg; do
    name=$(basename "$cfg" .cfg)
    echo "--- $cfg ---"
    "$PYTHON" src/main.py -o "output/$name.json" < "$cfg"
done

if command -v pwsh >/dev/null 2>&1; then
    echo "Проверки PowerShell"
    pwsh -NoProfile -File tests/test_syntax.ps1
    pwsh -NoProfile -File tests/test_errors.ps1
    pwsh -NoProfile -File tests/test_examples.ps1
fi

echo "Все проверки пройдены."
