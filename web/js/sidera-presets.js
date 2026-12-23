/* Sidera web workbench — sidera-presets.js
 * Verified historical benchmark presets (chains, horoscopes, houses, zij dates, primary directions,
 * fixed-star and court-astrology examples). Data only; depends on sidera-math.js.
 */
const CHAIN_PRESETS = {
  musa940: { text: "940 = 5° Gemini 30'\n941 = 17° Leo 00'\n942 = 20° Scorpio 46'", lat: 33.31, model: "365.2584375", eps: 23.58 },
  mashaallah: { text: "571 = 22° Libra 00'\n749 = 25° Scorpio 00'\n809 = 3° Cancer 00'", lat: 33.31, model: "365.2590278", eps: 23.61 },
  musaEq: { text: "571 = 27° Sagittarius 00'\n749 = 27° Sagittarius 28'\n809 = 2° Cancer 00'", lat: 0.0, model: "365.2584375", eps: 23.61 },
  musa4c: { text: "571 = 11° Sagittarius 20'\n749 = 11° Sagittarius 32'\n809 = 1° Cancer 44'", lat: 36.0, model: "365.2584375", eps: 23.61 },
  abumashar: { text: "571 = 27° Libra 54'\n749 = 27° Virgo 00'\n809 = 7° Leo 27'", lat: 33.31, model: "365.25900", eps: 23.61 }
};

