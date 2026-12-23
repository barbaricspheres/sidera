"""Ancient Greek, Byzantine, Arabic, and Medieval Latin horoscope forensic auditor.

Combines:
  - Exact modern Swiss Ephemeris tropical positions
  - Exact analytical Ptolemy Almagest (AD 150) 7-planet positions
  - Empirical sidereal-shift diagnosis (identifying Babylonian System A/B, Greco-Egyptian
    papyrus norms, Spica 29° Vir, Sasanian Persian, and tropical/Almagest frames)
  - Multi-script paleographic outlier checks (Greek Milesian, Medieval Latin Roman, Arabic Abjad)
  - Classical structural diagnostics (sect, Egyptian/Ptolemaic bounds, Lots, planetary
    elongation/phasis status, Ptolemy's 7 climes rising times, and ancient era dates)
"""

from __future__ import annotations

import math
import statistics
from dataclasses import dataclass
from typing import Mapping, Optional

from .bounds import BoundSystem, bound_at, domicile_lord, is_day_chart, triplicity_lords
from .core import (
    SIGNS,
    LatitudeSolution,
    format_lon,
    mean_obliquity,
    norm360,
    oblique_ascension,
    parse_lon,
    sign_index,
    signed_diff,
    solve_latitude_from_asc_mc,
)
from .ephem import SEVEN_CLASSICAL, all_planets, julday
from .eras import summarize_eras
from .paleography import PaleographicSlip, ScriptKind, encode_numeral, paleographic_neighbors
from .ptolemy import almagest_all_planets, babylonian_sidereal_offset_deg

ANCIENT_CITIES: tuple[tuple[str, float, str], ...] = (
    ("Meroe / Clime I (13h)", 16.45, "Ptolemy Clime I (Almagest II.6/II.8)"),
    ("Syene / Clime II (13.5h)", 24.08, "Ptolemy Clime II (Almagest 23°51′)"),
    ("Hermopolis (P.Lond. 130)", 27.78, "Middle Egypt"),
    ("Alexandria / Clime III (14h)", 30.97, "Ptolemy Clime III (Handy Tables)"),
    ("Babylon / Baghdad", 33.31, "Mesopotamia / Abbasid"),
    ("Rhodes / Clime IV (14.5h)", 36.00, "Ptolemy Clime IV (Hipparchus)"),
    ("Italica (Baetica, Hadrian)", 37.44, "Roman Hispania"),
    ("Athens", 37.98, "Greece"),
    ("Toledo", 39.86, "Toledan / Alfonsine Spain"),
    ("Rome / Clime V (15h)", 41.90, "Roman Empire"),
    ("Byzantium / Constantinople", 41.01, "Byzantine Empire"),
    ("Bologna", 44.49, "Renaissance Italy"),
    ("Venice / Padua", 45.44, "Renaissance Italy"),
    ("Paris", 48.86, "Medieval / Early Modern France"),
    ("Nuremberg / Munich", 48.80, "German Empire / Regiomontanus"),
)


def _safe_norm360(deg: float) -> float:
    val = norm360(deg)
    return 0.0 if val >= 360.0 else val


def _circular_median_deg(angles_deg: list[float]) -> float:
    """Compute wrap-around-safe circular median on (-180°, +180°].

    Minimizes the circular L1 dispersion sum(|signed_diff(a_i, theta)|). Coincides
    with linear statistics.median to machine precision for datasets lying within a
    semicircle away from ±180°, while remaining exact when residuals straddle ±180°.
    """
    if not angles_deg:
        return 0.0
    if len(angles_deg) == 1:
        return signed_diff(angles_deg[0], 0.0)
    c = sum(math.cos(math.radians(a)) for a in angles_deg)
    s = sum(math.sin(math.radians(a)) for a in angles_deg)
    anchors = list(angles_deg)
    if math.hypot(c, s) > 1e-12:
        anchors.append(math.degrees(math.atan2(s, c)))
    best_m = 0.0
    best_key = (float("inf"), float("inf"))
    for anchor in anchors:
        unwrapped = [signed_diff(a, anchor) for a in angles_deg]
        cand = signed_diff(anchor + statistics.median(unwrapped), 0.0)
        loss = sum(abs(signed_diff(a, cand)) for a in angles_deg)
        key = (round(loss, 10), abs(cand))
        if key < best_key:
            best_key = key
            best_m = cand
    return best_m


