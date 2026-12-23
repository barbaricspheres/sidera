"""Babylonian mathematical astronomy: exact sexagesimal rationals, System A/B, rising times, micro-zodiacs, and Normal Stars.

Pure-Python, zero-external-dependency engine backed throughout by exact
``fractions.Fraction`` rational arithmetic so that multi-century cuneiform
step-function and zigzag ephemerides exhibit strictly zero IEEE-754 drift.

Implemented components:
1. **Exact Sexagesimal Rational Arithmetic** (``SexagesimalRational`` and
   helpers): parses and formats Assyriological place-value and DISHAS
   semicolon-comma strings (e.g., ``"28;7,30"``, ``"1,49;0"``, ``"12;22,8"``),
   plus floating cuneiform notation (e.g., ``"6.40"``, ``"12.9"``), regular-number
   testing (prime factors subset of ``{2, 3, 5}``), exact Babylonian ``IGI``
   reciprocals, and Ossendrijver (2014) Powers-of-9 reciprocal tables.
2. **System A Step-Function & System B Zigzag-Function Engines + Forensic Fitter**:
   - Continuous-phase exact ``StepZone`` integration proving ``P = Pi / Z``
     to zero remainder for canonical System A Solar Column B (``2783/225 = 12;22,8``),
     Jupiter 2-zone (``391/36 = 10;51,40``), Saturn 2-zone (``256/9 = 28;26,40``),
     and Mars 6-zone (``133/18 = 7;23,20``).
   - Exact reflecting linear zigzag engine (``ZigzagSpec``, ``system_b_zigzag_series``)
     with canonical Solar System B Column A (``10019/810``), Lunar System B
     Column F (``251/18``), Lunar System A Column F (``6247/448``), and
     Babylonian 3:2 schematic daylight zigzag.
   - Forensic zigzag table fitter (``fit_system_b_zigzag``) recovering
     ``(m, M, d, P)`` from damaged or noisy tablet/papyrus columns and flagging
     scribal errors via Least Number of Errors Criterion (LNEC).
3. **Babylonian & Greco-Egyptian Rising-Time (Anaphora) Schemes**:
   - Exact arithmetic-progression rising times in time-degrees (``US``, summing
     strictly to ``360 US``) for Babylon System A (3:2), Babylon System B (3:2,
     double-step at solstices), Alexandria Clime 3 System A (7:5, Hypsicles /
     Vettius Valens / Anubio tradition), Alexandria System B (7:5), and
     Clime 5 / Rome System A (5:3), plus general longest-day constructors.
   - Piecewise-linear ``ascendant_from_anaphora`` and exact spherical-trigonometric
     residual diagnostics against ``sidera.core.oblique_ascension``.
4. **x12 vs. x13 Dodekatemoria (Micro-Zodiacs) & Normal Stars (KUS / SU.SI)**:
   - Exact rational ``dodekatemoria_12`` (Hellenistic x12 rule), ``dodekatemoria_13``
     (Babylonian *Kalendartext* / Manilius / Rhetorius x13 micro-zodiac), and
     ``identify_dodekatemoria_scheme`` with exact ``0..30 deg`` ambiguity analysis.
   - Exact cubit/finger (``1 KUS = 24 SU.SI``) angular conversions supporting both
     theoretical ``2.0 deg`` and Astronomical Diary ``2.5 deg`` scales, plus the
     31 canonical Sachs-Hunger / Jones Babylonian Normal Stars with J2000 and
     epoch ``-300`` (301 BC, Seleucid Era) ecliptic coordinates.

Scholarly references:
- Neugebauer, O. (1955), *Astronomical Cuneiform Texts* (ACT); (1975), *HAMA*.
- Sachs, A. & Hunger, H. (1988), *Astronomical Diaries and Related Texts from Babylonia*, Vol. I.
- Jones, A. (1991), "The Adaptation of Babylonian Methods in Greek Numerical Astronomy," *Isis* 82.
- Jones, A. (1998), "Three Astronomical Tables from Tebtunis," *ZPE* 121.
- Jones, A. (2004), "A Study of Babylonian Observations of Planets near Normal Stars," *AHES* 58.
- Ossendrijver, M. (2014), "The Powers of 9 and Related Mathematical Tables from Babylon," *JCS* 66.
- Ossendrijver, M. (ed., 2017), *Studies on the Ancient Exact Sciences in Honor of Lis Brack-Bernsen*.
- Ossendrijver, M. (2021, 2025), ERC *ZODIAC* Project (FU Berlin).
- Heilen, S. (2015), "Anubio Reconsidered," *Aestimatio* 7.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass
from fractions import Fraction
from typing import Iterable, Optional, Sequence, Union

from .core import (
    SIGNS,
    SIGNS_SHORT,
    asc_from_oa,
    format_lon,
    norm360,
    oblique_ascension,
    signed_diff,
)

__all__ = [
    # 1. Exact Sexagesimal Rational Arithmetic
    "SexagesimalRational",
    "to_fraction",
    "parse_sexagesimal_rational",
    "format_sexagesimal_rational",
    "is_regular_sexagesimal",
    "is_terminating_sexagesimal",
    "regular_factorization",
    "reciprocal_sexagesimal",
    "powers_of_9_reciprocal_table",
    # 2. System A Step-Function & System B Zigzag-Function Engines + Forensic Fitter
    "StepZone",
    "SystemAModel",
    "SYSTEM_A_MODELS",
    "system_a_period",
    "system_a_step_advance",
    "system_a_series",
    "ZigzagSpec",
    "ZIGZAG_SPECS",
    "system_b_zigzag_step",
    "system_b_zigzag_series",
    "ZigzagRowAudit",
    "ZigzagFitReport",
    "fit_system_b_zigzag",
    # 3. Babylonian & Greco-Egyptian Rising-Time (Anaphora) Schemes
    "RisingTimeScheme",
    "BABYLONIAN_RISING_SCHEMES",
    "babylonian_rising_times",
    "AnaphoraAscendantResult",
    "AnaphoraSignComparison",
    "AnaphoraComparisonReport",
    "ascendant_from_anaphora",
    "compare_anaphora_to_spherical",
    # 4. Dodekatemoria (x12 vs x13) & Normal Stars (KUS / SU.SI)
    "dodekatemoria_12",
    "dodekatemoria_13",
    "DodekatemoriaIdentification",
    "identify_dodekatemoria_scheme",
    "FINGERS_PER_CUBIT",
    "cubits_fingers_to_deg",
    "deg_to_cubits_fingers",
    "NormalStar",
    "BABYLONIAN_NORMAL_STARS",
    "get_normal_star",
    "nearest_normal_star",
]

RationalInput = Union[Fraction, int, float, str, "SexagesimalRational"]

# ---------------------------------------------------------------------------
# 1. Exact Sexagesimal Rational Arithmetic
# ---------------------------------------------------------------------------

_ABS_SEXAG_RE = re.compile(
    r"^\s*([+-]?)\s*(\d+(?:,\d+)*)(?:;(\d+(?:,\d+)*))?\s*$"
)
_FLOAT_SEXAG_RE = re.compile(
    r"^\s*([+-]?)\s*(\d+(?:[.,]\d+)*)\s*$"
)


def _strip_regular_factors(n: int) -> tuple[int, int, int, int]:
    """Factor out all powers of 2, 3, and 5 from positive integer ``n``.

    Returns ``(p, q, r, remainder)`` such that ``n == (2**p) * (3**q) * (5**r) * remainder``
    and ``gcd(remainder, 60) == 1``.
    """
    if n <= 0:
        raise ValueError(f"Expected a positive integer, got {n}")
    p = q = r = 0
    rem = n
    while rem % 2 == 0:
        rem //= 2
        p += 1
    while rem % 3 == 0:
        rem //= 3
        q += 1
    while rem % 5 == 0:
        rem //= 5
        r += 1
    return p, q, r, rem


def is_regular_sexagesimal(value: Union[int, Fraction, str, "SexagesimalRational"]) -> bool:
    """Return True iff ``value`` is a positive Babylonian regular number.

    A positive integer ``n`` is *regular* (has a finite base-60 reciprocal) iff
    its prime factors are a subset of ``{2, 3, 5}`` (Ossendrijver 2014, p. 151).
    For a rational ``a / b`` in lowest terms, both ``a`` and ``b`` must have
    prime factors in ``{2, 3, 5}`` so that both ``value`` and ``1 / value``
    admit finite sexagesimal representations.
    """
    q = to_fraction(value)
    if q <= 0:
        return False
    _, _, _, rem_num = _strip_regular_factors(q.numerator)
    _, _, _, rem_den = _strip_regular_factors(q.denominator)
    return rem_num == 1 and rem_den == 1


def is_terminating_sexagesimal(value: Union[int, Fraction, str, "SexagesimalRational"]) -> bool:
    """Return True iff ``value`` has a finite (terminating) base-60 expansion.

    Holds iff the reduced denominator of ``Fraction(value)`` has prime factors
    subset of ``{2, 3, 5}``.
    """
    q = to_fraction(value)
    _, _, _, rem_den = _strip_regular_factors(q.denominator)
    return rem_den == 1


def regular_factorization(n: int) -> tuple[int, int, int]:
    """Return ``(p, q, r)`` such that ``n == 2**p * 3**q * 5**r``.

    Raises ``ValueError`` if ``n`` is not a positive regular integer.
    """
    if not isinstance(n, int) or isinstance(n, bool) or n <= 0:
        raise ValueError(f"regular_factorization requires a positive int, got {n!r}")
    p, q, r, rem = _strip_regular_factors(n)
    if rem != 1:
        raise ValueError(
            f"{n} is irregular in base 60 (non-{{2,3,5}} cofactor {rem}); no finite reciprocal exists."
        )
    return p, q, r


def parse_sexagesimal_rational(text: str, *, floating: bool = False) -> Fraction:
    """Parse an Assyriological or DISHAS sexagesimal string into an exact ``Fraction``.

    Absolute place-value mode (``floating=False``, default):
      - Semicolon ``;`` separates the integer part (``60^k .. 60^0``) from the
        fractional places (``60^-1 .. 60^-m``).
      - Commas ``,`` separate sexagesimal places on either side of ``;``.
      - Examples:
        * ``"28;7,30"``  -> ``Fraction(225, 8)``
        * ``"1,49;0"``   -> ``Fraction(109, 1)``
        * ``"12;22,8"``  -> ``Fraction(2783, 225)``
        * ``"46,23"``    -> ``Fraction(2783, 1)``
        * ``"330;45"``   -> ``Fraction(1323, 4)`` (DISHAS ungrouped whole degrees)
        * ``"-2;14,0"``  -> ``Fraction(-67, 30)``

    Relative / floating cuneiform mode (``floating=True``):
      - Accepts dot- or comma-separated sexagesimal digits (as in Ossendrijver 2014,
        e.g. ``"6.40"``, ``"12.9"``, ``"4.56.17.46.40"``) and normalizes the value
        into ``[1, 60)`` (or ``0``) by placing the leading nonzero digit at ``60^0``.
    """
    if not isinstance(text, str):
        raise TypeError(f"Expected sexagesimal str, got {type(text).__name__}")
    s = text.strip()
    if not s:
        raise ValueError("Empty sexagesimal string.")

    if floating:
        m = _FLOAT_SEXAG_RE.match(s)
        if not m:
            raise ValueError(f"Invalid floating sexagesimal string: {text!r}")
        sign = -1 if m.group(1) == "-" else 1
        raw_digits = [int(tok) for tok in re.split(r"[.,]", m.group(2))]
        for d in raw_digits:
            if d >= 60:
                raise ValueError(f"Floating sexagesimal digit >= 60 in {text!r} (got {d})")
        # Strip leading zeros
        while raw_digits and raw_digits[0] == 0:
            raw_digits.pop(0)
        if not raw_digits:
            return Fraction(0)
        val = Fraction(0)
        for idx, d in enumerate(raw_digits):
            val += Fraction(d, 60**idx)
        return sign * val

    m = _ABS_SEXAG_RE.match(s)
    if not m:
        raise ValueError(
            f"Invalid absolute sexagesimal string: {text!r} "
            "(expected e.g. '28;7,30', '1,49;0', or '12;22,8')"
        )
    sign = -1 if m.group(1) == "-" else 1
    int_tokens = [int(tok) for tok in m.group(2).split(",")]
    if len(int_tokens) > 1:
        for idx, d in enumerate(int_tokens):
            if idx > 0 and d >= 60:
                raise ValueError(f"Sexagesimal integer digit >= 60 in {text!r} (got {d})")
            if idx == 0 and d >= 60:
                raise ValueError(
                    f"Leading comma-grouped sexagesimal digit >= 60 in {text!r} (got {d})"
                )
    whole = 0
    for d in int_tokens:
        whole = whole * 60 + d

    val = Fraction(whole)
    if m.group(3):
        frac_tokens = [int(tok) for tok in m.group(3).split(",")]
        for idx, d in enumerate(frac_tokens, start=1):
            if d >= 60:
                raise ValueError(f"Sexagesimal fractional digit >= 60 in {text!r} (got {d})")
            val += Fraction(d, 60**idx)
    return sign * val


def to_fraction(value: RationalInput, *, max_float_denominator: int = 216_000) -> Fraction:
    """Convert a ``Fraction``, ``SexagesimalRational``, ``int``, ``str``, or ``float`` to ``Fraction``."""
    if isinstance(value, Fraction):
        return value
    if isinstance(value, SexagesimalRational):
        return value.fraction
    if isinstance(value, bool):
        raise TypeError("Boolean is not a valid rational input.")
    if isinstance(value, int):
        return Fraction(value)
    if isinstance(value, str):
        s = value.strip()
        if ";" in s or "," in s:
            return parse_sexagesimal_rational(s)
        if "/" in s:
            return Fraction(s)
        return Fraction(s)
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError(f"Non-finite float cannot be converted to Fraction: {value!r}")
        return Fraction(value).limit_denominator(max_float_denominator)
    raise TypeError(f"Cannot convert {type(value).__name__} to Fraction.")


def _encode_base60_int(n: int, *, pad: bool = False) -> str:
    """Encode a non-negative integer ``n`` as comma-separated base-60 digits."""
    if n == 0:
        return "0"
    digits: list[int] = []
    rem = n
    while rem > 0:
        digits.append(rem % 60)
        rem //= 60
    digits.reverse()
    if pad:
        return ",".join(f"{d:02d}" if i > 0 else str(d) for i, d in enumerate(digits))
    return ",".join(str(d) for d in digits)


def format_sexagesimal_rational(
    value: RationalInput,
    *,
    max_places: int = 12,
    min_places: int = 0,
    floating: bool = False,
    pad: bool = False,
    base60_integer: bool = True,
) -> str:
    """Format an exact rational in Assyriological or DISHAS base-60 notation.

    Parameters
    ----------
    value : RationalInput
        Exact ``Fraction``, ``SexagesimalRational``, ``int``, ``str``, or ``float``.
    max_places : int
        Maximum fractional sexagesimal places (default ``12``; rounded half-up if
        a non-terminating rational exceeds ``max_places``).
    min_places : int
        Minimum fractional places to emit in absolute mode (e.g. ``min_places=1``
        formats ``109`` as ``"1,49;0"``).
    floating : bool
        If True, emit relative floating cuneiform notation with dot separators
        (Ossendrijver 2014 convention: e.g. ``1/9 -> "6.40"``, ``9**3 -> "12.9"``).
    pad : bool
        Zero-pad non-leading base-60 digits to 2 characters (e.g. ``"28;07,30"``).
    base60_integer : bool
        If True (default), group integer parts ``>= 60`` into base-60 places
        separated by commas (``109 -> "1,49"``); if False, keep decimal whole
        degrees (DISHAS style, e.g. ``330;45``).
    """
    if max_places < 0:
        raise ValueError(f"max_places must be >= 0, got {max_places}")
    if min_places < 0 or min_places > max_places:
        raise ValueError(f"min_places ({min_places}) must be in 0..max_places ({max_places})")

    q = to_fraction(value)
    if q == 0:
        if floating:
            return "0"
        if min_places > 0:
            zeros = ",".join("00" if pad else "0" for _ in range(min_places))
            return f"0;{zeros}"
        return "0"

    sign = "-" if q < 0 else ""
    mag = abs(q)

    if floating:
        # Normalize into [1, 60)
        shifted = mag
        while shifted >= 60:
            shifted /= 60
        while shifted < 1:
            shifted *= 60
        # Exact extraction up to max_places + 1 digits
        digits: list[int] = []
        rem = shifted
        limit = max_places + 1
        for _ in range(limit):
            d = int(rem)
            digits.append(d)
            rem = (rem - d) * 60
            if rem == 0:
                break
        if rem != 0 and rem >= 30:
            # Half-up round on the last retained digit
            carry = 1
            for i in range(len(digits) - 1, -1, -1):
                s = digits[i] + carry
                if s >= 60:
                    digits[i] = s - 60
                    carry = 1
                else:
                    digits[i] = s
                    carry = 0
                    break
            if carry:
                digits.insert(0, 1)
        while len(digits) > 1 and digits[-1] == 0:
            digits.pop()
        if pad:
            body = ".".join(f"{d:02d}" if i > 0 else str(d) for i, d in enumerate(digits))
        else:
            body = ".".join(str(d) for d in digits)
        return f"{sign}{body}"

    # Absolute place-value formatting
    # Check exact termination within max_places first; otherwise round at max_places
    scale = 60**max_places
    scaled = mag * scale
    if scaled.denominator == 1:
        total_units = scaled.numerator
    else:
        # Round half-up to nearest 60^-max_places
        num, den = scaled.numerator, scaled.denominator
        total_units = (2 * num + den) // (2 * den)

    frac_digits: list[int] = []
    rem_units = total_units
    for _ in range(max_places):
        frac_digits.append(rem_units % 60)
        rem_units //= 60
    whole = rem_units
    frac_digits.reverse()

    while len(frac_digits) > min_places and frac_digits[-1] == 0:
        frac_digits.pop()

    if whole == 0 and all(d == 0 for d in frac_digits):
        sign = ""

    int_str = _encode_base60_int(whole, pad=pad) if base60_integer else str(whole)
    if not frac_digits:
        return f"{sign}{int_str}"
    if pad:
        frac_str = ",".join(f"{d:02d}" for d in frac_digits)
    else:
        frac_str = ",".join(str(d) for d in frac_digits)
    return f"{sign}{int_str};{frac_str}"


def reciprocal_sexagesimal(
    n: RationalInput,
    *,
    floating: bool = False,
    pad: bool = False,
    max_places: int = 32,
) -> tuple[Fraction, str]:
    """Compute the exact Babylonian reciprocal (``IGI``) of a regular number.

    Returns ``(Fraction(1) / q, formatted_sexagesimal)``. Raises ``ValueError``
    if ``n`` is not a positive regular number (prime factors of numerator and
    denominator must be a subset of ``{2, 3, 5}``).
    """
    q = to_fraction(n)
    if not is_regular_sexagesimal(q):
        raise ValueError(
            f"{n!r} (={q}) is not a regular sexagesimal number; no finite reciprocal exists."
        )
    rec = Fraction(1) / q
    # Determine exact place depth required for finite expansion
    p, q3, r5, _ = _strip_regular_factors(rec.denominator)
    exact_places = max((p + 1) // 2, q3, r5)
    places = max(max_places, exact_places)
    formatted = format_sexagesimal_rational(
        rec, max_places=places, floating=floating, pad=pad
    )
    return rec, formatted


def powers_of_9_reciprocal_table(max_power: int = 12) -> tuple[dict, ...]:
    """Reproduce Ossendrijver (2014) Table 1: exact ``9^k`` and ``(6.40)^k`` reciprocals.

    In Late Babylonian factorization tablets (e.g. BM 55557 / Ossendrijver 2014),
    ``9 = 3^2`` has exact floating reciprocal ``6.40`` (``0;6,40 = 1/9``), so
    ``9^k`` pairs with ``(6.40)^k = 1 / 9^k`` in exact sexagesimal arithmetic.
    """
    if max_power < 0:
        raise ValueError(f"max_power must be >= 0, got {max_power}")
    rows: list[dict] = []
    for k in range(max_power + 1):
        val = Fraction(9**k)
        rec, rec_float = reciprocal_sexagesimal(val, floating=True, max_places=2 * k + 4)
        rec_abs = format_sexagesimal_rational(rec, max_places=2 * k + 4)
        rows.append(
            {
                "power": k,
                "value": val.numerator,
                "value_floating": format_sexagesimal_rational(val, floating=True, max_places=2 * k + 4),
                "value_absolute": format_sexagesimal_rational(val, max_places=0),
                "reciprocal_fraction": rec,
                "reciprocal_floating": rec_float,
                "reciprocal_absolute": rec_abs,
                "factorization_2_3_5": (0, 2 * k, 0),
            }
        )
    return tuple(rows)


@dataclass(frozen=True, order=True)
class SexagesimalRational:
    """Exact base-60 rational backed by ``fractions.Fraction``."""

    fraction: Fraction

    def __init__(self, value: RationalInput, *, floating: bool = False) -> None:
        if isinstance(value, str) and floating:
            frac = parse_sexagesimal_rational(value, floating=True)
        else:
            frac = to_fraction(value)
        object.__setattr__(self, "fraction", frac)

    @classmethod
    def parse(cls, text: str, *, floating: bool = False) -> "SexagesimalRational":
        return cls(parse_sexagesimal_rational(text, floating=floating))

    @classmethod
    def from_parts(cls, whole: int, *frac: int) -> "SexagesimalRational":
        """Build exact rational from integer whole part and base-60 fractional digits."""
        sign = -1 if whole < 0 else 1
        mag = Fraction(abs(whole))
        for idx, d in enumerate(frac, start=1):
            if not (0 <= d < 60):
                raise ValueError(f"Fractional base-60 digit must be in 0..59, got {d}")
            mag += Fraction(d, 60**idx)
        return cls(sign * mag)

    @property
    def numerator(self) -> int:
        return self.fraction.numerator

    @property
    def denominator(self) -> int:
        return self.fraction.denominator

    @property
    def is_regular(self) -> bool:
        return is_regular_sexagesimal(self.fraction)

    @property
    def is_terminating(self) -> bool:
        return is_terminating_sexagesimal(self.fraction)

    def reciprocal(self) -> "SexagesimalRational":
        rec, _ = reciprocal_sexagesimal(self.fraction)
        return SexagesimalRational(rec)

    def format(
        self,
        *,
        max_places: int = 12,
        min_places: int = 0,
        floating: bool = False,
        pad: bool = False,
        base60_integer: bool = True,
    ) -> str:
        return format_sexagesimal_rational(
            self.fraction,
            max_places=max_places,
            min_places=min_places,
            floating=floating,
            pad=pad,
            base60_integer=base60_integer,
        )

    def to_floating(self, *, pad: bool = False, max_places: int = 24) -> str:
        return self.format(floating=True, pad=pad, max_places=max_places)

    def __str__(self) -> str:
        return self.format()

    def __float__(self) -> float:
        return float(self.fraction)

    def __int__(self) -> int:
        return int(self.fraction)

    def __neg__(self) -> "SexagesimalRational":
        return SexagesimalRational(-self.fraction)

    def __abs__(self) -> "SexagesimalRational":
        return SexagesimalRational(abs(self.fraction))

    def __add__(self, other: RationalInput) -> "SexagesimalRational":
        return SexagesimalRational(self.fraction + to_fraction(other))

    def __radd__(self, other: RationalInput) -> "SexagesimalRational":
        return SexagesimalRational(to_fraction(other) + self.fraction)

    def __sub__(self, other: RationalInput) -> "SexagesimalRational":
        return SexagesimalRational(self.fraction - to_fraction(other))

    def __rsub__(self, other: RationalInput) -> "SexagesimalRational":
        return SexagesimalRational(to_fraction(other) - self.fraction)

    def __mul__(self, other: RationalInput) -> "SexagesimalRational":
        return SexagesimalRational(self.fraction * to_fraction(other))

    def __rmul__(self, other: RationalInput) -> "SexagesimalRational":
        return SexagesimalRational(to_fraction(other) * self.fraction)

    def __truediv__(self, other: RationalInput) -> "SexagesimalRational":
        return SexagesimalRational(self.fraction / to_fraction(other))

    def __rtruediv__(self, other: RationalInput) -> "SexagesimalRational":
        return SexagesimalRational(to_fraction(other) / self.fraction)

    def __mod__(self, other: RationalInput) -> "SexagesimalRational":
        return SexagesimalRational(self.fraction % to_fraction(other))

    def to_dict(self) -> dict:
        return {
            "sexagesimal": self.format(),
            "numerator": self.numerator,
            "denominator": self.denominator,
            "decimal": float(self.fraction),
            "is_regular": self.is_regular,
            "is_terminating": self.is_terminating,
        }


# ---------------------------------------------------------------------------
# 2. System A Step-Function & System B Zigzag-Function Engines + Forensic Fitter
# ---------------------------------------------------------------------------

_CIRCLE = Fraction(360)


@dataclass(frozen=True)
class StepZone:
    """One constant-velocity ecliptic arc in a Babylonian System A step function.

    The zone covers ``[start_deg, end_deg)`` modulo ``360°`` (allowing wrap across
    ``0° Aries``, e.g., ``357° -> 163°`` for Solar System A slow arc) with exact
    synodic rate ``rate_deg`` (degrees per synodic occurrence).
    """

    start_deg: Fraction
    end_deg: Fraction
    rate_deg: Fraction
    label: str = ""

    def __post_init__(self) -> None:
        s = to_fraction(self.start_deg) % _CIRCLE
        e = to_fraction(self.end_deg) % _CIRCLE
        w = to_fraction(self.rate_deg)
        if w <= 0:
            raise ValueError(f"StepZone rate_deg must be > 0, got {w}")
        object.__setattr__(self, "start_deg", s)
        object.__setattr__(self, "end_deg", e)
        object.__setattr__(self, "rate_deg", w)

    @property
    def span_deg(self) -> Fraction:
        """Exact angular width of the zone in degrees ``(0, 360]``."""
        diff = (self.end_deg - self.start_deg) % _CIRCLE
        return _CIRCLE if diff == 0 else diff

    @property
    def zone_steps(self) -> Fraction:
        """Exact synodic steps consumed to traverse this zone: ``span_deg / rate_deg``."""
        return self.span_deg / self.rate_deg

    def contains(self, lon_deg: RationalInput) -> bool:
        """Return True iff ``lon_deg mod 360`` lies in ``[start_deg, end_deg)``."""
        lon = to_fraction(lon_deg) % _CIRCLE
        offset = (lon - self.start_deg) % _CIRCLE
        return offset < self.span_deg

    def remaining_arc_forward(self, lon_deg: RationalInput) -> Fraction:
        """Distance from ``lon_deg`` (inside zone) forward to ``end_deg``."""
        lon = to_fraction(lon_deg) % _CIRCLE
        offset = (lon - self.start_deg) % _CIRCLE
        return self.span_deg - offset

    def remaining_arc_backward(self, lon_deg: RationalInput) -> Fraction:
        """Distance from ``lon_deg`` (inside zone) backward to ``start_deg``."""
        lon = to_fraction(lon_deg) % _CIRCLE
        return (lon - self.start_deg) % _CIRCLE

    def to_dict(self) -> dict:
        return {
            "label": self.label,
            "start_deg": float(self.start_deg),
            "start_sexag": format_sexagesimal_rational(self.start_deg, base60_integer=False),
            "end_deg": float(self.end_deg),
            "end_sexag": format_sexagesimal_rational(self.end_deg, base60_integer=False),
            "span_deg": float(self.span_deg),
            "rate_deg": float(self.rate_deg),
            "rate_sexag": format_sexagesimal_rational(self.rate_deg, base60_integer=False),
            "zone_steps_fraction": f"{self.zone_steps.numerator}/{self.zone_steps.denominator}",
        }


def _validate_step_zones(zones: Sequence[StepZone]) -> tuple[StepZone, ...]:
    """Validate that ``zones`` contiguously partition the full 360-degree ecliptic."""
    if not zones:
        raise ValueError("System A requires at least one StepZone.")
    ordered = tuple(zones)
    total = sum((z.span_deg for z in ordered), Fraction(0))
    if total != _CIRCLE:
        raise ValueError(f"StepZone spans must sum to exactly 360 deg, got {total}")
    # Order zones around the circle by following start->end adjacency
    by_start: dict[Fraction, StepZone] = {}
    for z in ordered:
        if z.start_deg in by_start:
            raise ValueError(f"Duplicate StepZone start_deg: {z.start_deg}")
        by_start[z.start_deg] = z
    chain: list[StepZone] = [ordered[0]]
    for _ in range(len(ordered) - 1):
        nxt = by_start.get(chain[-1].end_deg)
        if nxt is None:
            raise ValueError(
                f"StepZones are not contiguous at boundary {chain[-1].end_deg} deg."
            )
        chain.append(nxt)
    if chain[-1].end_deg != chain[0].start_deg:
        raise ValueError(
            f"StepZone chain does not close cleanly: ends at {chain[-1].end_deg}, starts at {chain[0].start_deg}."
        )
    return tuple(chain)


def system_a_period(zones: Sequence[StepZone]) -> Fraction:
    """Compute the exact rational period ``P = Pi / Z = integral(d_lambda / w(lambda))``."""
    chain = _validate_step_zones(zones)
    return sum((z.span_deg / z.rate_deg for z in chain), Fraction(0))


def _locate_zone_index(lon: Fraction, chain: tuple[StepZone, ...]) -> int:
    for idx, z in enumerate(chain):
        if z.contains(lon):
            return idx
    raise RuntimeError(f"Failed to locate longitude {lon} in validated StepZone partition.")


def system_a_step_advance(
    lon_frac: RationalInput,
    zones: Sequence[StepZone],
    steps: int = 1,
) -> Fraction:
    """Advance an ecliptic longitude by ``steps`` synodic occurrences under System A.

    Uses exact continuous-phase integration (``integral d_lambda / w(lambda) = 1``
    per synodic step) in ``fractions.Fraction`` arithmetic. Whenever a step crosses
    a zone boundary ``b`` from rate ``w_i`` into rate ``w_j``, the nominal overshoot
    ``(w_i - r)`` is scaled by ``w_j / w_i`` — and multi-zone crossings (as in Mars's
    6-zone scheme where ``90 deg > 60 deg``) are handled identically without drift.
    Supports both forward (``steps > 0``) and backward (``steps < 0``) stepping.
    """
    chain = _validate_step_zones(zones)
    cur = to_fraction(lon_frac) % _CIRCLE
    if steps == 0:
        return cur

    n = len(chain)
    direction = 1 if steps > 0 else -1
    count = abs(steps)

    for _ in range(count):
        t_rem = Fraction(1)
        if direction > 0:
            idx = _locate_zone_index(cur, chain)
            while t_rem > 0:
                z = chain[idx]
                rem_arc = z.remaining_arc_forward(cur)
                dt_zone = rem_arc / z.rate_deg
                if t_rem < dt_zone:
                    cur = (cur + t_rem * z.rate_deg) % _CIRCLE
                    t_rem = Fraction(0)
                elif t_rem == dt_zone:
                    cur = z.end_deg % _CIRCLE
                    t_rem = Fraction(0)
                else:
                    t_rem -= dt_zone
                    cur = z.end_deg % _CIRCLE
                    idx = (idx + 1) % n
        else:
            # Backward stepping: if sitting exactly on a zone start, step into previous zone
            idx = _locate_zone_index(cur, chain)
            while t_rem > 0:
                z = chain[idx]
                rem_arc = z.remaining_arc_backward(cur)
                if rem_arc == 0:
                    idx = (idx - 1) % n
                    z = chain[idx]
                    rem_arc = z.span_deg
                dt_zone = rem_arc / z.rate_deg
                if t_rem <= dt_zone:
                    cur = (cur - t_rem * z.rate_deg) % _CIRCLE
                    t_rem = Fraction(0)
                else:
                    t_rem -= dt_zone
                    cur = z.start_deg % _CIRCLE
                    idx = (idx - 1) % n
    return cur


def system_a_series(
    lon0: RationalInput,
    zones: Sequence[StepZone],
    n_steps: int,
) -> tuple[Fraction, ...]:
    """Generate ``n_steps + 1`` exact ``Fraction`` longitudes under a System A step model."""
    if n_steps < 0:
        raise ValueError(f"n_steps must be >= 0, got {n_steps}")
    chain = _validate_step_zones(zones)
    cur = to_fraction(lon0) % _CIRCLE
    out: list[Fraction] = [cur]
    for _ in range(n_steps):
        cur = system_a_step_advance(cur, chain, steps=1)
        out.append(cur)
    return tuple(out)


@dataclass(frozen=True)
class SystemAModel:
    """Named historical Babylonian System A synodic step-function model."""

    key: str
    name: str
    body: str
    zones: tuple[StepZone, ...]
    vernal_equinox_deg: Fraction = Fraction(10)
    source_note: str = ""

    def __post_init__(self) -> None:
        validated = _validate_step_zones(self.zones)
        object.__setattr__(self, "zones", validated)
        object.__setattr__(self, "vernal_equinox_deg", to_fraction(self.vernal_equinox_deg))

    @property
    def period(self) -> Fraction:
        """Exact rational period ``P = Pi / Z`` (synodic occurrences per zodiacal revolution)."""
        return system_a_period(self.zones)

    @property
    def pi_period(self) -> int:
        """Great period ``Pi`` (integer synodic occurrences in exact return)."""
        return self.period.numerator

    @property
    def z_waves(self) -> int:
        """Wave number ``Z`` (integer sidereal revolutions in ``Pi`` occurrences)."""
        return self.period.denominator

    @property
    def mean_synodic_arc(self) -> Fraction:
        """Mean synodic arc ``360 / P`` (degrees per occurrence)."""
        return _CIRCLE / self.period

    def advance(self, lon_frac: RationalInput, steps: int = 1) -> Fraction:
        return system_a_step_advance(lon_frac, self.zones, steps=steps)

    def series(self, lon0: RationalInput, n_steps: int) -> tuple[Fraction, ...]:
        return system_a_series(lon0, self.zones, n_steps=n_steps)

    def to_dict(self) -> dict:
        p = self.period
        return {
            "key": self.key,
            "name": self.name,
            "body": self.body,
            "period_fraction": f"{p.numerator}/{p.denominator}",
            "period_sexag": format_sexagesimal_rational(p, max_places=6, base60_integer=False),
            "period_decimal": float(p),
            "pi_period": self.pi_period,
            "z_waves": self.z_waves,
            "mean_synodic_arc_deg": float(self.mean_synodic_arc),
            "vernal_equinox_deg": float(self.vernal_equinox_deg),
            "zones": [z.to_dict() for z in self.zones],
            "source_note": self.source_note,
        }


SYSTEM_A_MODELS: dict[str, SystemAModel] = {
    "solar_column_b": SystemAModel(
        key="solar_column_b",
        name="Babylonian Solar System A (Column B)",
        body="Sun",
        zones=(
            StepZone(Fraction(163), Fraction(357), Fraction(30), "Fast arc (Vir 13 to Psc 27, 194 deg)"),
            StepZone(
                Fraction(357),
                Fraction(163),
                parse_sexagesimal_rational("28;7,30"),
                "Slow arc (Psc 27 to Vir 13, 166 deg)",
            ),
        ),
        source_note=(
            "ACT / Neugebauer HAMA I.373; Ossendrijver (2017): fast 30 deg (194 deg) & "
            "slow 28;7,30 deg (166 deg), velocity ratio 16:15, exact period "
            "194/30 + 166/(225/8) = 2783/225 = 12;22,8 synodic months."
        ),
    ),
    "jupiter_2zone": SystemAModel(
        key="jupiter_2zone",
        name="Babylonian Jupiter System A (2-Zone)",
        body="Jupiter",
        zones=(
            StepZone(Fraction(85), Fraction(240), Fraction(30), "Slow arc (Gem 25 to Sgr 0, 155 deg)"),
            StepZone(Fraction(240), Fraction(85), Fraction(36), "Fast arc (Sgr 0 to Gem 25, 205 deg)"),
        ),
        source_note=(
            "ACT / Neugebauer HAMA I.429: slow 30 deg (155 deg) & fast 36 deg (205 deg), "
            "ratio 5:6, exact period 155/30 + 205/36 = 391/36 = 10;51,40 synodic occurrences "
            "(391 phenomena = 36 revolutions = 427 years)."
        ),
    ),
    "saturn_2zone": SystemAModel(
        key="saturn_2zone",
        name="Babylonian Saturn System A (2-Zone)",
        body="Saturn",
        zones=(
            StepZone(
                Fraction(130),
                Fraction(330),
                parse_sexagesimal_rational("11;43,7,30"),
                "Slow arc (Leo 10 to Psc 0, 200 deg)",
            ),
            StepZone(
                Fraction(330),
                Fraction(130),
                parse_sexagesimal_rational("14;3,45"),
                "Fast arc (Psc 0 to Leo 10, 160 deg)",
            ),
        ),
        source_note=(
            "ACT / Neugebauer HAMA I.435: slow 11;43,7,30 deg (200 deg) & fast 14;3,45 deg (160 deg), "
            "ratio 5:6, exact period 256/9 = 28;26,40 synodic occurrences (256 phenomena = 9 revolutions = 265 years)."
        ),
    ),
    "mars_6zone": SystemAModel(
        key="mars_6zone",
        name="Babylonian Mars System A (6-Zone)",
        body="Mars",
        zones=(
            StepZone(Fraction(270), Fraction(330), Fraction(90), "Cap + Aqr (60 deg)"),
            StepZone(Fraction(330), Fraction(30), parse_sexagesimal_rational("67;30"), "Psc + Ari (60 deg)"),
            StepZone(Fraction(30), Fraction(90), Fraction(45), "Tau + Gem (60 deg)"),
            StepZone(Fraction(90), Fraction(150), Fraction(30), "Cnc + Leo (60 deg)"),
            StepZone(Fraction(150), Fraction(210), Fraction(40), "Vir + Lib (60 deg)"),
            StepZone(Fraction(210), Fraction(270), Fraction(60), "Sco + Sgr (60 deg)"),
        ),
        source_note=(
            "ACT / Neugebauer HAMA I.456; Jones (1991): six 60-degree double-sign zones "
            "(90, 67;30, 45, 30, 40, 60 deg), exact period sum(60/w_i) = 133/18 = 7;23,20 "
            "(133 synodic phenomena = 18 sidereal revolutions = 284 years)."
        ),
    ),
}


# ---------------------------------------------------------------------------
# System B Linear Zigzag Function Engine
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class ZigzagSpec:
    """Exact Babylonian System B linear zigzag function specification.

    Parameters
    ----------
    m : Fraction
        Lower extremum (minimum).
    M : Fraction
        Upper extremum (maximum, strictly greater than ``m``).
    d : Fraction
        Constant step magnitude per tabular line (``d > 0``).
    """

    m: Fraction
    M: Fraction
    d: Fraction
    key: str = ""
    name: str = ""
    unit: str = ""
    source_note: str = ""

    def __post_init__(self) -> None:
        mv = to_fraction(self.m)
        Mv = to_fraction(self.M)
        dv = to_fraction(self.d)
        if Mv <= mv:
            raise ValueError(f"ZigzagSpec requires M > m, got m={mv}, M={Mv}")
        if dv <= 0:
            raise ValueError(f"ZigzagSpec requires d > 0, got d={dv}")
        object.__setattr__(self, "m", mv)
        object.__setattr__(self, "M", Mv)
        object.__setattr__(self, "d", dv)

    @property
    def mean(self) -> Fraction:
        """Mean value ``mu = (m + M) / 2``."""
        return (self.m + self.M) / 2

    @property
    def amplitude(self) -> Fraction:
        """Full range ``Delta = M - m``."""
        return self.M - self.m

    @property
    def period(self) -> Fraction:
        """Exact rational period ``P = 2 * (M - m) / d = Pi / Z``."""
        return 2 * (self.M - self.m) / self.d

    @property
    def pi_period(self) -> int:
        """Great period ``Pi`` (numerator of ``P`` in lowest terms)."""
        return self.period.numerator

    @property
    def z_waves(self) -> int:
        """Wave number ``Z`` (denominator of ``P`` in lowest terms)."""
        return self.period.denominator

    def to_dict(self) -> dict:
        p = self.period
        return {
            "key": self.key,
            "name": self.name,
            "unit": self.unit,
            "m_sexag": format_sexagesimal_rational(self.m, max_places=6, base60_integer=False),
            "M_sexag": format_sexagesimal_rational(self.M, max_places=6, base60_integer=False),
            "d_sexag": format_sexagesimal_rational(self.d, max_places=6, base60_integer=False),
            "mean_sexag": format_sexagesimal_rational(self.mean, max_places=6, base60_integer=False),
            "amplitude_sexag": format_sexagesimal_rational(self.amplitude, max_places=6, base60_integer=False),
            "m_decimal": float(self.m),
            "M_decimal": float(self.M),
            "d_decimal": float(self.d),
            "period_fraction": f"{p.numerator}/{p.denominator}",
            "period_sexag": format_sexagesimal_rational(p, max_places=6, base60_integer=False),
            "pi_period": self.pi_period,
            "z_waves": self.z_waves,
            "source_note": self.source_note,
        }


ZIGZAG_SPECS: dict[str, ZigzagSpec] = {
    "solar_b_velocity": ZigzagSpec(
        m=parse_sexagesimal_rational("28;10,39,40"),
        M=parse_sexagesimal_rational("30;1,59"),
        d=parse_sexagesimal_rational("0;18"),
        key="solar_b_velocity",
        name="Babylonian Solar System B (Column A, Monthly Velocity)",
        unit="deg/synodic_month",
        source_note=(
            "ACT / Neugebauer HAMA I.477; Ossendrijver (2017): m=28;10,39,40, M=30;1,59, "
            "d=0;18, mu=29;6,19,20, exact period P = 10019/810 = 12;22,8,53,20 synodic months."
        ),
    ),
    "lunar_b_velocity": ZigzagSpec(
        m=parse_sexagesimal_rational("11;5,5"),
        M=parse_sexagesimal_rational("15;16,5"),
        d=parse_sexagesimal_rational("0;36"),
        key="lunar_b_velocity",
        name="Babylonian Lunar System B (Column F, Daily Velocity)",
        unit="deg/day",
        source_note=(
            "ACT / Neugebauer HAMA I.483; Jones (1991); Ossendrijver (2017): "
            "m=11;5,5, M=15;16,5, d=0;36, mu=13;10,35 deg/day, exact period P = 251/18 = 13;56,40 synodic months."
        ),
    ),
    "lunar_a_velocity": ZigzagSpec(
        m=parse_sexagesimal_rational("11;4,5,9,22,30"),
        M=parse_sexagesimal_rational("15;56,54,50,37,30"),
        d=parse_sexagesimal_rational("0;42"),
        key="lunar_a_velocity",
        name="Babylonian Lunar System A (Column F, Daily Velocity)",
        unit="deg/day",
        source_note=(
            "ACT / Neugebauer HAMA I.477; Ossendrijver (2017) p. 166: "
            "d=0;42, mu=13;30,30, Delta=4;52,49,41,15 (6247/1280), exact period P = 6247/448 synodic months."
        ),
    ),
    "babylon_daylight_schematic": ZigzagSpec(
        m=Fraction(144),
        M=Fraction(216),
        d=Fraction(12),
        key="babylon_daylight_schematic",
        name="Babylonian Daylight Length Zigzag (3:2 Schematic Year)",
        unit="US",
        source_note=(
            "MUL.APIN / EAE 14 / System B 3:2 clime: m=2,24 US (144 deg = 9h36m), "
            "M=3,36 US (216 deg = 14h24m), d=12 US/schematic month, exact period P = 12 months."
        ),
    ),
}


def system_b_zigzag_step(
    v: RationalInput,
    direction: int,
    spec: ZigzagSpec,
) -> tuple[Fraction, int]:
    """Advance one step along a Babylonian linear zigzag function with exact reflection.

    Reflection law:
      - Ascending (``direction = +1``): if ``v + d > M``, reflect to ``2*M - (v + d)``
        and flip ``direction = -1``.
      - Descending (``direction = -1``): if ``v - d < m``, reflect to ``2*m - (v - d)``
        and flip ``direction = +1``.
    Multi-reflection folding is iterated so arbitrarily large ``d`` remains exact.
    """
    if direction not in (1, -1):
        raise ValueError(f"direction must be +1 or -1, got {direction!r}")
    val = to_fraction(v)
    if val < spec.m or val > spec.M:
        raise ValueError(f"Initial value {val} lies outside zigzag bounds [{spec.m}, {spec.M}]")

    cur = val + direction * spec.d
    d_cur = direction
    while cur > spec.M or cur < spec.m:
        if cur > spec.M:
            cur = 2 * spec.M - cur
            d_cur = -1
        elif cur < spec.m:
            cur = 2 * spec.m - cur
            d_cur = 1
    if cur == spec.M:
        d_cur = -1
    elif cur == spec.m:
        d_cur = 1
    return cur, d_cur


def system_b_zigzag_series(
    v0: RationalInput,
    direction: int,
    spec: ZigzagSpec,
    n_steps: int,
) -> tuple[tuple[Fraction, int], ...]:
    """Generate ``n_steps + 1`` exact ``(value, direction)`` pairs for a linear zigzag."""
    if n_steps < 0:
        raise ValueError(f"n_steps must be >= 0, got {n_steps}")
    if direction not in (1, -1):
        raise ValueError(f"direction must be +1 or -1, got {direction!r}")
    cur = to_fraction(v0)
    if cur < spec.m or cur > spec.M:
        raise ValueError(f"v0={cur} lies outside [{spec.m}, {spec.M}]")
    d_cur = direction
    out: list[tuple[Fraction, int]] = [(cur, d_cur)]
    for _ in range(n_steps):
        cur, d_cur = system_b_zigzag_step(cur, d_cur, spec)
        out.append((cur, d_cur))
    return tuple(out)


def _zigzag_step_backward(v: Fraction, direction_after: int, spec: ZigzagSpec) -> tuple[Fraction, int]:
    """Exact inverse of ``system_b_zigzag_step`` (steps one index backward)."""
    # Reversing time flips branch sign; stepping forward from (v, -direction_after)
    # and negating the resulting branch sign yields the exact predecessor state.
    prev_val, rev_dir = system_b_zigzag_step(v, -direction_after, spec)
    prev_dir = -rev_dir
    if prev_val == spec.M:
        prev_dir = -1
    elif prev_val == spec.m:
        prev_dir = 1
    # Verify exact forward reproduction; if sitting exactly at an extremum with ambiguous sign,
    # check both signs.
    chk_v, chk_d = system_b_zigzag_step(prev_val, prev_dir, spec)
    if chk_v == v and (chk_d == direction_after or v in (spec.m, spec.M)):
        return prev_val, prev_dir
    chk_v2, chk_d2 = system_b_zigzag_step(prev_val, -prev_dir, spec)
    if chk_v2 == v:
        return prev_val, -prev_dir
    return prev_val, prev_dir


@dataclass(frozen=True)
class ZigzagRowAudit:
    """Row-by-row forensic audit of a cuneiform/papyrus zigzag column."""

    index: int
    observed: Fraction
    predicted: Fraction
    residual: Fraction
    direction: int
    status: str  # "exact", "rounding", "scribal_error"

    def to_dict(self) -> dict:
        return {
            "index": self.index,
            "observed_sexag": format_sexagesimal_rational(self.observed, max_places=6, base60_integer=False),
            "predicted_sexag": format_sexagesimal_rational(self.predicted, max_places=6, base60_integer=False),
            "residual_sexag": format_sexagesimal_rational(self.residual, max_places=6, base60_integer=False),
            "observed_decimal": float(self.observed),
            "predicted_decimal": float(self.predicted),
            "residual_decimal": float(self.residual),
            "direction": self.direction,
            "status": self.status,
        }


@dataclass(frozen=True)
class ZigzagFitReport:
    """Forensic recovery report for a Babylonian System B zigzag column."""

    m: Fraction
    M: Fraction
    d: Fraction
    mean: Fraction
    amplitude: Fraction
    period: Fraction
    pi_period: int
    z_waves: int
    initial_value: Fraction
    initial_direction: int
    n_entries: int
    exact_count: int
    rounding_count: int
    scribal_error_indices: tuple[int, ...]
    max_abs_residual: Fraction
    rms_residual: float
    nearest_canonical_spec: Optional[str]
    rows: tuple[ZigzagRowAudit, ...]
    note: str = ""

    def to_dict(self) -> dict:
        return {
            "m_sexag": format_sexagesimal_rational(self.m, max_places=6, base60_integer=False),
            "M_sexag": format_sexagesimal_rational(self.M, max_places=6, base60_integer=False),
            "d_sexag": format_sexagesimal_rational(self.d, max_places=6, base60_integer=False),
            "mean_sexag": format_sexagesimal_rational(self.mean, max_places=6, base60_integer=False),
            "amplitude_sexag": format_sexagesimal_rational(self.amplitude, max_places=6, base60_integer=False),
            "period_fraction": f"{self.period.numerator}/{self.period.denominator}",
            "period_sexag": format_sexagesimal_rational(self.period, max_places=6, base60_integer=False),
            "pi_period": self.pi_period,
            "z_waves": self.z_waves,
            "initial_value_sexag": format_sexagesimal_rational(
                self.initial_value, max_places=6, base60_integer=False
            ),
            "initial_direction": self.initial_direction,
            "n_entries": self.n_entries,
            "exact_count": self.exact_count,
            "rounding_count": self.rounding_count,
            "scribal_error_indices": list(self.scribal_error_indices),
            "max_abs_residual": float(self.max_abs_residual),
            "rms_residual": round(self.rms_residual, 8),
            "nearest_canonical_spec": self.nearest_canonical_spec,
            "note": self.note,
            "rows": [r.to_dict() for r in self.rows],
        }


def _estimate_step_d(vals: Sequence[Fraction], tol: Fraction) -> Fraction:
    """Robustly recover exact zigzag step ``d`` from consecutive differences."""
    abs_diffs = [abs(vals[i + 1] - vals[i]) for i in range(len(vals) - 1) if vals[i + 1] != vals[i]]
    if not abs_diffs:
        raise ValueError("Cannot recover zigzag step from a constant column.")

    # Tolerance clustering when non-zero rounding tolerance is supplied
    if tol > 0:
        best_cluster: list[Fraction] = []
        best_med = Fraction(0)
        for anchor in abs_diffs:
            cluster = sorted(x for x in abs_diffs if abs(x - anchor) <= 2 * tol)
            med = cluster[len(cluster) // 2]
            if len(cluster) > len(best_cluster) or (
                len(cluster) == len(best_cluster) and med > best_med
            ):
                best_cluster = cluster
                best_med = med
        if best_cluster:
            c_counts = Counter(best_cluster)
            top_val, top_cnt = c_counts.most_common(1)[0]
            if top_cnt * 2 >= len(best_cluster):
                return top_val
            return best_med

    # Exact mode (handles rational / sexagesimal tables with scribal corruption cleanly)
    counts = Counter(abs_diffs)
    max_freq = max(counts.values())
    if max_freq >= 2:
        # Among tied most-frequent values, prefer the largest (turning points always satisfy |diff| <= d)
        top_vals = [val for val, cnt in counts.items() if cnt == max_freq]
        return max(top_vals)

    return max(abs_diffs)


def _extract_clean_segments(
    vals: Sequence[Fraction],
    d: Fraction,
    tol: Fraction,
) -> list[tuple[int, int, int]]:
    """Find maximal contiguous interior runs ``(start_idx, end_idx, sign)`` with step ``sign * d``."""
    segs: list[tuple[int, int, int]] = []
    n = len(vals)
    i = 0
    while i < n - 1:
        diff = vals[i + 1] - vals[i]
        if abs(diff - d) <= tol:
            sign = 1
        elif abs(diff + d) <= tol:
            sign = -1
        else:
            i += 1
            continue
        start = i
        j = i + 1
        while j < n - 1 and abs((vals[j + 1] - vals[j]) - sign * d) <= tol:
            j += 1
        segs.append((start, j, sign))
        i = j
    return segs


def fit_system_b_zigzag(
    entries: Sequence[RationalInput],
    *,
    tolerance: RationalInput = Fraction(0),
) -> ZigzagFitReport:
    """Recover ``(m, M, d, P)`` and flag scribal errors from a System B zigzag column.

    Works on exact sexagesimal strings, ``Fraction`` sequences, or rounded/noisy
    decimal readings. Recovers the step size ``d`` from the interior difference mode,
    derives exact upper and lower turning extrema ``M = (y_a + y_b + (b - a)*d) / 2``
    and ``m = (y_a + y_b - (b - a)*d) / 2`` across adjacent opposite-slope runs (so
    even a corrupted entry directly at a turning point does not spoil recovery), and
    selects the parameter hypothesis that minimizes the Least Number of Errors
    Criterion (LNEC), directly complementing ``sidera.zij.fit_obliquity_from_declinations``.
    """
    if len(entries) < 4:
        raise ValueError("Provide at least 4 zigzag entries to fit (m, M, d).")
    vals = [to_fraction(x) for x in entries]
    tol = abs(to_fraction(tolerance))

    d = _estimate_step_d(vals, tol)
    segs = _extract_clean_segments(vals, d, tol)
    if not segs:
        raise ValueError("No linear slope segments matching step d were detected in the column.")

    # Candidate upper extrema M from adjacent ascending -> descending segment pairs,
    # and lower extrema m from adjacent descending -> ascending segment pairs.
    M_cands: list[Fraction] = []
    m_cands: list[Fraction] = []

    for idx in range(len(segs) - 1):
        s1_start, s1_end, dir1 = segs[idx]
        s2_start, s2_end, dir2 = segs[idx + 1]
        if dir1 == 1 and dir2 == -1:
            # Peak reflection between s1_end and s2_start
            M_est = (vals[s1_end] + vals[s2_start] + (s2_start - s1_end) * d) / 2
            if M_est >= max(vals[s1_end], vals[s2_start]) - tol:
                M_cands.append(M_est)
        elif dir1 == -1 and dir2 == 1:
            # Trough reflection between s1_end and s2_start
            m_est = (vals[s1_end] + vals[s2_start] - (s2_start - s1_end) * d) / 2
            if m_est <= min(vals[s1_end], vals[s2_start]) + tol:
                m_cands.append(m_est)

    # Also inspect single-point turning edges (e.g. a column starting/ending right after a turn)
    clean_vals = [vals[k] for s0, s1, _ in segs for k in range(s0, s1 + 1)]
    min_clean = min(clean_vals)
    max_clean = max(clean_vals)

    note_parts: list[str] = []
    if not M_cands:
        M_cands = [max_clean]
        note_parts.append("No upper reflection observed; M bounded by max clean entry.")
    if not m_cands:
        m_cands = [min_clean]
        note_parts.append("No lower reflection observed; m bounded by min clean entry.")

    # Deduplicate candidate extrema, prioritizing mode values
    def _rank_candidates(cands: list[Fraction]) -> list[Fraction]:
        cnt = Counter(cands)
        ranked = [val for val, _ in cnt.most_common()]
        if len(cands) >= 3:
            ordered = sorted(cands)
            med = ordered[len(ordered) // 2]
            if med not in ranked:
                ranked.append(med)
        return ranked[:6]

    M_list = _rank_candidates(M_cands)
    m_list = _rank_candidates(m_cands)

    # Anchor hypotheses from the longest clean segments
    segs_by_len = sorted(segs, key=lambda s: -(s[1] - s[0]))[:4]

    best_score: Optional[tuple[int, float, Fraction, Fraction, Fraction, int, tuple[tuple[Fraction, int], ...]]] = None
    n = len(vals)

    for m_cand in m_list:
        for M_cand in M_list:
            if M_cand <= m_cand:
                continue
            spec = ZigzagSpec(m=m_cand, M=M_cand, d=d)
            for s_start, s_end, s_dir in segs_by_len:
                anchor_idx = s_start
                anchor_val = vals[anchor_idx]
                if anchor_val < m_cand or anchor_val > M_cand:
                    continue
                # Step backward from anchor_idx to index 0
                cur_v, cur_d = anchor_val, s_dir
                ok = True
                for _ in range(anchor_idx):
                    try:
                        cur_v, cur_d = _zigzag_step_backward(cur_v, cur_d, spec)
                    except ValueError:
                        ok = False
                        break
                if not ok:
                    continue
                series = system_b_zigzag_series(cur_v, cur_d, spec, n - 1)
                err_cnt = 0
                ss_inliers = 0.0
                for obs, (pred, _) in zip(vals, series):
                    res = abs(obs - pred)
                    if res > tol:
                        err_cnt += 1
                    else:
                        ss_inliers += float(res) ** 2
                score = (err_cnt, ss_inliers)
                if best_score is None or score < (best_score[0], best_score[1]):
                    best_score = (err_cnt, ss_inliers, m_cand, M_cand, cur_v, cur_d, series)

    if best_score is None:
        raise ValueError("Unable to construct a consistent System B zigzag model for these entries.")

    _, _, best_m, best_M, v0, dir0, best_series = best_score
    best_spec = ZigzagSpec(m=best_m, M=best_M, d=d)

    rows: list[ZigzagRowAudit] = []
    exact_cnt = 0
    rounding_cnt = 0
    scribal_idx: list[int] = []
    max_res = Fraction(0)
    sq_sum = 0.0

    for idx, (obs, (pred, branch_dir)) in enumerate(zip(vals, best_series)):
        res = obs - pred
        abs_res = abs(res)
        if abs_res > max_res:
            max_res = abs_res
        sq_sum += float(res) ** 2
        if abs_res == 0:
            status = "exact"
            exact_cnt += 1
        elif abs_res <= tol:
            status = "rounding"
            rounding_cnt += 1
        else:
            status = "scribal_error"
            scribal_idx.append(idx)
        rows.append(
            ZigzagRowAudit(
                index=idx,
                observed=obs,
                predicted=pred,
                residual=res,
                direction=branch_dir,
                status=status,
            )
        )

    # Match against canonical ZIGZAG_SPECS
    nearest_key: Optional[str] = None
    best_canon_dist = float("inf")
    for key, canon in ZIGZAG_SPECS.items():
        dist = abs(float(canon.m - best_m)) + abs(float(canon.M - best_M)) + abs(float(canon.d - d))
        if dist < best_canon_dist:
            best_canon_dist = dist
            nearest_key = key
    if best_canon_dist > 0.25:
        nearest_key = None

    return ZigzagFitReport(
        m=best_m,
        M=best_M,
        d=d,
        mean=best_spec.mean,
        amplitude=best_spec.amplitude,
        period=best_spec.period,
        pi_period=best_spec.pi_period,
        z_waves=best_spec.z_waves,
        initial_value=v0,
        initial_direction=dir0,
        n_entries=n,
        exact_count=exact_cnt,
        rounding_count=rounding_cnt,
        scribal_error_indices=tuple(scribal_idx),
        max_abs_residual=max_res,
        rms_residual=math.sqrt(sq_sum / n),
        nearest_canonical_spec=nearest_key,
        rows=tuple(rows),
        note=" ".join(note_parts),
    )


# ---------------------------------------------------------------------------
# 3. Babylonian & Greco-Egyptian Rising-Time (Anaphora) Schemes
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class RisingTimeScheme:
    """Exact arithmetic-progression rising-time (*anaphora*) table across 12 signs.

    All rising times are stored as exact ``Fraction`` values in time-degrees
    (``US``; ``15 US = 1 equinoctial hour``) summing strictly to ``360 US``.
    """

    key: str
    name: str
    system: str  # "system_a" or "system_b"
    longest_day_us: Fraction
    shortest_day_us: Fraction
    ratio_label: str
    step_us: Fraction
    double_step_us: Fraction
    sign_times_us: tuple[Fraction, ...]
    reference_lat_deg: float
    source_note: str = ""

    def __post_init__(self) -> None:
        times = tuple(to_fraction(x) for x in self.sign_times_us)
        if len(times) != 12:
            raise ValueError(f"Expected 12 sign rising times, got {len(times)}")
        if sum(times, Fraction(0)) != _CIRCLE:
            raise ValueError(
                f"Rising times must sum to exactly 360 US, got {sum(times, Fraction(0))}"
            )
        object.__setattr__(self, "sign_times_us", times)
        object.__setattr__(self, "longest_day_us", to_fraction(self.longest_day_us))
        object.__setattr__(self, "shortest_day_us", to_fraction(self.shortest_day_us))
        object.__setattr__(self, "step_us", to_fraction(self.step_us))
        object.__setattr__(self, "double_step_us", to_fraction(self.double_step_us))

    @property
    def total_us(self) -> Fraction:
        return sum(self.sign_times_us, Fraction(0))

    @property
    def longest_day_hours(self) -> Fraction:
        return self.longest_day_us / 15

    @property
    def shortest_day_hours(self) -> Fraction:
        return self.shortest_day_us / 15

    def sign_table(self) -> tuple[tuple[str, Fraction], ...]:
        """Return 12 ``(sign_name, rising_time_us)`` pairs (Aries .. Pisces)."""
        return tuple(zip(SIGNS, self.sign_times_us))

    def oblique_ascension_us(self, lon_deg: RationalInput) -> Fraction:
        """Piecewise-linear cumulative rising time (``US``, in ``[0, 360)``) from ``0 deg Ari``."""
        lon = to_fraction(lon_deg) % _CIRCLE
        sign_idx = int(lon // 30)
        deg_in_sign = lon - Fraction(30 * sign_idx)
        cum = sum(self.sign_times_us[:sign_idx], Fraction(0))
        return cum + self.sign_times_us[sign_idx] * deg_in_sign / 30

    def longitude_from_oa_us(self, oa_us: RationalInput) -> Fraction:
        """Exact piecewise-linear inverse of ``oblique_ascension_us`` (degrees in ``[0, 360)``)."""
        target = to_fraction(oa_us) % _CIRCLE
        cum = Fraction(0)
        for idx, span_us in enumerate(self.sign_times_us):
            if target < cum + span_us:
                return Fraction(30 * idx) + (target - cum) * 30 / span_us
            cum += span_us
        return Fraction(0)

    def daylight_us(self, sun_lon_deg: RationalInput) -> Fraction:
        """Exact daylight arc (``US``) when the Sun stands at ``sun_lon_deg``.

        Computed as the cumulative rising time of the 180-degree semicircle
        ``[sun_lon, sun_lon + 180 deg)`` rising from sunrise to sunset.
        """
        sun = to_fraction(sun_lon_deg) % _CIRCLE
        oa_rise = self.oblique_ascension_us(sun)
        oa_set = self.oblique_ascension_us((sun + 180) % _CIRCLE)
        return (oa_set - oa_rise) % _CIRCLE

    def seasonal_hour_us(self, sun_lon_deg: RationalInput) -> Fraction:
        """Length of one diurnal seasonal hour (``daylight_us / 12``, in ``US``)."""
        return self.daylight_us(sun_lon_deg) / 12

    def to_dict(self) -> dict:
        return {
            "key": self.key,
            "name": self.name,
            "system": self.system,
            "ratio_label": self.ratio_label,
            "longest_day_us": float(self.longest_day_us),
            "shortest_day_us": float(self.shortest_day_us),
            "longest_day_hours": float(self.longest_day_hours),
            "shortest_day_hours": float(self.shortest_day_hours),
            "step_us_sexag": format_sexagesimal_rational(self.step_us, max_places=4, base60_integer=False),
            "double_step_us_sexag": format_sexagesimal_rational(
                self.double_step_us, max_places=4, base60_integer=False
            ),
            "reference_lat_deg": self.reference_lat_deg,
            "signs": [
                {
                    "sign": s,
                    "rising_time_us": float(t),
                    "rising_time_sexag": format_sexagesimal_rational(t, max_places=4, base60_integer=False),
                }
                for s, t in self.sign_table()
            ],
            "total_us": float(self.total_us),
            "source_note": self.source_note,
        }


def _build_rising_scheme(
    *,
    key: str,
    name: str,
    system: str,
    longest_day_hours: RationalInput,
    reference_lat_deg: float,
    source_note: str = "",
) -> RisingTimeScheme:
    """Construct an exact System A or System B rising-time scheme from longest-day length."""
    M_h = to_fraction(longest_day_hours)
    if not (Fraction(12) < M_h < Fraction(24)):
        raise ValueError(f"longest_day_hours must lie strictly between 12 and 24, got {M_h}")
    M_us = M_h * 15
    m_us = _CIRCLE - M_us
    ratio = M_us / m_us
    ratio_label = f"{ratio.numerator}:{ratio.denominator}"

    sys_norm = system.strip().lower()
    if sys_norm in ("system_a", "a"):
        # M - m = 18 * d; alpha_1 = 30 - 5*d/2
        d = (M_us - m_us) / 18
        a1 = Fraction(30) - Fraction(5, 2) * d
        half = [a1 + i * d for i in range(6)]
        double_step = d
        sys_tag = "system_a"
    elif sys_norm in ("system_b", "b"):
        # Steps d, d, 2d, d, d -> M - m = 24 * d; alpha_1 = 30 - 3*d
        d = (M_us - m_us) / 24
        a1 = Fraction(30) - 3 * d
        half = [a1, a1 + d, a1 + 2 * d, a1 + 4 * d, a1 + 5 * d, a1 + 6 * d]
        double_step = 2 * d
        sys_tag = "system_b"
    else:
        raise ValueError(f"Unknown rising-time system {system!r}; expected 'system_a' or 'system_b'.")

    times = tuple(half + list(reversed(half)))
    return RisingTimeScheme(
        key=key,
        name=name,
        system=sys_tag,
        longest_day_us=M_us,
        shortest_day_us=m_us,
        ratio_label=ratio_label,
        step_us=d,
        double_step_us=double_step,
        sign_times_us=times,
        reference_lat_deg=reference_lat_deg,
        source_note=source_note,
    )


BABYLONIAN_RISING_SCHEMES: dict[str, RisingTimeScheme] = {
    "babylon_system_a": _build_rising_scheme(
        key="babylon_system_a",
        name="Babylon System A (3:2, Constant Step 4 US)",
        system="system_a",
        longest_day_hours=Fraction(72, 5),  # 14.4 h = 14h24m = 216 US
        reference_lat_deg=32.54,
        source_note=(
            "Babylonian System A rising times (M:m = 3:2, M=216 US, m=144 US): "
            "20, 24, 28, 32, 36, 40 | 40, 36, 32, 28, 24, 20 US (step 4 US)."
        ),
    ),
    "babylon_system_b": _build_rising_scheme(
        key="babylon_system_b",
        name="Babylon System B (3:2, Double-Step 6 US at Solstices)",
        system="system_b",
        longest_day_hours=Fraction(72, 5),  # 14.4 h = 14h24m = 216 US
        reference_lat_deg=32.54,
        source_note=(
            "Babylonian System B rising times (M:m = 3:2, M=216 US, m=144 US): "
            "21, 24, 27, 33, 36, 39 | 39, 36, 33, 27, 24, 21 US (step 3 US, double-step 6 US)."
        ),
    ),
    "alexandria_system_a": _build_rising_scheme(
        key="alexandria_system_a",
        name="Alexandria Clime 3 System A (7:5, M=14h, Step 3;20 US)",
        system="system_a",
        longest_day_hours=Fraction(14),  # 14 h = 210 US
        reference_lat_deg=31.20,
        source_note=(
            "Hypsicles Anaphorikos / Vettius Valens I.7 / Anubio tradition (Heilen 2015): "
            "M:m = 7:5 (M=14h=210 US, m=10h=150 US), 21;40, 25;00, 28;20, 31;40, 35;00, 38;20 US."
        ),
    ),
    "alexandria_system_b": _build_rising_scheme(
        key="alexandria_system_b",
        name="Alexandria Clime 3 System B (7:5, M=14h, Step 2;30 US)",
        system="system_b",
        longest_day_hours=Fraction(14),  # 14 h = 210 US
        reference_lat_deg=31.20,
        source_note=(
            "Alexandria Clime 3 System B (M:m = 7:5, M=210 US, m=150 US): "
            "22;30, 25;00, 27;30, 32;30, 35;00, 37;30 US (step 2;30 US, double-step 5 US)."
        ),
    ),
    "rome_system_a": _build_rising_scheme(
        key="rome_system_a",
        name="Clime 5 / Rome System A (5:3, M=15h, Step 5 US)",
        system="system_a",
        longest_day_hours=Fraction(15),  # 15 h = 225 US
        reference_lat_deg=41.90,
        source_note=(
            "Clime 5 / Rome linear rising times (M:m = 5:3, M=15h=225 US, m=9h=135 US): "
            "17;30, 22;30, 27;30, 32;30, 37;30, 42;30 US (step 5 US)."
        ),
    ),
}


def babylonian_rising_times(
    scheme: str = "babylon_system_a",
    *,
    longest_day_hours: Optional[RationalInput] = None,
    system: str = "system_a",
    reference_lat_deg: float = 32.54,
) -> RisingTimeScheme:
    """Return a canonical Babylonian/Greco-Egyptian rising-time scheme or construct a custom clime."""
    if longest_day_hours is not None:
        return _build_rising_scheme(
            key=f"custom_{system}_{longest_day_hours}h",
            name=f"Custom {system} ({longest_day_hours}h longest day)",
            system=system,
            longest_day_hours=longest_day_hours,
            reference_lat_deg=reference_lat_deg,
            source_note="Constructed via exact linear anaphora progression.",
        )
    key = scheme.strip().lower()
    if key not in BABYLONIAN_RISING_SCHEMES:
        valid = ", ".join(sorted(BABYLONIAN_RISING_SCHEMES))
        raise KeyError(f"Unknown rising-time scheme {scheme!r}. Available: {valid}")
    return BABYLONIAN_RISING_SCHEMES[key]


@dataclass(frozen=True)
class AnaphoraAscendantResult:
    """Ascendant computed from linear *anaphora* rising times vs. exact spherical trigonometry."""

    scheme_key: str
    sun_lon_deg: float
    time_since_sunrise_hours: float
    seasonal_hours: bool
    elapsed_us: Fraction
    sun_oa_us: Fraction
    asc_oa_us: Fraction
    asc_lon_frac: Fraction
    asc_lon_deg: float
    asc_formatted: str
    spherical_lat_deg: float
    spherical_eps_deg: float
    spherical_asc_deg: float
    spherical_asc_formatted: str
    residual_deg: float  # signed_diff(anaphora_asc, spherical_asc)

    def to_dict(self) -> dict:
        return {
            "scheme_key": self.scheme_key,
            "sun_lon_deg": round(self.sun_lon_deg, 6),
            "time_since_sunrise_hours": round(self.time_since_sunrise_hours, 6),
            "seasonal_hours": self.seasonal_hours,
            "elapsed_us": float(self.elapsed_us),
            "asc_lon_deg": round(self.asc_lon_deg, 6),
            "asc_lon_sexag": format_sexagesimal_rational(
                self.asc_lon_frac, max_places=4, base60_integer=False
            ),
            "asc_formatted": self.asc_formatted,
            "spherical_lat_deg": self.spherical_lat_deg,
            "spherical_eps_deg": self.spherical_eps_deg,
            "spherical_asc_deg": round(self.spherical_asc_deg, 6),
            "spherical_asc_formatted": self.spherical_asc_formatted,
            "residual_deg": round(self.residual_deg, 4),
        }


def ascendant_from_anaphora(
    sun_lon_deg: RationalInput,
    time_since_sunrise_hours: RationalInput,
    *,
    scheme: Union[str, RisingTimeScheme] = "babylon_system_a",
    seasonal_hours: bool = False,
    lat_deg: Optional[float] = None,
    eps_deg: float = 23.855556,
) -> AnaphoraAscendantResult:
    """Compute the Ascendant from solar longitude and time since sunrise via linear rising times.

    Also computes the exact spherical trigonometric Ascendant at ``lat_deg``
    (defaulting to the scheme's historical reference latitude) and ``eps_deg``
    (defaulting to Ptolemy's ``23;51,20 deg``) and returns the signed residual
    ``anaphora - spherical`` in degrees.
    """
    sch = scheme if isinstance(scheme, RisingTimeScheme) else babylonian_rising_times(scheme)
    sun_frac = to_fraction(sun_lon_deg) % _CIRCLE
    hrs_frac = to_fraction(time_since_sunrise_hours)

    if seasonal_hours:
        elapsed_us = hrs_frac * sch.seasonal_hour_us(sun_frac)
    else:
        elapsed_us = hrs_frac * 15

    sun_oa = sch.oblique_ascension_us(sun_frac)
    asc_oa = (sun_oa + elapsed_us) % _CIRCLE
    asc_frac = sch.longitude_from_oa_us(asc_oa)
    asc_deg = float(asc_frac)

    # Exact spherical benchmark via sidera.core
    phi = sch.reference_lat_deg if lat_deg is None else float(lat_deg)
    sun_f = float(sun_frac)
    sph_oa_sun = oblique_ascension(sun_f, phi, eps_deg)
    if seasonal_hours:
        sph_oa_set = oblique_ascension(norm360(sun_f + 180.0), phi, eps_deg)
        sph_daylight = norm360(sph_oa_set - sph_oa_sun)
        sph_elapsed = float(hrs_frac) * (sph_daylight / 12.0)
    else:
        sph_elapsed = float(hrs_frac) * 15.0
    sph_asc = asc_from_oa(norm360(sph_oa_sun + sph_elapsed), phi, eps_deg)
    res_deg = signed_diff(asc_deg, sph_asc)

    return AnaphoraAscendantResult(
        scheme_key=sch.key,
        sun_lon_deg=sun_f,
        time_since_sunrise_hours=float(hrs_frac),
        seasonal_hours=seasonal_hours,
        elapsed_us=elapsed_us,
        sun_oa_us=sun_oa,
        asc_oa_us=asc_oa,
        asc_lon_frac=asc_frac,
        asc_lon_deg=asc_deg,
        asc_formatted=format_lon(asc_deg),
        spherical_lat_deg=phi,
        spherical_eps_deg=eps_deg,
        spherical_asc_deg=sph_asc,
        spherical_asc_formatted=format_lon(sph_asc),
        residual_deg=res_deg,
    )


@dataclass(frozen=True)
class AnaphoraSignComparison:
    sign: str
    anaphora_us: Fraction
    spherical_us: float
    residual_us: float


@dataclass(frozen=True)
class AnaphoraComparisonReport:
    """Per-sign comparison of a linear *anaphora* scheme against exact spherical rising times."""

    scheme_key: str
    lat_deg: float
    eps_deg: float
    max_abs_residual_us: float
    rms_residual_us: float
    signs: tuple[AnaphoraSignComparison, ...]

    def to_dict(self) -> dict:
        return {
            "scheme_key": self.scheme_key,
            "lat_deg": self.lat_deg,
            "eps_deg": self.eps_deg,
            "max_abs_residual_us": round(self.max_abs_residual_us, 4),
            "rms_residual_us": round(self.rms_residual_us, 4),
            "signs": [
                {
                    "sign": s.sign,
                    "anaphora_us": float(s.anaphora_us),
                    "spherical_us": round(s.spherical_us, 4),
                    "residual_us": round(s.residual_us, 4),
                }
                for s in self.signs
            ],
        }


def compare_anaphora_to_spherical(
    scheme: Union[str, RisingTimeScheme] = "babylon_system_a",
    *,
    lat_deg: Optional[float] = None,
    eps_deg: float = 23.855556,
) -> AnaphoraComparisonReport:
    """Compare all 12 signs' linear rising times against exact spherical trigonometry."""
    sch = scheme if isinstance(scheme, RisingTimeScheme) else babylonian_rising_times(scheme)
    phi = sch.reference_lat_deg if lat_deg is None else float(lat_deg)
    oas = [oblique_ascension(30.0 * i, phi, eps_deg) for i in range(12)]
    rows: list[AnaphoraSignComparison] = []
    sq_sum = 0.0
    max_abs = 0.0
    for i in range(12):
        sph = norm360(oas[(i + 1) % 12] - oas[i])
        lin = sch.sign_times_us[i]
        res = float(lin) - sph
        sq_sum += res * res
        max_abs = max(max_abs, abs(res))
        rows.append(AnaphoraSignComparison(SIGNS[i], lin, sph, res))
    return AnaphoraComparisonReport(
        scheme_key=sch.key,
        lat_deg=phi,
        eps_deg=eps_deg,
        max_abs_residual_us=max_abs,
        rms_residual_us=math.sqrt(sq_sum / 12.0),
        signs=tuple(rows),
    )


# ---------------------------------------------------------------------------
# 4. x12 vs. x13 Dodekatemoria (Micro-Zodiacs) & Normal Stars (KUS / SU.SI)
# ---------------------------------------------------------------------------

def dodekatemoria_12(lon_deg: RationalInput) -> Fraction:
    """Hellenistic x12 *dodekatemorion* (Paul of Alexandria, Firmicus Maternus).

    Formula: ``(sign_start + 12 * deg_in_sign) mod 360``.
    Each ``2;30 deg`` twelfth of a sign maps linearly across one full ``30 deg`` sign.
    """
    lon = to_fraction(lon_deg) % _CIRCLE
    sign_idx = int(lon // 30)
    deg_in_sign = lon - Fraction(30 * sign_idx)
    return (Fraction(30 * sign_idx) + 12 * deg_in_sign) % _CIRCLE


def dodekatemoria_13(lon_deg: RationalInput) -> Fraction:
    """Babylonian *Kalendartext* / Manilius / Rhetorius x13 *dodekatemorion* (micro-zodiac).

    Formula: ``(lon + 12 * deg_in_sign) mod 360 == (sign_start + 13 * deg_in_sign) mod 360``.
    Advances by ``13 deg`` per degree within the sign (studied by Sachs 1952 and ERC ZODIAC).
    """
    lon = to_fraction(lon_deg) % _CIRCLE
    sign_idx = int(lon // 30)
    deg_in_sign = lon - Fraction(30 * sign_idx)
    return (lon + 12 * deg_in_sign) % _CIRCLE


@dataclass(frozen=True)
class DodekatemoriaIdentification:
    """Forensic discriminator between the x12 and x13 *dodekatemoria* rules.

    Because ``dodekatemoria_13(lon) - dodekatemoria_12(lon) == deg_in_sign (mod 360)``,
    the separation between the two schemes equals ``deg_in_sign`` across ``[0, 30)``
    degrees: they coincide identically at ``0 deg`` of every sign and reach maximum
    discriminating power (``30 deg`` = one full sign) near ``30 deg``.
    """

    base_lon_deg: float
    target_lon_deg: float
    deg_in_sign: float
    pred_12_deg: float
    pred_13_deg: float
    residual_12_deg: float
    residual_13_deg: float
    scheme_separation_deg: float
    orb_deg: float
    verdict: str  # "x12", "x13", "ambiguous", "neither"
    ambiguous_zone: bool
    note: str

    def to_dict(self) -> dict:
        return {
            "base_lon_deg": round(self.base_lon_deg, 6),
            "target_lon_deg": round(self.target_lon_deg, 6),
            "deg_in_sign": round(self.deg_in_sign, 6),
            "pred_12_deg": round(self.pred_12_deg, 6),
            "pred_13_deg": round(self.pred_13_deg, 6),
            "residual_12_deg": round(self.residual_12_deg, 4),
            "residual_13_deg": round(self.residual_13_deg, 4),
            "scheme_separation_deg": round(self.scheme_separation_deg, 6),
            "orb_deg": self.orb_deg,
            "verdict": self.verdict,
            "ambiguous_zone": self.ambiguous_zone,
            "note": self.note,
        }


def identify_dodekatemoria_scheme(
    base_lon_deg: RationalInput,
    target_lon_deg: RationalInput,
    *,
    orb_deg: float = 2.0,
) -> DodekatemoriaIdentification:
    """Identify whether ``target_lon_deg`` was derived from ``base_lon_deg`` via x12 or x13.

    Explicitly diagnoses the ``0..30 deg`` in-sign ambiguity zone where ``x13 - x12 = deg_in_sign``
    causes both rules to converge near ``0 deg`` of each sign.
    """
    if orb_deg < 0:
        raise ValueError(f"orb_deg must be >= 0, got {orb_deg}")
    base_frac = to_fraction(base_lon_deg) % _CIRCLE
    targ_frac = to_fraction(target_lon_deg) % _CIRCLE
    sign_idx = int(base_frac // 30)
    deg_in_sign = float(base_frac - Fraction(30 * sign_idx))

    p12 = float(dodekatemoria_12(base_frac))
    p13 = float(dodekatemoria_13(base_frac))
    targ = float(targ_frac)
    r12 = signed_diff(targ, p12)
    r13 = signed_diff(targ, p13)
    sep = abs(signed_diff(p13, p12))

    hit12 = abs(r12) <= orb_deg + 1e-9
    hit13 = abs(r13) <= orb_deg + 1e-9
    ambiguous_zone = sep <= 2.0 * orb_deg + 1e-9

    if hit12 and hit13:
        verdict = "ambiguous"
        note = (
            f"Both x12 (res {r12:+.2f} deg) and x13 (res {r13:+.2f} deg) match within "
            f"{orb_deg:.2f} deg; scheme separation at {deg_in_sign:.2f} deg of sign is only {sep:.2f} deg."
        )
    elif hit12:
        verdict = "x12"
        note = (
            f"Matches Hellenistic x12 rule (res {r12:+.2f} deg vs x13 {r13:+.2f} deg; "
            f"separation {sep:.2f} deg)."
        )
    elif hit13:
        verdict = "x13"
        note = (
            f"Matches Babylonian/Kalendartext x13 rule (res {r13:+.2f} deg vs x12 {r12:+.2f} deg; "
            f"separation {sep:.2f} deg)."
        )
    else:
        verdict = "neither"
        note = (
            f"Neither x12 (res {r12:+.2f} deg) nor x13 (res {r13:+.2f} deg) fits within "
            f"{orb_deg:.2f} deg orb."
        )

    return DodekatemoriaIdentification(
        base_lon_deg=float(base_frac),
        target_lon_deg=targ,
        deg_in_sign=deg_in_sign,
        pred_12_deg=p12,
        pred_13_deg=p13,
        residual_12_deg=r12,
        residual_13_deg=r13,
        scheme_separation_deg=sep,
        orb_deg=orb_deg,
        verdict=verdict,
        ambiguous_zone=ambiguous_zone or (hit12 and hit13),
        note=note,
    )


# ---------------------------------------------------------------------------
# Babylonian Cubits (KUS), Fingers (SU.SI), and Normal Stars Catalogue
# ---------------------------------------------------------------------------

FINGERS_PER_CUBIT: int = 24


def cubits_fingers_to_deg(
    cubits: RationalInput,
    fingers: RationalInput = 0,
    *,
    cubit_deg: RationalInput = Fraction(2),
) -> Fraction:
    """Convert Babylonian cubits (``KUS``) and fingers (``SU.SI``) to exact degrees.

    ``1 KUS = 24 SU.SI``.
    - Canonical theoretical scale: ``cubit_deg = 2`` (``1 KUS = 2 deg``, ``1 SU.SI = 5' = 1/12 deg``).
    - Astronomical Diary empirical scale (Jones 2004): ``cubit_deg = 2.5`` (``Fraction(5, 2)``,
      ``1 KUS = 2;30 deg``, ``1 SU.SI = 6'15"``).
    """
    c = to_fraction(cubits)
    f = to_fraction(fingers)
    scale = to_fraction(cubit_deg)
    if scale <= 0:
        raise ValueError(f"cubit_deg must be > 0, got {scale}")
    return (c + f / FINGERS_PER_CUBIT) * scale


def deg_to_cubits_fingers(
    deg: RationalInput,
    *,
    cubit_deg: RationalInput = Fraction(2),
) -> tuple[int, Fraction]:
    """Convert an angle in degrees into ``(whole_cubits, remaining_fingers)``."""
    angle = to_fraction(deg)
    scale = to_fraction(cubit_deg)
    if scale <= 0:
        raise ValueError(f"cubit_deg must be > 0, got {scale}")
    sign = -1 if angle < 0 else 1
    total_cubits = abs(angle) / scale
    whole = int(total_cubits)
    rem_fingers = (total_cubits - whole) * FINGERS_PER_CUBIT
    return sign * whole, sign * rem_fingers if whole == 0 else rem_fingers


@dataclass(frozen=True)
class NormalStar:
    """One canonical Babylonian Astronomical Diary reference star (*Normal Star*).

    Catalogue order follows Sachs & Hunger (1988, Vol. I, pp. 17-19) and Jones (2004).
    Ecliptic longitudes and latitudes are given for both J2000.0 and astronomical year
    ``-300`` (301 BC, Seleucid Era epoch, computed via IAU 1976 Lieske precession).
    """

    number: int
    akkadian_name: str
    english_gloss: str
    bayer_id: str
    modern_name: str
    mag: float
    lon_j2000_deg: float
    lat_j2000_deg: float
    lon_m300_deg: float
    lat_m300_deg: float

    def to_dict(self) -> dict:
        return {
            "number": self.number,
            "akkadian_name": self.akkadian_name,
            "english_gloss": self.english_gloss,
            "bayer_id": self.bayer_id,
            "modern_name": self.modern_name,
            "mag": self.mag,
            "lon_j2000_deg": self.lon_j2000_deg,
            "lat_j2000_deg": self.lat_j2000_deg,
            "lon_m300_deg": self.lon_m300_deg,
            "lat_m300_deg": self.lat_m300_deg,
            "lon_m300_formatted": format_lon(self.lon_m300_deg),
        }


# 31 canonical Babylonian Normal Stars (Sachs & Hunger 1988 Vol. I pp. 17-19; Jones 2004 Table 1)
BABYLONIAN_NORMAL_STARS: tuple[NormalStar, ...] = (
    NormalStar(1, "MÚL KUR šá DUR nu-nu", "Bright star of the Ribbon of the Fishes", "eta Psc", "Alpherg", 3.62, 26.816, 5.378, 354.875, 5.242),
    NormalStar(2, "MÚL IGI šá SAG HUN", "Front star of the Head of the Hired Man", "beta Ari", "Sheratan", 2.65, 33.970, 8.487, 2.041, 8.318),
    NormalStar(3, "MÚL ár šá SAG HUN", "Rear star of the Head of the Hired Man", "alpha Ari", "Hamal", 2.01, 37.662, 9.965, 5.738, 9.780),
    NormalStar(4, "MÚL.MÚL", "The Bristle (Pleiades)", "eta Tau", "Alcyone", 2.87, 59.992, 4.051, 28.036, 3.788),
    NormalStar(5, "is le10", "The Jaw of the Bull", "alpha Tau", "Aldebaran", 0.86, 69.789, -5.467, 37.812, -5.753),
    NormalStar(6, "ŠUR GIGIR šá SI", "Northern star of the Chariot", "beta Tau", "Elnath", 1.65, 82.575, 5.385, 50.612, 5.083),
    NormalStar(7, "ŠUR GIGIR šá ULÙ", "Southern star of the Chariot", "zeta Tau", "Tianguan", 3.03, 84.785, -2.196, 52.817, -2.499),
    NormalStar(8, "MÚL IGI šá še-pít MAŠ.MAŠ", "Front star of the Twins' Feet", "eta Gem", "Propus", 3.28, 93.436, -0.888, 61.470, -1.193),
    NormalStar(9, "MÚL ár šá še-pít MAŠ.MAŠ", "Rear star of the Twins' Feet", "mu Gem", "Tejat", 2.87, 95.302, -0.820, 63.336, -1.124),
    NormalStar(10, "MAŠ.MAŠ šá SIPA", "Twin star near the Shepherd", "gamma Gem", "Alhena", 1.92, 99.105, -6.743, 67.144, -7.044),
    NormalStar(11, "MAŠ.MAŠ IGI", "Front Twin", "alpha Gem", "Castor", 1.58, 110.240, 10.096, 78.255, 9.809),
    NormalStar(12, "MAŠ.MAŠ ár", "Rear Twin", "beta Gem", "Pollux", 1.14, 113.216, 6.684, 81.235, 6.403),
    NormalStar(13, "MÚL IGI šá ALLA šá SI", "Northern front star of the Crab", "eta Cnc", "eta Cnc", 5.33, 125.408, 1.571, 93.437, 1.322),
    NormalStar(14, "MÚL ár šá ALLA šá SI", "Northern rear star of the Crab", "gamma Cnc", "Asellus Borealis", 4.65, 127.538, 3.190, 95.562, 2.947),
    NormalStar(15, "MÚL ár šá ALLA šá ULÙ", "Southern rear star of the Crab", "delta Cnc", "Asellus Australis", 3.94, 128.722, 0.077, 96.755, -0.162),
    NormalStar(16, "SAG A", "Head of the Lion", "epsilon Leo", "Algenubi", 2.98, 140.705, 9.715, 108.698, 9.521),
    NormalStar(17, "LUGAL", "The King (Heart of the Lion)", "alpha Leo", "Regulus", 1.40, 149.829, 0.465, 117.861, 0.310),
    NormalStar(18, "MÚL TUR šá 4 KÙŠ ár LUGAL", "Small star 4 cubits behind the King", "rho Leo", "rho Leo", 3.87, 156.389, 0.150, 124.422, 0.026),
    NormalStar(19, "GIŠ.KUN A", "Rump of the Lion", "theta Leo", "Chertan", 3.35, 163.423, 9.674, 131.407, 9.585),
    NormalStar(20, "GÌR ár šá A", "Rear Foot of the Lion", "beta Vir", "Zavijava", 3.60, 177.164, 0.694, 145.194, 0.677),
    NormalStar(21, "DELE šá IGI ABSIN", "Single star in front of the Furrow", "gamma Vir", "Porrima", 2.74, 190.141, 2.790, 158.160, 2.842),
    NormalStar(22, "SA4 šá ABSIN", "Bright star of the Furrow", "alpha Vir", "Spica", 0.97, 203.841, -2.054, 171.884, -1.933),
    NormalStar(23, "RÍN šá ULÙ", "Southern Part of the Scales", "alpha Lib", "Zubenelgenubi", 2.75, 225.083, 0.333, 193.114, 0.548),
    NormalStar(24, "RÍN šá SI", "Northern Part of the Scales", "beta Lib", "Zubeneschamali", 2.62, 229.372, 8.496, 197.375, 8.726),
    NormalStar(25, "MÚL MURUB4 šá SAG GÍR.TAB", "Middle star of the Head of the Scorpion", "delta Sco", "Dschubba", 2.32, 242.571, -1.986, 210.609, -1.716),
    NormalStar(26, "MÚL e šá SAG GÍR.TAB", "Upper star of the Head of the Scorpion", "beta Sco", "Acrab", 2.62, 243.190, 1.008, 211.221, 1.279),
    NormalStar(27, "SI4", "The Red One (Heart of the Scorpion)", "alpha Sco", "Antares", 0.91, 249.762, -4.570, 217.804, -4.284),
    NormalStar(28, "MÚL KUR šá KIR4 šil PA", "Bright star at the Tip of Pabilsag's Arrow", "theta Oph", "theta Oph", 3.26, 261.395, -1.844, 229.430, -1.542),
    NormalStar(29, "SI MÁŠ", "Horn of the Goat-Fish", "beta Cap", "Dabih", 3.08, 304.047, 4.589, 272.095, 4.843),
    NormalStar(30, "MÚL IGI šá SUHUR MÁŠ", "Front star of the Tail of the Goat-Fish", "gamma Cap", "Nashira", 3.67, 321.791, -2.557, 289.814, -2.367),
    NormalStar(31, "MÚL ár šá SUHUR MÁŠ", "Rear star of the Tail of the Goat-Fish", "delta Cap", "Deneb Algedi", 2.83, 323.543, -2.602, 291.565, -2.419),
)


def _normalize_star_key(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower())


def get_normal_star(query: Union[int, str]) -> NormalStar:
    """Look up a Babylonian Normal Star by Sachs-Hunger number (1..31), modern name, Bayer ID, or Akkadian name."""
    if isinstance(query, int) and not isinstance(query, bool):
        for star in BABYLONIAN_NORMAL_STARS:
            if star.number == query:
                return star
        raise KeyError(f"Normal Star number out of range (1..31): {query}")
    key = _normalize_star_key(str(query))
    for star in BABYLONIAN_NORMAL_STARS:
        if key in (
            _normalize_star_key(star.modern_name),
            _normalize_star_key(star.bayer_id),
            _normalize_star_key(star.akkadian_name),
        ):
            return star
    # Partial prefix/substring fallback for Akkadian transliteration without diacritics
    ascii_key = (
        key.replace("ú", "u")
        .replace("ù", "u")
        .replace("š", "s")
        .replace("á", "a")
        .replace("í", "i")
        .replace("ì", "i")
        .replace("é", "e")
    )
    for star in BABYLONIAN_NORMAL_STARS:
        akk_ascii = (
            _normalize_star_key(star.akkadian_name)
            .replace("ú", "u")
            .replace("ù", "u")
            .replace("š", "s")
            .replace("á", "a")
            .replace("í", "i")
            .replace("ì", "i")
            .replace("é", "e")
        )
        if ascii_key == akk_ascii:
            return star
    raise KeyError(f"Unknown Babylonian Normal Star: {query!r}")


def nearest_normal_star(
    lon_deg: float,
    *,
    epoch: str = "-300",
) -> tuple[NormalStar, float]:
    """Find the closest Babylonian Normal Star in ecliptic longitude at epoch ``'-300'`` or ``'J2000'``.

    Returns ``(star, signed_diff_deg)`` where ``signed_diff_deg = lon_deg - star_lon``
    (positive = planet lies east / behind the star; negative = west / in front of the star).
    """
    ep = epoch.strip().lower()
    if ep not in ("-300", "j2000"):
        raise ValueError(f"epoch must be '-300' or 'J2000', got {epoch!r}")
    best_star = BABYLONIAN_NORMAL_STARS[0]
    best_diff = 999.0
    for star in BABYLONIAN_NORMAL_STARS:
        slon = star.lon_m300_deg if ep == "-300" else star.lon_j2000_deg
        diff = signed_diff(float(lon_deg), slon)
        if abs(diff) < abs(best_diff):
            best_diff = diff
            best_star = star
    return best_star, best_diff
