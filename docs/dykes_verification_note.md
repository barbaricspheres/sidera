# Computational Verification Notes on *The Book of Religions & Dynasties* and *The Book of Periods & Epochs*

**Prepared with:** `Sidera` v0.1.0 (open-source historical astronomy & horoscopic verification toolkit)  
**Reproducibility:** Every figure below is reproduced directly by running `python3 examples/verify_dykes_rd_pe.py` (using Swiss Ephemeris and Meeus *Astronomical Algorithms*, 2nd ed., Table 31.A) or interactively in the offline browser workbench (`web/index.html`).

---

## 1. Resolution of Abū Maʿshar VIII.2's Sign-vs.-Degree Year Count (AD 749 and 809)

In *The Book of Religions & Dynasties* (VIII.2, sentences 16–31), Abū Maʿshar gives two worked sets of profections from the AD 571 shift chart (Ascendant Libra, conjunction Scorpio) to AD 749 (Yazdijird year 117) and AD 809 (Yazdijird year 177):
- His **stated profected signs** are **Cancer and Leo** for both 749 and 809.
- In the *same sentences*, his **1°/year distribution (*qisma*)** from the 20th degree of Pisces reaches the **19th portion of Virgo** (749) and the **19th portion of Scorpio** (809).

Checking both quantities side by side resolves the apparent discrepancy with Mūsā b. Nawbakht's and your worked convention (`count = Y − Y₀`, where the conjunction's own year takes the first sign):

| Quantity | AD 749 (YZ yr 117) | AD 809 (YZ yr 177) |
|---|---|---|
| Complete Yazdijird years elapsed | `116` | `176` |
| Truncated whole-year sum (`complete + 61`) | `177` (drops `2m 12d 16h` + YZ fraction) | `237` (drops fractional carry) |
| Signs from Libra & Scorpio under `177 / 237` | **Cancer, Leo** *(matches text)* | **Cancer, Leo** *(matches text)* |
| True elapsed years (`Y − 571`, carrying fractions) | `178` (`178y 14d`) | `238` (`238y 29d`) |
| 1°/yr *qisma* from `20° Pisces` under `178 / 238` | `18°00′ Virgo` = **start of 19th portion** *(matches text)* | `18°00′ Scorpio` = **start of 19th portion** *(matches text)* |

**Takeaway:** A deliberate convention excluding the conjunction's own year would have shifted the degree distribution back by 1° as well (to the 18th portion). Because the degree count uses the true elapsed years (`178`, `238`) while the sign count truncates both fractional intervals before adding (`116 + 61 = 177`), Abū Maʿshar's underlying rule is the same inclusive convention (`Y − Y₀`) seen across Mūsā's worked examples.

---

## 2. Mūsā b. Nawbakht's 940–942 Ascendant Sequence (*Periods & Epochs*, pp. 15–16)

In Introduction §2 (pp. 15–16), Mūsā's consecutive revolution Ascendants for AD 940–942 (`5°30′ Gemini`, `17°00′ Leo`, `20°46′ Scorpio`) appear severely erratic when tested pairwise:
- `940 → 941`: **`79.5°–80.5°`** of oblique ascension across `30°–36° N` (far below the `~92°–93°` sidereal excess);
- `941 → 942`: **`109.1°–114.4°`** of oblique ascension (far above `~92°–93°`).

Auditing the multi-year chain simultaneously exposes that the two anomalies are **anti-correlated and cancel**:
- Over the full two-year span **`940 → 942`** (`5°30′ Gemini → 20°46′ Scorpio`), the mean annual advance is **`94.31°/yr`** at `30° N` and **`93.36°/yr`** at `28° N`—closely matching Sasanian sidereal excess (`93.04°/yr`).
- Testing a single **`+10°` tens-digit emendation in the middle chart (`941`: `17° Leo` → `27° Leo`, Arabic `يز` / `١٧` vs. `كز` / `٢٧`)** restores the `940 → 941` jump to **`92.12°` OA at Baghdad (`33.3° N`)** and **`92.84°` OA at `36° N`**—right on sidereal excess of revolution.

---

## 3. Recast Abū Maʿshar Charts (`571`, `749`, `809`) & Stated Text Hours

