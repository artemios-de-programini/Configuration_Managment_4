# Транслятор учебного конфигурационного языка в JSON (Вариант №8)

## 1. Общее описание

Инструмент командной строки переводит текст на учебном конфигурационном языке
(вариант №8) в файл формата **JSON**. Исходный текст читается из стандартного
ввода, готовый документ записывается в файл, путь к которому задан ключом
`-o` / `--output`. При обнаружении ошибки программа печатает диагностику с номером
строки и столбца в стандартный поток ошибок и завершается с кодом `1`.

Проект написан на Python 3.9+ и использует только стандартную библиотеку:
`argparse`, `json`, `re`, `sys`, `dataclasses`, `pathlib`, `unittest`.
Устанавливать дополнительные пакеты не нужно.

### Синтаксис входного языка

Символы языка сверены с изображением страниц 22–23 документа
`8 вариант КУ Дондук.pdf`; текстовый слой PDF для кириллицы искажён, поэтому
шаблоны читались именно с картинки.

| Конструкция | Синтаксис | Пример |
| :--- | :--- | :--- |
| Многострочный комментарий | `/* ... */` | `/* текст */`, в том числе на несколько строк |
| Восьмеричное число | `0[oO][0-7]+` | `0o0`, `0o755`, `0O120` |
| Массив | `({ значение, значение, ... })` | `({ 0o1, 0o2 })`, `({ })` |
| Имя | `[_A-Z][_a-zA-Z0-9]*` | `BASE_PORT`, `_TMP`, `MODE_2` |
| Объявление константы | `(define имя значение);` | `(define BASE 0o10);` |
| Постфиксное выражение | `^[ токены ]` | `^[BASE 0o1 +]` |
| Операции и функции | `+`, `-`, `*`, `max()` | `^[A B + C * D max()]` |

Особенности языка:

* комментарии только блочные; строчных комментариев в варианте нет, поэтому
  символ `#` или пара `//` вызывают ошибку «Неизвестный символ»;
* числа записываются исключительно в восьмеричной форме `0o...`; десятичная
  запись (`42`) и цифры `8`, `9` после префикса недопустимы;
* имена начинаются с заглавной латинской буквы или подчёркивания; служебные
  слова `define` и `max` распознаются только в своих позициях;
* значениями являются числа и массивы произвольной вложенности;
* объявление `(define ...);` вычисляется сразу, хранится в таблице констант и
  **не попадает** в результат;
* в постфиксной записи операндами служат восьмеричные числа и имена уже
  объявленных констант; массив в качестве операнда арифметики или `max()`
  приводит к ошибке типа;
* вычитание некоммутативно: в `^[A B -]` из `A` вычитается `B`, то есть
  верхнее значение стека является правым операндом.

### JSON-представление результата

* корень файла — **единственное** итоговое значение документа;
* число превращается в JSON-число в десятичной записи (`0o755` → `493`),
  поскольку восьмеричных литералов в JSON нет;
* массив превращается в JSON-массив с сохранением порядка и вложенности;
* имя константы, использованное в `^[ ... ]`, подставляет её значение; если
  константа хранит массив, то `^[ИМЯ]` возвращает этот массив целиком;
* документ форматируется через `json.dumps(..., indent=2, ensure_ascii=False)`
  и завершается переводом строки.

Если верхнеуровневых значений нет или их больше одного, транслятор сообщает об
ошибке: в итоговый JSON всегда попадает ровно одно значение.

### Структура репозитория