const HOROSCOPE_PRESETS = {
  hadrian_l76: {
    label: "Emperor Hadrian (Antigonus of Nicaea / Hephaistio II.18, L 76)",
    year: 76, month: 1, day: 24, hour: 6.0, cal: "julian", jd: julianToJd(76, 1, 24, 6.0), script: "greek", eps: 23.855556,
    asc: "1° Aquarius 00'", mc: "22° Scorpio 00'",
    text: { Sun: 308, Moon: 301, Mercury: 282, Venus: 342, Mars: 352, Jupiter: 301, Saturn: 280 },
    sky:  { Sun: 302.69223247050274, Moon: 297.29486043232185, Mercury: 276.91464728412853, Venus: 344.0333126855938, Mars: 349.2271634793263, Jupiter: 296.5544282752322, Saturn: 269.956458377511 }
  },
  antigonus_l40: {
    label: "Antigonus of Nicaea 2nd Nativity (Hephaistio II.18, L 40)",
    year: 40, month: 4, day: 5, hour: 10.0, cal: "julian", jd: julianToJd(40, 4, 5, 10.0), script: "greek", eps: 23.855556,
    asc: "24° Cancer 00'", mc: null,
    text: { Sun: 19, Moon: 75, Mercury: 6, Venus: 5, Mars: 15, Jupiter: 306, Saturn: 200 },
    sky:  { Sun: 13.647458328384857, Moon: 70.91004216487241, Mercury: 354.9301010964584, Venus: 358.7941055954948, Mars: 8.00450022512822, Jupiter: 298.8978020460198, Saturn: 197.3865869358869 }
  },
  ptolemy_antoninus_139: {
    label: "Ptolemy Almagest Era Reference (AD 139-05-17 12:00 UT, Antoninus Yr 2)",
    year: 139, month: 5, day: 17, hour: 12.0, cal: "julian", jd: julianToJd(139, 5, 17, 12.0), script: "greek", eps: 23.855556,
    asc: null, mc: null,
    text: { Sun: 30 + 22 + 52/60, Moon: 60 + 14 + 21/60, Mercury: 60 + 17 + 11/60, Venus: 30 + 7 + 49/60, Mars: 240 + 5 + 35/60, Jupiter: 60 + 3 + 25/60, Saturn: 300 + 24 + 7/60 },
    sky:  { Sun: 54.03897303171818, Moon: 75.8984004376118, Mercury: 78.21409318170728, Venus: 39.15807032003536, Mars: 246.04023244728162, Jupiter: 64.34237984317785, Saturn: 324.7750198310304 }
  },
  conjunction_1504: {
    label: "Great Conjunction in Cancer (AD 1504-05-25 Julian, True Sky vs. Almagest)",
    year: 1504, month: 5, day: 25, hour: 12.0, cal: "julian", jd: julianToJd(1504, 5, 25, 12.0), script: "latin", eps: 23.503,
    asc: null, mc: null,
    text: { Sun: 60 + 13 + 6/60, Moon: 210 + 5 + 51/60, Mercury: 30 + 28 + 24/60, Venus: 30 + 6 + 17/60, Mars: 120 + 17 + 12/60, Jupiter: 90 + 16 + 28/60, Saturn: 90 + 16 + 27/60 },
    sky:  { Sun: 73.10028692288725, Moon: 215.85248779842956, Mercury: 58.400537622696454, Venus: 36.28895995982151, Mars: 137.20529590538683, Jupiter: 106.47316982424881, Saturn: 106.44999804646946 }
  },
  seyrig_gem_215: {
    label: "Paris Seyrig Gem (Hor. gr. 215.VI.23 · AD 215-06-23, Beirut)",
    year: 215, month: 6, day: 22, hour: 23.40, cal: "julian", jd: julianToJd(215, 6, 22, 23.40), script: "greek", eps: 23.668607,
    asc: "11° Taurus 00'", mc: null,
    text: { Sun: 91, Moon: 198, Mercury: 111, Venus: 92, Mars: 79, Jupiter: 197, Saturn: 177 },
    sky:  { Sun: 89.37368463770468, Moon: 194.5121325995791, Mercury: 108.36043903492751, Venus: 82.7860387905398, Mars: 73.29755679392969, Jupiter: 197.87931820504954, Saturn: 177.01609725448918 }
  },
  tarutius_rome_oct754: {
    label: "L. Tarutius Firmanus — Horoscope of Rome (754 BCE Oct 4 · Solinus / Lydus)",
    year: -753, month: 10, day: 4, hour: 7.5833333333, cal: "julian", jd: julianToJd(-753, 10, 4, 7.5833333333), script: "greek", eps: 23.786502,
    asc: "15° Scorpio 00'", mc: null,
    text: { Sun: 45, Moon: 195, Mercury: 225, Venus: 225, Mars: 225, Jupiter: 345, Saturn: 225 },
    sky:  { Sun: 183.03496589738128, Moon: 206.24126964055208, Mercury: 175.4115479434295, Venus: 211.5987921179665, Mars: 197.01894008688012, Jupiter: 347.50393352560866, Saturn: 214.43392656692308 }
  },
  parilia_rome_apr753: {
    label: "Parilia Foundation of Rome Contrast Chart (753 BCE Apr 21 · +16° Sidereal)",
    year: -752, month: 4, day: 21, hour: 4.6666666667, cal: "julian", jd: julianToJd(-752, 4, 21, 4.6666666667), script: "greek", eps: 23.786795,
    asc: null, mc: null,
    text: { Sun: 39, Moon: 327, Mercury: 21, Venus: 16, Mars: 6, Jupiter: 27, Saturn: 242 },
    sky:  { Sun: 22.779517953413432, Moon: 311.52032245254867, Mercury: 4.98716665096583, Venus: 359.8069088049725, Mars: 350.3680426348838, Jupiter: 10.896730508465069, Saturn: 225.50044937897508 }
  }
};

