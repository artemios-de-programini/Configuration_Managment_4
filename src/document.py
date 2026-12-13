"""Построение документа и вычисление постфиксных выражений."""

from faults import TranslationError
from spec import (
    KIND_CARET,
    KIND_COMMA,
    KIND_DEFINE,
    KIND_EOF,
    KIND_LBRACE,
    KIND_LBRACKET,
    KIND_LPAREN,
    KIND_MAX,
    KIND_MINUS,
    KIND_NAME,
    KIND_NUMBER,
    KIND_PLUS,
    KIND_RBRACE,
    KIND_RBRACKET,
    KIND_RPAREN,
    KIND_SEMICOLON,
    KIND_STAR,
    OCTAL_RADIX,
    ONE,
    TWO,
    ZERO,
)

MESSAGE_DUPLICATE = "Константа уже объявлена"
MESSAGE_NO_VALUE = "Документ не содержит итогового значения"
MESSAGE_NUMBERS_ONLY = "Операция применима только к числам"
MESSAGE_OPERANDS = "Недостаточно операндов в выражении"
MESSAGE_SINGLE_VALUE = "Допустимо только одно итоговое значение"
MESSAGE_STACK = "В выражении остались лишние значения"
MESSAGE_UNDEFINED = "Необъявленная константа"

MISSING = object()


