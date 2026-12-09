"""Scholarly interchange formats: LaTeX apparatus tables, DISHAS-style table JSON/CSV, kanon tuples.

- :func:`export_latex_horoscope_table`, :func:`export_latex_houses_table`, and
  :func:`export_latex_directions_table` emit a self-contained ``table``/``tabular`` block in
  plain LaTeX (no packages beyond the kernel), with degrees written ``$8^{\\circ}00^{\\prime}$``
  and a paleographic apparatus printed as lettered notes under the tabular.
- :func:`export_dishas_table_json` / :func:`import_dishas_table_json` write and read a
  one-argument astronomical table in the semicolon-comma sexagesimal notation used by DISHAS
  (``2;1,0``). The layout is Sidera's own DISHAS-style layout (format
  ``sidera-dishas-table``); it is not a certified DISHAS export.
- :func:`export_table_csv` / :func:`import_table_csv` write and read the same tables as CSV.
- :func:`to_kanon_sexagesimal_tuple` returns ``(sign, integer_digits, fractional_digits)``,
  the structure of a sexagesimal number in the ``kanon`` library; ``kanon`` itself is not
  imported, so Sidera's runtime dependencies stay unchanged.
"""

from __future__ import annotations

import csv
import io
import json
import math
from typing import Any, Iterable, Mapping, Optional, Sequence

from .core import SIGNS_SHORT, norm360
from .zij import format_sexagesimal, parse_sexagesimal

DISHAS_FORMAT: str = "sidera-dishas-table"
DISHAS_FORMAT_VERSION: str = "1.0"

# ---------------------------------------------------------------------------
# kanon-style sexagesimal tuples
# ---------------------------------------------------------------------------


def to_kanon_sexagesimal_tuple(val: float, places: int = 3) -> tuple[int, tuple[int, ...], tuple[int, ...]]:
    """Decimal -> ``(sign, integer_digits, fractional_digits)`` in base 60, rounded at ``places``.

    ``23.855556`` -> ``(1, (23,), (51, 20, 0))``; ``-2.235`` -> ``(-1, (2,), (14, 6, 0))``;
    ``75.5`` -> ``(1, (1, 15), (30, 0, 0))`` (integer part ``1,15`` = 75).
    """
    if not math.isfinite(val):
        raise ValueError(f"Cannot convert non-finite value {val!r}")
    if places < 0 or places > 8:
        raise ValueError(f"places must be in 0..8, got {places}")
    total = int(round(abs(val) * 60 ** places))
    sign = -1 if (val < 0 and total) else 1
    frac: list[int] = []
    for _ in range(places):
        total, d = divmod(total, 60)
        frac.append(d)
    frac.reverse()
    integer: list[int] = []
    while True:
        total, d = divmod(total, 60)
        integer.append(d)
        if total == 0:
            break
    integer.reverse()
    return sign, tuple(integer), tuple(frac)


def from_kanon_sexagesimal_tuple(t: Sequence[Any]) -> float:
    """Inverse of :func:`to_kanon_sexagesimal_tuple`."""
    sign, integer, frac = t
    if sign not in (1, -1):
        raise ValueError(f"sign must be 1 or -1, got {sign!r}")
    for d in list(integer) + list(frac):
        if not (0 <= int(d) < 60):
            raise ValueError(f"sexagesimal digit out of range: {d!r}")
    whole = 0
    for d in integer:
        whole = whole * 60 + int(d)
    val = float(whole) + sum(int(d) / 60.0 ** (i + 1) for i, d in enumerate(frac))
    return sign * val


def kanon_string(t: Sequence[Any]) -> str:
    """``(1, (1, 15), (30, 0))`` -> ``'01,15;30,00'`` (kanon/DISHAS display form)."""
    sign, integer, frac = t
    s = "-" if sign < 0 else ""
    ip = ",".join(f"{int(d):02d}" for d in integer)
    if not frac:
        return s + ip
    return s + ip + ";" + ",".join(f"{int(d):02d}" for d in frac)


