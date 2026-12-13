"""Исключение транслятора с координатами во входном тексте."""


class TranslationError(Exception):
    """Ошибка разбора или вычисления с точной позицией."""

    def __init__(self, reason, line, column):
        """Сохранить причину ошибки, строку и столбец."""
        self.reason = reason
        self.line = line
        self.column = column
        super().__init__(self.describe())

    def describe(self):
        """Вернуть сообщение 'Строка N, столбец M: причина'."""
        return f"Строка {self.line}, столбец {self.column}: {self.reason}"