const HOUSE_PRESETS_JS = {
  regiomontanus1559: {
    label: "Regiomontanus, Tabulae Directionum Prob. XIV (1467 / Tübingen 1559, p. 39)",
    ramc: "82;10", lat: 48.0, eps: 23.5, system: "regiomontanus",
    printed: { 10: "22°40′ Gemini", 11: "01°28′ Leo", 12: "01°04′ Virgo", 1: "24°14′ Virgo", 2: "17°01′ Libra", 3: "15°24′ Scorpio" },
    note: "Regiomontanus worked with integer-degree poles (29° and 44°) where exact poles are 29°02′ and 43°53′.",
  },
  partridge_cromwell: {
    label: "John Partridge (1790, p. 183), Oliver Cromwell nativity, Huntingdon",
    ramc: "67.2", lat: 52.0 + 22.0 / 60.0, eps: 23.5, system: "placidus",
    printedPoles: { 1: 52 + 22 / 60, 2: 41 + 44 / 60, 12: 41 + 44 / 60, 3: 24 + 8 / 60, 11: 24 + 8 / 60 },
    note: "Partridge tabulates Huntingdon Placidus house poles: 1st 52°22′, 2nd/12th 41°44′, 3rd/11th 24°08′.",
  },
  morin1661: {
    label: "J.-B. Morin, Astrologia Gallica Book XVII (1661, pp. 479/484), Paris",
    ramc: "284;27", lat: 48.0 + 50.0 / 60.0, eps: 23.5, system: "regiomontanus",
    note: "Morin's Paris comparison of rational (Regiomontanus) and Campanus cusps.",
  },
  morin1661_campanus: {
    label: "J.-B. Morin, Astrologia Gallica Book XVII (1661), Paris, Campanus contrast",
    ramc: "284;27", lat: 48.0 + 50.0 / 60.0, eps: 23.5, system: "campanus",
    note: "Same Paris nativity divided by Campanus' prime-vertical method.",
  },
};

const HOUSE_INV_PRESETS_JS = {
  regiomontanus1559: "10 = 22° Gemini 40'\n11 = 1° Leo 28'\n12 = 1° Virgo 04'\n1 = 24° Virgo 14'\n2 = 17° Libra 01'\n3 = 15° Scorpio 24'",
};

/* --- ZIJ BROWSER HANDLERS --- */
const ZIJ_PRESET_DATES = {
  hadrian: [76, 1, 24, 6, "julian"],
  antoninus: [139, 5, 17, 12, "julian"],
  alfonso: [1252, 6, 1, 12, "julian"],
  ilkhani: [1272, 1, 1, 12, "julian"],
};

/* --- PRIMARY DIRECTIONS BROWSER PRESETS & HANDLERS --- */
const CROMWELL_BODIES_TEXT = [
  "Saturn = RA 192;04 Dec -2;00",
  "Jupiter = RA 106;23 Dec 22;24",
  "Mars = RA 9;59 Dec 3;09",
  "Sun = RA 41;26 Dec 16;05",
  "Venus = RA 57;26 Dec 20;41",
  "Mercury = RA 43;45 Dec 17;04",
  "Moon = RA 164;52 Dec 3;47",
].join("\n");

