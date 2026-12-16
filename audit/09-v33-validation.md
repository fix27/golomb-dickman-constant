# 09. Валидация v33: логические тесты и заблокированный Arb-аудит

**Объект:** `golomb_dickman_33.py` — вариант производительности и аудита
поверх `golomb_dickman_32.py`.
**База:** HEAD `d371af3f` (14.12.2026); v32, существующие сертификаты и
контрольные суммы не изменялись.
**Дата:** 16.12.2026.
**Итоговый статус:** `INCOMPLETE` — реальная проверка в Arb не выполнена,
`python-flint` на этой машине не импортируется. Логические тесты под
mpmath-stand-in пройдены, но они **не являются доказательством**.

## 1. Сводка

| Что проверено | Вердикт |
|---|---|
| `golomb_dickman_32.py` не изменён (рабочее дерево) | **PASS** (SHA-256 ниже) |
| `py_compile` для v33, `compare_v32_v33.py`, тестов | **PASS** |
| `tests/test_v33_changes.py` (24 теста, mpmath stand-in) | **24/24 OK**, но **NON-PROOF** |
| `tests/test_100000_paper_counts.py` (статья 100k не тронута) | **7/7 PASS** |
| Полный `unittest discover -s tests` | **31 PASS, 1 ERROR**: нет `scipy` в `test_75000_statistics.py` (окружение, не v33) |
| `audit/compare_v32_v33.py` (реальный Arb) | **`NOT_RUN` / `BLOCKED`**, код возврата 2 |
| `python golomb_dickman_33.py test` | **`NOT_RUN`**: `import flint` падает с ошибкой DLL |
| Сравнение v32/v33 на 10 000 и 100 000 знаках | **`NOT_RUN`** (ожидает рабочий python-flint) |
| Запуск на 1 000 000 знаков | **`NOT_RUN`** — запрещён до прохождения 10k/100k |

## 2. Артефакты и SHA-256

Хэши вычислены на этой машине; доверенного манифеста для них нет, поэтому
статус — `computed, UNVERIFIED (no trusted reference)`, а не `MATCH`.
Все перечисленные текстовые файлы — UTF-8/ASCII, LF, без BOM.

| Файл | Размер | SHA-256 | Статус |
|---|---:|---|---|
| `golomb_dickman_32.py` | 207 312 | `1bad8d4870bffd6caf29df62b20bdeb571aedc8646cd8ed51f1b80b5214865b3` | без изменений |
| `golomb_dickman_33.py` | 221 559 | `2a7ecc648120b47315cbe8189cdc7dbe6228764fd3e152125ad011accb9be0a8` | computed, UNVERIFIED |
| `audit/compare_v32_v33.py` | 26 583 | `60d8884c2ac994b10edfe69af177fa6eb77a3424210ff8368f0bb8ce08424e2b` | computed, UNVERIFIED |
| `tests/test_v33_changes.py` | 29 407 | `f1c9cf5d83ebc06394aeef56c01a61bd62cc5c0f9368ac2074557176d316dc93` | computed, UNVERIFIED |
| `tests/_flint_standin.py` | 8 972 | `dae7789b29b6ea3c37df3855d8766a9ab4d2c6ba78c3cb99c4bbaafc436eb0df` | stand-in, с `IS_STANDIN = True` |
| `audit/reports/v33_compare_NOT_RUN.json` | 1 670 | `3bc8024a9e9481e16ce2f98caeea0b18681753ff5dd9cb43cd9276f91e530c8d` | отчёт о блокировке |
| `audit/reports/v33_standin_tests.txt` | 4 193 | `260e45535ee199d7bc670fb687614d9cd4bbdfe4d01063d0cf3c722685b6c008` | лог stand-in тестов |

## 3. Что изменено в v33 относительно v32

Математические формулы, план сертификации, радиусы интервалов и
существующие сертификаты не менялись. Изменения затрагивают округление,
кэширование, идентичность чекпоинтов и проверяемость границ bit-burst.
Дифф: `+368 / −57` строк (`v32`: 4 874 строки, `v33`: 5 185 строк).