def _circular_mean_deg(angles_deg: list[float]) -> float:
    """Compute wrap-around-safe circular mean on (-180°, +180°].

    Unwraps residuals around the circular unit-vector direction atan2(sum sin, sum cos)
    so non-wrapping charts match the exact arithmetic mean while ±180°-straddling
    residuals average near ±180° instead of cancelling to 0°.
    """
    if not angles_deg:
        return 0.0
    c = sum(math.cos(math.radians(a)) for a in angles_deg)
    s = sum(math.sin(math.radians(a)) for a in angles_deg)
    if math.hypot(c, s) <= 1e-12:
        return _circular_median_deg(angles_deg)
    mu0 = math.degrees(math.atan2(s, c))
    unwrapped = [signed_diff(a, mu0) for a in angles_deg]
    return signed_diff(mu0 + sum(unwrapped) / len(unwrapped), 0.0)


@dataclass(frozen=True)
class LotPosition:
    name: str
    lon_deg: float
    formatted: str
    egyptian_bound: str
    ptolemaic_bound: str
    formula_note: str


@dataclass(frozen=True)
class VisibilityStatus:
    body: str
    elongation_deg: float       # signed_diff(body, sun): >0 occidental (evening), <0 oriental (morning)
    abs_elongation_deg: float
    solar_side: str             # "oriental (morning)" | "occidental (evening)" | "conjunct"
    phase_label: str            # "cazimi" | "combust" | "under_beams" | "visible"
    retrograde: Optional[bool]


@dataclass(frozen=True)
class PlanetAuditRow:
    body: str
    text_lon_deg: float
    sky_lon_deg: float
    almagest_lon_deg: float
    diff_vs_sky_deg: float
    diff_vs_almagest_deg: float
    diff_after_median_shift_deg: float
    egyptian_bound_lord: str
    ptolemaic_bound_lord: str
    domicile_lord: str
    visibility: Optional[VisibilityStatus]
    paleographic_fixes: tuple[tuple[PaleographicSlip, float], ...]  # (slip, new_residual_deg)


@dataclass(frozen=True)
class HoroscopeAuditReport:
    label: str
    script: ScriptKind
    jd_ut: float
    eras: dict[str, str]
    median_shift_deg: float             # median(text - modern tropical sky)
    mean_shift_deg: float
    rms_vs_sky_deg: float
    rms_vs_almagest_deg: float
    rms_after_median_shift_deg: float
    best_historical_frame: str
    frame_offsets_deg: dict[str, float]  # predicted offsets at this JD for standard historical norms
    sect: Optional[str]                 # "diurnal" | "nocturnal" | "ambiguous_horizon"
    asc_deg: Optional[float]
    mc_deg: Optional[float]
    latitude_solution: Optional[LatitudeSolution]
    nearest_cities: tuple[tuple[str, float, float], ...]  # (name, lat, |delta|)
    lots: tuple[LotPosition, ...]
    planets: tuple[PlanetAuditRow, ...]


