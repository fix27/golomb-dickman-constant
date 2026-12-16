"""A small mpmath-based stand-in for python-flint's ``arb``/``ctx``.

This exists ONLY so the v33 regression tests can exercise the Python-level
control flow (LRU bounds, recurrence regrouping, bit-burst bound selection)
on a machine where the real python-flint DLL is blocked by Application
Control.  It is not Arb, it is not a proof, and nothing here should ever be
used to certify digits.

IS_STANDIN = True  # explicit marker: audit/compare_v32_v33.py refuses this

The interval endpoints are mpmath.mpf values; +, -, *, /, exp, log, sqrt,
sin, cos and integer powers go through mpmath.iv (outward rounded).
arb.ei is evaluated with mpmath.e1/e_i at both interval endpoints and
inflated by a conservative relative margin.
"""

from __future__ import annotations

import math

import mpmath as _mp

_L2_10 = math.log10(2.0)
_DEFAULT_PREC = 256


class _Ctx:
    def __init__(self) -> None:
        self._prec = _DEFAULT_PREC
        self._apply()

    def _apply(self) -> None:
        dps = max(15, int(self._prec * _L2_10) + 10)
        _mp.iv.dps = dps
        _mp.mp.dps = dps + 20

    @property
    def prec(self) -> int:
        return self._prec

    @prec.setter
    def prec(self, value: int) -> None:
        self._prec = int(value)
        self._apply()


ctx = _Ctx()


def _mpf(x):
    if isinstance(x, _mp.mpf):
        return x
    if isinstance(x, int):
        return _mp.mpf(x)
    if isinstance(x, float):
        return _mp.mpf(x)
    if isinstance(x, str):
        return _mp.mpf(x)
    return _mp.mpf(x)


def _inflate(val, bits_guard=8, scale_one=False):
    """Return (val - eps, val + eps) with eps ~ 2^-(prec+guard)*|val|."""
    v = _mp.mpf(val)
    if scale_one:
        mag = max(_mp.mpf(1), abs(v))
    else:
        mag = abs(v)
    eps = _mp.ldexp(mag, -(int(ctx.prec) + bits_guard))
    return v - eps, v + eps


def _pair_from_iv(z):
    lo_t, hi_t = z._mpi_
    return _mp.make_mpf(lo_t), _mp.make_mpf(hi_t)


def _iv_from_bounds(lo, hi):
    return _mp.iv.mpf([lo, hi])