1. **Ограниченные LRU-кэши.** `_POW2_CACHE`,
   `_BB_P2_CACHE`, `_ANCHORS` переведены на `OrderedDict` с ёмкостями
   `POW2_CACHE_MAX = 256`, `BB_P2_CACHE_MAX = 256`,
   `ANCHOR_CACHE_MAX = 64`; добавлены `_CACHE_STATS`, `cache_stats()`,
   `clear_caches(reset_stats=False)`. В v32 словари росли без ограничения.
2. **Один продукт `hA * k` в `_mk_u()`.** В v32 произведение
   вычислялось дважды; в v33 один раз при `work_prec = max(ctx.prec,
   em_bits)`. Меняется только округление `em`, не формула.
3. **Настраиваемый блок CF.** `cf_f_hull(..., block=CF_BLOCK)` с
   `CF_BLOCK = 32` (значение v32); проверка `block >= 1`; `cf_block`
   протянут в план, `tuning_v33.json`, идентичность чекпоинта, sidecar,
   `replay`, CLI `--cf-block`, добавлен `bench --cf-blocks`.
4. **Перегруппировка `_eval_asym()`.** Один раз вычисляется `inv_u = 1/u`,
   далее умножения вместо повторных делений; алгебраически тождественно.
   Тест сравнивает с v32 и проверяет вложенность в mpmath-интервал.
5. **Усиление bit-burst.** Выделена `_bb_choose_N_i()`;
   `_bb_tail_radius()` требует `a_arb.lower() > 0`, `d_arb.lower() > 0`,
   а для оценки (ii) также `a_arb.lower() > N`; `_bb_choose_and_bound()`
   проверяет в Arb `tau.upper() <= limit.lower()`, при невалидной оценке
   (ii) откатывается на (i), повторяет выбор `N`, считает статистику и
   выбрасывает `ArithmeticError` после исчерпания попыток. В
   `e1_bitburst()` добавлены проверки `um > ru`, `s_J > 0`,
   `xm = um - ru > 0`; self-тесты вызывают `_bb_choose_and_bound()`.
6. **Отпечаток v33.** `VERSION = "33"`; `_checkpoint_identity()`
   включает `program_version` и `cf_block`; `_identity_key()` отклоняет
   чекпоинты v32 и чекпоинты с другим `cf_block`; настройки хранятся в
   `tuning_v33.json` и проверяются по `program_version`/`cf_block`;
   `bench` печатает `cache_stats()`.

## 4. Результаты тестов (только stand-in, NON-PROOF)

**Важно.** При недоступности `python-flint` `tests/test_v33_changes.py`
подставляет `tests/_flint_standin.py` — интервальную обёртку на mpmath.
Она **не является Arb** и не даёт доказательства сертификата. Маркер
`IS_STANDIN = True` (и версия `0.0-standin-not-proof`) не позволяют
`audit/compare_v32_v33.py` принять её за настоящий flint. После загрузки
тестируемых модулей тест убирает stand-in из `sys.modules`, чтобы не
загрязнять глобальное состояние.

| Команда | Результат |
|---|---|
| `python -m py_compile golomb_dickman_33.py audit/compare_v32_v33.py tests/test_v33_changes.py tests/_flint_standin.py` | код 0 |
| `python -m unittest tests.test_v33_changes -v` | 24/24 OK, 0.359 с; лог `audit/reports/v33_standin_tests.txt` |
| `python -m unittest tests.test_100000_paper_counts -v` | 7/7 OK, 0.005 с |
| `python -m unittest discover -s tests -v` | 31 OK, 1 ERROR (`test_75000_statistics.py`: `ModuleNotFoundError: No module named 'scipy'`; не связано с v33) |
| `python audit/compare_v32_v33.py --json audit/reports/v33_compare_NOT_RUN.json` | код 2; `status=NOT_RUN`, `proof_bearing=false`, `flint.available=false`; JSON канонический LF без BOM |
| `python golomb_dickman_33.py test` | код 1 на `import flint` (DLL заблокирована политикой приложений) |