def compute_lots(
    asc_deg: float,
    sun_deg: float,
    moon_deg: float,
    is_day: bool,
    planets: Optional[Mapping[str, float]] = None,
) -> tuple[LotPosition, ...]:
    """Compute classical Hellenistic & Latin Lots (Fortune/Spirit reversed & unreversed + 7 Hermetic)."""
    def _mk(name: str, lon: float, note: str) -> LotPosition:
        l = _safe_norm360(lon)
        return LotPosition(
            name=name,
            lon_deg=l,
            formatted=format_lon(l),
            egyptian_bound=bound_at(l, BoundSystem.EGYPTIAN).lord,
            ptolemaic_bound=bound_at(l, BoundSystem.PTOLEMAIC).lord,
            formula_note=note,
        )

    fort_rev = norm360(asc_deg + (moon_deg - sun_deg) if is_day else asc_deg + (sun_deg - moon_deg))
    spir_rev = norm360(asc_deg + (sun_deg - moon_deg) if is_day else asc_deg + (moon_deg - sun_deg))
    fort_ptol = norm360(asc_deg + (moon_deg - sun_deg))

    out: list[LotPosition] = [
        _mk("Fortune (Valens/Paulus)", fort_rev, "ASC + Moon - Sun (day) / reversed (night)"),
        _mk("Spirit (Valens/Paulus)", spir_rev, "ASC + Sun - Moon (day) / reversed (night)"),
        _mk("Fortune (Ptolemy unreversed)", fort_ptol, "ASC + Moon - Sun (always)"),
    ]
    if planets:
        # Remaining 5 Hermetic Lots (Paulus Alexandrinus Ch. 23)
        if "Venus" in planets:
            eros = norm360(asc_deg + (planets["Venus"] - spir_rev) if is_day else asc_deg + (spir_rev - planets["Venus"]))
            out.append(_mk("Eros (Hermetic)", eros, "ASC + Venus - Spirit (day) / reversed (night)"))
        if "Mercury" in planets:
            nec = norm360(asc_deg + (fort_rev - planets["Mercury"]) if is_day else asc_deg + (planets["Mercury"] - fort_rev))
            out.append(_mk("Necessity (Hermetic)", nec, "ASC + Fortune - Mercury (day) / reversed (night)"))
        if "Mars" in planets:
            cour = norm360(asc_deg + (fort_rev - planets["Mars"]) if is_day else asc_deg + (planets["Mars"] - fort_rev))
            out.append(_mk("Courage (Hermetic)", cour, "ASC + Fortune - Mars (day) / reversed (night)"))
        if "Jupiter" in planets:
            vict = norm360(asc_deg + (planets["Jupiter"] - spir_rev) if is_day else asc_deg + (spir_rev - planets["Jupiter"]))
            out.append(_mk("Victory (Hermetic)", vict, "ASC + Jupiter - Spirit (day) / reversed (night)"))
        if "Saturn" in planets:
            nem = norm360(asc_deg + (fort_rev - planets["Saturn"]) if is_day else asc_deg + (planets["Saturn"] - fort_rev))
            out.append(_mk("Nemesis (Hermetic)", nem, "ASC + Fortune - Saturn (day) / reversed (night)"))
    return tuple(out)


def visibility_phase(
    body: str,
    lon_deg: float,
    sun_lon_deg: float,
    speed_deg_day: Optional[float] = None,
) -> VisibilityStatus:
    """Classical solar-elongation visibility status (oriental/occidental, beams, combust, cazimi).

    Classical thresholds:
      - cazimi ('in the heart of the Sun' / samim): <= 0°17′ (17/60 ≈ 0.2833°, solar semi-diameter;
        Lilly 1647 p. 113; cf. 16′ in Abu Ma'shar / al-Biruni)
      - combust: <= 8°30′ (8.5°)
      - under_beams: < 15°00′ (Hellenistic idealized heliacal visibility limit)
      - visible: >= 15°00′
    """
    if body == "Sun":
        return VisibilityStatus("Sun", 0.0, 0.0, "solar_center", "visible", False)
    elong = signed_diff(lon_deg, sun_lon_deg)
    ael = abs(elong)
    if ael <= 17.0 / 60.0:
        phase = "cazimi"
    elif ael <= 8.5:
        phase = "combust"
    elif ael < 15.0:
        phase = "under_beams"
    else:
        phase = "visible"
    if ael < 0.5:
        side = "conjunct"
    elif elong < 0.0:
        side = "oriental (morning)"
    else:
        side = "occidental (evening)"
    retro = (speed_deg_day < 0.0) if speed_deg_day is not None else None
    return VisibilityStatus(body, elong, ael, side, phase, retro)