```text
Configuration_Managment_4/
├── src/
│   ├── spec.py            # шаблоны, виды токенов, настройки вывода
│   ├── faults.py          # TranslationError с координатами
│   ├── scanner.py         # Lexeme и Scanner
│   ├── document.py        # DocumentParser и вычисление постфиксных выражений
│   ├── json_output.py     # формирование и запись JSON-файла
│   └── main.py            # CLI: stdin -> JSON-файл по ключу -o
├── tests/
│   ├── comments_octals.cfg        # комментарии и восьмеричные числа
│   ├── arrays_nested.cfg          # пустые и вложенные массивы
│   ├── constants_postfix.cfg      # константы и все четыре операции
│   ├── err_undef_const.cfg        # ошибка: необъявленная константа
│   ├── err_bad_name.cfg           # ошибка: имя со строчной буквы
│   ├── err_bad_octal.cfg          # ошибка: цифра 8 или 9 в числе
│   ├── err_no_semicolon.cfg       # ошибка: нет точки с запятой
│   ├── err_unclosed_comment.cfg   # ошибка: комментарий не закрыт
│   ├── err_array_syntax.cfg       # ошибка: двойная запятая в массиве
│   ├── err_postfix_stack.cfg      # ошибка: нехватка операндов
│   ├── err_type_mismatch.cfg      # ошибка: арифметика над массивом
│   ├── unix_permissions.cfg       # Пример 1: права POSIX и квоты
│   ├── plc_registers.cfg          # Пример 2: регистры контроллера
│   ├── warehouse_routing.cfg      # Пример 3: склад и тарифы
│   ├── path_setup.py              # подключение src к путям импорта тестов
│   ├── test_translator.py         # модульные тесты транслятора
│   ├── test_compliance.py         # автопроверка правил оформления
│   ├── test_syntax.ps1            # конструкции языка через stdin
│   ├── test_errors.ps1            # файлы с ошибками через stdin
│   └── test_examples.ps1          # три предметных примера через stdin
├── .gitignore
├── README.md
├── run.bat                        # полный прогон проверок в Windows
└── run.sh                         # полный прогон проверок в Linux/Git Bash
```

---

## 2. Описание всех функций, настроек и синтаксиса

### Аргументы командной строки

| Аргумент | Обязательность | Назначение |
| :--- | :--- | :--- |
| `-o`, `--output <путь>` | Обязательный | Файл, в который записывается JSON-результат |
| `-h`, `--help` | Необязательный | Справка с таблицей синтаксиса варианта |

Коды завершения:

* `0` — документ успешно разобран и записан;
* `1` — синтаксическая, семантическая ошибка или ошибка ввода-вывода;
* `2` — ошибка аргументов командной строки (её формирует `argparse`, например
  при отсутствии `-o`).

Сообщение об ошибке печатается в `stderr` в формате
`Ошибка: Строка N, столбец M: причина`; при ошибке файл результата не создаётся.

### Модуль `src/spec.py`

Хранилище всех именованных констант, поэтому в коде нет магических чисел в
сравнениях.

* `EXIT_OK`, `EXIT_FAILURE` — коды возврата;
* `ZERO`, `ONE`, `TWO` — числа для сравнений;
* `INPUT_ENCODING`, `OUTPUT_ENCODING`, `BOM`, `NEWLINE`, `ERROR_PREFIX` —
  работа с потоками и текстом сообщений;
* `COMMENT_OPEN`, `COMMENT_CLOSE`, `DEFINE_WORD`, `MAX_WORD` — служебные слова;
* `OCTAL_RE`, `OCTAL_HEAD_RE`, `WORD_RE`, `NAME_RE` — регулярные выражения;
* `OCTAL_RADIX`, `OCTAL_DIGITS`, `DIGIT_CHARS`, `WHITESPACE` — наборы символов;
* `KIND_*` — виды токенов и `SINGLE_CHAR_KINDS` — таблица односимвольных знаков;
* `JSON_INDENT`, `JSON_ENSURE_ASCII`, `JSON_SUFFIX` — настройки сериализации.

### Модуль `src/faults.py`

#### `TranslationError(Exception)`
* `__init__(reason, line, column)` — сохраняет причину и координаты;
* `describe()` — собирает строку `Строка N, столбец M: причина`.

### Модуль `src/scanner.py`

#### `Lexeme`
Неизменяемый `dataclass` с полями `kind`, `text`, `line`, `column`.

#### `Scanner`
* `scan()` — возвращает список токенов, последний из которых `KIND_EOF`;
* `next_lexeme()` — пропускает отступы и комментарии, возвращает очередной токен;
* `_skip_layout()`, `_skip_comment()` — пропуск пробелов и блока `/* ... */`
  с диагностикой незакрытого комментария в позиции открытия;
* `_read_number()` — читает восьмеричное число по шаблону `0[oO][0-7]+`;
* `_reject_number()` — объясняет, почему запись числа недопустима (нет цифр,
  десятичная форма, цифры 8 и 9);
