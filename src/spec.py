"""Константы грамматики, токенов и настроек вывода варианта 8."""

import re

EXIT_OK = 0
EXIT_FAILURE = 1

ZERO = 0
ONE = 1
TWO = 2

INPUT_ENCODING = "utf-8"
OUTPUT_ENCODING = "utf-8"
BOM = "\ufeff"
NEWLINE = "\n"
ERROR_PREFIX = "Ошибка: "

COMMENT_OPEN = "/*"
COMMENT_CLOSE = "*/"
DEFINE_WORD = "define"
MAX_WORD = "max"

OCTAL_RE = re.compile(r"0[oO][0-7]+")
OCTAL_HEAD_RE = re.compile(r"0[oO]")
WORD_RE = re.compile(r"[_a-zA-Z][_a-zA-Z0-9]*")
NAME_RE = re.compile(r"[_A-Z][_a-zA-Z0-9]*")

OCTAL_RADIX = 8
OCTAL_DIGITS = frozenset("01234567")
DIGIT_CHARS = frozenset("0123456789")
WHITESPACE = frozenset(" \t\r\n\f\v")

KIND_EOF = "eof"
KIND_NUMBER = "number"
KIND_NAME = "name"
KIND_DEFINE = "define"
KIND_MAX = "max"
KIND_LPAREN = "lparen"
KIND_RPAREN = "rparen"
KIND_LBRACE = "lbrace"
KIND_RBRACE = "rbrace"
KIND_COMMA = "comma"
KIND_SEMICOLON = "semicolon"
KIND_CARET = "caret"
KIND_LBRACKET = "lbracket"
KIND_RBRACKET = "rbracket"
KIND_PLUS = "plus"
KIND_MINUS = "minus"
KIND_STAR = "star"

SINGLE_CHAR_KINDS = {
    "(": KIND_LPAREN,
    ")": KIND_RPAREN,
    "{": KIND_LBRACE,
    "}": KIND_RBRACE,
    ",": KIND_COMMA,
    ";": KIND_SEMICOLON,
    "^": KIND_CARET,
    "[": KIND_LBRACKET,
    "]": KIND_RBRACKET,
    "+": KIND_PLUS,
    "-": KIND_MINUS,
    "*": KIND_STAR,
}

JSON_INDENT = 2
JSON_ENSURE_ASCII = False
JSON_SUFFIX = ".json"