const DIR_PRESETS_JS = {
  cromwell_sun_jupiter: {
    label: "Partridge (1790, pp. 183, 185) — Cromwell: Sun to dexter square Jupiter in mundo (printed 4°54′)",
    ramc: "237;40", lat: 52 + 22 / 60, eps: "23.5", aya: 0, bodies: CROMWELL_BODIES_TEXT,
    sig: "Sun", prom: "Jupiter", aspect: "-90", system: "semi_arc", motion: "direct", ray: "in_mundo", key: "naibod",
    raptA: "Sun", raptB: "Mars", scanSigs: "ASC, MC",
  },
  cromwell_moon_mars: {
    label: "Partridge (1790, pp. 185–193) — Cromwell: Moon to square Mars in mundo, converse (printed 69°17′)",
    ramc: "237;40", lat: 52 + 22 / 60, eps: "23.5", aya: 0, bodies: CROMWELL_BODIES_TEXT,
    sig: "Moon", prom: "Mars", aspect: "90", system: "semi_arc", motion: "converse_true", ray: "in_mundo", key: "naibod",
    raptA: "Sun", raptB: "Mars", scanSigs: "Sun, Moon",
  },
  cromwell_mc_jupiter: {
    label: "Partridge (1790, pp. 185–193) — Cromwell: Midheaven to opposition Jupiter (printed 48°44′)",
    ramc: "237;40", lat: 52 + 22 / 60, eps: "23.5", aya: 0, bodies: CROMWELL_BODIES_TEXT,
    sig: "MC", prom: "Jupiter", aspect: "180", system: "semi_arc", motion: "direct", ray: "in_mundo", key: "naibod",
    raptA: "Sun", raptB: "Mars", scanSigs: "ASC, MC",
  },
  morin_louis14: {
    label: "Morin, Astrologia Gallica (1661, Book XXII, p. 555) — Louis XIV: Ascendant converse to corrected Moon square (Morin 8°57′)",
    ramc: "151;44", lat: 49.0, eps: "23;31,30", aya: 0,
    bodies: "Square Moon (printed) = RA 211;54 Dec -17;30\nSquare Moon (exact) = 5° Scorpio 42' lat -4;17",
    sig: "ASC", prom: "Square Moon (printed)", aspect: "0", system: "regiomontanus", motion: "converse_true", ray: "body_lat_zero_rays", key: "naibod",
    raptA: "Square Moon (printed)", raptB: "Square Moon (exact)", scanSigs: "ASC, MC",
  },
  balbillus_l71: {
    label: "Balbillus L −71 (Gansten 2012, GRBS 52, p. 600) — Saturn to Mars at Alexandria 31° N (rising times ~37°, semi-arc 45–47°)",
    ramc: "330;35", lat: 31.0, eps: "23;51,20", aya: 0,
    bodies: "Saturn = 4° Capricorn 00'\nMars = 14° Aquarius 00'",
    sig: "Saturn", prom: "Mars", aspect: "0", system: "cardinal", motion: "direct", ray: "ecliptic_zero", key: "ptolemy_equatorial",
    raptA: "Saturn", raptB: "Mars", scanSigs: "Saturn, ASC",
  },
};

/* --- v0.5 FIXED STARS & HELIACAL PHASES (sidera.phasis) --- */
const PHASIS_PRESETS_JS = {
  star: {
    regulus1530: { star: "Regulus", year: 1530 },
    spica_hipparchus: { star: "Spica", year: -128 },
    aldebaran137: { star: "Aldebaran", year: 137 },
  },
  heliacal: {
    // Censorinus, De die natali 21.10: the Sothic year began with Sirius's heliacal rising in AD 139
    sirius139: { star: "Sirius", year: 139, lat: 29.85, lon: 31.25, cal: "historical" },
    // Hesiod, Works and Days 383-384: Pleiades rising and setting as the farmer's calendar (Ascra, Boeotia)
    pleiades_hesiod: { star: "Alcyone", year: -700, lat: 38.35, lon: 23.1, cal: "julian" },
    // Hieronymus Wolf's Augsburg: Canopus never clears the horizon at 48 deg N
    canopus1558: { star: "Canopus", year: 1558, lat: 48.0 + 8.0 / 60.0, lon: 10.0 + 54.0 / 60.0, cal: "historical" },
  },
};

/* --- v0.5 COURT ASTROLOGY (sidera.courts) --- */
const COURTS_PRESETS_JS = {
  // Hieronymus Wolf's nativity, Augsburg 1558 Jan 1, 10:15 local mean time (a Saturday, hour of the Sun)
  wolf1558: { year: 1558, month: 1, day: 1, hour: 10.25, lat: 48.0 + 8.0 / 60.0, lon: 10.0 + 54.0 / 60.0, cal: "historical" },
  // Paris Seyrig gem, Hor. gr. 215.VI.23, Beirut: 1:46 a.m. local time
  seyrig215: { year: 215, month: 6, day: 23, hour: 1.0 + 46.0 / 60.0, lat: 33.0 + 40.0 / 60.0, lon: 35.5, cal: "historical" },
  // A Milanese court election at noon, 1490 May 1
  sforza1490: { year: 1490, month: 5, day: 1, hour: 12.0, lat: 45.4642, lon: 9.19, cal: "historical" },
};

