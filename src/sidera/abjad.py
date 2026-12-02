"""Arabic Abjad (جُمَّل) sexagesimal numeral encoder and paleographic slip detector.

Distinguishes strictly between three historically attested manuscript error classes
in medieval Arabic astronomical tables (zījāt) and prose horoscopes
(cf. R. A. K. Irani 1955; E. S. Kennedy; D. A. King; B. van Dalen):

  1. `rasm` (highest paleographic confidence): identical undotted letter skeletons
     differing solely by diacritical dots (iʿjām), e.g.:
       - ج (3) ↔ ح (8)
       - ي (10) ↔ ن (50) ↔ ب (2)  [initial/medial single-tooth rasm]
  2. `cursive` (moderate confidence): visually confusable short or tall strokes in
     rapid naskh/taʿlīq astronomical tables, e.g.:
       - د (4) ↔ ز (7) ↔ و (6)
       - ك (20) ↔ ل (30)
       - ا (1) ↔ ل (30)
       - ه (5) ↔ م (40) ↔ 0 (ṣifr)
  3. `tens_or_verbal` (secondary): ±10°/±20° tens-digit slips in verbal Arabic
     numerals, Hindu-Arabic digits (١٧ ↔ ٢٧), or sexagesimal carry errors.
"""

from __future__ import annotations

from dataclasses import dataclass

ABJAD_UNITS: dict[int, tuple[str, str]] = {
    0: ("٠", "ṣifr"),
    1: ("ا", "alif"),
    2: ("ب", "bāʾ"),
    3: ("ج", "jīm"),
    4: ("د", "dāl"),
    5: ("ه", "hāʾ"),
    6: ("و", "wāw"),
    7: ("ز", "zāy"),
    8: ("ح", "ḥāʾ"),
    9: ("ط", "ṭāʾ"),
}

ABJAD_TENS: dict[int, tuple[str, str]] = {
    10: ("ي", "yāʾ"),
    20: ("ك", "kāf"),
    30: ("ل", "lām"),
    40: ("م", "mīm"),
    50: ("ن", "nūn"),
}

# Verified paleographic confusion edges within sexagesimal digits (0..59)
# Each entry: (a, b, error_class, explanation)
_BASE_CONFUSIONS: tuple[tuple[int, int, str, str], ...] = (
    # Class 1: Exact undotted rasm (iʿjām dot confusions)
    (3, 8, "rasm", "ج (3) ↔ ح (8): identical undotted skeleton (1 dot vs. 0 dots)"),
    (10, 50, "rasm", "ي (10) ↔ ن (50): identical initial/medial tooth (2 dots below vs. 1 above)"),
    (2, 10, "rasm", "ب (2) ↔ ي (10): identical initial/medial tooth (1 dot below vs. 2 below)"),
    (2, 50, "rasm", "ب (2) ↔ ن (50): identical single-tooth skeleton (1 dot below vs. 1 above)"),
    # Class 2: Cursive stroke confusions attested in medieval zīj tables (Irani / King / van Dalen)
    (4, 7, "cursive", "د (4) ↔ ز (7): short curved stroke confusion in cursive tables"),
    (6, 7, "cursive", "و (6) ↔ ز (7): closed vs. open short descending stroke"),
    (4, 6, "cursive", "د (4) ↔ و (6): short rounded stroke confusion"),
    (1, 7, "cursive", "ا (1) ↔ ز (7): short upright vs. slanted stroke"),
    (20, 30, "cursive", "ك (20) ↔ ل (30): tall vertical initial stroke in rapid hand"),
    (1, 30, "cursive", "ا (1) ↔ ل (30): vertical stroke with abbreviated ligature foot"),
    (5, 40, "cursive", "ه (5) ↔ م (40): small closed loop in astronomical tables"),
    (0, 5, "cursive", "ṣifr (0) ↔ ه (5): small open/dotted circle vs. final hāʾ"),
    # Class 3: Tens-digit / Hindu-Arabic / verbal numeral shifts
    (10, 20, "tens_or_verbal", "10 ↔ 20 (يز/كز or ١x/٢x): tens-digit slip in Hindu-Arabic digits, verbal numerals, or carry"),
    (20, 40, "tens_or_verbal", "20 ↔ 40: tens-digit slip"),
    (10, 30, "tens_or_verbal", "10 ↔ 30: tens-digit slip"),
)

# Common Arabic zodiac sign copyist / orthographic confusions
ZODIAC_SCRIBAL_CONFUSIONS: dict[str, tuple[tuple[str, str], ...]] = {
    "Aries": (("Libra", "180° opposite sign / house polarity swap"),),
    "Taurus": (("Scorpio", "180° opposite sign swap"),),
    "Gemini": (("Cancer", "adjacent sign / table row shift"), ("Sagittarius", "180° opposite sign swap")),
    "Cancer": (("Capricorn", "180° opposite sign swap"), ("Gemini", "adjacent sign shift")),
    "Leo": (("Virgo", "adjacent sign (الأسد / السنبلة) or row shift"), ("Aquarius", "180° opposite sign swap")),
    "Virgo": (("Scorpio", "frequent MS substitution in medieval Latin/Arabic tables (e.g., BRD 749 discussion)"), ("Leo", "adjacent sign shift")),
    "Libra": (("Aries", "180° opposite sign swap"), ("Scorpio", "adjacent sign shift")),
    "Scorpio": (("Virgo", "frequent MS substitution"), ("Taurus", "180° opposite sign swap")),
    "Sagittarius": (("Capricorn", "adjacent sign (القوس / الجدي)"), ("Gemini", "180° opposite sign swap")),
    "Capricorn": (("Cancer", "180° opposite sign swap"), ("Sagittarius", "adjacent sign shift")),
    "Aquarius": (("Leo", "180° opposite sign swap"), ("Pisces", "adjacent sign shift")),
    "Pisces": (("Virgo", "180° opposite sign swap"), ("Aquarius", "adjacent sign shift")),
}


