"""Автопроверка соблюдения правил оформления репозитория."""

import ast
import re
import subprocess
import tokenize
import unittest
from pathlib import Path

import path_setup

PROJECT_ROOT = path_setup.PROJECT_ROOT
SOURCE_DIR = PROJECT_ROOT / "src"
TEST_DIR = PROJECT_ROOT / "tests"

PYTHON_SUFFIX = ".py"
STYLE_SUFFIXES = (".cfg", ".ps1", ".sh", ".bat")

LIMIT_FILE_LINES = 1000
LIMIT_PYTHON_LINE = 79
LIMIT_OTHER_LINE = 120
LIMIT_FUNCTION_LINES = 40
LIMIT_ARGUMENTS = 7
LIMIT_COMPLEXITY = 10
COMPLEXITY_BASE = 1
ZERO = 0
ONE = 1

REQUIRED_FILES = ("README.md", ".gitignore", "run.sh", "run.bat")
REQUIRED_DIRS = ("src", "tests")

COMMIT_RE = re.compile(r"^feat(\([^)]+\))?!?: \S.*$")
MODULE_RE = re.compile(r"^[a-z_][a-z0-9_]*\.py$")
CLASS_RE = re.compile(r"^[A-Z][A-Za-z0-9]*$")
FUNCTION_RE = re.compile(r"^[a-z_][a-z0-9_]*$")
CONSTANT_RE = re.compile(r"^[A-Z_][A-Z0-9_]*$")

FORBIDDEN_METHODS = ("setUp", "tearDown")

ARCHIVE_SUFFIXES = (".zip", ".tar", ".gz", ".tgz", ".7z", ".rar", ".bz2")
BINARY_SUFFIXES = (
    ".exe",
    ".dll",
    ".so",
    ".dylib",
    ".bin",
    ".pyc",
    ".pyo",
    ".class",
    ".jar",
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".pdf",
    ".whl",
    ".ico",
)
SERVICE_DIRS = frozenset({"__pycache__", ".pytest_cache", ".mypy_cache"})
SERVICE_SUFFIXES = (".pyc", ".pyo")
BUILD_DIRS = frozenset({"build", "dist", "output", ".eggs"})
EDITOR_DIRS = frozenset({".vscode", ".idea"})

FUNCTION_NODES = (ast.FunctionDef, ast.AsyncFunctionDef)
DEFINITION_NODES = FUNCTION_NODES + (ast.ClassDef,)
DECISION_NODES = (
    ast.If,
    ast.For,
    ast.AsyncFor,
    ast.While,
    ast.ExceptHandler,
    ast.IfExp,
    ast.comprehension,
)


def relative(path):
    """Вернуть путь файла относительно корня проекта."""
    return path.relative_to(PROJECT_ROOT).as_posix()


def project_python_files():
    """Вернуть все Python-файлы проекта."""
    files = sorted(SOURCE_DIR.glob("*.py"))
    files.extend(sorted(TEST_DIR.glob("*.py")))
    return files


def project_text_files():
    """Вернуть файлы, для которых действуют ограничения размеров."""
    files = project_python_files()
    for suffix in STYLE_SUFFIXES:
        files.extend(sorted(TEST_DIR.glob("*" + suffix)))
    extra = (
        PROJECT_ROOT / "run.sh",
        PROJECT_ROOT / "run.bat",
        PROJECT_ROOT / "README.md",
        PROJECT_ROOT / ".gitignore",
    )
    files.extend(extra)
    return [path for path in files if path.is_file()]


def read_lines(path):
    """Прочитать файл и вернуть список строк."""
    return path.read_text(encoding="utf-8", errors="replace").splitlines()


def parse_tree(path):
    """Разобрать Python-файл в синтаксическое дерево."""
    return ast.parse(path.read_text(encoding="utf-8"), filename=str(path))


def functions_of(tree):
    """Вернуть все функции и методы синтаксического дерева."""
    return [
        node
        for node in ast.walk(tree)
        if isinstance(node, FUNCTION_NODES)
    ]


def definitions_of(tree):
    """Вернуть все классы, функции и методы дерева."""
    return [
        node
        for node in ast.walk(tree)
        if isinstance(node, DEFINITION_NODES)
    ]