# ---------------------------------------------------------------------------
# LaTeX helpers
# ---------------------------------------------------------------------------

_LATEX_ESCAPES: dict[str, str] = {
    "\\": r"\textbackslash{}",
    "&": r"\&",
    "%": r"\%",
    "$": r"\$",
    "#": r"\#",
    "_": r"\_",
    "{": r"\{",
    "}": r"\}",
    "~": r"\textasciitilde{}",
    "^": r"\textasciicircum{}",
    "°": r"\textdegree{}",
    "′": "'",
    "″": "''",
    "−": "$-$",
    "±": r"$\pm$",
    "Δ": r"$\Delta$",
}


def latex_escape(text: str) -> str:
    """Escape LaTeX special characters in running text."""
    return "".join(_LATEX_ESCAPES.get(ch, ch) for ch in str(text))


def latex_lon(lon_deg: float) -> str:
    """Ecliptic longitude as ``$8^{\\circ}00^{\\prime}$~Aqr`` (degree within sign, rounded to the minute)."""
    lon = norm360(lon_deg)
    total = int(round(lon * 60.0)) % (360 * 60)
    idx, rem = divmod(total, 30 * 60)
    d, m = divmod(rem, 60)
    return f"${d}^{{\\circ}}{m:02d}^{{\\prime}}$~{SIGNS_SHORT[idx]}"


def latex_dm(deg: float, signed: bool = False) -> str:
    """Scalar angle as ``$+1^{\\circ}23^{\\prime}$`` (rounded to the minute)."""
    sgn = "-" if deg < 0 else ("+" if signed else "")
    total = int(round(abs(deg) * 60.0))
    d, m = divmod(total, 60)
    if total == 0:
        sgn = "\\pm" if signed else ""
    return f"${sgn}{d}^{{\\circ}}{m:02d}^{{\\prime}}$"