class arb:
    """Tiny subset of python-flint.arb used by the v32/v33 code paths."""

    __slots__ = ("lo", "hi")

    def __init__(self, x=0, rad=None):
        if isinstance(x, arb):
            if rad is None:
                self.lo = x.lo
                self.hi = x.hi
                return
            mid = (x.lo + x.hi) / 2
        else:
            mid = _mpf(x)
        if rad is not None:
            if isinstance(rad, arb):
                r = max(abs(rad.lo), abs(rad.hi))
            else:
                r = abs(_mpf(rad))
            self.lo = mid - r
            self.hi = mid + r
        else:
            self.lo = mid
            self.hi = mid

    # ---- basic accessors -------------------------------------------------
    def lower(self):
        return arb._from_bounds(self.lo, self.lo)

    def upper(self):
        return arb._from_bounds(self.hi, self.hi)

    def mid(self):
        m = (self.lo + self.hi) / 2
        return arb._from_bounds(m, m)

    def rad(self):
        m = (self.lo + self.hi) / 2
        r = max(self.hi - m, m - self.lo)
        return arb._from_bounds(r, r)

    def is_finite(self):
        return bool(_mp.isfinite(self.lo) and _mp.isfinite(self.hi))

    def man_exp(self):
        m = (self.lo + self.hi) / 2
        if m == 0:
            return 0, 0
        sign, man, exp, _bc = m._mpf_
        if sign:
            man = -man
        return man, int(exp)

    def unique_fmpz(self):
        if self.lo == self.hi:
            fl = _mp.floor(self.lo)
            if self.lo == fl:
                return int(fl)
        return None

    def floor(self):
        fl = _mp.floor(self.lo)
        fh = _mp.floor(self.hi)
        if fl == fh:
            return arb._from_bounds(fl, fl)
        return arb._from_bounds(fl, fh)

    # ---- elementary functions -------------------------------------------
    def exp(self):
        z = _mp.iv.exp(_iv_from_bounds(self.lo, self.hi))
        return arb._from_bounds(*_pair_from_iv(z))

    def log(self):
        z = _mp.iv.log(_iv_from_bounds(self.lo, self.hi))
        return arb._from_bounds(*_pair_from_iv(z))

    def sqrt(self):
        z = _mp.iv.sqrt(_iv_from_bounds(self.lo, self.hi))
        return arb._from_bounds(*_pair_from_iv(z))

    def sin(self):
        z = _mp.iv.sin(_iv_from_bounds(self.lo, self.hi))
        return arb._from_bounds(*_pair_from_iv(z))

    def cos(self):
        z = _mp.iv.cos(_iv_from_bounds(self.lo, self.hi))
        return arb._from_bounds(*_pair_from_iv(z))

    # ---- class methods ---------------------------------------------------
    @staticmethod
    def _from_bounds(lo, hi):
        obj = object.__new__(arb)
        obj.lo = _mp.mpf(lo)
        obj.hi = _mp.mpf(hi)
        if obj.lo > obj.hi:
            obj.lo, obj.hi = obj.hi, obj.lo
        return obj

    @staticmethod
    def pi():
        v = +_mp.pi
        lo, hi = _inflate(v, scale_one=True)
        return arb._from_bounds(lo, hi)

    @staticmethod
    def const_euler():
        v = +_mp.euler
        lo, hi = _inflate(v, scale_one=True)
        return arb._from_bounds(lo, hi)

    @staticmethod
    def ei(x):
        x = _coerce(x)
        with _work_dps(ctx.prec + 32):
            if x.hi <= 0:
                # Ei(-u) = -E1(u); E1 is decreasing on u > 0.
                u_lo = -x.hi
                u_hi = -x.lo
                v_lo = -_mp.e1(u_lo)
                v_hi = -_mp.e1(u_hi)
                # inflate each endpoint relative to its own magnitude
                e_lo = _mp.ldexp(abs(v_lo), -(int(ctx.prec) + 8))
                e_hi = _mp.ldexp(abs(v_hi), -(int(ctx.prec) + 8))
                return arb._from_bounds(v_lo - e_lo, v_hi + e_hi)
            # Not used by the production positive-u E1 code; still return a
            # conservative ball around the midpoint value.
            m = (x.lo + x.hi) / 2
            v = _mp.ei(m)
            eps = _mp.ldexp(max(abs(v), _mp.mpf(1)), -(int(ctx.prec) + 8))
            return arb._from_bounds(v - eps, v + eps)

    # ---- arithmetic ------------------------------------------------------
    def __add__(self, other):
        o = _coerce(other)
        z = _iv_from_bounds(self.lo, self.hi) + _iv_from_bounds(o.lo, o.hi)
        return arb._from_bounds(*_pair_from_iv(z))

    __radd__ = __add__

    def __sub__(self, other):
        o = _coerce(other)
        z = _iv_from_bounds(self.lo, self.hi) - _iv_from_bounds(o.lo, o.hi)
        return arb._from_bounds(*_pair_from_iv(z))

    def __rsub__(self, other):
        return _coerce(other).__sub__(self)

    def __mul__(self, other):
        o = _coerce(other)
        z = _iv_from_bounds(self.lo, self.hi) * _iv_from_bounds(o.lo, o.hi)
        return arb._from_bounds(*_pair_from_iv(z))

    __rmul__ = __mul__

    def __truediv__(self, other):
        o = _coerce(other)
        z = _iv_from_bounds(self.lo, self.hi) / _iv_from_bounds(o.lo, o.hi)
        return arb._from_bounds(*_pair_from_iv(z))

    def __rtruediv__(self, other):
        return _coerce(other).__truediv__(self)

    def __pow__(self, exponent):
        if isinstance(exponent, int):
            z = _iv_from_bounds(self.lo, self.hi) ** exponent
            return arb._from_bounds(*_pair_from_iv(z))
        o = _coerce(exponent)
        z = _iv_from_bounds(self.lo, self.hi) ** _iv_from_bounds(o.lo, o.hi)
        return arb._from_bounds(*_pair_from_iv(z))

    def __neg__(self):
        return arb._from_bounds(-self.hi, -self.lo)

    def __abs__(self):
        if self.lo >= 0:
            return arb._from_bounds(self.lo, self.hi)
        if self.hi <= 0:
            return arb._from_bounds(-self.hi, -self.lo)
        return arb._from_bounds(0, max(-self.lo, self.hi))

    # ---- comparisons (definite relations only) ---------------------------
    def __eq__(self, other):
        try:
            o = _coerce(other)
        except Exception:
            return False
        return bool(self.lo == o.lo and self.hi == o.hi)

    def __ne__(self, other):
        return not self.__eq__(other)

    def __lt__(self, other):
        o = _coerce(other)
        return bool(self.hi < o.lo)

    def __le__(self, other):
        o = _coerce(other)
        return bool(self.hi <= o.lo)

    def __gt__(self, other):
        o = _coerce(other)
        return bool(self.lo > o.hi)

    def __ge__(self, other):
        o = _coerce(other)
        return bool(self.lo >= o.hi)

    def __float__(self):
        m = (self.lo + self.hi) / 2
        return float(m)

    def __repr__(self):
        return "arb([%s, %s])" % (_mp.nstr(self.lo, 18), _mp.nstr(self.hi, 18))


def _coerce(x):
    if isinstance(x, arb):
        return x
    return arb(x)


class _work_dps:
    def __init__(self, dps):
        self.dps = max(15, int(dps))

    def __enter__(self):
        self.old = _mp.mp.dps
        _mp.mp.dps = self.dps
        return self

    def __exit__(self, *exc):
        _mp.mp.dps = self.old
        return False