24 теста v33 покрывают: отпечаток/версию/канонический текст, отказ от
v32-чекпоинта, раздельность `tuning_v33.json`, LRU-вытеснение и счётчики,
совпадение `_mk_u`/`_eval_asym` с v32 и вложенность в mpmath-интервал,
блоки `cf_f_hull` 1/8/16/32/64/128, валидацию `block`, границы
`_bb_tail_radius`, откат (ii)→(i), исчерпание 128 попыток, защитные
условия `e1_bitburst`, проводку флагов `compare_v32_v33.py`, защиту от
stand-in, статусы хэшей `computed` vs `MATCH`/`MISMATCH`, выбор узлов по
всем ветвям (`series`, `cf`, `asym`).

## 5. Точная причина блокировки Arb

```
ImportError: DLL load failed while importing pyflint:
Политика управления приложениями заблокировала этот файл.
```

Ранее также не сработали `python-flint==0.7.0` (нет
`flint_context`), `python-flint==0.8.0` (DLL `acb`), `gmpy2 2.3.2`
(заблокирован), WSL-дистрибутив отсутствует, Python 3.13
непригоден. Поэтому `audit/compare_v32_v33.py` при недоступном
настоящем flint печатает `BLOCKED`, записывает `status: NOT_RUN` и
возвращает код 2; подмена stand-in запрещена.

## 6. Протокол сравнения v32/v33 (после появления рабочего python-flint)

`compare_v32_v33.py` требует одинаковые параметры и разные свежие
каталоги чекпоинтов. По умолчанию:

- `D = 10000, 100000`, `guard = 30`;
- `cf_min_u` — из общей эвристики (или явный `--cf-min-u`);
- `rs_m` — общий `RS_M = 64` (или явный `--rs-m`);
- `cf_block = 32` (v32 жёстко использует 32; другое значение отклоняется);
- `bb_min_u = inf` (`--no-bb`) для основного сравнения; для проверки
  самого bit-burst нужен отдельный прогон с одинаковым явным
  `--bb-min-u <число>` для обеих версий;
- чанк вычисляется одинаково; `--jobs 0` использует доступные ядра;
- узловой режим выбирает узлы по всем ветвям (`series`/`cf`/`asym`/`skip`),
  проверяет совпадение метода, конечность, верхнюю границу радиуса и
  пересечение Arb-шаров v32/v33;
- полный режим запускает `certify` v32 и v33 отдельными процессами,
  строго разбирает сертификаты `strict_parse_certificate`, требует
  совпадения цифр и `S`, пересечения интервалов, канонических LF-файлов;
  pickle-файлы чекпоинтов скрипт не читает;
- хэши помечаются `computed, UNVERIFIED`, если не передан
  `--trusted-manifest`; при передаче возможны `MATCH` или `MISMATCH`.

Команды (выполнять только при рабочем `import flint`):

```text
python -c "import flint; print(flint.__version__)"
python golomb_dickman_33.py test
python golomb_dickman_33.py smoke
python audit/compare_v32_v33.py --digits 10000 100000 --mode both \
    --nodes 12 --json audit/reports/v33_compare_REAL.json
python audit/compare_v32_v33.py --digits 10000 --mode nodes \
    --nodes 12 --bb-min-u 0 --json audit/reports/v33_compare_BB_10000.json
```

После успешного `v33_compare_REAL.json` (`status: PASS`,
`proof_bearing: true`) и отдельной проверки BB-ветки можно принимать
решение о запуске 1 000 000 знаков в v33 со свежим `--ckpt` и новой
идентичностью v33. До этого общий статус остаётся `INCOMPLETE`; никакие
заявления о доказанных 1 000 000 знаках или мировом рекорде не делаются.

## 7. Итог

v33 реализован, компилируется и проходит 24 логических теста под
mpmath-stand-in (не доказательство). `golomb_dickman_32.py`, статья
100 000 знаков и существующие сертификаты не изменялись. Реальное
сравнение v32/v33 в Arb на 10 000 и 100 000 знаках — `NOT_RUN` из-за
блокировки DLL `pyflint`; отчёт о блокировке сохранён в
`audit/reports/v33_compare_NOT_RUN.json`. Общий статус валидации v33:
`INCOMPLETE`.
