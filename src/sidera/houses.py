"""Historical 12-cusp house division systems and forensic manuscript inverter.

Implements eight pre-modern and early-modern house division methods from exact
spherical astronomy (zero external ephemeris dependencies required), together
with an automated J. D. North (*Horoscopes and History*, 1986) forensic solver
that identifies which house system and geographical latitude produced a set of
manuscript house cusps.

Supported historical systems:
- ``whole_sign``   : Hellenistic sign-based houses (Dorotheus, Valens, Paulus)
- ``equal``        : Equal 30 deg ecliptic divisions from Ascendant (Ptolemy, Firmicus)
- ``porphyry``     : Ecliptic quadrant trisection (Porphyry, Rhetorius)
- ``alcabitius``   : Declination / Ascendant semi-arc equatorial trisection
                     (al-Qabisi, standard medieval Arabic and Latin tables)
- ``campanus``     : Prime-vertical 30 deg trisection through N/S horizon points
                     (Campanus of Novara, Regiomontanus Problem XVI)
- ``regiomontanus``: Equatorial 30 deg trisection through N/S horizon points
                     (Regiomontanus *Tabulae Directionum* Problem XIV, 1467/1559)
- ``placidus``     : Temporal-hour semi-arc division (Ptolemy / Placidus de Titis
                     *Physiomathematica* Book II, 1675; Partridge 1790)
- ``equatorial``   : Meridian / equatorial 30 deg projection (Regiomontanus Problem XV)
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import Enum
from typing import Mapping

from .core import (
    asc_from_oa,
    declination,
    format_lon,
    norm360,
    parse_lon,
    right_ascension,
    signed_diff,
    solve_latitude_from_asc_mc,
)

DEG2RAD = math.pi / 180.0
RAD2DEG = 180.0 / math.pi


def ecliptic_to_ra_dec(lon_deg: float, eps_deg: float) -> tuple[float, float]:
    """Return ``(RA, Dec)`` in degrees for an ecliptic point (beta = 0)."""
    return right_ascension(lon_deg, eps_deg), declination(lon_deg, eps_deg)


class HouseSystem(str, Enum):
    WHOLE_SIGN = "whole_sign"
    EQUAL = "equal"
    PORPHYRY = "porphyry"
    ALCABITIUS = "alcabitius"
    CAMPANUS = "campanus"
    REGIOMONTANUS = "regiomontanus"
    PLACIDUS = "placidus"
    EQUATORIAL = "equatorial"


HOUSE_SYSTEM_LABELS: dict[HouseSystem, str] = {
    HouseSystem.WHOLE_SIGN: "Whole Sign (Hellenistic zodia)",
    HouseSystem.EQUAL: "Equal from Ascendant (Ptolemy / Firmicus)",
    HouseSystem.PORPHYRY: "Porphyry (Ecliptic Quadrant Trisection)",
    HouseSystem.ALCABITIUS: "Alcabitius (Declination / ASC Semi-Arc)",
    HouseSystem.CAMPANUS: "Campanus (Prime-Vertical Trisection)",
    HouseSystem.REGIOMONTANUS: "Regiomontanus (Rational / Equatorial Horizon)",
    HouseSystem.PLACIDUS: "Placidus (Temporal-Hour Semi-Arc)",
    HouseSystem.EQUATORIAL: "Equatorial / Meridian (Regiomontanus Prob. XV)",
}


def ecliptic_from_ra(ra_deg: float, obliquity_deg: float) -> float:
    """Intersection longitude (degrees) of meridian circle ``ra_deg`` with the ecliptic."""
    r = norm360(ra_deg) * DEG2RAD
    e = obliquity_deg * DEG2RAD
    return norm360(math.atan2(math.sin(r), math.cos(r) * math.cos(e)) * RAD2DEG)


def _ascensional_difference(dec_deg: float, lat_deg: float) -> float | None:
    """Return ascensional difference ``asin(tan(dec)*tan(lat))`` in degrees, or None if circumpolar."""
    val = math.tan(dec_deg * DEG2RAD) * math.tan(lat_deg * DEG2RAD)
    if abs(val) > 1.0:
        if abs(val) <= 1.0 + 1e-12:
            val = math.copysign(1.0, val)
        else:
            return None
    return math.asin(val) * RAD2DEG


def _placidus_cusp(ramc_deg: float, lat_deg: float, obliquity_deg: float, frac: float, diurnal: bool) -> float:
    """Solve Placidus temporal-hour cusp iteratively.

    Diurnal cusps (H11: ``frac=1/3``, H12: ``frac=2/3``) satisfy
    ``RA(lam) - RAMC = frac * (90 + AD(lam))``.
    Nocturnal eastern cusps (H2: ``frac=2/3``, H3: ``frac=1/3``) satisfy
    ``RAIC - RA(lam) = frac * (90 - AD(lam))``.
    """
    ra = norm360(ramc_deg + frac * 90.0) if diurnal else norm360(ramc_deg + 180.0 - frac * 90.0)
    for _ in range(120):
        lam = ecliptic_from_ra(ra, obliquity_deg)
        _, dec = ecliptic_to_ra_dec(lam, obliquity_deg)
        ad = _ascensional_difference(dec, lat_deg)
        if ad is None:
            raise ValueError(
                f"Placidus cusp undefined at polar latitude {lat_deg:.2f} deg (obliquity {obliquity_deg:.2f} deg)."
            )
        ra_new = norm360(ramc_deg + frac * (90.0 + ad)) if diurnal else norm360(ramc_deg + 180.0 - frac * (90.0 - ad))
        if abs(signed_diff(ra_new, ra)) < 1e-13:
            ra = ra_new
            break
        ra = ra_new
    return ecliptic_from_ra(ra, obliquity_deg)


def _placidus_cusp_pole(cusp_lon: float, lat_deg: float, obliquity_deg: float, frac: float) -> float | None:
    """Exact Placidian polar elevation of a temporal-hour cusp ``cusp_lon``.

    A cusp at semi-arc fraction ``frac`` (``1/3`` for H11/H3/H5/H9, ``2/3`` for
    H12/H2/H6/H8) satisfies ``sin(AD_p) = tan(dec) * tan(phi_p)`` with
    ``AD_p = frac * AD(dec, phi)``, yielding the exact spherical pole:

        tan(phi_p) = sin(frac * AD(dec, phi)) / tan(dec)

    with smooth equatorial limit ``tan(phi_p) -> frac * tan(phi)`` as ``dec -> 0``.
    """
    _, dec = ecliptic_to_ra_dec(cusp_lon, obliquity_deg)
    if abs(dec) < 1e-6:
        return math.atan(frac * math.tan(lat_deg * DEG2RAD)) * RAD2DEG
    ad = _ascensional_difference(dec, lat_deg)
    if ad is None:
        return None
    return math.atan(math.sin((frac * ad) * DEG2RAD) / math.tan(dec * DEG2RAD)) * RAD2DEG


@dataclass(frozen=True)
class HouseCusps:
    """Complete 12-cusp house division result."""

    system: HouseSystem
    ramc_deg: float
    latitude_deg: float
    obliquity_deg: float
    asc_deg: float
    mc_deg: float
    cusps: tuple[float, ...]  # 12 ecliptic longitudes (index 0 = House 1 .. index 11 = House 12)
    poles: dict[int, float]   # House number (1..12) -> polar elevation in degrees

    def cusp(self, house_num: int) -> float:
        if not (1 <= house_num <= 12):
            raise ValueError(f"House number must be in 1..12, got {house_num}")
        return self.cusps[house_num - 1]

    def to_dict(self) -> dict:
        return {
            "system": self.system.value,
            "system_label": HOUSE_SYSTEM_LABELS[self.system],
            "ramc_deg": round(self.ramc_deg, 6),
            "latitude_deg": round(self.latitude_deg, 6),
            "obliquity_deg": round(self.obliquity_deg, 6),
            "asc_deg": round(self.asc_deg, 6),
            "asc_str": format_lon(self.asc_deg),
            "mc_deg": round(self.mc_deg, 6),
            "mc_str": format_lon(self.mc_deg),
            "cusps": {
                str(i + 1): {"lon_deg": round(c, 6), "lon_str": format_lon(c)}
                for i, c in enumerate(self.cusps)
            },
            "poles": {str(k): round(v, 4) for k, v in sorted(self.poles.items())},
        }


def compute_houses(
    ramc_deg: float,
    latitude_deg: float,
    obliquity_deg: float = 23.5,
    system: HouseSystem | str = HouseSystem.REGIOMONTANUS,
) -> HouseCusps:
    """Compute all 12 house cusps for a given ``(RAMC, latitude, obliquity)``."""
    sys_enum = HouseSystem(system) if isinstance(system, str) else system
    if not (-89.9 <= latitude_deg <= 89.9):
        raise ValueError(f"Latitude must be in [-89.9, 89.9], got {latitude_deg}")
    if not (0.1 <= obliquity_deg <= 45.0):
        raise ValueError(f"Obliquity must be in [0.1, 45.0], got {obliquity_deg}")

    ramc = norm360(ramc_deg)
    mc = ecliptic_from_ra(ramc, obliquity_deg)
    ic = norm360(mc + 180.0)
    asc = asc_from_oa(ramc + 90.0, latitude_deg, obliquity_deg)
    dsc = norm360(asc + 180.0)

    c = [0.0] * 12
    poles: dict[int, float] = {1: latitude_deg, 7: latitude_deg, 4: 0.0, 10: 0.0}

    if sys_enum == HouseSystem.WHOLE_SIGN:
        s0 = math.floor(asc / 30.0) * 30.0
        c = [norm360(s0 + 30.0 * i) for i in range(12)]
    elif sys_enum == HouseSystem.EQUAL:
        c = [norm360(asc + 30.0 * i) for i in range(12)]
    elif sys_enum == HouseSystem.PORPHYRY:
        q1 = norm360(ic - asc)
        q4 = norm360(asc - mc)
        c[0], c[3], c[6], c[9] = asc, ic, dsc, mc
        c[1], c[2] = norm360(asc + q1 / 3.0), norm360(asc + 2.0 * q1 / 3.0)
        c[10], c[11] = norm360(mc + q4 / 3.0), norm360(mc + 2.0 * q4 / 3.0)
        c[4], c[5] = norm360(c[10] + 180.0), norm360(c[11] + 180.0)
        c[7], c[8] = norm360(c[1] + 180.0), norm360(c[2] + 180.0)
    elif sys_enum == HouseSystem.EQUATORIAL:
        # Meridian / equatorial 30 deg steps projected via meridian circles (Regiomontanus Prob. XV)
        c[9] = mc
        for offset in range(12):
            h_idx = (9 + offset) % 12
            c[h_idx] = ecliptic_from_ra(ramc + 30.0 * offset, obliquity_deg)
        for h in range(1, 13):
            poles[h] = 0.0
    elif sys_enum == HouseSystem.ALCABITIUS:
        ra_asc, dec_asc = ecliptic_to_ra_dec(asc, obliquity_deg)
        ad_asc = _ascensional_difference(dec_asc, latitude_deg)
        if ad_asc is None:
            raise ValueError(f"Alcabitius undefined at polar latitude {latitude_deg:.2f} deg.")
        dsa_asc = 90.0 + ad_asc
        nsa_asc = 90.0 - ad_asc
        c[0], c[3], c[6], c[9] = asc, ic, dsc, mc
        c[10] = ecliptic_from_ra(ramc + dsa_asc / 3.0, obliquity_deg)
        c[11] = ecliptic_from_ra(ramc + 2.0 * dsa_asc / 3.0, obliquity_deg)
        c[1] = ecliptic_from_ra(ra_asc + nsa_asc / 3.0, obliquity_deg)
        c[2] = ecliptic_from_ra(ra_asc + 2.0 * nsa_asc / 3.0, obliquity_deg)
        c[4], c[5] = norm360(c[10] + 180.0), norm360(c[11] + 180.0)
        c[7], c[8] = norm360(c[1] + 180.0), norm360(c[2] + 180.0)
    elif sys_enum == HouseSystem.REGIOMONTANUS:
        c[0], c[3], c[6], c[9] = asc, ic, dsc, mc
        for idx, h_eq in [(10, 30.0), (11, 60.0), (1, 120.0), (2, 150.0)]:
            phi_h = math.atan(math.sin(h_eq * DEG2RAD) * math.tan(latitude_deg * DEG2RAD)) * RAD2DEG
            c[idx] = asc_from_oa(ramc + h_eq, phi_h, obliquity_deg)
            poles[idx + 1] = abs(phi_h)
            poles[((idx + 6) % 12) + 1] = abs(phi_h)
        c[4], c[5] = norm360(c[10] + 180.0), norm360(c[11] + 180.0)
        c[7], c[8] = norm360(c[1] + 180.0), norm360(c[2] + 180.0)
    elif sys_enum == HouseSystem.CAMPANUS:
        c[0], c[3], c[6], c[9] = asc, ic, dsc, mc
        for idx, h_pv in [(10, 30.0), (11, 60.0), (1, 120.0), (2, 150.0)]:
            a_eq = math.atan2(
                math.sin(h_pv * DEG2RAD) * math.cos(latitude_deg * DEG2RAD),
                math.cos(h_pv * DEG2RAD),
            ) * RAD2DEG
            phi_c = math.asin(math.sin(h_pv * DEG2RAD) * math.sin(latitude_deg * DEG2RAD)) * RAD2DEG
            c[idx] = asc_from_oa(ramc + a_eq, phi_c, obliquity_deg)
            poles[idx + 1] = abs(phi_c)
            poles[((idx + 6) % 12) + 1] = abs(phi_c)
        c[4], c[5] = norm360(c[10] + 180.0), norm360(c[11] + 180.0)
        c[7], c[8] = norm360(c[1] + 180.0), norm360(c[2] + 180.0)
    elif sys_enum == HouseSystem.PLACIDUS:
        c[0], c[3], c[6], c[9] = asc, ic, dsc, mc
        c[10] = _placidus_cusp(ramc, latitude_deg, obliquity_deg, 1.0 / 3.0, True)
        c[11] = _placidus_cusp(ramc, latitude_deg, obliquity_deg, 2.0 / 3.0, True)
        c[1] = _placidus_cusp(ramc, latitude_deg, obliquity_deg, 2.0 / 3.0, False)
        c[2] = _placidus_cusp(ramc, latitude_deg, obliquity_deg, 1.0 / 3.0, False)
        c[4], c[5] = norm360(c[10] + 180.0), norm360(c[11] + 180.0)
        c[7], c[8] = norm360(c[1] + 180.0), norm360(c[2] + 180.0)
        # Classical Placidian cusp poles: tan(phi_h) = f * tan(phi) (Partridge 1790 Table of Poles of Houses)
        for h_num, frac in [(11, 1.0 / 3.0), (5, 1.0 / 3.0), (3, 1.0 / 3.0), (9, 1.0 / 3.0),
                            (12, 2.0 / 3.0), (6, 2.0 / 3.0), (2, 2.0 / 3.0), (8, 2.0 / 3.0)]:
            p_val = _placidus_cusp_pole(c[h_num - 1], latitude_deg, obliquity_deg, frac)
            if p_val is not None:
                poles[h_num] = abs(p_val)

    return HouseCusps(
        system=sys_enum,
        ramc_deg=ramc,
        latitude_deg=latitude_deg,
        obliquity_deg=obliquity_deg,
        asc_deg=asc,
        mc_deg=mc,
        cusps=tuple(c),
        poles=poles,
    )


def compute_houses_from_asc_mc(
    asc_deg: float | str,
    mc_deg: float | str,
    obliquity_deg: float = 23.5,
    system: HouseSystem | str = HouseSystem.REGIOMONTANUS,
) -> HouseCusps:
    """Invert latitude and RAMC from ``(ASC, MC)``, then compute all 12 house cusps."""
    asc = parse_lon(asc_deg) if isinstance(asc_deg, str) else norm360(asc_deg)
    mc = parse_lon(mc_deg) if isinstance(mc_deg, str) else norm360(mc_deg)
    sol = solve_latitude_from_asc_mc(asc, mc, eps_deg=obliquity_deg)
    if not sol.feasible or sol.latitude_deg is None:
        raise ValueError(f"Cannot compute houses: (ASC={format_lon(asc)}, MC={format_lon(mc)}) is geometrically infeasible: {sol.note}")
    return compute_houses(sol.ramc_deg, sol.latitude_deg, obliquity_deg=obliquity_deg, system=system)


@dataclass(frozen=True)
class HouseSystemFit:
    """Residual fit of one historical house system against manuscript cusps."""

    system: HouseSystem
    system_label: str
    feasible: bool
    implied_latitude_deg: float
    implied_ramc_deg: float
    rms_error_deg: float
    max_abs_error_deg: float
    cusp_residuals: dict[int, float]  # house_num -> signed_diff(text_cusp, computed_cusp)
    computed_cusps: dict[int, float]
    note: str = ""

    def to_dict(self) -> dict:
        return {
            "system": self.system.value,
            "system_label": self.system_label,
            "feasible": self.feasible,
            "implied_latitude_deg": round(self.implied_latitude_deg, 4),
            "implied_ramc_deg": round(self.implied_ramc_deg, 4),
            "rms_error_deg": round(self.rms_error_deg, 4),
            "max_abs_error_deg": round(self.max_abs_error_deg, 4),
            "cusp_residuals_deg": {str(k): round(v, 4) for k, v in sorted(self.cusp_residuals.items())},
            "computed_cusps_str": {str(k): format_lon(v) for k, v in sorted(self.computed_cusps.items())},
            "note": self.note,
        }


@dataclass(frozen=True)
class HouseForensicReport:
    """Ranked forensic comparison of all eight historical house systems against a manuscript."""

    given_cusps: dict[int, float]
    obliquity_deg: float
    asc_mc_latitude_deg: float | None
    ramc_deg: float
    rankings: tuple[HouseSystemFit, ...]

    @property
    def best_match(self) -> HouseSystemFit:
        return self.rankings[0]

    def to_dict(self) -> dict:
        return {
            "given_cusps": {str(k): format_lon(v) for k, v in sorted(self.given_cusps.items())},
            "obliquity_deg": round(self.obliquity_deg, 4),
            "asc_mc_latitude_deg": round(self.asc_mc_latitude_deg, 4) if self.asc_mc_latitude_deg is not None else None,
            "ramc_deg": round(self.ramc_deg, 4),
            "best_system": self.best_match.system.value,
            "best_rms_deg": round(self.best_match.rms_error_deg, 4),
            "rankings": [r.to_dict() for r in self.rankings],
        }


def _golden_min(fn, lo: float, hi: float, iters: int = 40) -> tuple[float, float]:
    """1D golden-section minimization on ``[lo, hi]``."""
    phi = (math.sqrt(5.0) - 1.0) / 2.0
    a, b = lo, hi
    c = b - phi * (b - a)
    d = a + phi * (b - a)
    fc, fd = fn(c), fn(d)
    for _ in range(iters):
        if fc < fd:
            b, d, fd = d, c, fc
            c = b - phi * (b - a)
            fc = fn(c)
        else:
            a, c, fc = c, d, fd
            d = a + phi * (b - a)
            fd = fn(d)
    x = 0.5 * (a + b)
    return x, fn(x)


def identify_house_system(
    cusps_given: Mapping[int, float | str],
    obliquity_deg: float = 23.5,
    latitude_deg: float | None = None,
    ramc_deg: float | None = None,
    lat_bounds: tuple[float, float] = (-64.0, 64.0),
    systems: tuple[HouseSystem, ...] | None = None,
) -> HouseForensicReport:
    """Identify which historical house system best reproduces a manuscript's cusps.

    Ranks candidate systems strictly from ``0°00′`` RMS residual outward (zero
    statistical gatekeeping). Supports partial cusp sets (e.g., ``{1, 10, 11, 12}``
    or full 12-cusp charts). If ``latitude_deg`` is omitted and both House 1 (ASC)
    and House 10 (MC) are supplied, the exact ``(ASC, MC)`` latitude is computed
    first and also refined per system over ``lat_bounds`` when intermediate cusps
    constrain latitude independently.
    """
    parsed: dict[int, float] = {}
    for k, v in cusps_given.items():
        h = int(k)
        if not (1 <= h <= 12):
            raise ValueError(f"House number must be in 1..12, got {k}")
        parsed[h] = parse_lon(v) if isinstance(v, str) else norm360(float(v))
    if len(parsed) < 2:
        raise ValueError("Provide at least 2 house cusps (ideally ASC, MC, and at least one intermediate cusp).")

    # Resolve baseline RAMC and (ASC, MC) latitude
    asc_mc_lat: float | None = None
    if ramc_deg is not None:
        base_ramc = norm360(ramc_deg)
    elif 10 in parsed:
        base_ramc, _ = ecliptic_to_ra_dec(parsed[10], obliquity_deg)
    elif 4 in parsed:
        ra_ic, _ = ecliptic_to_ra_dec(parsed[4], obliquity_deg)
        base_ramc = norm360(ra_ic - 180.0)
    else:
        raise ValueError("Cannot infer RAMC without House 10 (MC), House 4 (IC), or explicit ramc_deg.")

    if 1 in parsed and (10 in parsed or 4 in parsed):
        mc_val = parsed[10] if 10 in parsed else norm360(parsed[4] + 180.0)
        sol = solve_latitude_from_asc_mc(parsed[1], mc_val, eps_deg=obliquity_deg)
        if sol.feasible and sol.latitude_deg is not None:
            asc_mc_lat = sol.latitude_deg

    target_systems = systems or tuple(HouseSystem)
    fits: list[HouseSystemFit] = []

    for sys_enum in target_systems:
        def eval_at_lat(phi_try: float) -> tuple[float, HouseCusps | None]:
            try:
                hc = compute_houses(base_ramc, phi_try, obliquity_deg=obliquity_deg, system=sys_enum)
            except ValueError:
                return 1e9, None
            errs = [signed_diff(parsed[h], hc.cusp(h)) for h in parsed]
            rms = math.sqrt(sum(e * e for e in errs) / len(errs))
            return rms, hc

        if latitude_deg is not None:
            best_lat = latitude_deg
            best_rms, best_hc = eval_at_lat(best_lat)
            note = f"Evaluated at fixed latitude {latitude_deg:.2f}°"
        else:
            # Coarse 1-degree scan across lat_bounds + golden-section polish
            lo, hi = lat_bounds
            best_coarse_lat = asc_mc_lat if asc_mc_lat is not None else 36.0
            best_coarse_rms = 1e9
            steps = max(12, int(round(hi - lo)))
            for i in range(steps + 1):
                phi_g = lo + (hi - lo) * i / steps
                r_g, _ = eval_at_lat(phi_g)
                if r_g < best_coarse_rms:
                    best_coarse_rms = r_g
                    best_coarse_lat = phi_g
            if asc_mc_lat is not None and lo <= asc_mc_lat <= hi:
                r_exact, _ = eval_at_lat(asc_mc_lat)
                if r_exact < best_coarse_rms:
                    best_coarse_rms = r_exact
                    best_coarse_lat = asc_mc_lat
            win_lo = max(lo, best_coarse_lat - 2.0)
            win_hi = min(hi, best_coarse_lat + 2.0)
            best_lat, best_rms = _golden_min(lambda x: eval_at_lat(x)[0], win_lo, win_hi, iters=36)
            best_rms, best_hc = eval_at_lat(best_lat)
            note = f"Best-fit latitude {best_lat:.2f}°"
            if asc_mc_lat is not None:
                note += f" (ASC/MC exact: {asc_mc_lat:.2f}°)"

        if best_hc is None or best_rms >= 1e8:
            fits.append(
                HouseSystemFit(
                    system=sys_enum,
                    system_label=HOUSE_SYSTEM_LABELS[sys_enum],
                    feasible=False,
                    implied_latitude_deg=best_lat,
                    implied_ramc_deg=base_ramc,
                    rms_error_deg=999.0,
                    max_abs_error_deg=999.0,
                    cusp_residuals={},
                    computed_cusps={},
                    note="Infeasible at target latitude (polar singularity).",
                )
            )
            continue

        residuals = {h: signed_diff(parsed[h], best_hc.cusp(h)) for h in parsed}
        max_err = max(abs(v) for v in residuals.values())
        fits.append(
            HouseSystemFit(
                system=sys_enum,
                system_label=HOUSE_SYSTEM_LABELS[sys_enum],
                feasible=True,
                implied_latitude_deg=best_lat,
                implied_ramc_deg=base_ramc,
                rms_error_deg=best_rms,
                max_abs_error_deg=max_err,
                cusp_residuals=residuals,
                computed_cusps={h: best_hc.cusp(h) for h in parsed},
                note=note,
            )
        )

    fits.sort(key=lambda r: (not r.feasible, r.rms_error_deg, r.max_abs_error_deg))
    return HouseForensicReport(
        given_cusps=parsed,
        obliquity_deg=obliquity_deg,
        asc_mc_latitude_deg=asc_mc_lat,
        ramc_deg=base_ramc,
        rankings=tuple(fits),
    )


# ---------------------------------------------------------------------------
# Primary-source historical house benchmarks
# ---------------------------------------------------------------------------

HOUSE_BENCHMARKS: dict[str, dict] = {
    "regiomontanus_prob14_1559": {
        "label": "Regiomontanus, Tabulae Directionum Prob. XIV (1467 / Tübingen 1559, p. 39)",
        "expected_system": HouseSystem.REGIOMONTANUS,
        "ramc_deg": 82.0 + 10.0 / 60.0,
        "latitude_deg": 48.0,
        "obliquity_deg": 23.5,
        "cusps": {
            10: "22°40′ Gemini",
            11: "01°28′ Leo",
            12: "01°04′ Virgo",
            1: "24°14′ Virgo",
            2: "17°01′ Libra",
            3: "15°24′ Scorpio",
        },
        "note": (
            "Regiomontanus used RAMC = 82°10′, phi = 48°, eps = 23°30′, and integer-degree "
            "Tabula Positionum poles (29° for H11/H3 and 44° for H12/H2 instead of 29°02′ and 43°53′)."
        ),
    },
    "partridge_cromwell_1599": {
        "label": "John Partridge (1790, p. 183) — Oliver Cromwell Nativity (Huntingdon, phi=52°22′)",
        "expected_system": HouseSystem.PLACIDUS,
        "ramc_deg": 67.20,
        "latitude_deg": 52.0 + 22.0 / 60.0,
        "obliquity_deg": 23.5,
        "note": "Partridge tabulates Huntingdon Placidus house poles (1st 52°22′, 2nd/12th 41°44′, 3rd/11th 24°08′).",
    },
    "morin_book17_1661": {
        "label": "J.-B. Morin, Astrologia Gallica Book XVII (1661, pp. 479/484, Paris phi=48°50′)",
        "expected_system": HouseSystem.REGIOMONTANUS,
        "ramc_deg": 284.0 + 27.0 / 60.0,
        "latitude_deg": 48.0 + 50.0 / 60.0,
        "obliquity_deg": 23.5,
        "note": "Morin's canonical Paris comparison contrasting Campanus and Regiomontanus rational house cusps.",
    },
}