def to_abjad(value: int) -> tuple[str, str]:
    """Encode an integer 0..59 in Eastern Arabic Abjad sexagesimal notation.

    Returns (arabic_glyphs, transliteration).
    """
    if not (0 <= value <= 59):
        raise ValueError(f"Sexagesimal abjad value must be in 0..59, got {value}")
    if value < 10:
        return ABJAD_UNITS[value]
    tens = (value // 10) * 10
    units = value % 10
    t_ar, t_tr = ABJAD_TENS[tens]
    if units == 0:
        return t_ar, t_tr
    u_ar, u_tr = ABJAD_UNITS[units]
    return f"{t_ar}{u_ar}", f"{t_tr}-{u_tr}"


@dataclass(frozen=True)
class AbjadNeighbor:
    """A candidate paleographic corruption of a sexagesimal integer (0..59)."""

    original: int
    candidate: int
    original_abjad: str
    candidate_abjad: str
    error_class: str  # "rasm", "cursive", or "tens_or_verbal"
    reason: str


def abjad_neighbors(
    value: int,
    max_val: int = 59,
    include_tens_verbal: bool = True,
) -> list[AbjadNeighbor]:
    """Return all single-step paleographic neighbors for a degree (0..29) or minute (0..59)."""
    if not (0 <= value <= max_val):
        raise ValueError(f"Value {value} out of range 0..{max_val}")

    orig_ar, _ = to_abjad(value)
    tens = (value // 10) * 10
    units = value % 10

    seen: dict[int, AbjadNeighbor] = {}
    rank_order = {"rasm": 0, "cursive": 1, "tens_or_verbal": 2}

    def _add(cand: int, eclass: str, reason: str) -> None:
        if cand == value or not (0 <= cand <= max_val):
            return
        if eclass == "tens_or_verbal" and not include_tens_verbal:
            return
        cand_ar, _ = to_abjad(cand)
        item = AbjadNeighbor(
            original=value,
            candidate=cand,
            original_abjad=orig_ar,
            candidate_abjad=cand_ar,
            error_class=eclass,
            reason=reason,
        )
        prev = seen.get(cand)
        if prev is None or rank_order[eclass] < rank_order[prev.error_class]:
            seen[cand] = item

    # 1. Whole-value confusions (for single-letter values like 2↔10↔50, 1↔30, 5↔40, 0↔5)
    for a, b, eclass, reason in _BASE_CONFUSIONS:
        if value == a:
            _add(b, eclass, reason)
        elif value == b:
            _add(a, eclass, reason)

    # 2. Units-component confusions (e.g., 13 ↔ 18, 24 ↔ 27)
    if units > 0:
        for a, b, eclass, reason in _BASE_CONFUSIONS:
            if a < 10 and b < 10:
                if units == a:
                    _add(tens + b, eclass, f"units digit: {reason}")
                elif units == b:
                    _add(tens + a, eclass, f"units digit: {reason}")
        # Dropping the tens letter completely (e.g., 17 -> 7, 27 -> 7)
        if tens > 0:
            _add(units, "cursive", f"omitted tens letter {ABJAD_TENS[tens][0]} ({tens})")

    # 3. Tens-component confusions (e.g., 17 ↔ 57 via ي↔ن, 27 ↔ 37 via ك↔ل, 17 ↔ 27 tens slip)
    if tens >= 10:
        for a, b, eclass, reason in _BASE_CONFUSIONS:
            if a >= 10 and b >= 10:
                if tens == a:
                    _add(b + units, eclass, f"tens digit: {reason}")
                elif tens == b:
                    _add(a + units, eclass, f"tens digit: {reason}")
            # Single tooth confusion in compound form: e.g. ب (2) read as tens ي (10) or vice versa
    elif value > 0 and value < 10:
        # Added spurious tens letter (10+u or 20+u)
        _add(10 + value, "tens_or_verbal", f"added tens digit 10 ({value} → {10 + value})")
        _add(20 + value, "tens_or_verbal", f"added tens digit 20 ({value} → {20 + value})")

    return sorted(seen.values(), key=lambda x: (rank_order[x.error_class], abs(x.candidate - value), x.candidate))


def explain_degree_discrepancy(
    printed_deg: float,
    expected_deg: float,
    tolerance_deg: float = 2.0,
) -> list[AbjadNeighbor]:
    """Given a printed in-sign degree (0..29.99) and expected in-sign degree, find matching slips."""
    p_int = int(printed_deg) % 30
    p_frac = printed_deg - int(printed_deg)
    hits: list[AbjadNeighbor] = []
    for nb in abjad_neighbors(p_int, max_val=29, include_tens_verbal=True):
        cand_deg = nb.candidate + p_frac
        if abs(cand_deg - expected_deg) <= tolerance_deg:
            hits.append(nb)
    return hits