class DocumentParser:
    """Разбирает токены и вычисляет константы этапа трансляции."""

    def __init__(self, lexemes):
        """Сохранить токены и завести пустую таблицу констант."""
        self._lexemes = lexemes
        self._at = ZERO
        self._constants = {}

    @property
    def _look(self):
        """Вернуть текущий токен."""
        return self._lexemes[self._at]

    def build(self):
        """Вернуть единственное итоговое значение документа."""
        value = MISSING
        while self._look.kind != KIND_EOF:
            if self._starts_define():
                self._parse_define()
                continue
            if value is not MISSING:
                raise self._error(MESSAGE_SINGLE_VALUE, self._look)
            value = self._parse_value()
        if value is MISSING:
            raise self._error(MESSAGE_NO_VALUE, self._look)
        return value

    def _starts_define(self):
        """Проверить, что текущая пара токенов открывает define."""
        if self._look.kind != KIND_LPAREN:
            return False
        return self._kind_after(ONE) == KIND_DEFINE

    def _kind_after(self, offset):
        """Вернуть вид токена со смещением от текущего."""
        position = self._at + offset
        if position >= len(self._lexemes):
            return KIND_EOF
        return self._lexemes[position].kind

    def _advance(self):
        """Перейти к следующему токену и вернуть предыдущий."""
        lexeme = self._look
        if self._at < len(self._lexemes) - ONE:
            self._at += ONE
        return lexeme

    def _error(self, reason, lexeme):
        """Собрать ошибку с координатами указанного токена."""
        return TranslationError(reason, lexeme.line, lexeme.column)

    def _describe(self, lexeme):
        """Коротко описать токен для текста ошибки."""
        if lexeme.kind == KIND_EOF:
            return "конец файла"
        return f"'{lexeme.text}'"

    def _unexpected(self, expected):
        """Собрать ошибку о неожиданном текущем токене."""
        lexeme = self._look
        reason = f"Ожидалось {expected}, получено {self._describe(lexeme)}"
        return self._error(reason, lexeme)

    def _expect(self, kind, description):
        """Потребовать токен заданного вида и перейти к следующему."""
        lexeme = self._look
        if lexeme.kind != kind:
            raise self._unexpected(description)
        self._advance()
        return lexeme

    def _parse_define(self):
        """Разобрать (define имя значение); и запомнить константу."""
        self._expect(KIND_LPAREN, "'('")
        self._expect(KIND_DEFINE, "define")
        name = self._expect(KIND_NAME, "имя константы")
        value = self._parse_value()
        self._expect(KIND_RPAREN, "')'")
        self._expect(KIND_SEMICOLON, "';'")
        self._remember(name, value)

    def _remember(self, name, value):
        """Записать константу в таблицу с проверкой уникальности."""
        if name.text in self._constants:
            raise self._error(MESSAGE_DUPLICATE, name)
        self._constants[name.text] = value

    def _parse_value(self):
        """Разобрать число, массив или постфиксное выражение."""
        lexeme = self._look
        if lexeme.kind == KIND_NUMBER:
            self._advance()
            return int(lexeme.text, OCTAL_RADIX)
        if lexeme.kind == KIND_LPAREN:
            return self._parse_array()
        if lexeme.kind == KIND_CARET:
            return self._parse_postfix()
        raise self._unexpected("значение")

    def _parse_array(self):
        """Разобрать массив ({ значение, значение, ... })."""
        self._expect(KIND_LPAREN, "'('")
        self._expect(KIND_LBRACE, "'{'")
        items = []
        if self._look.kind != KIND_RBRACE:
            items.append(self._parse_value())
            while self._look.kind == KIND_COMMA:
                self._advance()
                items.append(self._parse_value())
        self._expect(KIND_RBRACE, "'}'")
        self._expect(KIND_RPAREN, "')'")
        return items

    def _parse_postfix(self):
        """Разобрать и вычислить выражение ^[ ... ]."""
        self._expect(KIND_CARET, "'^'")
        self._expect(KIND_LBRACKET, "'['")
        stack = []
        while self._look.kind not in (KIND_RBRACKET, KIND_EOF):
            self._apply_lexeme(stack)
        closing = self._expect(KIND_RBRACKET, "']'")
        if len(stack) != ONE:
            raise self._error(MESSAGE_STACK, closing)
        return stack[ZERO]

    def _apply_lexeme(self, stack):
        """Применить один токен постфиксной записи к стеку."""
        lexeme = self._look
        if lexeme.kind == KIND_NUMBER:
            self._advance()
            stack.append(int(lexeme.text, OCTAL_RADIX))
        elif lexeme.kind == KIND_NAME:
            self._advance()
            stack.append(self._lookup(lexeme))
        elif lexeme.kind == KIND_MAX:
            self._parse_max_call(stack)
        elif lexeme.kind in (KIND_PLUS, KIND_MINUS, KIND_STAR):
            self._advance()
            self._run_operator(stack, lexeme)
        else:
            raise self._unexpected("операнд или операцию")

    def _lookup(self, lexeme):
        """Найти значение объявленной константы по имени."""
        if lexeme.text not in self._constants:
            reason = f"{MESSAGE_UNDEFINED} '{lexeme.text}'"
            raise self._error(reason, lexeme)
        return self._constants[lexeme.text]

    def _parse_max_call(self, stack):
        """Разобрать вызов max() в постфиксной форме."""
        lexeme = self._advance()
        self._expect(KIND_LPAREN, "'('")
        self._expect(KIND_RPAREN, "')'")
        left, right = self._pop_pair(stack, lexeme)
        self._require_numbers(left, right, lexeme)
        stack.append(max(left, right))

    def _run_operator(self, stack, lexeme):
        """Выполнить арифметическую операцию над двумя числами."""
        left, right = self._pop_pair(stack, lexeme)
        self._require_numbers(left, right, lexeme)
        if lexeme.kind == KIND_PLUS:
            stack.append(left + right)
        elif lexeme.kind == KIND_MINUS:
            stack.append(left - right)
        else:
            stack.append(left * right)

    def _pop_pair(self, stack, lexeme):
        """Снять два верхних значения стека в порядке left, right."""
        if len(stack) < TWO:
            raise self._error(MESSAGE_OPERANDS, lexeme)
        right = stack.pop()
        left = stack.pop()
        return left, right

    def _require_numbers(self, left, right, lexeme):
        """Убедиться, что оба операнда являются числами."""
        if not isinstance(left, int) or not isinstance(right, int):
            raise self._error(MESSAGE_NUMBERS_ONLY, lexeme)