/* --- v1.1 MANUSCRIPT TABLE FORENSICS LAB PRESETS --- */
const FORENSICS_PRESETS_JS = {
  almagest_declination: {
    label: "Almagest I.14 Declination Table with 2 Scribal Corruptions",
    mode: "declination",
    quantum: "1",
    argName: "longitude",
    entryName: "declination",
    note: "Ptolemy's Almagest obliquity (23;51,20) at 6° steps with two classic minuscule scribal slips injected at 30° (11;40 → 11;50, μ↔ν +10′) and 66° (21;40,58 → 21;20,58, μ↔κ −20′).",
    text: [
      "6, 2;25,22", "12, 4;49,25", "18, 7;10,46", "24, 9;28,05",
      "30, 11;50,00", "36, 13;45,07", "42, 15;42,04", "48, 17;29,27",
      "54, 19;05,54", "60, 20;30,09", "66, 21;20,58", "72, 22;37,17",
      "78, 23;18,11", "84, 23;43,01", "90, 23;51,20",
    ].join("\n"),
  },
  babylonian_zigzag: {
    label: "Babylonian System B Daylight/Lunar Zigzag Fragment",
    mode: "zigzag",
    quantum: "1",
    argName: "step",
    entryName: "lunar_velocity_deg_per_day",
    note: "Babylonian System B lunar velocity zigzag (ACT Col. F: m = 11;05,05, M = 15;16,05, d = 0;36,00, exact period P = 251/18 = 13;56,40) with one cuneiform 10-wedge slip injected at row 8 (13;00,10 → 12;50,10, −10′).",
    text: [
      "1, 13;20,00", "2, 13;56,00", "3, 14;32,00", "4, 15;08,00",
      "5, 14;48,10", "6, 14;12,10", "7, 13;36,10", "8, 12;50,10",
      "9, 12;24,10", "10, 11;48,10", "11, 11;12,10", "12, 11;34,00",
      "13, 12;10,00", "14, 12;46,00", "15, 13;22,00", "16, 13;58,00",
      "17, 14;34,00", "18, 15;10,00",
    ].join("\n"),
  },
  paradosis_equation: {
    label: "Displaced Paradosis Equation Fragment",
    mode: "equation",
    quantum: "1",
    argName: "anomaly",
    entryName: "displaced_solar_equation",
    note: "Byzantine Paradosis / Zīj-i Ilkhānī positive-displaced solar equation (max 2;00,30, displacement +2;01,00) at 20° steps with one scribal slip injected at 140° (0;41,27 → 0;51,27, +10′).",
    text: [
      "20, 1;21,07", "40, 0;45,36", "60, 0;18,30", "80, 0;03,08",
      "100, 0;01,41", "120, 0;14,51", "140, 0;51,27", "160, 1;18,24",
      "180, 2;01,00", "200, 2;43,36", "220, 3;20,33", "240, 3;47,09",
      "260, 4;00,19", "280, 3;58,52", "300, 3;43,30", "320, 3;16,24",
      "340, 2;40,53",
    ].join("\n"),
  },
};