def _footmark(i: int) -> str:
    letters = "abcdefghijklmnopqrstuvwxyz"
    return letters[i] if i < 26 else letters[i // 26 - 1] + letters[i % 26]


def _table(spec: str, header: str, rows: list[str], caption: str, label: str, notes: list[str]) -> str:
    out = [
        "\\begin{table}[htbp]",
        "\\centering",
        f"\\caption{{{latex_escape(caption)}}}",
        f"\\label{{{label}}}",
        f"\\begin{{tabular}}{{{spec}}}",
        "\\hline",
        header + " \\\\",
        "\\hline",
    ]
    out += [r + " \\\\" for r in rows]
    out += ["\\hline", "\\end{tabular}"]
    if notes:
        out.append("\\par\\smallskip")
        out.append("\\begin{minipage}{0.92\\linewidth}\\footnotesize")
        out += [n + "\\par" for n in notes]
        out.append("\\end{minipage}")
    out.append("\\end{table}")
    return "\n".join(out) + "\n"


def _safe_label(label: str) -> str:
    return "".join(ch for ch in label if ch.isalnum() or ch in ":-_.")


def export_latex_horoscope_table(
    audit_report: Any,
    caption: Optional[str] = None,
    label: Optional[str] = None,
) -> str:
    """LaTeX table for a :class:`sidera.horoscopes.HoroscopeAuditReport`.

    Columns: body, text, modern sky, text minus sky ($\\Delta$), Almagest, text minus Almagest,
    residual after the median frame shift, Egyptian/Ptolemaic bound lords. Rows with a
    paleographic emendation get a lettered mark in the text column and a note under the table.
    """
    caption = caption or f"Audit of {audit_report.label}"
    label = _safe_label(label or "tab:horoscope-audit")
    rows: list[str] = []
    notes: list[str] = []
    for row in audit_report.planets:
        mark = ""
        if row.paleographic_fixes:
            m = _footmark(len(notes))
            mark = f"$^{{\\mathrm{{{m}}}}}$"
            parts = []
            for slip, new_res in row.paleographic_fixes:
                parts.append(
                    f"{latex_escape(slip.original_glyph)} ({slip.original}) $\\rightarrow$ "
                    f"{latex_escape(slip.candidate_glyph)} ({slip.candidate}), "
                    f"{latex_escape(slip.slip_class)}; residual {latex_dm(new_res, signed=True)}"
                )
            notes.append(f"$^{{\\mathrm{{{m}}}}}$ {latex_escape(row.body)}: " + "; ".join(parts) + ".")
        rows.append(" & ".join([
            latex_escape(row.body),
            latex_lon(row.text_lon_deg) + mark,
            latex_lon(row.sky_lon_deg),
            latex_dm(row.diff_vs_sky_deg, signed=True),
            latex_lon(row.almagest_lon_deg),
            latex_dm(row.diff_vs_almagest_deg, signed=True),
            latex_dm(row.diff_after_median_shift_deg, signed=True),
            f"{latex_escape(row.egyptian_bound_lord)} / {latex_escape(row.ptolemaic_bound_lord)}",
        ]))
    summary = (
        f"Median shift {latex_dm(audit_report.median_shift_deg, signed=True)}; "
        f"RMS after shift {latex_dm(audit_report.rms_after_median_shift_deg)}; "
        f"nearest frame: {latex_escape(audit_report.best_historical_frame)}."
    )
    if audit_report.asc_deg is not None:
        summary += f" ASC {latex_lon(audit_report.asc_deg)}."
    if audit_report.mc_deg is not None:
        summary += f" MC {latex_lon(audit_report.mc_deg)}."
    notes.append(summary)
    header = (
        "Body & Text & Sky & $\\Delta_{\\mathrm{sky}}$ & \\textit{Alm.} & $\\Delta_{\\mathrm{Alm}}$ "
        "& $\\Delta_{\\mathrm{shift}}$ & Bounds (Eg./Pt.)"
    )
    return _table("lllrlrrl", header, rows, caption, label, notes)


def export_latex_houses_table(
    house_report: Any,
    caption: Optional[str] = None,
    label: Optional[str] = None,
) -> str:
    """LaTeX table ranking house systems from a :class:`sidera.houses.HouseForensicReport`
    (smallest RMS residual first, nothing filtered)."""
    caption = caption or "House-system identification from the printed cusps"
    label = _safe_label(label or "tab:house-systems")
    cusp_keys = sorted(house_report.given_cusps)
    rows: list[str] = []
    for fit in house_report.rankings:
        if not fit.feasible:
            rows.append(f"{latex_escape(fit.system_label)} & no & -- & -- & -- & " + " & ".join("--" for _ in cusp_keys))
            continue
        rows.append(" & ".join(
            [latex_escape(fit.system_label), "yes", latex_dm(fit.implied_latitude_deg),
             f"${fit.rms_error_deg * 60.0:.1f}^{{\\prime}}$", f"${fit.max_abs_error_deg * 60.0:.1f}^{{\\prime}}$"]
            + [latex_dm(fit.cusp_residuals.get(k, 0.0), signed=True) for k in cusp_keys]
        ))
    header = "System & Feasible & $\\varphi$ & RMS & Max & " + " & ".join(f"$\\Delta_{{{k}}}$" for k in cusp_keys)
    given = "; ".join(f"{k}: {latex_lon(v)}" for k, v in sorted(house_report.given_cusps.items()))
    notes = [f"Printed cusps: {given}. Obliquity {latex_dm(house_report.obliquity_deg)}; RAMC {latex_dm(house_report.ramc_deg)}."]
    return _table("llrrr" + "r" * len(cusp_keys), header, rows, caption, label, notes)


def export_latex_directions_table(
    hits: Iterable[Any],
    caption: Optional[str] = None,
    label: Optional[str] = None,
) -> str:
    """LaTeX table of :class:`sidera.directions.DirectionHit` rows (arc, years, key, notes)."""
    caption = caption or "Primary directions"
    label = _safe_label(label or "tab:directions")
    rows: list[str] = []
    notes: list[str] = []
    for h in hits:
        mark = ""
        if getattr(h, "note", ""):
            m = _footmark(len(notes))
            mark = f"$^{{\\mathrm{{{m}}}}}$"
            notes.append(f"$^{{\\mathrm{{{m}}}}}$ {latex_escape(h.note)}")
        years = "--" if h.years is None else f"{h.years:.2f}"
        rows.append(" & ".join([
            latex_escape(h.significator), latex_escape(h.promissor) + mark, f"${h.aspect_deg:g}^{{\\circ}}$",
            latex_escape(h.system), latex_escape(h.motion), latex_dm(h.arc_deg), years, latex_escape(h.key),
        ]))
    header = "Significator & Promissor & Aspect & System & Motion & Arc & Years & Key"
    return _table("llrllrrl", header, rows, caption, label, notes)


def _row_field(row: Any, names: Sequence[str], default: Any = None) -> Any:
    if isinstance(row, Mapping):
        for n in names:
            if n in row:
                return row[n]
        return default
    for n in names:
        if hasattr(row, n):
            return getattr(row, n)
    return default


def _latex_sexagesimal(val: float, places: int = 2, signed: bool = False) -> str:
    txt = format_sexagesimal(val, places=places)
    if signed and not txt.startswith("-"):
        if abs(val) < 0.5 * 60.0 ** -places:
            txt = "\\pm " + txt
        else:
            txt = "+" + txt
    return f"${txt}$"


def export_latex_critical_table(
    rows: Sequence[Any],
    *,
    caption: Optional[str] = None,
    label: Optional[str] = None,
    model_label: str = "Model",
    arg_label: str = "Arg.",
    arg_places: int = 0,
    entry_places: int = 2,
    outlier_threshold_deg: float = 2.0 / 60.0,
    notes: Optional[Sequence[str]] = None,
) -> str:
    """Export a numerical manuscript table audit as a balanced ``booktabs`` LaTeX table.

    Each element of ``rows`` may be a mapping or an attribute-bearing object (such as a
    dataclass audit row) exposing:

    - ``argument`` (aliases: ``arg``, ``x``, ``step``, ``index``)
    - ``manuscript`` (aliases: ``observed``, ``ms``, ``text``, ``value``, ``entry``)
    - ``model`` (optional; aliases: ``recomputed``, ``predicted``, ``computed``, ``expected``)
    - ``residual`` (optional; aliases: ``delta``, ``diff``, ``error``; auto-computed as
      ``manuscript - model`` when omitted)
    - ``delta1`` / ``delta2`` (optional; aliases ``d1``/``d2``, ``first_diff``/``second_diff``;
      auto-computed from consecutive manuscript values when omitted)
    - ``is_outlier`` (optional; aliases ``outlier``, ``flagged``, ``is_scribal``; auto-flagged
      when ``|residual| > outlier_threshold_deg``)
    - ``note`` (optional; aliases ``apparatus_note``, ``reason``)

    Outlier rows receive a ``\\dagger`` marker on the manuscript cell and a critical apparatus
    footnote underneath the ``tabular`` environment.
    """
    caption = caption or f"Critical audit of manuscript table against {model_label}"
    label = _safe_label(label or "tab:critical-table")

    # Normalize values first so omitted Δ / Δ¹ / Δ² can be computed cleanly across rows.
    parsed: list[dict[str, Any]] = []
    for i, row in enumerate(rows):
        raw_arg = _row_field(row, ("argument", "arg", "x", "step", "index"), i)
        raw_ms = _row_field(row, ("manuscript", "observed", "ms", "text", "value", "entry"))
        if raw_ms is None:
            raise ValueError(f"rows[{i}] is missing a manuscript/observed value")
        raw_mod = _row_field(row, ("model", "recomputed", "predicted", "computed", "expected"))
        raw_res = _row_field(row, ("residual", "delta", "diff", "error"))
        raw_d1 = _row_field(row, ("delta1", "d1", "first_diff"))
        raw_d2 = _row_field(row, ("delta2", "d2", "second_diff"))
        raw_out = _row_field(row, ("is_outlier", "outlier", "flagged", "is_scribal"))
        raw_note = _row_field(row, ("note", "apparatus_note", "reason"))

        arg_val = _as_decimal(raw_arg)
        ms_val = _as_decimal(raw_ms)
        mod_val = None if raw_mod is None else _as_decimal(raw_mod)
        res_val = (
            _as_decimal(raw_res)
            if raw_res is not None
            else (None if mod_val is None else ms_val - mod_val)
        )
        parsed.append({
            "arg": arg_val,
            "ms": ms_val,
            "mod": mod_val,
            "res": res_val,
            "d1": None if raw_d1 is None else _as_decimal(raw_d1),
            "d2": None if raw_d2 is None else _as_decimal(raw_d2),
            "out": raw_out,
            "note": "" if raw_note is None else str(raw_note),
        })

    for i, p in enumerate(parsed):
        if p["d1"] is None and i >= 1:
            p["d1"] = p["ms"] - parsed[i - 1]["ms"]
    for i, p in enumerate(parsed):
        if p["d2"] is None and i >= 2 and p["d1"] is not None and parsed[i - 1]["d1"] is not None:
            p["d2"] = p["d1"] - parsed[i - 1]["d1"]
        if p["out"] is None:
            p["out"] = bool(p["res"] is not None and abs(p["res"]) > outlier_threshold_deg + 1e-12)
        else:
            p["out"] = bool(p["out"])

    body_lines: list[str] = []
    apparatus: list[str] = []
    for p in parsed:
        arg_str = _latex_sexagesimal(p["arg"], places=arg_places, signed=False)
        ms_str = _latex_sexagesimal(p["ms"], places=entry_places, signed=False)
        if p["out"]:
            ms_str += "$^{\\dagger}$"
            arg_plain = format_sexagesimal(p["arg"], places=arg_places)
            ms_plain = format_sexagesimal(p["ms"], places=entry_places)
            bits = [f"arg. {latex_escape(arg_plain)}: MS {latex_escape(ms_plain)}"]
            if p["mod"] is not None:
                mod_plain = format_sexagesimal(p["mod"], places=entry_places)
                bits.append(f"{latex_escape(model_label)} {latex_escape(mod_plain)}")
            if p["res"] is not None:
                bits.append(f"$\\Delta = {_latex_sexagesimal(p['res'], places=entry_places, signed=True)[1:-1]}$")
            if p["note"]:
                bits.append(latex_escape(p["note"]))
            apparatus.append("$^{\\dagger}$ " + "; ".join(bits) + ".")
        mod_str = "--" if p["mod"] is None else _latex_sexagesimal(p["mod"], places=entry_places, signed=False)
        res_str = "--" if p["res"] is None else _latex_sexagesimal(p["res"], places=entry_places, signed=True)
        d1_str = "--" if p["d1"] is None else _latex_sexagesimal(p["d1"], places=entry_places, signed=True)
        d2_str = "--" if p["d2"] is None else _latex_sexagesimal(p["d2"], places=entry_places, signed=True)
        body_lines.append(" & ".join([arg_str, ms_str, mod_str, res_str, d1_str, d2_str]))

    if notes:
        for n in notes:
            apparatus.append(latex_escape(n))

    header = (
        f"{latex_escape(arg_label)} & Manuscript & {latex_escape(model_label)} "
        "& $\\Delta$ & $\\Delta^{1}$ & $\\Delta^{2}$"
    )
    out = [
        "\\begin{table}[htbp]",
        "\\centering",
        f"\\caption{{{latex_escape(caption)}}}",
        f"\\label{{{label}}}",
        "\\begin{tabular}{rrrrrr}",
        "\\toprule",
        header + " \\\\",
        "\\midrule",
    ]
    out += [r + " \\\\" for r in body_lines]
    out += ["\\bottomrule", "\\end{tabular}"]
    if apparatus:
        out.append("\\par\\smallskip")
        out.append("\\begin{minipage}{0.92\\linewidth}\\footnotesize")
        out += [n + "\\par" for n in apparatus]
        out.append("\\end{minipage}")
    out.append("\\end{table}")
    return "\n".join(out) + "\n"


def latex_is_balanced(tex: str) -> bool:
    """True when unescaped braces balance, inline ``$`` pair up, and environments nest correctly."""
    import re

    depth = 0
    dollars = 0
    i = 0
    while i < len(tex):
        ch = tex[i]
        if ch == "\\" and i + 1 < len(tex):
            i += 2
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth < 0:
                return False
        elif ch == "$":
            dollars += 1
        i += 1
    if depth != 0 or dollars % 2:
        return False
    stack: list[str] = []
    for kind, env in re.findall(r"\\(begin|end)\{([^}]*)\}", tex):
        if kind == "begin":
            stack.append(env)
        elif not stack or stack.pop() != env:
            return False
    return not stack


# ---------------------------------------------------------------------------
# DISHAS-style table JSON / CSV
# ---------------------------------------------------------------------------


def _as_decimal(v: Any) -> float:
    if isinstance(v, str):
        return parse_sexagesimal(v)
    if isinstance(v, bool):
        raise ValueError(f"Table value must be a finite number or sexagesimal string, got {v!r}")
    try:
        fv = float(v)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Table value must be a finite number or sexagesimal string, got {v!r}") from exc
    if not math.isfinite(fv):
        raise ValueError(f"Table value must be a finite number or sexagesimal string, got {v!r}")
    return fv


def export_dishas_table_json(
    title: str,
    arg_name: str,
    entries: Iterable[tuple[Any, Any]],
    metadata: Optional[Mapping[str, Any]] = None,
    entry_name: str = "entry",
    arg_places: int = 0,
    entry_places: int = 2,
    indent: Optional[int] = 1,
) -> str:
    """Serialize a one-argument table as DISHAS-style JSON text.

    ``entries`` are ``(argument, entry)`` pairs given as decimals or semicolon-comma strings.
    Each value is stored twice: as sexagesimal text rounded at the declared number of places
    and as the full-precision decimal, so a round trip is lossless.
    """
    values = []
    for arg, ent in entries:
        a, e = _as_decimal(arg), _as_decimal(ent)
        values.append({
            "argument": format_sexagesimal(a, places=arg_places),
            "argument_decimal": a,
            "entry": format_sexagesimal(e, places=entry_places),
            "entry_decimal": e,
        })
    payload = {
        "format": DISHAS_FORMAT,
        "format_version": DISHAS_FORMAT_VERSION,
        "title": title,
        "argument": {"name": arg_name, "type_of_number": "sexagesimal", "fractional_places": arg_places},
        "entry": {"name": entry_name, "type_of_number": "sexagesimal", "fractional_places": entry_places},
        "values": values,
        "metadata": dict(metadata or {}),
    }
    return json.dumps(payload, ensure_ascii=False, indent=indent)


def import_dishas_table_json(payload: str | Mapping[str, Any], tolerance_units: float = 0.5) -> dict[str, Any]:
    """Read text or a dict written by :func:`export_dishas_table_json`.

    Returns ``{"title", "arg_name", "entry_name", "entries": [(arg, entry), ...], "metadata"}``.
    Decimal fields are preferred; when present they must agree with the sexagesimal text to
    within ``tolerance_units`` of the last declared place, otherwise ``ValueError`` is raised.
    """
    d = json.loads(payload) if isinstance(payload, str) else dict(payload)
    if d.get("format") != DISHAS_FORMAT:
        raise ValueError(f"Not a {DISHAS_FORMAT} payload (format={d.get('format')!r})")
    ap = int(d["argument"].get("fractional_places", 0))
    ep = int(d["entry"].get("fractional_places", 2))
    entries: list[tuple[float, float]] = []
    for i, row in enumerate(d["values"]):
        pair = []
        for key, places in (("argument", ap), ("entry", ep)):
            text_val = parse_sexagesimal(row[key])
            dec = row.get(f"{key}_decimal")
            if dec is None:
                pair.append(text_val)
                continue
            if abs(float(dec) - text_val) > tolerance_units * 60.0 ** -places + 1e-12:
                raise ValueError(f"values[{i}].{key}: text {row[key]!r} disagrees with decimal {dec!r}")
            pair.append(float(dec))
        entries.append((pair[0], pair[1]))
    return {
        "title": d["title"],
        "arg_name": d["argument"]["name"],
        "entry_name": d["entry"]["name"],
        "arg_places": ap,
        "entry_places": ep,
        "entries": entries,
        "metadata": d.get("metadata", {}),
    }


def export_table_csv(
    entries: Iterable[tuple[Any, Any]],
    arg_name: str = "argument",
    entry_name: str = "entry",
    arg_places: int = 0,
    entry_places: int = 2,
) -> str:
    """CSV with columns ``<arg>, <arg>_decimal, <entry>, <entry>_decimal`` (sexagesimal + decimal)."""
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow([arg_name, f"{arg_name}_decimal", entry_name, f"{entry_name}_decimal"])
    for arg, ent in entries:
        a, e = _as_decimal(arg), _as_decimal(ent)
        w.writerow([format_sexagesimal(a, places=arg_places), repr(a), format_sexagesimal(e, places=entry_places), repr(e)])
    return buf.getvalue()


def import_table_csv(text: str) -> list[tuple[float, float]]:
    """Read :func:`export_table_csv` output (decimal columns preferred; sexagesimal otherwise)."""
    rows = list(csv.reader(io.StringIO(text)))
    if not rows:
        return []
    out: list[tuple[float, float]] = []
    for r in rows[1:]:
        if not r:
            continue
        a = float(r[1]) if len(r) > 1 and r[1] else parse_sexagesimal(r[0])
        e = float(r[3]) if len(r) > 3 and r[3] else parse_sexagesimal(r[2])
        out.append((a, e))
    return out


def export_corpus_csv(records: Iterable[Any]) -> str:
    """One row per corpus record and body (``sidera.corpus.HoroscopeRecord``), with basis and source."""
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["chart_id", "tradition", "category", "julian_day_ut", "date_display", "point", "text",
                "lon_deg", "lon_sexagesimal", "basis", "source"])
    for rec in records:
        points = []
        if rec.asc:
            points.append(("ASC", rec.asc))
        if rec.mc:
            points.append(("MC", rec.mc))
        points += [(f"cusp_{k}", p) for k, p in sorted(rec.house_cusps.items())]
        points += list(rec.planets.items())
        if not points:
            points = [("", None)]
        for name, p in points:
            w.writerow([
                rec.id, rec.tradition, rec.category, "" if rec.julian_day_ut is None else repr(rec.julian_day_ut),
                rec.date_display, name, "" if p is None else p.text, "" if p is None else repr(p.lon_deg),
                "" if p is None else format_sexagesimal(p.lon_deg, places=2), "" if p is None else p.basis, rec.citation(),
            ])
    return buf.getvalue()


__all__ = [
    "DISHAS_FORMAT",
    "export_corpus_csv",
    "export_dishas_table_json",
    "export_latex_critical_table",
    "export_latex_directions_table",
    "export_latex_horoscope_table",
    "export_latex_houses_table",
    "export_table_csv",
    "from_kanon_sexagesimal_tuple",
    "import_dishas_table_json",
    "import_table_csv",
    "kanon_string",
    "latex_dm",
    "latex_escape",
    "latex_is_balanced",
    "latex_lon",
    "to_kanon_sexagesimal_tuple",
]
