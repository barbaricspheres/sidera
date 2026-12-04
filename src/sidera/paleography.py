"""Multi-script paleographic numeral slip engine (Greek Milesian, Medieval Latin Roman, Arabic Abjad).

Supports disciplined textual criticism for editors of ancient Greek papyrus/Byzantine
horoscopes, medieval Latin Ptolemaic manuscripts, and Arabic astronomical tables (zijes):

  - Greek Milesian alphabetic numerals (0–59: ο̄, αʹ–νθʹ; stigma ϛ, digamma ϝ, or ligature στ):
      * majuscule_papyrus   — classic uncial/papyrus visual confusions (α/δ/λ, ε/θ, η/ν, μ/ν, ο/θ)
      * byzantine_minuscule — attested Byzantine table-hand confusions (β/μ, ϛ/ε, ζ/ξ)
      * tens_or_dropped     — dropped/added tens letter (±10 iota, ±20 kappa)
      * ordinal-vs.-cardinal helper (`ordinal_degree_interval`) documenting the ancient Greek
        convention where ordinal degree N (1..30) denotes the ecliptic arc [N-1, N).
  - Medieval Latin Roman numerals (0–59: i–lix, plus medieval additive iiii/viiii/xiiii/xviiii/
    xxiiii/xxviiii/xxxx and final minim j):
      * inversion           — transposed subtractive/additive pairs (iv↔vi, ix↔xi, xiv↔xvi)
      * minim_stroke        — dropped/added vertical minim strokes (i/ii/iii/iiii, ii↔v/u)
      * tens_or_five        — dropped/added x or v (±5, ±10, v↔x)
  - Arabic Abjad (delegates to sidera.abjad).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

from .abjad import abjad_neighbors, to_abjad

ScriptKind = Literal["greek", "latin", "arabic"]
GreekSixGlyph = Literal["stigma", "digamma", "st"]

# ---------------------------------------------------------------------------
# Greek Milesian Alphabetic Numerals (0–59)
# ---------------------------------------------------------------------------

GREEK_UNITS: dict[int, str] = {
    0: "",
    1: "α",
    2: "β",
    3: "γ",
    4: "δ",
    5: "ε",
    6: "ϛ",   # stigma (Byzantine/edited texts; papyri also use digamma ϝ or ligature στ)
    7: "ζ",
    8: "η",
    9: "θ",
}

GREEK_TENS: dict[int, str] = {
    0: "",
    10: "ι",
    20: "κ",
    30: "λ",
    40: "μ",
    50: "ν",
}

_GREEK_SIX_GLYPHS: dict[str, str] = {
    "stigma": "ϛ",
    "digamma": "ϝ",
    "st": "στ",
}

# Attested Greek papyrological & Byzantine manuscript unit-letter confusions (1..9, tens-preserving)
# Format: (val_a, val_b, slip_class, mechanism)
_GREEK_UNIT_SLIPS: tuple[tuple[int, int, str, str], ...] = (
    (1, 4, "majuscule_papyrus", "α ↔ δ (triangular majuscule / closed alpha)"),
    (5, 9, "majuscule_papyrus", "ε ↔ θ (rounded lunate epsilon / closed crossbar theta)"),
    (5, 6, "byzantine_minuscule", "ε ↔ ϛ (minuscule epsilon / stigma loop)"),
    (6, 7, "majuscule_papyrus", "ϛ ↔ ζ (stigma / zeta diagonal stroke)"),
    (3, 6, "byzantine_minuscule", "γ ↔ ϛ (tall gamma / stigma)"),
    (3, 7, "majuscule_papyrus", "γ ↔ ζ (gamma / zeta top bar)"),
    (1, 2, "byzantine_minuscule", "α ↔ β (cursively looped alpha / beta)"),
    (2, 8, "byzantine_minuscule", "β ↔ η (minuscule beta / eta two-stroke body)"),
    (4, 9, "byzantine_minuscule", "δ ↔ θ (rounded minuscule delta / theta)"),
)

# Standalone & cross-rank Greek confusions (zero ↔ units, units ↔ tens, and tens ↔ tens)
# Note: ο ↔ θ applies ONLY to standalone zero (ο̄ = 0) vs θ (9), never to 10/20/30/40/50
# because Greek Milesian tens (ι, κ, λ, μ, ν) carry no zero omicron glyph.
_GREEK_CROSS_SLIPS: tuple[tuple[int, int, str, str], ...] = (
    (0, 9, "majuscule_papyrus", "ο ↔ θ (zero omicron / theta dot)"),
    (1, 30, "majuscule_papyrus", "α ↔ λ (1 vs 30: uncial alpha / lambda)"),
    (4, 30, "majuscule_papyrus", "δ ↔ λ (4 vs 30: uncial delta missing base bar -> lambda)"),
    (8, 50, "majuscule_papyrus", "η ↔ ν (8 vs 50: eta / nu upright stroke confusion)"),
    (2, 40, "byzantine_minuscule", "β ↔ μ (2 vs 40: minuscule beta / mu)"),
    (10, 20, "tens_or_dropped", "ι ↔ κ (10 vs 20: tens-digit shift)"),
    (20, 30, "tens_or_dropped", "κ ↔ λ (20 vs 30: tens-digit shift)"),
    (40, 50, "majuscule_papyrus", "μ ↔ ν (40 vs 50: mu / nu in minuscule & papyri)"),
    (30, 50, "majuscule_papyrus", "λ ↔ ν (30 vs 50: diagonal stroke confusion)"),
)


def greek_encode(value: int, six_glyph: GreekSixGlyph = "stigma") -> str:
    """Encode sexagesimal integer 0–59 in Greek Milesian numeral notation (0 = ο̄).

    The optional `six_glyph` selects how the unit 6 is rendered:
      - 'stigma'  (default): Byzantine/editorial stigma ϛ (6 = ϛʹ, 16 = ιϛʹ, 26 = κϛʹ)
      - 'digamma': papyrus/epigraphic digamma ϝ (6 = ϝʹ, 16 = ιϝʹ)
      - 'st':      expanded ligature στ (6 = στʹ, 16 = ιστʹ)
    """
    if not (0 <= value <= 59):
        raise ValueError(f"Greek sexagesimal value must be in 0..59, got {value}")
    if six_glyph not in _GREEK_SIX_GLYPHS:
        raise ValueError(f"Unsupported six_glyph {six_glyph!r}; expected 'stigma', 'digamma', or 'st'")
    if value == 0:
        return "ο̄"
    tens = (value // 10) * 10
    units = value % 10
    u_glyph = _GREEK_SIX_GLYPHS[six_glyph] if units == 6 else GREEK_UNITS[units]
    return f"{GREEK_TENS[tens]}{u_glyph}ʹ"


_GREEK_TEN_VAL: dict[str, int] = {"ι": 10, "κ": 20, "λ": 30, "μ": 40, "ν": 50}
_GREEK_UNIT_VAL: dict[str, int] = {
    "α": 1,
    "β": 2,
    "γ": 3,
    "δ": 4,
    "ε": 5,
    "ϛ": 6,
    "ϝ": 6,
    "ζ": 7,
    "η": 8,
    "θ": 9,
}


def greek_decode(text: str) -> int:
    """Decode a Greek Milesian sexagesimal numeral (0–59) into an integer.

    Accepts uppercase or lowercase letters, optional keraia/prime/macron/overbar marks,
    zero omicron (ο / ο̄ / Ο), and all three attested representations of 6:
    stigma (ϛ / Ϛ), digamma (ϝ / Ϝ), and ligature expansion (στ / ΣΤ).
    Rejects malformed combinations (e.g. non-decreasing rank order such as ΒΑ).
    """
    s = text.strip().lower()
    # Strip combining overbars/macrons, numeral keraia signs, primes, and spaces
    s = re.sub(r"[\s\u0304\u0305\u02b9\u0374'′`´¯]+", "", s)
    # Normalize final sigma if present in στ ligature
    s = s.replace("ς", "σ")
    if not s:
        raise ValueError(f"Empty Greek numeral: {text!r}")
    if s == "ο":
        return 0
    # Normalize στ -> ϛ before parsing tens/units
    if s.endswith("στ"):
        s = s[:-2] + "ϛ"
    if len(s) == 1:
        if s in _GREEK_TEN_VAL:
            return _GREEK_TEN_VAL[s]
        if s in _GREEK_UNIT_VAL:
            return _GREEK_UNIT_VAL[s]
        raise ValueError(f"Unrecognized Greek sexagesimal numeral (0..59): {text!r}")
    if len(s) == 2 and s[0] in _GREEK_TEN_VAL and s[1] in _GREEK_UNIT_VAL:
        return _GREEK_TEN_VAL[s[0]] + _GREEK_UNIT_VAL[s[1]]
    raise ValueError(f"Malformed or out-of-range Greek sexagesimal numeral (0..59): {text!r}")


def ordinal_degree_interval(ordinal_deg: int) -> tuple[int, int]:
    """Map an ancient Greek ordinal degree N (1..30) to its cardinal arc [N-1, N).

    In Greek papyri and literary horoscopes (e.g. Antigonus of Nicaea, Seyrig gem),
    an integer degree such as μοῖρα αʹ ('1st degree') or μοῖρα ϛʹ ('6th degree') denotes
    the 1° ecliptic arc [N-1, N) rather than the modern cardinal point N°00′. Thus an
    apparent −1° offset against truncated modern longitudes or a bound-edge case (e.g.
    Antigonus L 40 Mercury in the 6th degree of Aries = [5°, 6°) inside Jupiter's 0°–6°
    Egyptian bound) is a counting convention rather than a paleographic slip.
    """
    if not (1 <= ordinal_deg <= 30):
        raise ValueError(f"Ordinal in-sign degree must be in 1..30, got {ordinal_deg}")
    return (ordinal_deg - 1, ordinal_deg)


# ---------------------------------------------------------------------------
# Medieval Latin Roman Numerals (0–59)
# ---------------------------------------------------------------------------

def roman_encode(value: int, medieval_lower: bool = True, additive: bool = False) -> str:
    """Encode integer 0–59 in classical subtractive or medieval Latin additive Roman notation.

    With `additive=False` (default): classical subtractive forms (4='iv', 9='ix', 14='xiv',
    19='xix', 24='xxiv', 29='xxix', 40='xl').
    With `additive=True`: medieval manuscript additive forms (4='iiii', 9='viiii', 14='xiiii',
    19='xviiii', 24='xxiiii', 29='xxviiii', 40='xxxx', 59='lviiii').
    """
    if not (0 <= value <= 59):
        raise ValueError(f"Roman sexagesimal value must be in 0..59, got {value}")
    if value == 0:
        return "0"
    parts = (
        [(50, "L"), (10, "X"), (5, "V"), (1, "I")]
        if additive
        else [(50, "L"), (40, "XL"), (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")]
    )
    rem = value
    out = []
    for num, sym in parts:
        while rem >= num:
            out.append(sym)
            rem -= num
    s = "".join(out)
    return s.lower() if medieval_lower else s


_ROMAN_0_59_LOOKUP: dict[str, int] = {"0": 0, "nihil": 0, "nulla": 0}
for _v in range(1, 60):
    _sub = roman_encode(_v, medieval_lower=True, additive=False)
    _add = roman_encode(_v, medieval_lower=True, additive=True)
    _ROMAN_0_59_LOOKUP[_sub] = _v
    _ROMAN_0_59_LOOKUP[_add] = _v
    # Also allow mixed forms such as xl + iiii (44) or xl + viiii (49) or xxxx + iv (44) / xxxx + ix (49)
    if 40 <= _v <= 49:
        _u = _v - 40
        if _u > 0:
            _ROMAN_0_59_LOOKUP["xl" + roman_encode(_u, medieval_lower=True, additive=True)] = _v
            _ROMAN_0_59_LOOKUP["xxxx" + roman_encode(_u, medieval_lower=True, additive=False)] = _v


def roman_decode(text: str) -> int:
    """Decode a classical subtractive or medieval additive Roman numeral in 0..59.

    Supports subtractive forms (iv, ix, xl), medieval additive forms (iiii, viiii, xiiii,
    xviiii, xxiiii, xxviiii, xxxx), medieval lengthened final minim j (e.g. iiij=4, viiij=9),
    and zero markers (0, nihil, nulla).
    """
    s = text.strip().lower().rstrip(".")
    if not s:
        raise ValueError(f"Empty Roman numeral: {text!r}")
    if s in _ROMAN_0_59_LOOKUP:
        return _ROMAN_0_59_LOOKUP[s]
    # Medieval Latin final minim lengthening: ij -> ii, iiij -> iiii, viiij -> viiii
    if s.endswith("j") and len(s) >= 2 and s[-2] in ("i", "v", "x", "l"):
        norm = s[:-1] + "i"
        if norm in _ROMAN_0_59_LOOKUP:
            return _ROMAN_0_59_LOOKUP[norm]
    raise ValueError(f"Unrecognized or out-of-range Roman numeral (0..59): {text!r}")


@dataclass(frozen=True)
class PaleographicSlip:
    script: ScriptKind
    original: int
    candidate: int
    original_glyph: str
    candidate_glyph: str
    slip_class: str
    mechanism: str


def greek_neighbors(value: int, max_val: int = 59) -> list[PaleographicSlip]:
    """Return attested Greek Milesian paleographic neighbors for 0..max_val."""
    if not (0 <= value <= max_val <= 59):
        raise ValueError(f"Expected 0 <= {value} <= {max_val} <= 59")
    seen: dict[int, PaleographicSlip] = {}
    orig_g = greek_encode(value)

    def _add(cand: int, scls: str, mech: str) -> None:
        if cand == value or not (0 <= cand <= max_val):
            return
        rank = {"majuscule_papyrus": 0, "byzantine_minuscule": 1, "tens_or_dropped": 2}
        if cand not in seen or rank.get(scls, 9) < rank.get(seen[cand].slip_class, 9):
            seen[cand] = PaleographicSlip(
                script="greek",
                original=value,
                candidate=cand,
                original_glyph=orig_g,
                candidate_glyph=greek_encode(cand),
                slip_class=scls,
                mechanism=mech,
            )

    tens = (value // 10) * 10
    units = value % 10

    # 1. Unit-letter slips preserving tens prefix (e.g. ιβ 12 <-> ιη 18)
    for a, b, scls, mech in _GREEK_UNIT_SLIPS:
        if units == a:
            _add(tens + b, scls, mech)
        elif units == b:
            _add(tens + a, scls, mech)

    # 2. Direct cross-rank / tens slips
    for a, b, scls, mech in _GREEK_CROSS_SLIPS:
        if value == a:
            _add(b, scls, mech)
        elif value == b:
            _add(a, scls, mech)
        # Also apply tens-letter swap preserving units (e.g. 17 <-> 27, 42 <-> 52)
        if a >= 10 and b >= 10 and units > 0:
            if tens == a:
                _add(b + units, scls, mech)
            elif tens == b:
                _add(a + units, scls, mech)

    # 3. Dropped or inserted iota (10) in papyri/tables (e.g. β 2 <-> ιβ 12)
    if value >= 10 and value < 20:
        _add(value - 10, "tens_or_dropped", "dropped iota (ι, −10)")
    elif 1 <= value <= 9 and value + 10 <= max_val:
        _add(value + 10, "tens_or_dropped", "inserted iota (ι, +10)")

    # 4. Pure ±10 / ±20 tens shift
    for delta in (-20, -10, 10, 20):
        cand = value + delta
        if 0 <= cand <= max_val and cand not in seen:
            _add(cand, "tens_or_dropped", f"{delta:+d} tens-letter shift")

    order = {"majuscule_papyrus": 0, "byzantine_minuscule": 1, "tens_or_dropped": 2}
    return sorted(seen.values(), key=lambda s: (order.get(s.slip_class, 9), abs(s.candidate - value), s.candidate))


def latin_roman_neighbors(value: int, max_val: int = 59) -> list[PaleographicSlip]:
    """Return attested medieval Latin Roman-numeral manuscript slips for 0..max_val."""
    if not (0 <= value <= max_val <= 59):
        raise ValueError(f"Expected 0 <= {value} <= {max_val} <= 59")
    seen: dict[int, PaleographicSlip] = {}
    orig_g = roman_encode(value)

    def _add(cand: int, scls: str, mech: str) -> None:
        if cand == value or not (0 <= cand <= max_val):
            return
        rank = {"inversion": 0, "minim_stroke": 1, "tens_or_five": 2}
        if cand not in seen or rank.get(scls, 9) < rank.get(seen[cand].slip_class, 9):
            seen[cand] = PaleographicSlip(
                script="latin",
                original=value,
                candidate=cand,
                original_glyph=orig_g,
                candidate_glyph=roman_encode(cand),
                slip_class=scls,
                mechanism=mech,
            )

    u = value % 10
    # 1. Classic subtractive/additive inversions (iv <-> vi, ix <-> xi)
    # Guard bounds before calling roman_encode so value == 59 (59 + 2 = 61) never overflows 0..59.
    if u == 4 and value + 2 <= max_val:
        _add(value + 2, "inversion", f"{orig_g} ↔ {roman_encode(value + 2)} (iv/vi inversion)")
    elif u == 6 and value - 2 >= 0:
        _add(value - 2, "inversion", f"{orig_g} ↔ {roman_encode(value - 2)} (vi/iv inversion)")
    if u == 9 and value + 2 <= max_val:
        _add(value + 2, "inversion", f"{orig_g} ↔ {roman_encode(value + 2)} (ix/xi inversion)")
    elif u == 1 and value >= 11 and value - 2 >= 0:
        _add(value - 2, "inversion", f"{orig_g} ↔ {roman_encode(value - 2)} (xi/ix inversion)")

    # 2. Minim stroke errors (±1 on strings of i's among Roman numerals 1..max_val, and ii <-> v/u)
    # Restricting both source and candidate to >= 1 keeps the neighbor graph symmetric at 0/1.
    if value >= 1:
        orig_add = roman_encode(value, additive=True)
        for d in (-1, 1):
            cand = value + d
            if 1 <= cand <= max_val:
                cand_g = roman_encode(cand)
                cand_add = roman_encode(cand, additive=True)
                if orig_add != orig_g or cand_add != cand_g:
                    mech = f"{orig_g} ↔ {cand_g} (minim stroke ±1; medieval additive {orig_add} ↔ {cand_add})"
                else:
                    mech = f"{orig_g} ↔ {cand_g} (minim stroke ±1)"
                _add(cand, "minim_stroke", mech)
    if u == 2 and value + 3 <= max_val:
        _add(value + 3, "minim_stroke", "ii ↔ v/u (Gothic two-minim / v confusion, +3)")
    elif u == 5 and value - 3 >= 0:
        _add(value - 3, "minim_stroke", "v/u ↔ ii (Gothic v / two-minim confusion, −3)")

    # 3. Dropped/added v (±5) or x (±10) and v ↔ x stroke confusion
    for d, lbl in ((-5, "dropped v (−5)"), (5, "inserted v / v↔x (+5)"), (-10, "dropped x (−10)"), (10, "inserted x (+10)")):
        cand = value + d
        if 0 <= cand <= max_val:
            _add(cand, "tens_or_five", lbl)

    order = {"inversion": 0, "minim_stroke": 1, "tens_or_five": 2}
    return sorted(seen.values(), key=lambda s: (order.get(s.slip_class, 9), abs(s.candidate - value), s.candidate))


def paleographic_neighbors(value: int, script: ScriptKind = "greek", max_val: int = 59) -> list[PaleographicSlip]:
    """Unified multi-script paleographic slip lookup across Greek, Latin Roman, and Arabic Abjad."""
    sc = script.lower()
    if sc == "greek":
        return greek_neighbors(value, max_val=max_val)
    if sc == "latin":
        return latin_roman_neighbors(value, max_val=max_val)
    if sc == "arabic":
        return [
            PaleographicSlip(
                script="arabic",
                original=s.original,
                candidate=s.candidate,
                original_glyph=s.original_abjad,
                candidate_glyph=s.candidate_abjad,
                slip_class=s.error_class,
                mechanism=s.reason,
            )
            for s in abjad_neighbors(value, max_val=max_val)
        ]
    raise ValueError(f"Unsupported script: {script!r} (expected 'greek', 'latin', or 'arabic')")


def encode_numeral(value: int, script: ScriptKind = "greek") -> str:
    """Format sexagesimal 0..59 in Greek Milesian, Medieval Latin Roman, or Arabic Abjad."""
    sc = script.lower()
    if sc == "greek":
        return greek_encode(value)
    if sc == "latin":
        return roman_encode(value)
    if sc == "arabic":
        return to_abjad(value)[0]
    raise ValueError(f"Unsupported script: {script!r}")