/* --- v1.1 DE SPHAERA, NOTEWORTHY CITIES & BABYLONIAN ZODIAC PRESETS --- */
const SPHAERA_PRESETS_JS = {
  clime: {
    rhodes: { lat: "36", hours: "", eps: "23;51,20", alt: "54", gnomon: "60" },
    alexandria: { lat: "31", hours: "", eps: "23;51,20", alt: "59", gnomon: "60" },
    rome: { lat: "41.6667", hours: "", eps: "23.56", alt: "45", gnomon: "12" },
    wittenberg: { lat: "51.9", hours: "", eps: "23.56", alt: "38.1", gnomon: "12" },
  },
  cities: {
    alex_babylon: { a: "Alexandria", b: "Babylon", mode: "historical" },
    toledo_venice: { a: "Toledo", b: "Venice", mode: "historical" },
    toledo_wittenberg: { a: "Toledo", b: "Wittenberg", mode: "historical" },
    alex_rome: { a: "Alexandria", b: "Rome", mode: "historical" },
  },
  babylonian: {
    solar_a: { model: "solar_column_b", start: "10", steps: "12" },
    lunar_b: { model: "lunar_b_velocity", start: "13;20", steps: "14" },
    anaph_bab: { scheme: "babylon_system_a", sun: "15° Aries", hrs: "4" },
    anaph_alex: { scheme: "alexandria_system_a", sun: "15° Aries", hrs: "4" },
    dod_x13: { base: "15° Taurus", target: "15° Scorpio", orb: "2" },
  },
  astrolabe: {
    alexandria: { lat: "31", eps: "23.5", label: "Alexandria (31° N, Clime III)" },
    rhodes: { lat: "36", eps: "23.5", label: "Rhodes (36° N, Clime IV)" },
    bologna: { lat: "44.5", eps: "23.5", label: "Bologna (44.5° N)" },
    louvain: { lat: "50.9", eps: "23.5", label: "Louvain (50.9° N, Mercator)" },
  },
};

/* --- v1.2 MAGINI (1607) & ALCHEMEAST IATRO PRESETS --- */
const IATRO_PRESETS_JS = {
  magini: {
    perigee_1607: { year: 1606, month: 1, day: 1, hour: 11.244, cal: "gregorian", label: "Magini 1607 f. 34v · Perigee Fast Moon (1 Jan 1606)" },
    apogee_1607: { year: 1553, month: 5, day: 10, hour: 19.3873, cal: "julian", label: "Magini 1607 f. 34r · Campionibus Apogee Slow Moon (10 May 1553)" },
  },
  mizan: {
    dhahab: { word: "ذهب", hot: "4", cold: "1", lon: "15° Leo", label: "Gold (dhahab)" },
    fidda: { word: "فضة", hot: "1", cold: "2", lon: "15° Cancer", label: "Silver (fiḍḍa)" },
    hadid: { word: "حديد", hot: "8", cold: "1", lon: "15° Aries", label: "Iron (ḥadīd)" },
    rasas: { word: "رصاص", hot: "1", cold: "8", lon: "15° Capricorn", label: "Lead (raṣāṣ)" },
  },
};

/* --- v1.3 GALILEO 1610 MEDICEAN STARS, BRUNO DE IMMENSO, TUSI COUPLE & REVOLUTIONS PRESETS --- */
const MEDICEAN_PRESETS_JS = {
  padua_stack: { mode: "stack", year: 1610, month: 1, day: 7, hour: 17, label: "Galileo's Padua Log: 7–15 Jan 1610 (8 nights)" },
  jan7_1610:   { mode: "single", year: 1610, month: 1, day: 7, hour: 17, label: "7 Jan 1610 17h UT · First Discovery (2E, 1W)" },
  jan13_1610:  { mode: "single", year: 1610, month: 1, day: 13, hour: 18, label: "13 Jan 1610 18h UT · First All-Four Sighting (1E, 3W)" },
  jan15_1610:  { mode: "single", year: 1610, month: 1, day: 15, hour: 19, label: "15 Jan 1610 19h UT · Four All West (0E, 4W)" },
};

const REV_PRESETS_JS = {
  alfonsine_10y: { ramc: "82;10", years: 10, retRamc: "235;20", canon: "alfonsine_1483", lat: "48", lon: "15° Scorpio", age: "28.5", sect: "diurnal" },
  tajika_10y:    { ramc: "82;10", years: 10, retRamc: "293;40", canon: "suryasiddhanta_tajika", lat: "23.18", lon: "15° Aries", age: "34.25", sect: "nocturnal_deferred_nodes" },
  battani_25y:   { ramc: "120;00", years: 25, retRamc: "125;00", canon: "al_battani", lat: "35.95", lon: "1° Aquarius", age: "42.0", sect: "nocturnal_embedded_nodes" },
};