* `_check_number_tail()` — запрещает склейку числа с буквами и цифрами;
* `_read_word()` — различает имена, `define` и `max`, проверяет первую букву;
* `_read_symbol()` — односимвольные знаки; неизвестный символ даёт ошибку;
* `_step()`, `_peek()`, `_at_end()`, `_fail()`, `_make()` — работа с курсором
  и координатами.

### Модуль `src/document.py`

#### `DocumentParser`
* `build()` — разбирает документ и возвращает единственное итоговое значение;
* `_starts_define()`, `_kind_after()` — определяют начало `(define ...);`;
* `_parse_define()` — разбирает объявление и вычисляет значение;
* `_remember()` — сохраняет константу, повторное имя запрещено;
* `_parse_value()` — число, массив или постфиксное выражение;
* `_parse_array()` — разбирает `({ ... })`, пустой массив и вложенные элементы,
  отвергая висячие и двойные запятые;
* `_parse_postfix()` — собирает токены внутри `^[ ... ]` и вычисляет результат;
* `_apply_lexeme()` — применяет операнд или операцию к стеку;
* `_parse_max_call()` — разбирает `max()` и кладёт максимум двух чисел;
* `_run_operator()` — выполняет `+`, `-`, `*` в порядке `left` и `right`;
* `_pop_pair()`, `_require_numbers()` — контроль стека и типов;
* `_lookup()`, `_expect()`, `_unexpected()`, `_error()`, `_advance()` —
  поиск констант и формирование диагностики с координатами.

### Модуль `src/json_output.py`

* `render_json(value)` — возвращает отформатированный JSON-текст;
* `write_document(value, target)` — создаёт каталоги назначения при
  необходимости и записывает файл в UTF-8 с завершающим переводом строки.

### Модуль `src/main.py`

* `configure_streams()` — переводит стандартные потоки в UTF-8;
* `read_stdin()` — читает весь ввод и снимает BOM;
* `translate(source)` — связывает `Scanner` и `DocumentParser`;
* `build_cli()` — настраивает `argparse` с обязательным ключом `-o`;
* `main(argv=None)` — выполняет трансляцию, печатает ошибку и возвращает код.

### Тесты

* `tests/test_translator.py` — более 50 проверок: лексика, разбор, все четыре
  операции, порядок операндов вычитания, контроль стека и типов, JSON-файл,
  CLI и коды возврата, три примера и восемь файлов с ошибками;
* `tests/test_compliance.py` — автопроверка правил оформления репозитория;
* `tests/test_syntax.ps1`, `tests/test_errors.ps1`, `tests/test_examples.ps1` —
  PowerShell-прогоны через `stdin` с записью результата в `output/`.

---

## 3. Команды для сборки и запуска тестов

Отдельная сборка не нужна. Проверьте версию Python:

```powershell
python --version
```

Запуск транслятора в PowerShell (текст подаётся в `stdin`):

```powershell
Get-Content -Raw tests\unix_permissions.cfg | python src/main.py -o output\unix_permissions.json
```

Модульные тесты и автопроверка правил оформления:

```powershell
python -m unittest discover -s tests -v
```

Проверки через PowerShell:

```powershell
.\tests\test_syntax.ps1
.\tests\test_errors.ps1
.\tests\test_examples.ps1
```

Полный прогон одной командой в Windows:

```powershell
.\run.bat
```

Запуск в Linux или Git Bash:

```bash
chmod +x run.sh
./run.sh
```

`run.sh` прогоняет `unittest`, переводит три примера в `output/`, а при наличии
`pwsh` дополнительно запускает PowerShell-скрипты.

### Что проверяет автопроверка

| Правило | Проверка |
| :--- | :--- |
| С1–С5 | наличие `README.md`, `.gitignore`, `src/`, `tests/`, `run.sh`, `run.bat` |
| С6 | сообщения всех коммитов начинаются с `feat:` |
| Г1–Г5 | в индексе git нет архивов, бинарников, `__pycache__`, сборок и IDE-файлов |
| Р1 | файл не длиннее 1000 строк |
| Р2 | строка `.py` не длиннее 79 символов |
| Р6 | строка `.cfg`, `.ps1`, `.sh`, `.bat`, `.md` не длиннее 120 символов |
| Ф1 | функция не длиннее 40 строк |
| А1 | у функции не больше 7 параметров |
| К1 | нет `#`-комментариев, у всех модулей, классов и функций есть docstring |
| Ц1 | цикломатическая сложность функции не выше 10 |
| М1 | в сравнениях нет числовых литералов |
| И1 | имена соответствуют PEP 8, нет `setUp` и `tearDown` |

