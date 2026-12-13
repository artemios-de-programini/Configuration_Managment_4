"""Запись результата трансляции в JSON-файл."""

import json
from pathlib import Path

from spec import JSON_ENSURE_ASCII, JSON_INDENT, OUTPUT_ENCODING


def render_json(value):
    """Вернуть отформатированное JSON-представление значения."""
    return json.dumps(
        value,
        indent=JSON_INDENT,
        ensure_ascii=JSON_ENSURE_ASCII,
    )


def write_document(value, target):
    """Записать значение в файл target, создав каталоги при надобности."""
    path = Path(target)
    if not path.parent.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        render_json(value) + "\n",
        encoding=OUTPUT_ENCODING,
    )
