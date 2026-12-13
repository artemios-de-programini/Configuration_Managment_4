"""Лексический анализ исходного текста варианта 8."""

from dataclasses import dataclass

from faults import TranslationError
from spec import (
    COMMENT_CLOSE,
    COMMENT_OPEN,
    DEFINE_WORD,
    DIGIT_CHARS,
    KIND_DEFINE,
    KIND_EOF,
    KIND_MAX,
    KIND_NAME,
    KIND_NUMBER,
    MAX_WORD,
    NAME_RE,
    NEWLINE,
    OCTAL_HEAD_RE,
    OCTAL_RE,
    ONE,
    SINGLE_CHAR_KINDS,
    TWO,
    WHITESPACE,
    WORD_RE,
    ZERO,
)

MESSAGE_COMMENT = "Незакрытый комментарий /* ... */"
MESSAGE_NAME_HEAD = "Имя должно начинаться с A-Z или подчёркивания"
MESSAGE_NUMBER_HEAD = "Число записывается в восьмеричной форме 0o..."
MESSAGE_NUMBER_TAIL = "Недопустимый символ сразу после числа"
MESSAGE_OCTAL_DIGIT = "Недопустимая цифра в восьмеричном числе"
MESSAGE_OCTAL_EMPTY = "После префикса 0o нужна хотя бы одна цифра"
MESSAGE_SYMBOL = "Неизвестный символ"


@dataclass(frozen=True)
class Lexeme:
    """Токен с координатами начала в исходном тексте."""

    kind: str
    text: str
    line: int
    column: int


class Scanner:
    """Превращает исходный текст в последовательность токенов."""

    def __init__(self, source):
        """Запомнить текст и поставить курсор в самое начало."""
        self._source = source
        self._index = ZERO
        self._line = ONE
        self._column = ONE

    def scan(self):
        """Вернуть список токенов, завершающийся токеном EOF."""
        tokens = []
        while True:
            lexeme = self.next_lexeme()
            tokens.append(lexeme)
            if lexeme.kind == KIND_EOF:
                return tokens

    def next_lexeme(self):
        """Вернуть очередной токен, пропустив отступы и комментарии."""
        self._skip_layout()
        if self._at_end():
            return self._make(KIND_EOF, "", self._line, self._column)
        symbol = self._peek()
        if symbol in DIGIT_CHARS:
            return self._read_number()
        if symbol.isalpha() or symbol == "_":
            return self._read_word()
        return self._read_symbol()

    def _make(self, kind, text, line, column):
        """Создать токен указанного вида с координатами."""
        return Lexeme(kind, text, line, column)

    def _at_end(self):
        """Проверить, что курсор дошёл до конца текста."""
        return self._index >= len(self._source)

    def _peek(self, offset=ZERO):
        """Вернуть символ со смещением offset или пустую строку."""
        position = self._index + offset
        if position >= len(self._source):
            return ""
        return self._source[position]

    def _step(self, count):
        """Сдвинуть курсор на count символов и обновить координаты."""
        for _ in range(count):
            if self._source[self._index] == NEWLINE:
                self._line += ONE
                self._column = ONE
            else:
                self._column += ONE
            self._index += ONE

    def _fail(self, message, position):
        """Прервать разбор ошибкой в указанной позиции текста."""
        column = self._column + (position - self._index)
        raise TranslationError(message, self._line, column)

    def _skip_layout(self):
        """Пропустить пробелы, переводы строк и комментарии."""
        while True:
            while not self._at_end() and self._peek() in WHITESPACE:
                self._step(ONE)
            if not self._source.startswith(COMMENT_OPEN, self._index):
                return
            self._skip_comment()

    def _skip_comment(self):
        """Пропустить блок /* ... */ целиком."""
        line = self._line
        column = self._column
        self._step(TWO)
        while not self._at_end():
            if self._source.startswith(COMMENT_CLOSE, self._index):
                self._step(TWO)
                return
            self._step(ONE)
        raise TranslationError(MESSAGE_COMMENT, line, column)

    def _read_number(self):
        """Прочитать восьмеричное число вида 0o755."""
        line = self._line
        column = self._column
        match = OCTAL_RE.match(self._source, self._index)
        if match is None:
            self._reject_number()
        self._check_number_tail(match.end())
        self._step(len(match.group()))
        return self._make(KIND_NUMBER, match.group(), line, column)

    def _reject_number(self):
        """Объяснить, почему запись числа недопустима."""
        head = OCTAL_HEAD_RE.match(self._source, self._index)
        if head is None:
            self._fail(MESSAGE_NUMBER_HEAD, self._index)
        position = head.end()
        if position >= len(self._source):
            self._fail(MESSAGE_OCTAL_EMPTY, position)
        if self._source[position] in DIGIT_CHARS:
            self._fail(MESSAGE_OCTAL_DIGIT, position)
        self._fail(MESSAGE_OCTAL_EMPTY, position)

    def _check_number_tail(self, end):
        """Проверить символ сразу после восьмеричного числа."""
        if end >= len(self._source):
            return
        symbol = self._source[end]
        if symbol in DIGIT_CHARS:
            self._fail(MESSAGE_OCTAL_DIGIT, end)
        if symbol.isalnum() or symbol == "_":
            self._fail(MESSAGE_NUMBER_TAIL, end)

    def _read_word(self):
        """Прочитать слово: имя, ключевое слово define или max."""
        line = self._line
        column = self._column
        word = WORD_RE.match(self._source, self._index).group()
        self._step(len(word))
        if word == DEFINE_WORD:
            return self._make(KIND_DEFINE, word, line, column)
        if word == MAX_WORD:
            return self._make(KIND_MAX, word, line, column)
        if NAME_RE.fullmatch(word) is None:
            raise TranslationError(MESSAGE_NAME_HEAD, line, column)
        return self._make(KIND_NAME, word, line, column)

    def _read_symbol(self):
        """Прочитать односимвольный знак языка."""
        line = self._line
        column = self._column
        symbol = self._peek()
        kind = SINGLE_CHAR_KINDS.get(symbol)
        if kind is None:
            self._fail(MESSAGE_SYMBOL, self._index)
        self._step(ONE)
        return self._make(kind, symbol, line, column)