def git_text(*arguments):
    """Выполнить команду git и вернуть её вывод."""
    finished = subprocess.run(
        ["git", *arguments],
        cwd=str(PROJECT_ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if finished.returncode != ZERO:
        return ""
    return finished.stdout


def non_empty_lines(text):
    """Разбить вывод команды на непустые строки."""
    return [line.strip() for line in text.splitlines() if line.strip()]


def git_ready():
    """Проверить, что git доступен в системе."""
    finished = subprocess.run(
        ["git", "--version"],
        capture_output=True,
        check=False,
    )
    return finished.returncode == ZERO


def check_layout():
    """Проверить обязательные файлы и каталоги."""
    problems = []
    for name in REQUIRED_FILES:
        if not (PROJECT_ROOT / name).is_file():
            problems.append(f"С1-С5: нет файла {name}")
    for name in REQUIRED_DIRS:
        if not (PROJECT_ROOT / name).is_dir():
            problems.append(f"С3-С4: нет каталога {name}")
    return problems


def check_commits():
    """Проверить формат сообщений всех коммитов."""
    subjects = non_empty_lines(git_text("log", "--all", "--format=%s"))
    problems = []
    for subject in subjects:
        if not COMMIT_RE.match(subject):
            problems.append(f"С6: недопустимый коммит: {subject}")
    if not subjects:
        problems.append("С6: в репозитории нет коммитов")
    return problems


def artifact_problems(item):
    """Вернуть нарушения Г1-Г5 для одного файла из индекса."""
    problems = []
    lower = item.lower()
    parts = set(Path(item).parts)
    if lower.endswith(ARCHIVE_SUFFIXES):
        problems.append(f"Г1: архив в индексе: {item}")
    if lower.endswith(BINARY_SUFFIXES):
        problems.append(f"Г2: бинарный файл в индексе: {item}")
    if parts & SERVICE_DIRS or lower.endswith(SERVICE_SUFFIXES):
        problems.append(f"Г3: служебный файл Python: {item}")
    if parts & BUILD_DIRS:
        problems.append(f"Г4: артефакт сборки в индексе: {item}")
    if parts & EDITOR_DIRS:
        problems.append(f"Г5: настройки редактора: {item}")
    return problems


def check_artifacts():
    """Проверить отсутствие артефактов среди файлов git."""
    problems = []
    for item in non_empty_lines(git_text("ls-files")):
        problems.extend(artifact_problems(item))
    return problems


def check_file_sizes():
    """Проверить, что файлы не длиннее 1000 строк."""
    problems = []
    for path in project_text_files():
        size = len(read_lines(path))
        if size > LIMIT_FILE_LINES:
            problems.append(f"Р1: {relative(path)}: {size} строк")
    return problems


def check_line_sizes():
    """Проверить длину строк в файлах проекта."""
    problems = []
    for path in project_text_files():
        name = relative(path)
        if path.suffix == PYTHON_SUFFIX:
            limit = LIMIT_PYTHON_LINE
        else:
            limit = LIMIT_OTHER_LINE
        for number, line in enumerate(read_lines(path), start=ONE):
            if len(line) > limit:
                problems.append(
                    f"Р2/Р6: {name}:{number}: {len(line)} символов"
                )
    return problems


def check_function_sizes():
    """Проверить, что функции не длиннее 40 строк."""
    problems = []
    for path in project_python_files():
        name = relative(path)
        for node in functions_of(parse_tree(path)):
            size = node.end_lineno - node.lineno + ONE
            if size > LIMIT_FUNCTION_LINES:
                problems.append(f"Ф1: {name}:{node.lineno}: {size} строк")
    return problems


def check_argument_counts():
    """Проверить число параметров функций."""
    problems = []
    for path in project_python_files():
        name = relative(path)
        for node in functions_of(parse_tree(path)):
            args = node.args
            count = len(args.args) + len(args.kwonlyargs)
            if count > LIMIT_ARGUMENTS:
                problems.append(
                    f"А1: {name}:{node.lineno}: {count} аргументов"
                )
    return problems


def cyclomatic(node):
    """Посчитать цикломатическую сложность функции."""
    total = COMPLEXITY_BASE
    for child in ast.walk(node):
        if isinstance(child, ast.BoolOp):
            total += len(child.values) - ONE
        elif isinstance(child, DECISION_NODES):
            total += ONE
    return total


def check_complexity():
    """Проверить цикломатическую сложность функций."""
    problems = []
    for path in project_python_files():
        name = relative(path)
        for node in functions_of(parse_tree(path)):
            value = cyclomatic(node)
            if value > LIMIT_COMPLEXITY:
                problems.append(f"Ц1: {name}:{node.lineno}: сложность {value}")
    return problems


def docstring_gaps(name, tree):
    """Вернуть определения без docstring."""
    problems = []
    for node in definitions_of(tree):
        if ast.get_docstring(node) is None:
            problems.append(f"К1: {name}:{node.lineno}: нет docstring")
    return problems


def check_docstrings():
    """Проверить наличие docstring у модулей, классов и функций."""
    problems = []
    for path in project_python_files():
        name = relative(path)
        tree = parse_tree(path)
        if ast.get_docstring(tree) is None:
            problems.append(f"К1: {name}: нет docstring модуля")
        problems.extend(docstring_gaps(name, tree))
    return problems


def check_comments():
    """Найти комментарии вместо docstring в Python-файлах."""
    problems = []
    for path in project_python_files():
        name = relative(path)
        with path.open(encoding="utf-8") as stream:
            for token in tokenize.generate_tokens(stream.readline):
                if token.type == tokenize.COMMENT:
                    line = token.start[0]
                    problems.append(f"К1: {name}:{line}: комментарий")
    return problems


def is_number_literal(node):
    """Проверить, что узел дерева является числовым литералом."""
    if not isinstance(node, ast.Constant):
        return False
    if isinstance(node.value, bool):
        return False
    return isinstance(node.value, (int, float))


def comparison_literals(name, node):
    """Вернуть нарушения М1 для одного узла сравнения."""
    problems = []
    operands = [node.left]
    operands.extend(node.comparators)
    for operand in operands:
        if is_number_literal(operand):
            problems.append(
                f"М1: {name}:{operand.lineno}: число в сравнении"
            )
    return problems


def check_comparisons():
    """Найти числовые литералы внутри сравнений."""
    problems = []
    for path in project_python_files():
        name = relative(path)
        for node in ast.walk(parse_tree(path)):
            if isinstance(node, ast.Compare):
                problems.extend(comparison_literals(name, node))
    return problems


def definition_names(name, tree):
    """Проверить имена классов, функций и методов."""
    problems = []
    for node in definitions_of(tree):
        if isinstance(node, ast.ClassDef):
            if not CLASS_RE.match(node.name):
                problems.append(f"И1: {name}:{node.lineno}: {node.name}")
        elif not FUNCTION_RE.match(node.name):
            problems.append(f"И1: {name}:{node.lineno}: {node.name}")
        elif node.name in FORBIDDEN_METHODS:
            problems.append(f"И1: {name}:{node.lineno}: {node.name}")
    return problems


def constant_names(name, tree):
    """Проверить имена констант уровня модуля."""
    problems = []
    for node in tree.body:
        if not isinstance(node, ast.Assign):
            continue
        for target in node.targets:
            if isinstance(target, ast.Name):
                if not CONSTANT_RE.match(target.id):
                    problems.append(
                        f"И1: {name}:{node.lineno}: {target.id}"
                    )
    return problems


def check_identifiers():
    """Проверить имена файлов, классов, функций и констант."""
    problems = []
    for path in project_python_files():
        name = relative(path)
        if not MODULE_RE.match(path.name):
            problems.append(f"И1: недопустимое имя файла {name}")
        tree = parse_tree(path)
        problems.extend(definition_names(name, tree))
        problems.extend(constant_names(name, tree))
    return problems


def fail_unless_empty(case, problems):
    """Провалить проверку, если список нарушений не пуст."""
    case.assertFalse(problems, msg="\n".join(problems))


class ComplianceTest(unittest.TestCase):
    """Проверки соответствия правилам оформления репозитория."""

    def test_layout(self):
        """С1-С5: обязательные файлы и каталоги присутствуют."""
        fail_unless_empty(self, check_layout())

    def test_commits(self):
        """С6: все коммиты оформлены в стиле feat:."""
        if not git_ready():
            self.skipTest("git недоступен")
        fail_unless_empty(self, check_commits())

    def test_artifacts(self):
        """Г1-Г5: в индексе нет архивов, бинарников и артефактов."""
        if not git_ready():
            self.skipTest("git недоступен")
        fail_unless_empty(self, check_artifacts())

    def test_file_sizes(self):
        """Р1: файлы не длиннее 1000 строк."""
        fail_unless_empty(self, check_file_sizes())

    def test_line_sizes(self):
        """Р2 и Р6: длина строк в пределах ограничений."""
        fail_unless_empty(self, check_line_sizes())

    def test_function_sizes(self):
        """Ф1: функции не длиннее 40 строк."""
        fail_unless_empty(self, check_function_sizes())

    def test_argument_counts(self):
        """А1: у функций не больше семи параметров."""
        fail_unless_empty(self, check_argument_counts())

    def test_complexity(self):
        """Ц1: сложность функций не выше десяти."""
        fail_unless_empty(self, check_complexity())

    def test_docstrings(self):
        """К1: у модулей, классов и функций есть docstring."""
        fail_unless_empty(self, check_docstrings())

    def test_comments(self):
        """К1: в Python-коде нет комментариев вместо docstring."""
        fail_unless_empty(self, check_comments())

    def test_comparisons(self):
        """М1: в сравнениях нет числовых литералов."""
        fail_unless_empty(self, check_comparisons())

    def test_identifiers(self):
        """И1: имена соответствуют PEP 8."""
        fail_unless_empty(self, check_identifiers())


if __name__ == "__main__":
    unittest.main()