Recomputing your three modern approximations (`BRD` Figs. 53, 55, 57) in Local Apparent Time at `39° E` reproduces all planets to within `0′–2′` and confirms your observation on the Sasanian sidereal equinox:

| Chart (LAT, `39° E`) | Recomputed Angles | Sun (Tropical) | Sun (Sasanian Sidereal) |
|---|---|---|---|
| **571-03-19 19:44:41** (`4°31′ N`) | ASC `27°58′ Lib`, MC `24°50′ Cnc` | `00°41′ Ari` | **`00°36′ Ari`** |
| **749-03-20 17:36:14** (`4°31′ N`) | ASC `27°02′ Vir`, MC `27°25′ Gem` | `03°25′ Ari` | **`00°51′ Ari`** |
| **809-03-20 15:23:37** (`22°55′ N`) | ASC `27°29′ Leo`, MC `26°42′ Tau` | `03°46′ Ari` | **`00°22′ Ari`** |

Testing the text's own stated hours (Sun at `0° Aries`, equal hours, `ε = 23.61°`) adds a useful check on the two disputed signs/degrees:
- **571 ("second hour of the night", `14.0h`):** gives `27°45′ Libra` at Mecca (`21.4° N`) and `25°19′ Libra` at Baghdad (`33.3° N`), matching the drawn `27°54′ Libra`.
- **749 ("end of the 12th hour of the day" / sunset, `12.0h`):** gives `0°00′ Libra` at every latitude—within `3°` of the drawn `27°00′ Virgo` (confirming that Virgo is consistent with the stated hour rather than a miscopied Scorpio).
- **809 ("7½ hours of the day", `7.5h`):** gives `28°48′ Cancer` at Mecca and `03°36′ Leo` at Baghdad (`MC 24°20′ Aries`), aligning much more closely with the drawn `07°27′ Leo` than an emendation to `27°27′ Leo`.

---

## 4. *Periods & Epochs* Appendix A (122 Rows) vs. Meeus Table 31.A

Your Appendix A table (`Fig. 86`) reproduces cleanly across all **122/122 rows** from its constant-rate tropical step (`7253.4511 d`, `242.9754326°`) anchored at 20 July 1901 (`20:03:50 UT`, `15°12′16″ Capricorn`).

Comparing all 122 rows against **Meeus Table 31.A** (mean equinox of date, including secular $T^2$ and $T^3$ terms) shows that the 1901 linear series lags Meeus secular mean elements by `−0.61°` to `−0.95°` (`−8.8` to `−11.4` days) across 185 BC – AD 2219. **119 of 122 signs agree**; the **3 disagreements** are all triplicity shifts sitting within `1°` of a sign boundary:

| Row | Appendix A (1901 Linear) | Meeus Table 31.A (Secular) | Δ Days / Δ Deg | Triplicity Shift Effect |
|---:|---|---|---|---|
| `#10` | **6 BC**: `29°34′ Pisces` | **6 BC**: `00°27′ Aries` | `−10.9 d` / `−0.89°` | Shift to Fire: **AD 14** (App. A) vs. **6 BC** (Meeus) |
| `#20` | **AD 193**: `29°19′ Sagittarius` | **AD 193**: `00°09′ Capricorn` | `−10.5 d` / `−0.84°` | Shift to Earth: **AD 213** (App. A) vs. **AD 193** (Meeus) |
| `#121` | **AD 2199**: `29°50′ Aquarius` | **AD 2199**: `00°27′ Pisces` | `−8.8 d` / `−0.61°` | Shift to Water: **AD 2219** (App. A) vs. **AD 2199** (Meeus) |

*(A straight-line fit to true heliocentric longitudes over 1600–2100 produces an offset of almost the exact same sign and magnitude at 1901 due to the long-period Great Inequality of Jupiter and Saturn.)*

---

## 5. Excess-of-Revolution Chain Test (`571 → 749 → 809`) & Mūsā's 928 / 943 Charts