def rising_times_clime(lat_deg: float, eps_deg: float = 23.855556) -> tuple[tuple[str, float], ...]:
    """Exact spherical rising times (anaphorai, in equatorial degrees) for all 12 signs at lat_deg."""
    oas = [oblique_ascension(30.0 * i, lat_deg, eps_deg) for i in range(12)]
    out = []
    for i in range(12):
        span = norm360(oas[(i + 1) % 12] - oas[i])
        out.append((SIGNS[i], span))
    return tuple(out)


def audit_horoscope(
    label: str,
    jd_ut: float,
    text_planets: Mapping[str, float | str],
    asc: Optional[float | str] = None,
    mc: Optional[float | str] = None,
    script: ScriptKind = "greek",
    obliquity_deg: Optional[float] = None,
    outlier_threshold_deg: float = 3.0,
) -> HoroscopeAuditReport:
    """Audit any ancient or medieval horoscope against modern sky, Almagest, and sidereal norms."""
    parsed_planets: dict[str, float] = {
        k: _safe_norm360(parse_lon(v) if isinstance(v, str) else float(v))
        for k, v in text_planets.items()
    }
    asc_deg = _safe_norm360(parse_lon(asc) if isinstance(asc, str) else float(asc)) if asc is not None else None
    mc_deg = _safe_norm360(parse_lon(mc) if isinstance(mc, str) else float(mc)) if mc is not None else None

    sky = all_planets(jd_ut, zodiac="tropical", include_nodes=False)
    alm = almagest_all_planets(jd_ut)
    sas_sun = all_planets(jd_ut, zodiac="sassanian", include_nodes=False)["Sun"].lon

    # Predicted frame offsets (lambda_frame - lambda_tropical_sky)
    frame_offsets: dict[str, float] = {
        "Modern Tropical": 0.0,
        "Ptolemy Almagest (Sun)": signed_diff(alm["Sun"].true_lon_deg, sky["Sun"].lon),
        "Spica 29° Vir Sidereal": babylonian_sidereal_offset_deg(jd_ut, "spica_29vir"),
        "Babylonian System B / Papyrus Norm": babylonian_sidereal_offset_deg(jd_ut, "system_b_8ari"),
        "Babylonian System A (10° Ari)": babylonian_sidereal_offset_deg(jd_ut, "system_a_10ari"),
        "Sasanian Sidereal (Zij al-Shah)": signed_diff(sas_sun, sky["Sun"].lon),
    }

    # Compute raw residuals across common classical planets
    diffs_sky: list[float] = []
    diffs_alm: list[float] = []
    for body in SEVEN_CLASSICAL:
        if body in parsed_planets:
            diffs_sky.append(signed_diff(parsed_planets[body], sky[body].lon))
            diffs_alm.append(signed_diff(parsed_planets[body], alm[body].true_lon_deg))

    median_shift = _circular_median_deg(diffs_sky)
    mean_shift = _circular_mean_deg(diffs_sky)
    rms_sky = math.sqrt(sum(d * d for d in diffs_sky) / len(diffs_sky)) if diffs_sky else 0.0
    rms_alm = math.sqrt(sum(d * d for d in diffs_alm) / len(diffs_alm)) if diffs_alm else 0.0

    # Classify closest historical reference frame on the circle
    best_frame = min(frame_offsets.items(), key=lambda kv: abs(signed_diff(median_shift, kv[1])))[0]

    # Build per-planet audit rows with paleographic outlier scanner
    rows: list[PlanetAuditRow] = []
    shifted_resids: list[float] = []
    sky_sun = sky["Sun"].lon
    for body in SEVEN_CLASSICAL:
        if body not in parsed_planets:
            continue
        tlon = parsed_planets[body]
        slon = sky[body].lon
        alon = alm[body].true_lon_deg
        d_sky = signed_diff(tlon, slon)
        d_alm = signed_diff(tlon, alon)
        d_med = signed_diff(tlon, norm360(slon + median_shift))
        shifted_resids.append(d_med)

        # Automatic paleographic check when residual after frame shift exceeds threshold
        fixes: list[tuple[PaleographicSlip, float]] = []
        if abs(d_med) >= outlier_threshold_deg:
            s_idx = sign_index(tlon) % 12
            in_sign = tlon - 30.0 * s_idx
            deg_in_sign = min(29, max(0, int(in_sign)))
            frac = in_sign - deg_in_sign
            for slip in paleographic_neighbors(deg_in_sign, script=script, max_val=29):
                cand_lon = _safe_norm360(30.0 * s_idx + slip.candidate + frac)
                new_res = signed_diff(cand_lon, norm360(slon + median_shift))
                if abs(new_res) < min(abs(d_med) - 1.5, 2.5):
                    fixes.append((slip, new_res))
            fixes.sort(key=lambda item: abs(item[1]))

        vis = visibility_phase(body, slon, sky_sun, sky[body].speed)
        rows.append(
            PlanetAuditRow(
                body=body,
                text_lon_deg=tlon,
                sky_lon_deg=slon,
                almagest_lon_deg=alon,
                diff_vs_sky_deg=d_sky,
                diff_vs_almagest_deg=d_alm,
                diff_after_median_shift_deg=d_med,
                egyptian_bound_lord=bound_at(tlon, BoundSystem.EGYPTIAN).lord,
                ptolemaic_bound_lord=bound_at(tlon, BoundSystem.PTOLEMAIC).lord,
                domicile_lord=domicile_lord(tlon),
                visibility=vis,
                paleographic_fixes=tuple(fixes[:3]),
            )
        )

    rms_shifted = math.sqrt(sum(d * d for d in shifted_resids) / len(shifted_resids)) if shifted_resids else 0.0

    # Latitude / Clime inversion from (ASC, MC)
    lat_sol: Optional[LatitudeSolution] = None
    nearest_cities: tuple[tuple[str, float, float], ...] = ()
    if asc_deg is not None and mc_deg is not None:
        # Use historical obliquity (Almagest 23°51'20" for antiquity if not overridden)
        yr_approx = 2000.0 + (jd_ut - 2451545.0) / 365.25
        eps = obliquity_deg if obliquity_deg is not None else (23.855556 if yr_approx < 600 else mean_obliquity(yr_approx))
        lat_sol = solve_latitude_from_asc_mc(asc_deg, mc_deg, eps)
        if lat_sol.feasible and lat_sol.latitude_deg is not None:
            ranked = sorted(
                ((name, clat, abs(clat - lat_sol.latitude_deg)) for name, clat, _ in ANCIENT_CITIES),
                key=lambda x: x[2],
            )
            nearest_cities = tuple(ranked[:4])

    # Sect (requires only ASC + Sun) and Classical Lots (requires ASC + Sun + Moon)
    sect: Optional[str] = None
    lots: tuple[LotPosition, ...] = ()
    if asc_deg is not None and "Sun" in parsed_planets:
        # Sun is in the diurnal hemisphere above the horizon when norm360(ASC - Sun) in [0, 180)
        arc_above = _safe_norm360(asc_deg - parsed_planets["Sun"])
        is_day = is_day_chart(parsed_planets["Sun"], asc_deg)
        if arc_above < 6.0 or abs(arc_above - 180.0) < 6.0 or arc_above > 354.0:
            sect = "ambiguous_horizon"
        elif is_day:
            sect = "diurnal"
        else:
            sect = "nocturnal"
        if "Moon" in parsed_planets:
            lots = compute_lots(asc_deg, parsed_planets["Sun"], parsed_planets["Moon"], is_day, parsed_planets)

    return HoroscopeAuditReport(
        label=label,
        script=script,
        jd_ut=jd_ut,
        eras=summarize_eras(jd_ut),
        median_shift_deg=median_shift,
        mean_shift_deg=mean_shift,
        rms_vs_sky_deg=rms_sky,
        rms_vs_almagest_deg=rms_alm,
        rms_after_median_shift_deg=rms_shifted,
        best_historical_frame=best_frame,
        frame_offsets_deg=frame_offsets,
        sect=sect,
        asc_deg=asc_deg,
        mc_deg=mc_deg,
        latitude_solution=lat_sol,
        nearest_cities=nearest_cities,
        lots=lots,
        planets=tuple(rows),
    )


