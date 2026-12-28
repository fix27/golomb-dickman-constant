# Постоянная Голомба–Дикмана: сертифицированные знаки

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25365305.svg)](https://doi.org/10.5281/zenodo.25365305)

Постоянная Голомба–Дикмана $\lambda$ возникает в теории случайных
перестановок и в теории чисел. Если $a_n$ — средняя длина наибольшего цикла
перестановки множества из $n$ элементов, то $\lambda=\lim_{n\to\infty}a_n/n$;
одновременно это асимптотическая доля числа знаков наибольшего простого
делителя целого. Значение:

$$\lambda=0.624329988543550870992936383100837244\ldots$$

([OEIS A084945](https://oeis.org/A084945)). Неизвестно, рационально ли это число.

Автор расчётов, кода и сертификатов: **Поздняков Константин Николаевич**
(Konstantin N. Pozdnyakov), Сургут, ХМАО — Югра, Россия,
[fix@inbox.ru](mailto:fix@inbox.ru).

## Интегральные представления

$$
\lambda=\int_0^1 e^{\mathrm{li}(t)}\,\mathrm{d}t
=\int_0^\infty e^{-t-E_1(t)}\,\mathrm{d}t
=\int_0^\infty\frac{\rho(t)}{t+2}\,\mathrm{d}t
=\int_0^\infty\frac{\rho(t)}{(t+1)^2}\,\mathrm{d}t .
$$

Здесь $\mathrm{li}$ — интегральный логарифм,
$E_1(t)=\int_t^\infty e^{-s}/s\,ds$ — экспоненциальный интеграл, $\rho$ —
функция Дикмана. Расчёт использует второе представление после подстановки
Такахаси–Мори; подробности метода — в [`paper/main-150000.tex`](paper/main-150000.tex)
и [`audit/11-150000.md`](audit/11-150000.md).

## Текущий результат: 150 000 знаков

Тег [`v150000`](https://github.com/fix27/golomb-dickman-constant/releases/tag/v150000);
DOI архива чекпоинтов и релиза —
[10.5281/zenodo.25365305](https://doi.org/10.5281/zenodo.25365305).
Первые **150 000** десятичных знаков получены как доказанное усечение,
а не приближённое вычисление.

| Артефакт | Файл |
|---|---|
| Сертификат | [`150000/golomb_dickman_150000_certified.txt`](150000/golomb_dickman_150000_certified.txt) |
| Цифры, одной строкой | строка 4 сертификата (после `0.`) |
| Чекпоинты (9 818 чанков) | архив на Zenodo, см. ниже |
| Программа и команда запуска | [`150000/golomb_dickman_32.py`](150000/golomb_dickman_32.py), [`150000/run_gd.bat`](150000/run_gd.bat) |
| Манифест и контрольные суммы | [`150000/checkpoint_manifest.json`](150000/checkpoint_manifest.json), [`150000/SHA256SUMS.txt`](150000/SHA256SUMS.txt) |
| Препринт и PDF | [`paper/main-150000.tex`](paper/main-150000.tex), [`result_gd_150000.pdf`](result_gd_150000.pdf) |

Сертификат на 150 000 знаков получен программой
[`150000/golomb_dickman_32.py`](150000/golomb_dickman_32.py) (v32) напрямую,
без wrapper-обёртки. Метаданные `meta_v13.json` записывают
`source_sha256 = 1bad8d48…`, что совпадает с SHA-256 этого файла.
Первые 100 000 знаков байт-в-байт совпадают с доверенным сертификатом
[`100000/`](100000/) (SHA-256 цифр с LF: `3b208a11…`), первые 75 000 —
с доверенным файлом 75k (`0c5f2b21…`).

## Интервальная сертификация

Сертификат содержит целые $\Lambda_-<\Lambda_+$ и масштаб $S$, для которых
выполняется $\Lambda_-/2^S<\Lambda_+/2^S$ и обе границы
$10^{150000}\Lambda_\pm/2^S$ дают одну и ту же десятичную ячейку:

$$
\left\lfloor\frac{10^{150000}\Lambda_-}{2^S}\right\rfloor
=\left\lfloor\frac{10^{150000}\Lambda_+}{2^S}\right\rfloor
=\lfloor 10^{150000}\lambda\rfloor .
$$

То есть весь интервал $[\Lambda_-/2^S,\Lambda_+/2^S]$ попадает в одну
десятичную ячейку, и цифры следуют точно.

| Параметр сертификата | Значение |
|---|---|
| $D$ (сертифицированных знаков) | 150 000 |
| $S$ | 498 486 |
| $h$ (шаг сетки) | $27\,789\,185/2^{40}$ |
| $B$ | 1 |
| $C=T_R+T_L+B$ | 26 015 314 799 552 944 |
| Ширина интервала | $\approx 1.441\times10^{-150029}$ (≈28.84 запасных знака) |

Полная таблица ($G$, $K_L,K_R$, показатели радиусов, $T_R,T_L$), хеши и
оговорки — в [`audit/11-150000.md`](audit/11-150000.md); протокол запуска —
там же. Полный независимый Arb-аудит всех 981 725 узлов **не выполнен**,
поэтому итоговый статус — `INCOMPLETE`, а не `PASS`.

## Воспроизводимость и чекпоинты

Каталог `gd_rigorous_ckpt_150000/` занимает около 2.1 ГБ и **не хранится
в Git**. Он заархивирован в `gd_rigorous_ckpt_150000.tar.gz`
(2 231 567 879 байт) и опубликован на Zenodo:

- DOI: [10.5281/zenodo.25365305](https://doi.org/10.5281/zenodo.25365305)
- Прямая ссылка на файл:
  <https://zenodo.org/records/25365305/files/gd_rigorous_ckpt_150000.tar.gz?download=1>
- SHA-256 архива:
  `6455e6b9bef0aa5880e8f4ee0141305f8f8dc4ee3cc00206eafb994c70ae2948`
- Содержимое: 9 820 файлов — 9 818 чанков `c_*.pkl`, `meta_v13.json`,
  `tuning_v32.json`; узлы `-477148 … 504576`, всего 981 725.

Скачивание, проверка SHA-256 и распаковка в
`150000/gd_rigorous_ckpt_150000/`:

```bash
python scripts/download_ckpt_150000.py
```

Скрипт использует только стандартную библиотеку Python, сверяет
закреплённые в [`150000/checkpoint_manifest.json`](150000/checkpoint_manifest.json)
размер и SHA-256 до распаковки и отказывается извлекать архив с
неожиданными именами или символическими ссылками. Если архив уже
скачан, его можно передать через `--archive`.

Аудит структуры и точных сумм всех чанков:

```bash
python verification/audit_chunks.py \
    --ckpt 150000/gd_rigorous_ckpt_150000 \
    --cert 150000/golomb_dickman_150000_certified.txt
```

Ожидается `OK: 150000 digits, checkpoint audit`, `9818` чанков,
`981725` узлов, `B = 1`, `C = 26015314799552944` и совпадение шага с
`meta_v13.json`. Проверка структуры чекпоинта также включена в
[`tests/test_150000_checkpoint.py`](tests/test_150000_checkpoint.py).

Лицензия архива и кода — MIT; данные и код совместимы с лицензией
репозитория. Хеш связывает имя файла с байтами, но сам по себе ничего
не доказывает.

## Быстрая проверка

Потребуется **Python 3.11+**; для этой команды сторонние пакеты не нужны.

```bash
git clone https://github.com/fix27/golomb-dickman-constant.git
cd golomb-dickman-constant
python verification/verify_certificate.py \
    --cert 150000/golomb_dickman_150000_certified.txt \
    --sha256 golomb_dickman_150000_certified.txt=e33af2903fbf84933cd8362745f724a71e11536c1161c7853526e1095d13cbe9
```

Ожидается `OK: 150000 digits certified (interval arithmetic)`, ширина
`1.441 x 10^-150029` (28 guard digits), `OEIS prefix: checked`, `MATCH` и
код возврата 0. Скрипт проверяет целочисленный интервал, цифры и
102-значный префикс OEIS. Команда аудита структуры 9 818 чанков и
протокол запуска — в [`audit/11-150000.md`](audit/11-150000.md); полный
CLI и режимы расчёта — в [`75000/README.md`](75000/README.md).
Полный пересчёт узлов в Arb требует
[`python-flint`](https://github.com/flintlib/python-flint) и многих часов
работы; [`mpmath`](https://mpmath.org/) нужен только для численной
перепроверки.

## Статус независимой проверки

- Целочисленная проверка сертификата и цифр — **PASS**.
- Аудит структуры и точных сумм 9 818 чанков (981 725 узлов) — **PASS**;
  `B=1`, `C=26015314799552944`, план `meta_v13.json` совпадает с
  `make_plan(150000)`.
- Provenance: сертификат получен v32 напрямую; `source_sha256` в метаданных
  совпадает с [`150000/golomb_dickman_32.py`](150000/golomb_dickman_32.py).
- **Полный независимый Arb-аудит всех 981 725 узлов — NOT_RUN**; выборка
  Arb для 150k в этом релизе не выполнялась.
- Level C (независимая квадратура `mpmath`) для диапазона 150 000 знаков —
  **NOT_RUN**. Для первых 100 000 знаков ранее получено согласие двух
  квадратур на 340 знаках; это численная, не доказательная проверка.
- Итоговый статус — **INCOMPLETE**, а не `PASS`.

Это расширение опубликованного результата; заявки на рекорд или приоритет
нет. Нормальность $\lambda$ остаётся открытой проблемой.

## Статистика 150 000 знаков

Все числа ниже вычислены из строки 4 сертификата скриптом
[`audit/150000_statistics.py`](audit/150000_statistics.py); отчёт —
[`audit/150000_statistics.json`](audit/150000_statistics.json). Это
описательные проверки, а не доказательство нормальности.

- Частоты цифр: максимум отклонения $+194$ (цифра 7), минимум $-146$
  (цифра 1); $\chi^2=8.8223$, $df=9$, $p=0.453840$.
- Энтропия $3.3218856801\ldots$ бит при максимуме $\log_2 10=3.3219280949\ldots$.
- Все одно-, двух-, трёх- и четырёхзначные слова встречаются; покрытие
  пятизначных слов $77.757\%$, шестизначных — $13.9392\%$.
- 14 максимальных серий из пяти одинаковых цифр и 2 серии из шести;
  серий длины 7 и более нет.
- Earls: $a(1..5)=28,256,1967,387,86959$; слова `666666`, `7777777`,
  `88888888`, `999999999` в первых 150 000 знаках не встречаются.
- 63 пан-цифровых окна длины 10 (ожидание 54.43); строки `0123456789` и
  `9876543210` не встречаются.
- Блоки по 15 000 знаков однородны: $\chi^2=67.7009998$, $df=81$,
  $p=0.854306$; соседних равных пар 15 098 (ожидание 14 999.9,
  точный двусторонний биномиальный $p=0.200357$).
- Самая длинная повторяющаяся подстрока имеет длину 10 и ровно две
  реализации: `1891192031` (позиции 28 793 и 34 393) и `3889615485`
  (15 457 и 78 180). Самый длинный палиндром — `05224342250` длины 11,
  начинается в позиции 11 751.

## Предыдущие результаты

- [`100000/`](100000/README.md) — 100 000 знаков, $S=332390$; сертификат,
  чекпоинты и отчёт [`audit/08-100000.md`](audit/08-100000.md); Zenodo
  [24658344](https://zenodo.org/records/24658344).
- [`75000/`](75000/README.md) — 75 000 знаков, $S=249341$; сертификат,
  чекпоинты и отдельное описание сохранены.
- [`50000/`](50000/README.md) — 50 000 знаков, $S=166293$; сертификат и
  чекпоинты сохранены, отдельный файл цифр и b-file удалены.
- [`40000/`](40000/README.md) и [`40000-v2/`](40000-v2/README.md) — 40 000
  знаков; в `40000-v2/` есть полный Arb-replay, не запущенный на всём
  сертификате.
- [`old_version/30000/`](old_version/30000/README.md) — первая версия на
  30 000 знаков.

## Простые префиксы λ (A174974 / A174975)

Для $n\ge 1$ положим $N_n=\lfloor 10^n\lambda\rfloor$ — целое число из первых
$n$ десятичных цифр $\lambda$ после запятой. OEIS
[A174974](https://oeis.org/A174974)/[A174975](https://oeis.org/A174975) и
MathWorld фиксируют длины простых префиксов
$6, 27, 57, 60, 1659, 2508$ и поиск Вайсштейна до $15\,000$ знаков.

По сертифицированной 100 000-значной строке (она совпадает с первыми
100 000 знаками текущего сертификата) выполнен исчерпывающий поиск
всех $n\le 100\,000$ (`improved/gd_100000/prefix_primes.py`, рабочая копия в
Default Project; артефакты сканирования: `prefix_primes_scan.json`,
`prefix_primes_scan_values.txt`, `prefix_primes_scan.jsonl`). Решето по всем
простым $p\le 10^7$ оставило 3 539 кандидатов; все они проверены BPSW
(FLINT), ошибок и непроверенных кандидатов нет.

| Длины простых префиксов | Статус |
|---|---|
| 6, 27, 57, 60 | доказаны (`fmpz.is_prime`) |
| 1659, 2508 | вероятно простые (BPSW), как и в опубликованных данных |
| **91 528** | **вероятно простой (BPSW)**, новый кандидат в диапазоне до 100 000; ECPP/APR-CL доказательство не выполнялось |
| **114 087** | **вероятно простой (BPSW)**, найден отдельным exhaustive scan для 100 001..150 000; ECPP/APR-CL доказательство не выполнялось |

Независимые проверки $N_{91528}$: BPSW во FLINT и gmpy2, тест Ферма по
основанию 2 и проверка делимости малыми простыми $\le 10^7$.
Контрольные примеры ($N_{20}, N_{91527}, N_{91530}$ — составные; $N_6, N_{60}$ — простые)
проходят. Значение не следует называть доказанным простым без ECPP/APR-CL
сертификации.

Для диапазона $100\,001\le n\le 150\,000$ выполнен отдельный exhaustive scan
(артефакты handoff: `improved/golomb_dickman/golomb_150000_prime_scan_handoff/`; исходная локальная копия: `Default Project\\improved\\golomb_dickman\\golomb_150000_prime_scan_handoff`).
Лог: `golomb_150000_prime_scan_handoff/logs/scan150_20261221_160212.log`.
Итоговый JSON: `golomb_150000_prime_scan_handoff/prefix150_prime_scan.json`.
Метод: sieve по малым простым до $10^6$ оставил 2031 кандидата; все 2031 проверены
(этап 1: Miller-Rabin base 2 / `gmpy2.is_strong_prp(...,2)`, этап 2 для выживших: BPSW / `gmpy2.is_bpsw_prp`).
Результат: `status=COMPLETE`, `tested=2031/2031`, вероятно простых префиксов в этом диапазоне найдено 1: $n=114087$.
Проверка вероятностная (BPSW/MR), не доказательство простоты; ECPP/APR-CL не выполнялся.

Первые/последние 60 цифр $N_{91528}$:

```text
first 60: 624329988543550870992936383100837244179642620180529286973551
last  60: 170490273402521238605469471476571081396099851761683993305439
```

SHA-256 десятичной строки значения + LF:
`70f7cdcc8e735fdb51ecd102e9b2ef12922aa361f89e50456d097b606771f84d`.

## Статья, формализации и публикация

- Препринт 150 000 знаков: [`paper/main-150000.tex`](paper/main-150000.tex);
  скомпилированный PDF — [`result_gd_150000.pdf`](result_gd_150000.pdf).
- Препринт 100 000 знаков: [`paper/main-100000.tex`](paper/main-100000.tex) —
  включает раздел о сканировании простых префиксов до 100 000.
- Препринт 75 000 знаков: [`paper/main-75000.tex`](paper/main-75000.tex),
  [`paper/README.md`](paper/README.md), поля подачи —
  [`paper/ARXIV_SUBMISSION.md`](paper/ARXIV_SUBMISSION.md).
- Формализации отдельных лемм: [`coq/`](coq/README.md) и [`lean/`](lean/);
  они экспериментальны и не заменяют сертификат.
- Материалы релиза: GitHub release
  [`v150000`](https://github.com/fix27/golomb-dickman-constant/releases/tag/v150000),
  Zenodo [25365305](https://zenodo.org/records/25365305),
  [`RELEASE_v150000.md`](RELEASE_v150000.md), [`CHANGELOG.md`](CHANGELOG.md),
  [`.zenodo.json`](.zenodo.json), [`CITATION.cff`](CITATION.cff).
- Письма и статус отправок: [`submission/EMAILS.md`](submission/EMAILS.md),
  фиксация упоминания MathWorld —
  [`submission/MATHWORLD_MENTION.md`](submission/MATHWORLD_MENTION.md). Отправки
  в OEIS, SeqFan и MathWorld **не выполнялись** без подтверждения.
- Описание уровней проверки и их ограничений —
  [`verification/README.md`](verification/README.md).

## Зависимости и ограничения

Доказательство условно относительно: корректности интервальной арифметики
[Arb](https://arblib.org/) (`python-flint`), теоремы о трапециях для
аналитических функций в полосе (Trefethen & Weideman, *SIAM Review* 56 (2014),
Thm 5.1), классической теоремы Стилтьеса о подходящих дробях, лемм из
docstring вычислителя (§1–§7) и точной целочисленной арифметики Python.
Это не проверка в proof assistant. Хеши связывают имя файла с байтами, но
сами по себе ничего не доказывают. Полный независимый Arb-аудит узлов
**не выполнялся**; статус остаётся `INCOMPLETE`.

Лицензия: [MIT](LICENSE) © 2026 Поздняков Константин. Архив чекпоинтов
на Zenodo распространяется по той же лицензии MIT.

<details>
<summary><b>English summary</b></summary>

This repository contains an interval-arithmetic certificate for the first
**150,000 decimal digits** of the Golomb–Dickman constant (tag `v150000`,
DOI 10.5281/zenodo.25365305). The certificate proves that the whole interval
lies in one decimal cell; its width is $1.441\times10^{-150029}$ (about
28.84 guard digits, $S=498486$). The exact certificate check and the full
9,818-chunk / 981,725-node structure and exact-sum audit pass; the producer
hash in `meta_v13.json` matches `150000/golomb_dickman_32.py`, and the run
used no wrapper. The full independent Arb re-audit of all nodes was **not
run**, and no new Level-C quadrature was run for 150,000 digits, so the
overall status is `INCOMPLETE`, not `PASS`. The first 100,000 digits are
byte-identical to the trusted 100,000-digit certificate; the earlier
exhaustive scan of that prefix reproduces the six OEIS/MathWorld prime-prefix
lengths and finds one additional probable prime at $n=91{,}528$ (BPSW; no
ECPP/APR-CL proof). A separate exhaustive probable-prime scan of
$100{,}001\le n\le 150{,}000$ tested all 2,031 surviving candidates and found
one further probable prime at $n=114{,}087$ (BPSW/Miller–Rabin; no
ECPP/APR-CL proof). Earlier 75,000-, 50,000- and 40,000-digit results are
preserved in `75000/`, `50000/` and `40000/`. This extends a published
computation; no record or priority is claimed.

</details>
