# Постоянная Голомба–Дикмана: сертифицированные знаки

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
Такахаси–Мори; подробности метода — в [`75000/README.md`](75000/README.md) и
[`audit/08-100000.md`](audit/08-100000.md).

## Текущий результат: 100 000 знаков

GitHub pre-release [`v100000`](https://github.com/fix27/golomb-dickman-constant/releases/tag/v100000)
(Zenodo DOI [10.5281/zenodo.24658344](https://doi.org/10.5281/zenodo.24658344)).
Первые **100 000** десятичных знаков получены как доказанное усечение,
а не приближённое вычисление.

| Артефакт | Файл |
|---|---|
| Сертификат | [`100000/golomb_dickman_100000_certified.txt`](100000/golomb_dickman_100000_certified.txt) |
| Цифры, одной строкой | [`golomb_dickman_100000_digits.txt`](golomb_dickman_100000_digits.txt) |
| b-file для OEIS (100 000 термов, **не отправлен**) | [`submission/b084945.txt`](submission/b084945.txt) |
| Программа и чекпоинты | [`100000/`](100000/), [`golomb_dickman_27.py`](golomb_dickman_27.py) |

## Интервальная сертификация

Сертификат содержит целые $\Lambda_-<\Lambda_+$ и масштаб $S$, для которых
выполняется $\Lambda_-/2^S<\Lambda_+/2^S$ и обе границы
$10^{100000}\Lambda_\pm/2^S$ дают одну и ту же десятичную ячейку:

$$
\left\lfloor\frac{10^{100000}\Lambda_-}{2^S}\right\rfloor
=\left\lfloor\frac{10^{100000}\Lambda_+}{2^S}\right\rfloor
=\lfloor 10^{100000}\lambda\rfloor .
$$

То есть весь интервал $[\Lambda_-/2^S,\Lambda_+/2^S]$ попадает в одну
десятичную ячейку, и цифры следуют точно.

| Параметр сертификата | Значение |
|---|---|
| $D$ (сертифицированных знаков) | 100 000 |
| $S$ | 332 390 |
| $h$ (шаг сетки) | $40\,583\,008/2^{40}$ |
| $B$ | 1 |
| $C=T_R+T_L+B$ | 2 761 084 895 641 957 |
| Ширина интервала | $\approx 9.5\times10^{-100044}$ (≈43 запасных знака) |

Полная таблица ($G$, $K_L,K_R$, показатели радиусов, $T_R,T_L$), хеши и
оговорки — в [`audit/08-100000.md`](audit/08-100000.md); протокол запуска — там
же.

## Быстрая проверка

Потребуется **Python 3.11+**; для этой команды сторонние пакеты не нужны.

```bash
git clone https://github.com/fix27/golomb-dickman-constant.git
cd golomb-dickman-constant
python verification/verify_certificate.py \
    --cert 100000/golomb_dickman_100000_certified.txt \
    --digits-file golomb_dickman_100000_digits.txt \
    --bfile submission/b084945.txt \
    --sha256 golomb_dickman_100000_certified.txt=210dd362d0460548f61294c38c8fa9df47ed453f5bd62275eafac35c4ef1fc7c \
    --sha256 golomb_dickman_100000_digits.txt=3b208a1177a78cb5838842992ae5d760d6e8c0d22580bec0335aaa196ac45952 \
    --sha256 b084945.txt=22cad5703cf8a3a7e52d500820aca753bd9de679ae457918e5b7a22ef4606a5d
```

Ожидается `OK: 100000 digits certified (interval arithmetic)`, `b-file: 100000
terms`, `OEIS prefix: checked`, три `MATCH` и код возврата 0. Скрипт проверяет
целочисленный интервал, цифры, согласованность b-файла и 102-значный префикс
OEIS. Команда аудита структуры 6 503 чанков и протокол запуска — в
[`audit/08-100000.md`](audit/08-100000.md); полный CLI и режимы расчёта — в
[`75000/README.md`](75000/README.md).
Полный пересчёт узлов в Arb требует
[`python-flint`](https://github.com/flintlib/python-flint) и часов работы;
[`mpmath`](https://mpmath.org/) нужен только для численной перепроверки.

## Статус независимой проверки

- Целочисленная проверка сертификата, цифр и b-файла — **PASS**.
- Аудит структуры и сумм 6 503 чанков — **PASS**.
- Независимая квадратура `mpmath` (tanh-sinh и Gauss–Legendre) — 340
  совпадающих знаков при запросе 320; это численная, не доказательная проверка.
- **Полный Arb-аудит всех 650 273 узлов — NOT_RUN**: пересчитаны 16 чанков
  (1 573 узла), все contained. Итоговый статус — **INCOMPLETE**, а не `PASS`.

Это расширение опубликованного результата; заявки на рекорд или приоритет
нет. Нормальность $\lambda$ остаётся открытой проблемой.

Инструмент: [`golomb_dickman_29.py`](golomb_dickman_29.py) — форк v28 с
исправлениями checkpoint-логики, безопасной загрузкой pickle, встроенным
профилировщиком (`bench`) и строгим `parse_certificate()` (проверка
`a=⌊10^D·lam_lo/2^S⌋=b=⌊10^D·lam_hi/2^S⌋`, `digits==str(a).zfill(D)`,
`0<lam_lo<lam_hi`, ширина интервала; см. [`lean/OPEN_ITEMS.md`](lean/OPEN_ITEMS.md)).
Добавлена подкоманда `verify-certificate`, использующая общий модуль
[`verification/certificate.py`](verification/certificate.py). Канонический
сертификат на 100 000 знаков получен v27 через
[`100000/gd_27_turbo.py`](100000/gd_27_turbo.py); v27 остаётся
байт-в-байт неизменным, потому что его SHA-256 записан в метаданных
чекпоинтов как `source_sha256`. Значение `RS_M` по умолчанию остаётся 32,
поэтому существующие артефакты не меняются.

Экспериментальный [`golomb_dickman_34.py`](golomb_dickman_34.py) — форк v33,
в который портирована точная проверка радиуса `_rad_at_most_pow2()` из
`Glaisher-Kinkelin_v6.py` (bit_length по мантиссе радиуса Arb вместо верхней
оценки, которая могла быть на 1 бит строже). Формулы, план и сертификаты не
менялись; реальный Arb-прогон v34 — **NOT_RUN**, статус **INCOMPLETE**
(см. [`audit/10-v34-radius.md`](audit/10-v34-radius.md)).

## Предыдущие результаты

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

По сертифицированной 100 000-значной строке выполнен исчерпывающий поиск
всех $n\le 100\,000$ (`improved/gd_100000/prefix_primes.py`, рабочая копия в
Default Project; артефакты сканирования: `prefix_primes_scan.json`,
`prefix_primes_scan_values.txt`, `prefix_primes_scan.jsonl`). Решето по всем
простым $p\le 10^7$ оставило 3 539 кандидатов; все они проверены BPSW
(FLINT), ошибок и непроверенных кандидатов нет.

| Длины простых префиксов | Статус |
|---|---|
| 6, 27, 57, 60 | доказаны (`fmpz.is_prime`) |
| 1659, 2508 | вероятно простые (BPSW), как и в опубликованных данных |
| **91 528** | **вероятно простой (BPSW)**, новый кандидат; ECPP/APR-CL доказательство не выполнялось |

Независимые проверки $N_{91528}$: BPSW во FLINT и gmpy2, тест Ферма по
основанию 2 и проверка отсутствия простых делителей $\le 10^7$.
Отрицательные контроли ($N_{20}, N_{91527}, N_{91530}$ — составные; $N_6, N_{60}$ — простые)
проходят. Значение не следует называть доказанным простым без ECPP/APR-CL
сертификата.

Первые/последние 60 цифр $N_{91528}$:

```text
first 60: 624329988543550870992936383100837244179642620180529286973551
last  60: 170490273402521238605469471476571081396099851761683993305439
```

SHA-256 десятичной строки значения + LF:
`70f7cdcc8e735fdb51ecd102e9b2ef12922aa361f89e50456d097b606771f84d`.

## Статья, формализации и публикация

- Препринт 100 000 знаков: [`paper/main-100000.tex`](paper/main-100000.tex) —
  включает раздел о сканировании простых префиксов до 100 000.
- Препринт 75 000 знаков: [`paper/main-75000.tex`](paper/main-75000.tex),
  [`paper/README.md`](paper/README.md), поля подачи —
  [`paper/ARXIV_SUBMISSION.md`](paper/ARXIV_SUBMISSION.md).
- Формализации отдельных лемм: [`coq/`](coq/README.md) и [`lean/`](lean/);
  они экспериментальны и не заменяют сертификат.
- Материалы релиза: GitHub release
  [`v100000`](https://github.com/fix27/golomb-dickman-constant/releases/tag/v100000),
  Zenodo [`24658344`](https://zenodo.org/records/24658344); предыдущая версия —
  [`RELEASE_v75000.md`](RELEASE_v75000.md), [`.zenodo.json`](.zenodo.json),
  [`CITATION.cff`](CITATION.cff).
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
сами по себе ничего не доказывают.

Лицензия: [MIT](LICENSE) © 2026 Поздняков Константин.

<details>
<summary><b>English summary</b></summary>

This repository contains an interval-arithmetic certificate for the first
**100,000 decimal digits** of the Golomb–Dickman constant (release `v100000`,
DOI 10.5281/zenodo.24658344). The certificate proves that the whole interval
lies in one decimal cell; its width is $\approx 9.5\times10^{-100044}$ (about
43 guard digits, $S=332390$). Certificate checks and the 6,503-chunk audit
pass, but the full Arb re-audit of all 650,273 nodes was **not run** (1,573
nodes checked), so the overall status is `INCOMPLETE`, not `PASS`. Earlier
75,000-, 50,000- and 40,000-digit results are preserved in `75000/`, `50000/`
and `40000/`. This extends a published computation; no record or priority is
claimed.

An exhaustive scan of decimal prefixes $N_n=\lfloor 10^n\lambda\rfloor$ for
$n\le 100\,000$ (certified 100k digit string) reproduces the six
OEIS/MathWorld prime-prefix lengths $6,27,57,60,1659,2508$ and finds one
additional **probable prime** at $n=91\,528$ (BPSW; no ECPP/APR-CL proof).
The value passed independent BPSW/Fermat checks and has no prime factor
$\le 10^7$. See `paper/main-100000.tex` and the scan artifacts.

</details>