# ---------------------------------------------------------------------------
# Public-Domain Historical Benchmark Horoscopes (Antigonus of Nicaea, 1504, etc.)
# ---------------------------------------------------------------------------

BENCHMARK_HOROSCOPES: dict[str, dict[str, object]] = {
    "hadrian_l76": {
        "label": "Emperor Hadrian (Antigonus of Nicaea / Hephaistio II.18, L 76)",
        "jd_ut": julday(76, 1, 24, 6.0, calendar="julian"),
        "script": "greek",
        "obliquity_deg": 23.855556,
        "asc": "1° Aquarius 00'",
        "mc": "22° Scorpio 00'",
        "planets": {
            "Sun": "8° Aquarius 00'",
            "Moon": "1° Aquarius 00'",
            "Mercury": "12° Capricorn 00'",
            "Venus": "12° Pisces 00'",
            "Mars": "22° Pisces 00'",
            "Jupiter": "1° Aquarius 00'",
            "Saturn": "10° Capricorn 00'",
        },
        "source": "Public-domain 2nd-century Greek chart transmitted in Hephaistio Apotelesmatics II.18 (Neugebauer & van Hoesen L 76; Heilen Hadriani genitura).",
    },
    "antigonus_l40": {
        "label": "Antigonus of Nicaea 2nd Nativity (Hephaistio II.18, L 40)",
        "jd_ut": julday(40, 4, 5, 10.0, calendar="julian"),
        "script": "greek",
        "obliquity_deg": 23.855556,
        "asc": "24° Cancer 00'",
        "mc": None,
        "planets": {
            "Sun": "19° Aries 00'",
            "Moon": "15° Gemini 00'",
            "Mercury": "6° Aries 00'",
            "Venus": "5° Aries 00'",
            "Mars": "15° Aries 00'",
            "Jupiter": "6° Aquarius 00'",
            "Saturn": "20° Libra 00'",
        },
        "source": "Public-domain Greek chart in Hephaistio II.18 (Neugebauer & van Hoesen L 40); explicitly states Egyptian bound lords for 6 bodies.",
    },
    "conjunction_1504": {
        "label": "Great Conjunction in Cancer (AD 1504-05-25 Julian, True Sky vs. Almagest)",
        "jd_ut": julday(1504, 5, 25, 12.0, calendar="julian"),
        "script": "latin",
        "obliquity_deg": 23.503,
        "asc": None,
        "mc": None,
        "planets": {
            "Sun": "13° Gemini 06'",
            "Moon": "5° Scorpio 51'",
            "Mercury": "28° Taurus 24'",
            "Venus": "6° Taurus 17'",
            "Mars": "17° Leo 12'",
            "Jupiter": "16° Cancer 28'",
            "Saturn": "16° Cancer 27'",
        },
        "source": "Public-domain AD 1504-05-25 Julian Great Conjunction in Cancer (Heilen 2020 / Johannes von Lübeck), illustrating the ~5°–9° accumulated drift of unmodified Almagest precession by 1504.",
    },
    "ptolemy_antoninus_139": {
        "label": "Ptolemy Almagest Era Reference (AD 139-05-17 12:00 UT, Antoninus Yr 2)",
        "jd_ut": julday(139, 5, 17, 12.0, calendar="julian"),
        "script": "greek",
        "obliquity_deg": 23.855556,
        "asc": None,
        "mc": None,
        "planets": {
            "Sun": "22° Taurus 52'",
            "Moon": "14° Gemini 21'",
            "Mercury": "17° Gemini 11'",
            "Venus": "7° Taurus 49'",
            "Mars": "5° Sagittarius 35'",
            "Jupiter": "3° Gemini 25'",
            "Saturn": "24° Aquarius 07'",
        },
        "source": "Antoninus Year 2 epoch check (AD 139) verifying agreement between analytical Almagest Book III–XI models and modern Swiss Ephemeris at Ptolemy's own working era.",
    },
    "seyrig_gem_215": {
        "label": "Paris Seyrig Gem (Hor. gr. 215.VI.23 · AD 215-06-23, Beirut)",
        "jd_ut": julday(215, 6, 22, 23.40, calendar="julian"),
        "script": "greek",
        "obliquity_deg": 23.668607,
        "asc": "11° Taurus 00'",
        "mc": None,
        "planets": {
            "Sun": "1° Cancer 00'",
            "Moon": "18° Libra 00'",
            "Mercury": "21° Cancer 00'",
            "Venus": "2° Cancer 00'",
            "Mars": "19° Gemini 00'",
            "Jupiter": "17° Libra 00'",
            "Saturn": "27° Virgo 00'",
        },
        "source": "Authentic 3rd-c. intaglio gem BnF Seyrig.1972.1317.116 (Heilen & Mastrocinque, MHNH 17, 2017, Table 1); Palestrina modern imitation mis-engraved Mercury KA (21°) as impossible BA.",
    },
    "tarutius_rome_oct754": {
        "label": "L. Tarutius Firmanus — Horoscope of Rome (754 BCE Oct 4 · Solinus / Lydus)",
        "jd_ut": julday(-753, 10, 4, 7.5833333333, calendar="julian"),
        "script": "greek",
        "obliquity_deg": 23.786502,
        "asc": "15° Scorpio 00'",
        "mc": None,
        "planets": {
            "Sun": "15° Taurus 00'",
            "Moon": "15° Libra 00'",
            "Mercury": "15° Scorpio 00'",
            "Venus": "15° Scorpio 00'",
            "Mars": "15° Scorpio 00'",
            "Jupiter": "15° Pisces 00'",
            "Saturn": "15° Scorpio 00'",
        },
        "source": "Tarutius's 754 BCE Oct 4 (Egyptian 9 Pharmuthi) sign-level foundation chart of Rome (Heilen 2007, Culture & Cosmos 11): illustrates intermediary corruption changing Sun from Libra to Taurus despite Mercury/Venus in Scorpio.",
    },
    "parilia_rome_apr753": {
        "label": "Parilia Foundation of Rome Contrast Chart (753 BCE Apr 21 · +16° Sidereal)",
        "jd_ut": julday(-752, 4, 21, 4.6666666667, calendar="julian"),
        "script": "greek",
        "obliquity_deg": 23.786795,
        "asc": None,
        "mc": None,
        "planets": {
            "Sun": "9° Taurus 00'",
            "Moon": "27° Aquarius 00'",
            "Mercury": "21° Aries 00'",
            "Venus": "16° Aries 00'",
            "Mars": "6° Aries 00'",
            "Jupiter": "27° Aries 00'",
            "Saturn": "2° Sagittarius 00'",
        },
        "source": "Heilen (2007, Table 1, p. 60) Parilia sunrise chart for 21 April 753 BCE encoded in +16° sidereal longitudes, confirming ancient Babylonian/Greco-Egyptian sidereal offset scaling in the 8th c. BCE.",
    },
}


def audit_benchmark(key: str) -> HoroscopeAuditReport:
    """Run audit_horoscope on a built-in public-domain historical benchmark."""
    if key not in BENCHMARK_HOROSCOPES:
        raise ValueError(f"Unknown benchmark {key!r}; choose from {sorted(BENCHMARK_HOROSCOPES)}")
    b = BENCHMARK_HOROSCOPES[key]
    return audit_horoscope(
        label=str(b["label"]),
        jd_ut=float(b["jd_ut"]),
        text_planets=b["planets"],  # type: ignore[arg-type]
        asc=b["asc"],  # type: ignore[arg-type]
        mc=b["mc"],  # type: ignore[arg-type]
        script=b["script"],  # type: ignore[arg-type]
        obliquity_deg=float(b["obliquity_deg"]),
    )