---

## 4. Примеры использования

### Пример 1: права POSIX и квоты файлового сервера (`tests/unix_permissions.cfg`)

Исходный файл:

```text
/* Пример 1: права POSIX и квоты файлового сервера */

(define MODE_PRIVATE 0o600);
(define MODE_SHARED 0o644);
(define MODE_SCRIPT 0o755);
(define MODE_DIR 0o750);
(define STICKY_BIT 0o1000);
(define UMASK_DEFAULT 0o022);

/* Итоговые режимы после снятия маски и режим каталога с sticky */
(define MODE_SCRIPT_EFFECTIVE ^[MODE_SCRIPT UMASK_DEFAULT -]);
(define MODE_DIR_EFFECTIVE ^[MODE_DIR UMASK_DEFAULT -]);
(define MODE_STICKY_DIR ^[MODE_DIR STICKY_BIT +]);

/* Квоты: шаг на пользователя, число пользователей и базовая ставка */
(define QUOTA_BASE 0o1000);
(define QUOTA_STEP 0o100);
(define USER_COUNT 0o30);
(define QUOTA_TOTAL ^[QUOTA_STEP USER_COUNT *]);
(define QUOTA_HARD ^[QUOTA_TOTAL QUOTA_BASE max()]);
(define QUOTA_SOFT ^[QUOTA_TOTAL QUOTA_STEP -]);

({
    ({ ^[MODE_PRIVATE], ^[MODE_SHARED], ^[MODE_SCRIPT] }),
    ({ ^[MODE_SCRIPT_EFFECTIVE], ^[MODE_DIR_EFFECTIVE] }),
    ({ ^[MODE_STICKY_DIR] }),
    ({ ^[QUOTA_TOTAL], ^[QUOTA_HARD], ^[QUOTA_SOFT] })
})
```

Команда и результат в файле `output/unix_permissions.json`:

```powershell
Get-Content -Raw tests\unix_permissions.cfg | python src/main.py -o output\unix_permissions.json
```

```json
[
  [
    384,
    420,
    493
  ],
  [
    475,
    470
  ],
  [
    1000
  ],
  [
    1536,
    1536,
    1472
  ]
]
```

Здесь `0o600` = 384, `0o644` = 420, `0o755` = 493; маска `0o022` снимает 18,
а `max()` выбирает большую из двух квот.

### Пример 2: карта регистров промышленного контроллера (`tests/plc_registers.cfg`)

Исходный файл:

```text
/* Пример 2: карта регистров промышленного контроллера */

(define BASE_ADDR 0o100);
(define SLOT_STEP 0o20);
(define SLOT_COUNT 0o10);
(define CHANNEL_MASK 0o377);

/* Адреса первых каналов и последний адрес карты */
(define CH0 ^[BASE_ADDR]);
(define CH1 ^[CH0 SLOT_STEP +]);
(define CH2 ^[CH1 SLOT_STEP +]);
(define LAST_ADDR ^[BASE_ADDR SLOT_STEP SLOT_COUNT * +]);

/* Пороги канала: нижний, верхний, размах и аварийный уровень */
(define THRESHOLD_LOW 0o50);
(define THRESHOLD_HIGH 0o400);
(define THRESHOLD_SPAN ^[THRESHOLD_HIGH THRESHOLD_LOW -]);
(define THRESHOLD_SAFE ^[THRESHOLD_HIGH THRESHOLD_LOW max()]);
(define ALARM_LEVEL ^[THRESHOLD_SAFE THRESHOLD_SPAN +]);

({
    ({ ^[CH0], ^[CH1], ^[CH2], ^[LAST_ADDR] }),
    ({ ^[THRESHOLD_LOW], ^[THRESHOLD_HIGH], ^[THRESHOLD_SPAN] }),
    ({ ^[THRESHOLD_SAFE], ^[ALARM_LEVEL] }),
    ({ ^[CHANNEL_MASK], ({ ^[CH0], ^[CH2] }) })
})
```

Команда и результат в файле `output/plc_registers.json`:

```powershell
Get-Content -Raw tests\plc_registers.cfg | python src/main.py -o output\plc_registers.json
```

