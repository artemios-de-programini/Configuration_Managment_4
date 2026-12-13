"""Командная строка: текст из stdin, JSON в файл по ключу -o."""

import argparse
import sys

from document import DocumentParser
from faults import TranslationError
from json_output import write_document
from scanner import Scanner
from spec import (
    BOM,
    ERROR_PREFIX,
    EXIT_FAILURE,
    EXIT_OK,
    INPUT_ENCODING,
    NEWLINE,
)

DESCRIPTION = (
    "Транслятор учебного конфигурационного языка (вариант 8) в JSON.\n"
    "Текст читается из стандартного ввода в кодировке UTF-8,\n"
    "результат записывается в файл, указанный ключом -o."
)

EPILOG = (
    "Синтаксис варианта 8:\n"
    "  /* ... */              многострочный комментарий\n"
    "  0o755, 0O120           восьмеричное число\n"
    "  ({ 0o1, 0o2 })         массив\n"
    "  (define ИМЯ значение); объявление константы\n"
    "  ^[ ИМЯ 0o1 + ]         постфиксное выражение\n"
    "Операции постфиксной записи: +, -, *, max().\n"
    "Имена начинаются с A-Z или подчёркивания.\n"
)

OUTPUT_HELP = "путь к JSON-файлу результата (обязательный ключ)"


def configure_streams():
    """Перевести стандартные потоки в кодировку UTF-8."""
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(encoding=INPUT_ENCODING)


def read_stdin():
    """Прочитать весь текст из стандартного ввода без BOM."""
    return sys.stdin.read().lstrip(BOM)


def translate(source):
    """Перевести исходный текст в значение для JSON."""
    return DocumentParser(Scanner(source).scan()).build()


def build_cli():
    """Создать разборщик аргументов командной строки."""
    parser = argparse.ArgumentParser(
        prog="python src/main.py",
        description=DESCRIPTION,
        epilog=EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "-o",
        "--output",
        metavar="ПУТЬ",
        required=True,
        help=OUTPUT_HELP,
    )
    return parser


def main(argv=None):
    """Выполнить трансляцию и вернуть код завершения процесса."""
    configure_streams()
    options = build_cli().parse_args(argv)
    try:
        value = translate(read_stdin())
        write_document(value, options.output)
    except (TranslationError, OSError, UnicodeDecodeError) as error:
        sys.stderr.write(f"{ERROR_PREFIX}{error}{NEWLINE}")
        return EXIT_FAILURE
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
