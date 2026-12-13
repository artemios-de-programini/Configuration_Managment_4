"""Модульные тесты транслятора варианта 8."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import path_setup
from document import DocumentParser
from faults import TranslationError
from json_output import render_json, write_document
from scanner import Scanner
from spec import EXIT_OK

PROJECT_ROOT = path_setup.PROJECT_ROOT
TEST_DIR = Path(__file__).resolve().parent

EXAMPLE_FILES = (
    "unix_permissions.cfg",
    "plc_registers.cfg",
    "warehouse_routing.cfg",
)

ERROR_FILES = (
    "err_array_syntax.cfg",
    "err_bad_name.cfg",
    "err_bad_octal.cfg",
    "err_no_semicolon.cfg",
    "err_postfix_stack.cfg",
    "err_type_mismatch.cfg",
    "err_unclosed_comment.cfg",
    "err_undef_const.cfg",
)


def translate_text(source):
    """Перевести исходный текст в значение документа."""
    return DocumentParser(Scanner(source).scan()).build()


def run_cli(source, name="result.json"):
    """Запустить CLI на тексте и вернуть процесс и содержимое JSON."""
    with tempfile.TemporaryDirectory() as folder:
        target = Path(folder) / name
        process = subprocess.run(
            [sys.executable, "src/main.py", "-o", str(target)],
            input=source,
            capture_output=True,
            text=True,
            encoding="utf-8",
            cwd=str(PROJECT_ROOT),
            check=False,
        )
        body = ""
        if target.is_file():
            body = target.read_text(encoding="utf-8")
        return process, body


def read_config(name):
    """Прочитать текст тестовой конфигурации по имени файла."""
    return (TEST_DIR / name).read_text(encoding="utf-8")


class ScannerTest(unittest.TestCase):
    """Проверки лексического анализа."""

    def test_single_line_comment(self):
        """Комментарий в одну строку не влияет на результат."""
        self.assertEqual(translate_text("/* текст */ 0o10"), 8)

    def test_multiline_comment(self):
        """Комментарий из нескольких строк пропускается целиком."""
        source = "/*\n строка\n ещё строка\n*/\n0o7"
        self.assertEqual(translate_text(source), 7)

    def test_comment_between_tokens(self):
        """Комментарий допустим между токенами выражения."""
        source = "(define BASE 0o10);\n^[BASE /* шаг */ 0o7 +]"
        self.assertEqual(translate_text(source), 15)

    def test_octal_prefix_case(self):
        """Префикс восьмеричного числа принимает o и O."""
        self.assertEqual(translate_text("0o17"), 15)
        self.assertEqual(translate_text("0O17"), 15)

    def test_octal_zero(self):
        """Ноль записывается как 0o0."""
        self.assertEqual(translate_text("0o0"), 0)

    def test_empty_octal_rejected(self):
        """Префикс без цифр даёт ошибку."""
        with self.assertRaises(TranslationError) as caught:
            translate_text("0o")
        self.assertIn("хотя бы одна цифра", caught.exception.reason)

    def test_digit_nine_rejected(self):
        """Цифра 9 недопустима в восьмеричном числе."""
        with self.assertRaises(TranslationError) as caught:
            translate_text("0o89")
        self.assertIn("Недопустимая цифра", caught.exception.reason)

    def test_decimal_rejected(self):
        """Десятичное число вне формата 0o отклоняется."""
        with self.assertRaises(TranslationError) as caught:
            translate_text("42")
        self.assertIn("восьмеричной форме", caught.exception.reason)

    def test_glued_letters_rejected(self):
        """Склейка числа с буквами отклоняется."""
        with self.assertRaises(TranslationError) as caught:
            translate_text("0o7abc")
        self.assertIn("после числа", caught.exception.reason)

    def test_lowercase_name_rejected(self):
        """Имя со строчной буквы отклоняется."""
        with self.assertRaises(TranslationError) as caught:
            translate_text("(define lower 0o1);")
        self.assertIn("с A-Z", caught.exception.reason)

    def test_underscore_name_accepted(self):
        """Имя может начинаться с подчёркивания."""
        source = "(define _TMP 0o3);\n^[_TMP]"
        self.assertEqual(translate_text(source), 3)

    def test_unknown_symbol_rejected(self):
        """Неизвестный символ даёт понятную ошибку."""
        with self.assertRaises(TranslationError) as caught:
            translate_text("# 0o1")
        self.assertIn("Неизвестный символ", caught.exception.reason)

    def test_unclosed_comment_position(self):
        """Незакрытый комментарий указывает на его начало."""
        with self.assertRaises(TranslationError) as caught:
            translate_text("0o1\n  /* без конца")
        self.assertEqual(caught.exception.line, 2)
        self.assertEqual(caught.exception.column, 3)


class ParserTest(unittest.TestCase):
    """Проверки разбора документа и вычислений."""

    def test_empty_array(self):
        """Пустой массив допустим."""
        self.assertEqual(translate_text("({ })"), [])

    def test_single_element(self):
        """Массив из одного элемента допустим."""
        self.assertEqual(translate_text("({ 0o1 })"), [1])

    def test_nested_arrays(self):
        """Вложенность массивов произвольная."""
        source = "({ ({ 0o1 }), ({ ({ 0o2, 0o3 }) }) })"
        self.assertEqual(translate_text(source), [[1], [[2, 3]]])

    def test_trailing_comma_rejected(self):
        """Висячая запятая в массиве отклоняется."""
        with self.assertRaises(TranslationError):
            translate_text("({ 0o1, })")

    def test_double_comma_rejected(self):
        """Двойная запятая в массиве отклоняется."""
        with self.assertRaises(TranslationError):
            translate_text("({ 0o1, , 0o2 })")

    def test_define_and_reference(self):
        """Константа вычисляется и подставляется в массив."""
        source = "(define LIMIT 0o17);\n({ ^[LIMIT] })"
        self.assertEqual(translate_text(source), [15])

    def test_define_keeps_array(self):
        """Значением константы может быть массив."""
        source = "(define PAIR ({ 0o1, 0o2 }));\n^[PAIR]"
        self.assertEqual(translate_text(source), [1, 2])

    def test_duplicate_define_rejected(self):
        """Повторное объявление константы отклоняется."""
        with self.assertRaises(TranslationError) as caught:
            translate_text("(define A 0o1);\n(define A 0o2);\n0o1")
        self.assertIn("уже объявлена", caught.exception.reason)

    def test_missing_semicolon_rejected(self):
        """Пропущенная точка с запятой отклоняется."""
        with self.assertRaises(TranslationError) as caught:
            translate_text("(define A 0o1)")
        self.assertIn("';'", caught.exception.reason)

    def test_addition(self):
        """Сложение работает в постфиксной записи."""
        self.assertEqual(translate_text("^[0o10 0o7 +]"), 15)

    def test_subtraction_order(self):
        """Вычитание берёт операнды в прямом порядке."""
        self.assertEqual(translate_text("^[0o20 0o5 -]"), 11)

    def test_multiplication(self):
        """Умножение работает в постфиксной записи."""
        self.assertEqual(translate_text("^[0o7 0o7 *]"), 49)

    def test_max_function(self):
        """max() возвращает большее из двух чисел."""
        self.assertEqual(translate_text("^[0o7 0o10 max()]"), 8)

    def test_chain_of_operations(self):
        """Составное выражение вычисляется по стеку."""
        self.assertEqual(translate_text("^[0o2 0o3 + 0o4 *]"), 20)

    def test_undefined_constant(self):
        """Обращение к необъявленной константе отклоняется."""
        with self.assertRaises(TranslationError) as caught:
            translate_text("^[MISSING 0o1 +]")
        self.assertIn("Необъявленная константа", caught.exception.reason)

    def test_stack_underflow(self):
        """Нехватка операндов отклоняется."""
        with self.assertRaises(TranslationError) as caught:
            translate_text("^[0o1 +]")
        self.assertIn("Недостаточно операндов", caught.exception.reason)

    def test_stack_residue(self):
        """Лишние значения на стеке отклоняются."""
        with self.assertRaises(TranslationError) as caught:
            translate_text("^[0o1 0o2]")
        self.assertIn("лишние значения", caught.exception.reason)

    def test_type_mismatch(self):
        """Арифметика над массивом отклоняется."""
        with self.assertRaises(TranslationError) as caught:
            translate_text("(define T ({ 0o1 }));\n^[T 0o1 +]")
        self.assertIn("только к числам", caught.exception.reason)

    def test_two_values_rejected(self):
        """Два итоговых значения недопустимы."""
        with self.assertRaises(TranslationError) as caught:
            translate_text("0o1 0o2")
        self.assertIn("одно итоговое значение", caught.exception.reason)

    def test_no_value_rejected(self):
        """Документ без итогового значения отклоняется."""
        with self.assertRaises(TranslationError) as caught:
            translate_text("(define A 0o1);")
        self.assertIn("не содержит итогового", caught.exception.reason)


class JsonOutputTest(unittest.TestCase):
    """Проверки формирования JSON-файла."""

    def test_render_uses_indent(self):
        """JSON форматируется с отступом в два пробела."""
        text = render_json([1, 2])
        self.assertEqual(text.splitlines()[0], "[")
        self.assertEqual(text.splitlines()[1], "  1,")

    def test_render_nested(self):
        """Вложенные массивы сериализуются корректно."""
        self.assertEqual(json.loads(render_json([[1], [2]])), [[1], [2]])

    def test_write_creates_directories(self):
        """Каталоги назначения создаются автоматически."""
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "nested" / "result.json"
            write_document({"a": 1}, str(target))
            self.assertTrue(target.is_file())

    def test_write_adds_newline(self):
        """Файл завершается переводом строки."""
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "result.json"
            write_document([1], str(target))
            self.assertTrue(target.read_text("utf-8").endswith("\n"))


class CliTest(unittest.TestCase):
    """Проверки командной строки и кодов возврата."""

    def test_stdin_to_file(self):
        """Текст из stdin попадает в файл, указанный ключом -o."""
        process, body = run_cli("^[0o10 0o1 +]")
        self.assertEqual(process.returncode, EXIT_OK)
        self.assertEqual(json.loads(body), 9)

    def test_error_writes_stderr(self):
        """Ошибка попадает в stderr, код возврата ненулевой."""
        process, body = run_cli("0o89")
        self.assertNotEqual(process.returncode, EXIT_OK)
        self.assertIn("Строка", process.stderr)
        self.assertEqual(body, "")

    def test_help(self):
        """Ключ --help выводит справку и завершается успешно."""
        process = subprocess.run(
            [sys.executable, "src/main.py", "--help"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            cwd=str(PROJECT_ROOT),
            check=False,
        )
        self.assertEqual(process.returncode, EXIT_OK)
        self.assertIn("usage", process.stdout.lower())

    def test_output_is_required(self):
        """Без ключа -o программа завершается с ошибкой."""
        process = subprocess.run(
            [sys.executable, "src/main.py"],
            input="0o1",
            capture_output=True,
            text=True,
            encoding="utf-8",
            cwd=str(PROJECT_ROOT),
            check=False,
        )
        self.assertNotEqual(process.returncode, EXIT_OK)

    def test_nested_output_directory(self):
        """CLI создаёт вложенный каталог для результата."""
        process, body = run_cli("({ 0o1, 0o2 })", "./deep/out.json")
        self.assertEqual(process.returncode, EXIT_OK)
        self.assertEqual(json.loads(body), [1, 2])


class SamplesTest(unittest.TestCase):
    """Проверки предметных примеров и файлов с ошибками."""

    def test_examples_translate(self):
        """Каждый пример даёт корректный JSON."""
        for name in EXAMPLE_FILES:
            with self.subTest(example=name):
                process, body = run_cli(read_config(name))
                self.assertEqual(
                    process.returncode,
                    EXIT_OK,
                    msg=process.stderr,
                )
                parsed = json.loads(body)
                self.assertIsInstance(parsed, list)
                self.assertTrue(parsed)

    def test_error_files_fail(self):
        """Каждый файл с ошибкой завершается кодом 1."""
        for name in ERROR_FILES:
            with self.subTest(example=name):
                process, body = run_cli(read_config(name))
                self.assertNotEqual(process.returncode, EXIT_OK)
                self.assertIn("Ошибка", process.stderr)
                self.assertEqual(body, "")


if __name__ == "__main__":
    unittest.main()