```json
[
  [
    64,
    80,
    96,
    192
  ],
  [
    40,
    256,
    216
  ],
  [
    256,
    472
  ],
  [
    255,
    [
      64,
      96
    ]
  ]
]
```

### Пример 3: вместимость и тарифы склада (`tests/warehouse_routing.cfg`)

Исходный файл:

```text
/* Пример 3: вместимость и тарифы логистического склада */

(define AISLE_COUNT 0o6);
(define RACK_PER_AISLE 0o12);
(define PALLET_PER_RACK 0o24);
(define RESERVE_RATIO 0o2);

/* Вместимость стеллажа, прохода и всего склада */
(define AISLE_CAPACITY ^[RACK_PER_AISLE PALLET_PER_RACK *]);
(define TOTAL_CAPACITY ^[AISLE_CAPACITY AISLE_COUNT *]);
(define RESERVED_SLOTS ^[AISLE_CAPACITY RESERVE_RATIO *]);
(define FREE_SLOTS ^[TOTAL_CAPACITY RESERVED_SLOTS -]);

/* Тарифы: базовый, надбавка за холод и пиковый тариф */
(define BASE_TARIFF 0o120);
(define COLD_SURCHARGE 0o37);
(define COLD_TARIFF ^[BASE_TARIFF COLD_SURCHARGE +]);
(define PEAK_TARIFF ^[COLD_TARIFF BASE_TARIFF max()]);

({
    ({ ^[AISLE_CAPACITY], ^[TOTAL_CAPACITY] }),
    ({ ^[RESERVED_SLOTS], ^[FREE_SLOTS] }),
    ({ ^[BASE_TARIFF], ^[COLD_TARIFF], ^[PEAK_TARIFF] }),
    ({ ({ 0o0, ^[BASE_TARIFF] }), ({ 0o1, ^[COLD_TARIFF] }) })
})
```

Команда и результат в файле `output/warehouse_routing.json`:

```powershell
Get-Content -Raw tests\warehouse_routing.cfg | python src/main.py -o output\warehouse_routing.json
```

```json
[
  [
    200,
    1200
  ],
  [
    400,
    800
  ],
  [
    80,
    111,
    111
  ],
  [
    [
      0,
      80
    ],
    [
      1,
      111
    ]
  ]
]
```

### Пример 4: диагностика ошибки

Файл `tests/err_bad_octal.cfg`:

```text
/* Цифры 8 и 9 недопустимы в восьмеричном числе */
0o89
```

Команда:

```powershell
Get-Content -Raw tests\err_bad_octal.cfg | python src/main.py -o output\broken.json
```

Вывод в `stderr` (код возврата `1`, файл `output/broken.json` не создаётся):

```text
Ошибка: Строка 2, столбец 3: Недопустимая цифра в восьмеричном числе
```

Другие сообщения транслятора:

```text
Ошибка: Строка 3, столбец 3: Необъявленная константа 'UNKNOWN_CONST'
Ошибка: Строка 2, столбец 9: Имя должно начинаться с A-Z или подчёркивания
Ошибка: Строка 1, столбец 1: Число записывается в восьмеричной форме 0o...
Ошибка: Строка 4, столбец 1: Ожидалось ';', получено конец файла
Ошибка: Строка 1, столбец 1: Незакрытый комментарий /* ... */
Ошибка: Строка 2, столбец 9: Ожидалось значение, получено ','
Ошибка: Строка 2, столбец 22: Недостаточно операндов в выражении
Ошибка: Строка 3, столбец 13: Операция применима только к числам
```

---

## Приложение. Публикация на GitHub

```powershell
cd <путь_к_репозиторию>
git config user.name
git config user.email
```

Если в настройках указан другой автор, задайте нужные значения и обновите уже
созданные коммиты:

```powershell
git config user.name "artemios-de-programini"
git config user.email "218854858+artemios-de-programini@users.noreply.github.com"
git commit --amend --reset-author --no-edit
```

Создайте на <https://github.com/new> пустой репозиторий `Configuration_Managment_4`
без README, `.gitignore` и лицензии, затем выполните:

```powershell
git remote add origin https://github.com/artemios-de-programini/Configuration_Managment_4.git
git push -u origin main
```

Для авторизации используйте Personal Access Token со scope `repo`.
Проверка результата: `git status`, `git log --oneline`, `git ls-files`.