- **Māshāʾallāh (`571 → 749 → 809` at Baghdad `33.3° N`):** Carrying `22° Libra` forward by `93°15′/yr` predicts `749` within `−1.0°` (`23°57′ Sco` vs. `25° Sco`) and `809` within `+2.6°` (`05°37′ Cnc` vs. `03° Cnc`); under `365.259 d/yr`, `809` hits within `+0.5°`. His three charts form one clean Baghdad chain.
- **Mūsā b. Nawbakht (`571 → 749 → 809`, Sasanian year `365.2584375 d`):** Carrying his equatorial `571` Ascendant (`27° Sgr`) forward hits `749` to **`+0.2°`** (`27°37′ Sgr` vs. `27°28′ Sgr`) and `809` to **`−2.3°`** (`29°41′ Gem` vs. `02°00′ Cnc`); at `36° N` (`4th clime`), `571 → 749` agrees to **`+0.4°`**, confirming Van Brummelen's Sasanian year length.
- **Mūsā's 928 and 943 charts pinned by their printed Moons (Sasanian sidereal):** Sun lands at **`00°32′ Aries`** (928) and **`00°23′ Aries`** (943), matching your `~30′` finding; Jupiter and Saturn agree within `0.4°–2.4°`. Notably, in the **943 chart (`Fig. 48`)**, Sidera's paleographic slip detector flags that Mars's apparent `+9.94°` error (printed **`15°24′ Aries`** vs. computed **`25°20′ Aries`**) agrees to **`4′` in minutes** and differs by an exact **`10°` tens-digit shift (`يه` 15 ↔ `كه` 25)**—the *same* `10 ↔ 20` (`ي ↔ ك`) manuscript slip seen in Mūsā's 941 Ascendant (`17°` vs. `27° Leo`).

---

## 6. Saturn–Mars Conjunctions in Cancer (*BRD* Fig. 21) & Modern Examples

- **Saturn–Mars in Cancer (AD 615–950):** Eleven of the twelve AD years in Fig. 21 correspond to true sidereal Cancer conjunctions (`622, 652, 680, 710, 738/740, 768, 798, 826, 857, 887, 945`). **AD 916 has no Saturn–Mars conjunction**; the neighboring Cancer passes occur on **29 May 915** (`05°00′` Sasanian / `00°15′` Fagan–Bradley) and **22 June 917** (`27°20′` Fagan–Bradley).
- **Modern Worked Ingresses:** In your Sarajevo 1901/1903, Tehran 2020/2025, and Washington 2024/2025 charts, all planetary longitudes reproduce to `0′–1′`, Sarajevo angles agree to `0′–1′`, and the 2020–2025 Ascendants differ by `3′–5′` (`6–14 s` in UT, reflecting updated post-2019 observed IERS $\Delta T \approx 69.0\text{–}69.4\text{ s}$ in Swiss Ephemeris 2.10 vs. earlier polynomial $\Delta T$ extrapolations). Mapping the Tehran 2020 (`Aries` rising) + 2025 (`Cancer` rising) regional strip at `35.7° N` shows both local conditions hold together across **`34.5° E – 53.5° E`** (`5.4%` of the globe: Tehran, Baghdad, Riyadh, Doha, Baku, Damascus, Jerusalem, Moscow), illustrating the exact diagonal-strip geography discussed in *PE* §13.

---

## 7. Minor Print Errata Noted for Future Printings

1. ***PE*, Intro p. 12 (`§2`):** Conjunctional periods printed starting `7429.588…` and `7429.599…` (transposition for **`7249.588…`** and **`7249.599…`**, matching *BRD* Fig. 10 and *PE* Ch. 7's `19y 314d 14h 7m 30s`).
2. ***PE*, Appendix A (row `#106`, 1901):** Printed `8:03 AM` beside the 20:03:50 UT epoch (should read **`PM`**).
3. ***PE*, Intro p. 119:** `15` of `20` lords of the Ascendant in a stake (`75%`), leaving **`25%`** (printed `20%`) not in a stake.
4. ***PE*, Intro pp. 134–135:** Example 1 states Taurus held nothing in the 809 shift (p. 134) and Venus was in Taurus in the shift (p. 135); Fig. 54 prints Venus at `13°53′ Pisces`.
5. ***BRD*, Intro:** Venus's lesser fardār printed as `13` in one figure (should be **`8`**, summing to `75` as in VIII.2 sentence 43); Hijrah epoch year printed as `632` in one note (Yazdijird III is `632`, Hijrah is **`622`**); `916` in Fig. 21 (actual Saturn–Mars passes are **`915`** and **`917`**).
