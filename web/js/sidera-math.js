/* Sidera web workbench — sidera-math.js
 * Pure, deterministic kernels mirrored from the Python package (src/sidera/*):
 * sexagesimal and longitude parsing, spherical astronomy, abjad and Greek/Latin numerals,
 * eras and calendars, the Almagest, bounds, historical houses, zij solar models,
 * primary directions, fixed stars and heliacal phases (phasis), and court astrology (courts).
 * No DOM access, no network. Classic script: load order math -> svg -> presets -> app.
 */
const SIGNS = ["Aries","Taurus","Gemini","Cancer","Leo","Virgo","Libra","Scorpio","Sagittarius","Capricorn","Aquarius","Pisces"];
const SIGNS_SHORT = ["Ari","Tau","Gem","Cnc","Leo","Vir","Lib","Sco","Sgr","Cap","Aqr","Psc"];
const MONTHS_SHORT = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"];
const TRIPLICITIES = ["Fire","Earth","Air","Water"];
const SIGN_MAP = {"♈":0,"♉":1,"♊":2,"♋":3,"♌":4,"♍":5,"♎":6,"♏":7,"♐":8,"♑":9,"♒":10,"♓":11};
SIGNS.forEach((s,i)=>{ SIGN_MAP[s.toLowerCase()]=i; SIGN_MAP[SIGNS_SHORT[i].toLowerCase()]=i; });
Object.assign(SIGN_MAP, {can:3,cnc:3,scp:7,sag:8,sgr:8,cap:9,aqu:10,aqr:10,pis:11,psc:11});

const CLIMES = [
  ["Equator (Middle of the Earth)", 0.00],
  ["Clime I (Meroe, 13h)", 16.45],
  ["Mecca", 21.42],
  ["Ujjain / Arin", 23.18],
  ["Clime II (Syene, 13.5h)", 23.85],
  ["Cairo / Fustat", 30.04],
  ["Clime III (Alexandria, 14h)", 30.37],
  ["Jerusalem", 31.78],
  ["Kufa / Babylon", 32.03],
  ["Baghdad", 33.31],
  ["Damascus", 33.51],
  ["Raqqa (al-Battānī)", 35.95],
  ["Clime IV (Middle of 4th Clime, 14.5h)", 36.00],
  ["Nishapur / Balkh", 36.45],
  ["Cordoba", 37.88],
  ["Toledo", 39.86],
  ["Clime V (Rome, 15h)", 40.93],
  ["Constantinople", 41.01],
  ["Clime VI (Florence/Venice, 15.5h)", 45.02],
  ["Clime VII (Paris, 16h)", 48.53]
];

const norm360 = d => { const r = ((d % 360) + 360) % 360; return r >= 360 ? 0 : r; };
const signedDiff = (a, b) => { let d = ((a - b + 180) % 360 + 360) % 360 - 180; return d === -180 ? 180 : d; };
const rad = d => d * Math.PI / 180;
const deg = r => r * 180 / Math.PI;

function escHtml(val) {
  return String(val ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function parseStrictInt(raw, label, min=null, max=null) {
  const s = String(raw ?? "").trim();
  if (!/^-?\d+$/.test(s)) throw new Error(`${label} must be an integer (got "${s}").`);
  const n = Number(s);
  if (!Number.isSafeInteger(n)) throw new Error(`${label} out of integer range.`);
  if (min !== null && n < min) throw new Error(`${label} must be ≥ ${min} (got ${n}).`);
  if (max !== null && n > max) throw new Error(`${label} must be ≤ ${max} (got ${n}).`);
  return n;
}

function parseStrictFloat(raw, label, min=null, max=null, inclusiveMin=true, inclusiveMax=true) {
  const s = String(raw ?? "").trim();
  if (!s) throw new Error(`${label} cannot be empty.`);
  const n = Number(s);
  if (!Number.isFinite(n)) throw new Error(`${label} must be a finite number (got "${s}").`);
  if (min !== null && (inclusiveMin ? n < min : n <= min)) {
    throw new Error(`${label} must be ${inclusiveMin ? "≥" : ">"} ${min} (got ${n}).`);
  }
  if (max !== null && (inclusiveMax ? n > max : n >= max)) {
    throw new Error(`${label} must be ${inclusiveMax ? "≤" : "<"} ${max} (got ${n}).`);
  }
  return n;
}

function ordinal(n) {
  const a = Math.abs(n) % 100;
  if (a >= 11 && a <= 13) return `${n}th`;
  const r = a % 10;
  return `${n}${r === 1 ? "st" : r === 2 ? "nd" : r === 3 ? "rd" : "th"}`;
}

function daysInCalendarMonth(year, month, cal) {
  if (month < 1 || month > 12) return 0;
  if (month === 2) {
    const useGreg = cal === "gregorian" || (cal === "historical" && year > 1582);
    const isLeap = useGreg ? (year % 4 === 0 && (year % 100 !== 0 || year % 400 === 0)) : (((year % 4) + 4) % 4 === 0);
    return isLeap ? 29 : 28;
  }
  return [0,31,28,31,30,31,30,31,31,30,31,30,31][month];
}

function validateCalendarDate(year, month, day, cal) {
  if (cal !== "historical" && cal !== "julian" && cal !== "gregorian") {
    throw new Error(`Unknown calendar mode "${cal}".`);
  }
  if (month < 1 || month > 12) throw new Error(`Month must be 1–12 (got ${month}).`);
  const maxD = daysInCalendarMonth(year, month, cal);
  if (day < 1 || day > maxD) throw new Error(`Day must be 1–${maxD} for ${year}-${String(month).padStart(2,"0")} (${cal}), got ${day}.`);
  if (cal === "historical" && year === 1582 && month === 10 && day >= 5 && day <= 14) {
    throw new Error(`1582-10-${String(day).padStart(2,"0")} does not exist in the historical calendar.`);
  }
}

function circularMedianDeg(angles) {
  if (!angles.length) return 0;
  if (angles.length === 1) return signedDiff(angles[0], 0);
  const linMed = arr => {
    const s = [...arr].sort((a, b) => a - b);
    const m = Math.floor(s.length / 2);
    return s.length % 2 === 1 ? s[m] : 0.5 * (s[m - 1] + s[m]);
  };
  let c = 0, s = 0;
  for (const a of angles) { c += Math.cos(rad(a)); s += Math.sin(rad(a)); }
  const anchors = [...angles];
  if (Math.hypot(c, s) > 1e-12) anchors.push(deg(Math.atan2(s, c)));
  let bestM = 0, bestLoss = Infinity, bestAbs = Infinity;
  for (const anchor of anchors) {
    const unwrapped = angles.map(a => signedDiff(a, anchor));
    const cand = signedDiff(anchor + linMed(unwrapped), 0);
    const loss = Math.round(angles.reduce((acc, a) => acc + Math.abs(signedDiff(a, cand)), 0) * 1e10) / 1e10;
    const absC = Math.abs(cand);
    if (loss < bestLoss || (loss === bestLoss && absC < bestAbs)) {
      bestLoss = loss; bestAbs = absC; bestM = cand;
    }
  }
  return bestM;
}

function fmtLon(lon) {
  let l = norm360(lon);
  let idx = Math.floor(l / 30);
  let rem = l - idx * 30;
  let totMin = Math.round(rem * 60);
  if (totMin >= 1800) { totMin -= 1800; idx = (idx + 1) % 12; }
  let d = Math.floor(totMin / 60), m = totMin % 60;
  return `${String(d).padStart(2,'0')}°${String(m).padStart(2,'0')}′ ${SIGNS[idx]}`;
}

function parseLon(text) {
  const s = text.trim().replace(/[\uFE0E\uFE0F]/g, "");
  if (/^-?\d+(\.\d+)?$/.test(s)) return norm360(parseFloat(s));
  const rawTokens = s.match(/[A-Za-z]+|[♈♉♊♋♌♍♎♏♐♑♒♓]|\d+(?:\.\d+)?/g);
  if (!rawTokens) throw new Error(`Unrecognized longitude: "${text}"`);
  const unitSet = new Set(["d","m","s","deg","min","sec"]);
  const cleaned = rawTokens.filter(t => {
    const low = t.toLowerCase();
    return !(unitSet.has(low) && !(low in SIGN_MAP));
  });
  const signPos = [];
  cleaned.forEach((t, i) => { if (t.toLowerCase() in SIGN_MAP) signPos.push(i); });
  if (signPos.length !== 1) throw new Error(`Expected exactly one zodiac sign in "${text}"`);
  const sIdx = SIGN_MAP[cleaned[signPos[0]].toLowerCase()];
  const nums = cleaned.filter((_, i) => i !== signPos[0]).map(Number);
  if (nums.length < 1 || nums.length > 3 || nums.some(isNaN)) throw new Error(`Expected 1–3 numbers (deg [min [sec]]) in "${text}"`);
  const [d, mi=0, sc=0] = nums;
  if (d < 0 || d >= 30.000001 || mi < 0 || mi >= 60.000001 || sc < 0 || sc >= 60.000001) {
    throw new Error(`Out-of-bounds degree/minute in "${text}"`);
  }
  return norm360(sIdx * 30 + d + mi / 60 + sc / 3600);
}

function raOf(lam, eps) {
  const l = rad(norm360(lam)), e = rad(eps);
  return norm360(deg(Math.atan2(Math.sin(l)*Math.cos(e), Math.cos(l))));
}
function decOf(lam, eps) {
  return deg(Math.asin(Math.sin(rad(norm360(lam)))*Math.sin(rad(eps))));
}
function oaOf(lam, lat, eps) {
  const ra = raOf(lam, eps), dec = rad(decOf(lam, eps));
  const x = Math.tan(rad(lat))*Math.tan(dec);
  if (Math.abs(x) >= 1) throw new Error("Circumpolar point");
  return norm360(ra - deg(Math.asin(x)));
}
function mcFromRamc(ramc, eps) {
  const r = rad(norm360(ramc)), e = rad(eps);
  return norm360(deg(Math.atan2(Math.sin(r), Math.cos(r)*Math.cos(e))));
}
function ascFromRamc(ramc, lat, eps) {
  const r = rad(norm360(ramc)), e = rad(eps), p = rad(lat);
  return norm360(deg(Math.atan2(Math.cos(r), -(Math.sin(r)*Math.cos(e) + Math.tan(p)*Math.sin(e)))));
}
function ascFromOa(oa, lat, eps) { return ascFromRamc(norm360(oa - 90), lat, eps); }

function solveLat(asc, mc, eps) {
  const ramc = raOf(mc, eps);
  const oaReq = norm360(ramc + 90);
  const raAsc = raOf(asc, eps);
  const decAsc = decOf(asc, eps);
  const ad = signedDiff(raAsc, oaReq);
  if (Math.abs(ad) >= 89.5) return { feasible: false, lat: null, ramc, note: `Geometrically impossible pair (implied AD = ${ad.toFixed(2)}°).` };
  const tanDec = Math.tan(rad(decAsc));
  if (Math.abs(tanDec) < 1e-4) {
    return Math.abs(ad) < 1.5
      ? { feasible: true, lat: null, ramc, note: "Equinoctial Ascendant (δ ≈ 0°); latitude mathematically indeterminate." }
      : { feasible: false, lat: null, ramc, note: `Equinoctial Ascendant mismatch (${ad.toFixed(2)}°).` };
  }
  const phi = deg(Math.atan(Math.sin(rad(ad)) / tanDec));
  const check = ascFromRamc(ramc, phi, eps);
  const err = Math.abs(signedDiff(check, asc));
  if (Math.abs(phi) > 66.5 || err > 0.5) return { feasible: false, lat: phi, ramc, note: `Outside classical climes or hemisphere mismatch (φ = ${phi.toFixed(2)}°, err ${err.toFixed(2)}°).` };
  return { feasible: true, lat: phi, ramc, note: `Exact spherical fit at ${Math.abs(phi).toFixed(2)}° ${phi>=0?'N':'S'} (ε = ${eps.toFixed(2)}°).` };
}

/* --- ABJAD ENGINE --- */
const ABJ_U = {0:["٠","ṣifr"],1:["ا","alif"],2:["ب","bāʾ"],3:["ج","jīm"],4:["د","dāl"],5:["ه","hāʾ"],6:["و","wāw"],7:["ز","zāy"],8:["ح","ḥāʾ"],9:["ط","ṭāʾ"]};
const ABJ_T = {10:["ي","yāʾ"],20:["ك","kāf"],30:["ل","lām"],40:["م","mīm"],50:["ن","nūn"]};
const CONFUSIONS = [
  [3,8,"rasm","ج (3) ↔ ح (8): identical undotted skeleton (1 dot vs. 0 dots)"],
  [10,50,"rasm","ي (10) ↔ ن (50): identical initial/medial tooth (2 dots below vs. 1 above)"],
  [2,10,"rasm","ب (2) ↔ ي (10): identical initial/medial tooth (1 dot below vs. 2 below)"],
  [2,50,"rasm","ب (2) ↔ ن (50): identical single-tooth skeleton (1 dot below vs. 1 above)"],
  [4,7,"cursive","د (4) ↔ ز (7): short curved stroke confusion in cursive tables"],
  [6,7,"cursive","و (6) ↔ ز (7): closed vs. open short descending stroke"],
  [4,6,"cursive","د (4) ↔ و (6): short rounded stroke confusion"],
  [1,7,"cursive","ا (1) ↔ ز (7): short upright vs. slanted stroke"],
  [20,30,"cursive","ك (20) ↔ ل (30): tall vertical initial stroke in rapid hand"],
  [1,30,"cursive","ا (1) ↔ ل (30): vertical stroke with abbreviated ligature foot"],
  [5,40,"cursive","ه (5) ↔ م (40): small closed loop in astronomical tables"],
  [0,5,"cursive","ṣifr (0) ↔ ه (5): small open/dotted circle vs. final hāʾ"],
  [10,20,"tens_or_verbal","10 ↔ 20 (يز/كز or ١x/٢x): tens-digit slip in Hindu-Arabic digits, verbal numerals, or carry"],
  [20,40,"tens_or_verbal","20 ↔ 40: tens-digit slip"],
  [10,30,"tens_or_verbal","10 ↔ 30: tens-digit slip"]
];

function toAbjad(v) {
  if (!Number.isInteger(v) || v < 0 || v > 59) throw new Error(`Abjad value must be an integer 0–59 (got ${v}).`);
  if (v < 10) return ABJ_U[v];
  const t = Math.floor(v/10)*10, u = v%10;
  if (u === 0) return ABJ_T[t];
  return [ABJ_T[t][0] + ABJ_U[u][0], `${ABJ_T[t][1]}-${ABJ_U[u][1]}`];
}

function abjadNeighbors(val, maxVal=59) {
  const rank = {rasm:0, cursive:1, tens_or_verbal:2};
  const seen = new Map();
  const [origAr] = toAbjad(val);
  const tens = Math.floor(val/10)*10, units = val%10;
  function add(cand, cls, reason) {
    if (cand === val || cand < 0 || cand > maxVal) return;
    const prev = seen.get(cand);
    if (!prev || rank[cls] < rank[prev.cls]) {
      seen.set(cand, { orig:val, cand, origAr, candAr: toAbjad(cand)[0], cls, reason });
    }
  }
  for (const [a,b,cls,r] of CONFUSIONS) {
    if (val === a) add(b, cls, r); else if (val === b) add(a, cls, r);
  }
  if (units > 0) {
    for (const [a,b,cls,r] of CONFUSIONS) {
      if (a < 10 && b < 10) {
        if (units === a) add(tens+b, cls, "units digit: "+r);
        else if (units === b) add(tens+a, cls, "units digit: "+r);
      }
    }
    if (tens > 0) add(units, "cursive", `omitted tens letter ${ABJ_T[tens][0]} (${tens})`);
  }
  if (tens >= 10) {
    for (const [a,b,cls,r] of CONFUSIONS) {
      if (a >= 10 && b >= 10) {
        if (tens === a) add(b+units, cls, "tens digit: "+r);
        else if (tens === b) add(a+units, cls, "tens digit: "+r);
      }
    }
  } else if (val > 0 && val < 10) {
    add(10+val, "tens_or_verbal", `added tens digit 10 (${val} → ${10+val})`);
    add(20+val, "tens_or_verbal", `added tens digit 20 (${val} → ${20+val})`);
  }
  return [...seen.values()].sort((x,y) => rank[x.cls]-rank[y.cls] || Math.abs(x.cand-val)-Math.abs(y.cand-val));
}

/* --- TAB 4: MEEUS VS LINEAR 122-ROW COMPARATOR --- */
function meeusJS(jd) {
  const t = (jd - 2451545.0) / 36525.0;
  const j = norm360(34.351519 + 3036.3027748*t + 0.00022330*t*t + 0.000000037*t*t*t);
  const s = norm360(50.077444 + 1223.5110686*t + 0.00051908*t*t - 0.000000030*t*t*t);
  return [j, s];
}

function jdToCal(jd, calendar="historical") {
  const j = jd + 0.5;
  const Z = Math.floor(j);
  const F = j - Z;
  const forceJul = (calendar === false || calendar === "julian");
  const forceGreg = (calendar === "gregorian");
  const useGreg = forceGreg || (!forceJul && Z >= 2299161);
  let A = Z;
  if (useGreg) {
    const alpha = Math.floor((Z - 1867216.25) / 36524.25);
    A = Z + 1 + alpha - Math.floor(alpha / 4);
  }
  const B = A + 1524;
  const C = Math.floor((B - 122.1) / 365.25);
  const D = Math.floor(365.25 * C);
  const E = Math.floor((B - D) / 30.6001);
  const day = B - D - Math.floor(30.6001 * E);
  const hour = F * 24.0;
  const month = E < 14 ? E - 1 : E - 13;
  const year = month > 2 ? C - 4716 : C - 4715;
  const yrLabel = year <= 0 ? `${1 - year} BC` : `AD ${year}`;
  const str = `${String(day).padStart(2,'0')} ${MONTHS_SHORT[month-1]} ${yrLabel}`;
  return { year, month, day, hour, str };
}

let CONJ_DATA = [];
function computeConjComparison() {
  const P = (2531641.053 - 1653973.471) / 121.0;
  const A = 242.9754326;
  const out = [];
  let prevTripM = null;
  for (let k = 1; k <= 122; k++) {
    const jdLin = 2415585.836 + (k - 106) * P;
    const lonLin = norm360(285.2043109 + (k - 106) * A);
    let a = jdLin - 40, b = jdLin + 40;
    const f = t => { const [j,s] = meeusJS(t); return signedDiff(j, s); };
    for (let it=0; it<50; it++) { const m = 0.5*(a+b); if (f(a)*f(m) <= 0) b=m; else a=m; }
    const jdM = 0.5*(a+b);
    const lonM = meeusJS(jdM)[0];
    const sL = Math.floor(lonLin/30), sM = Math.floor(lonM/30);
    const tripL = TRIPLICITIES[sL%4], tripM = TRIPLICITIES[sM%4];
    const isShiftM = prevTripM !== null && tripM !== prevTripM;
    prevTripM = tripM;
    out.push({
      k, jdLin, lonLin, sL, tripL, calLin: jdToCal(jdLin),
      jdM, lonM, sM, tripM, calM: jdToCal(jdM), isShiftM,
      dDays: jdLin - jdM, dDeg: signedDiff(lonLin, lonM),
      same: sL === sM
    });
  }
  CONJ_DATA = out;
}

/* --- TAB 5: ERAS, PTOLEMY ALMAGEST (AD 150), BOUNDS & GREEK/LATIN PALEOGRAPHY --- */
const JD_NABONASSAR_NOON = 1448638.0;
const JD_UT_NABONASSAR_EPOCH = JD_NABONASSAR_NOON - 30.0 / 360.0;
const JD_PHILIP_NOON = 1603398.0;
const JD_YAZDIJIRD_MIDNIGHT = 1952062.5;
const EGYPTIAN_MONTHS = ["Thoth","Phaophi","Athyr","Choiak","Tybi","Mechir","Phamenoth","Pharmouthi","Pachon","Payni","Epiphi","Mesore","Epagomenal"];
const PERSIAN_MONTHS = ["Farwardin","Ardibihisht","Khurdad","Tir","Murdad","Shahrivar","Mihr","Aban","Adhar","Day","Bahman","Isfandarmudh","Epagomenal"];

function sexag(d, m=0, s=0, t=0, u=0, v=0) {
  return d + m/60 + s/3600 + t/216000 + u/12960000 + v/777600000;
}

function julianToJd(year, month, day, hour=0) {
  let y = year, m = month;
  if (m <= 2) { y -= 1; m += 12; }
  return Math.floor(365.25*(y+4716)) + Math.floor(30.6001*(m+1)) + (day + hour/24.0) - 1524.5;
}
function gregorianToJd(year, month, day, hour=0) {
  let y = year, m = month;
  if (m <= 2) { y -= 1; m += 12; }
  const a = Math.floor(y / 100);
  const b = 2 - a + Math.floor(a / 4);
  return Math.floor(365.25*(y+4716)) + Math.floor(30.6001*(m+1)) + (day + hour/24.0) + b - 1524.5;
}
function historicalToJd(year, month, day, hour=0) {
  if (year === 1582 && month === 10 && day >= 5 && day <= 14) {
    throw new Error(`1582-10-${String(day).padStart(2,"0")} does not exist in the historical calendar.`);
  }
  const before = (year < 1582) || (year === 1582 && (month < 10 || (month === 10 && day < 15)));
  return before ? julianToJd(year, month, day, hour) : gregorianToJd(year, month, day, hour);
}

function jdToVagueEra(jd, epochMidnight, eraName, months) {
  const dInt = Math.floor(jd - epochMidnight);
  const yIdx = Math.floor(dInt / 365);
  const rem = dInt - yIdx * 365;
  const mIdx = Math.min(Math.floor(rem / 30), 12);
  const day = (rem - mIdx * 30) + 1;
  return `${eraName} ${yIdx + 1}, ${months[mIdx]} ${day}`;
}

function jdToAlexandrian(jd) {
  const cal = jdToCal(jd, "julian");
  let jy = cal.year;
  function thoth1(y) { return julianToJd(y, 8, (((y % 4) + 4) % 4 === 3) ? 30 : 29, 0); }
  let t1 = thoth1(jy);
  if (jd < t1) { jy -= 1; t1 = thoth1(jy); }
  const dOff = Math.floor(jd - t1);
  const mIdx = Math.min(Math.floor(dOff / 30), 12);
  const day = (dOff - mIdx * 30) + 1;
  return `Alexandrian ${EGYPTIAN_MONTHS[mIdx]} ${day} (Diocletian ${jy - 283})`;
}

function eraToJd(era, year, month, day, hour=0, lonDeg=0) {
  const key = String(era || "").toLowerCase();
  if (key === "julian") return julianToJd(year, month, day, hour);
  if (key === "gregorian") return gregorianToJd(year, month, day, hour);
  if (key === "historical") return historicalToJd(year, month, day, hour);
  if (key === "nabonassar" || key === "philip" || key === "yazdijird") {
    if (month < 1 || month > 13) throw new Error(`Month must be 1..13, got ${month}`);
    const maxD = month === 13 ? 5 : 30;
    if (day < 1 || day > maxD) throw new Error(`Day must be 1..${maxD} for month ${month}, got ${day}`);
    const days = (year - 1) * 365 + (month - 1) * 30 + (day - 1);
    if (key === "nabonassar") return JD_NABONASSAR_NOON + days + hour / 24.0 - lonDeg / 360.0;
    if (key === "philip") return JD_PHILIP_NOON + days + hour / 24.0 - lonDeg / 360.0;
    return JD_YAZDIJIRD_MIDNIGHT + days + hour / 24.0;
  }
  if (key === "alexandrian" || key === "diocletian") {
    if (month < 1 || month > 13) throw new Error(`Month must be 1..13, got ${month}`);
    const isLeap = (((year % 4) + 4) % 4) === 3;
    const maxD = month === 13 ? (isLeap ? 6 : 5) : 30;
    if (day < 1 || day > maxD) throw new Error(`Day must be 1..${maxD} for Alexandrian year ${year} month ${month}, got ${day}`);
    const jy = year + 283;
    const thoth1 = julianToJd(jy, 8, ((((jy % 4) + 4) % 4) === 3) ? 30 : 29, 0);
    return thoth1 + (month - 1) * 30 + (day - 1) + hour / 24.0;
  }
  throw new Error(`Unknown era "${era}".`);
}

const ALM_RATE_SUN = sexag(0,59,8,17,13,12) + 31.0 / Math.pow(60, 6);
const ALM_RATE_MOON_LON = sexag(13,10,34,58,33,30) + 30.0 / Math.pow(60, 6);
const ALM_RATE_MOON_ANOM = sexag(13,3,53,56,17,51) + 59.0 / Math.pow(60, 6);
const ALM_PREC = 1.0 / 36500.0;
const ALM_PLANETS = {
  Saturn:  { lon0: sexag(296,43), anom0: sexag(34,2),   apogee0: sexag(224,10), rLon: sexag(0,2,0,33,31,28)+51/Math.pow(60,6),  rAnom: sexag(0,57,7,43,41,43)+40/Math.pow(60,6), e: sexag(3,25), r: sexag(6,30) },
  Jupiter: { lon0: sexag(184,41), anom0: sexag(146,4),  apogee0: sexag(152,9),  rLon: sexag(0,4,59,14,26,46)+31/Math.pow(60,6), rAnom: sexag(0,54,9,2,46,26),                    e: sexag(2,45), r: sexag(11,30) },
  Mars:    { lon0: sexag(3,32),   anom0: sexag(327,13), apogee0: sexag(106,40), rLon: sexag(0,31,26,36,53,51)+33/Math.pow(60,6),rAnom: sexag(0,27,41,40,19,20)+58/Math.pow(60,6),e: sexag(6,0),  r: sexag(39,30) },
  Venus:   { lon0: sexag(330,45), anom0: sexag(71,7),   apogee0: sexag(46,10),  rLon: ALM_RATE_SUN,                              rAnom: sexag(0,36,59,25,53,11)+28/Math.pow(60,6),e: sexag(1,15), r: sexag(43,10) },
  Mercury: { lon0: sexag(330,45), anom0: sexag(21,55),  apogee0: sexag(181,10), rLon: ALM_RATE_SUN,                              rAnom: sexag(3,6,24,6,59,35)+50/Math.pow(60,6),  e: sexag(3,0),  r: sexag(22,30) },
};

function almagestAllPlanets(jdUt) {
  const t = jdUt - JD_UT_NABONASSAR_EPOCH;
  const out = {};
  // Sun
  const sunMean = norm360(sexag(330,45) + ALM_RATE_SUN * t);
  const sunAp = sexag(65,30);
  const sk = norm360(sunMean - sunAp);
  const skr = rad(sk);
  const sTk = deg(Math.atan2(60*Math.sin(skr), 2.5 + 60*Math.cos(skr)));
  out.Sun = { lon: norm360(sunAp + sTk), meanLon: sunMean, eqCtr: signedDiff(sTk, sk), eqAnom: 0 };

  // Moon (Almagest Book V prosneusis)
  const mLon = norm360(sexag(41,22) + ALM_RATE_MOON_LON * t);
  const mAnom = norm360(sexag(268,49) + ALM_RATE_MOON_ANOM * t);
  const d2 = rad(2 * (mLon - sunMean));
  const eM = sexag(10,19), rM = sexag(49,41), epM = sexag(5,15);
  const rho = eM * Math.cos(d2) + Math.sqrt(rM*rM - Math.pow(eM*Math.sin(d2), 2));
  const c3 = deg(Math.atan2(eM*Math.sin(d2), rho + eM*Math.cos(d2)));
  const aTrue = rad(norm360(mAnom + c3));
  const eqA = deg(Math.atan2(-epM*Math.sin(aTrue), rho + epM*Math.cos(aTrue)));
  out.Moon = { lon: norm360(mLon + eqA), meanLon: mLon, eqCtr: c3, eqAnom: eqA };

  // Five planets
  for (const name of ["Mercury","Venus","Mars","Jupiter","Saturn"]) {
    const p = ALM_PLANETS[name];
    const ap = norm360(p.apogee0 + ALM_PREC * t);
    const ml = norm360(p.lon0 + p.rLon * t);
    const ma = norm360(p.anom0 + p.rAnom * t);
    const kb = norm360(ml - ap);
    const kr = rad(kb);
    let cx, cy;
    if (name === "Mercury") {
      const mx = 6 + p.e * Math.cos(kr), my = -p.e * Math.sin(kr);
      const dx = p.e - mx, dy = -my;
      const b = 2*(dx*Math.cos(kr) + dy*Math.sin(kr));
      const c = dx*dx + dy*dy - 3600;
      const rq = (-b + Math.sqrt(Math.max(0, b*b - 4*c))) / 2;
      cx = p.e + rq * Math.cos(kr); cy = rq * Math.sin(kr);
    } else {
      const b = 2 * p.e * Math.cos(kr);
      const c = p.e * p.e - 3600;
      const rq = (-b + Math.sqrt(Math.max(0, b*b - 4*c))) / 2;
      cx = 2 * p.e + rq * Math.cos(kr); cy = rq * Math.sin(kr);
    }
    const kt = deg(Math.atan2(cy, cx));
    const pa = rad(kb + ma);
    const ta = deg(Math.atan2(cy + p.r*Math.sin(pa), cx + p.r*Math.cos(pa)));
    out[name] = { lon: norm360(ap + ta), meanLon: ml, eqCtr: signedDiff(kt, kb), eqAnom: signedDiff(ta, kt) };
  }
  return out;
}

const EGYPTIAN_BOUNDS_JS = [
  [[6,"Jupiter"],[12,"Venus"],[20,"Mercury"],[25,"Mars"],[30,"Saturn"]],
  [[8,"Venus"],[14,"Mercury"],[22,"Jupiter"],[27,"Saturn"],[30,"Mars"]],
  [[6,"Mercury"],[12,"Jupiter"],[17,"Venus"],[24,"Mars"],[30,"Saturn"]],
  [[7,"Mars"],[13,"Venus"],[19,"Mercury"],[26,"Jupiter"],[30,"Saturn"]],
  [[6,"Jupiter"],[11,"Venus"],[18,"Saturn"],[24,"Mercury"],[30,"Mars"]],
  [[7,"Mercury"],[17,"Venus"],[21,"Jupiter"],[28,"Mars"],[30,"Saturn"]],
  [[6,"Saturn"],[14,"Mercury"],[21,"Jupiter"],[28,"Venus"],[30,"Mars"]],
  [[7,"Mars"],[11,"Venus"],[19,"Mercury"],[24,"Jupiter"],[30,"Saturn"]],
  [[12,"Jupiter"],[17,"Venus"],[21,"Mercury"],[26,"Saturn"],[30,"Mars"]],
  [[7,"Mercury"],[14,"Jupiter"],[22,"Venus"],[26,"Saturn"],[30,"Mars"]],
  [[7,"Mercury"],[13,"Venus"],[20,"Jupiter"],[25,"Mars"],[30,"Saturn"]],
  [[12,"Venus"],[16,"Jupiter"],[19,"Mercury"],[28,"Mars"],[30,"Saturn"]],
];
const PTOLEMAIC_BOUNDS_JS = [
  [[6,"Jupiter"],[14,"Venus"],[21,"Mercury"],[26,"Mars"],[30,"Saturn"]],
  [[8,"Venus"],[15,"Mercury"],[22,"Jupiter"],[26,"Saturn"],[30,"Mars"]],
  [[7,"Mercury"],[13,"Jupiter"],[20,"Venus"],[26,"Mars"],[30,"Saturn"]],
  [[6,"Mars"],[13,"Jupiter"],[20,"Mercury"],[27,"Venus"],[30,"Saturn"]],
  [[6,"Saturn"],[13,"Mercury"],[19,"Venus"],[25,"Jupiter"],[30,"Mars"]],
  [[7,"Mercury"],[13,"Venus"],[18,"Jupiter"],[24,"Saturn"],[30,"Mars"]],
  [[6,"Saturn"],[11,"Venus"],[19,"Jupiter"],[24,"Mercury"],[30,"Mars"]],
  [[6,"Mars"],[14,"Jupiter"],[21,"Venus"],[27,"Mercury"],[30,"Saturn"]],
  [[8,"Jupiter"],[14,"Venus"],[19,"Mercury"],[25,"Saturn"],[30,"Mars"]],
  [[6,"Venus"],[12,"Mercury"],[19,"Jupiter"],[25,"Mars"],[30,"Saturn"]],
  [[6,"Saturn"],[12,"Mercury"],[20,"Venus"],[25,"Jupiter"],[30,"Mars"]],
  [[8,"Venus"],[14,"Jupiter"],[20,"Mercury"],[26,"Mars"],[30,"Saturn"]],
];
const CHALDEAN_BOUNDS_JS = [
  [[8,"Jupiter"],[15,"Venus"],[21,"Saturn"],[26,"Mercury"],[30,"Mars"]],
  [[8,"Venus"],[15,"Saturn"],[21,"Mercury"],[26,"Mars"],[30,"Jupiter"]],
  [[8,"Saturn"],[15,"Mercury"],[21,"Mars"],[26,"Jupiter"],[30,"Venus"]],
  [[8,"Mars"],[15,"Jupiter"],[21,"Venus"],[26,"Saturn"],[30,"Mercury"]],
  [[8,"Jupiter"],[15,"Venus"],[21,"Saturn"],[26,"Mercury"],[30,"Mars"]],
  [[8,"Venus"],[15,"Saturn"],[21,"Mercury"],[26,"Mars"],[30,"Jupiter"]],
  [[8,"Saturn"],[15,"Mercury"],[21,"Mars"],[26,"Jupiter"],[30,"Venus"]],
  [[8,"Mars"],[15,"Jupiter"],[21,"Venus"],[26,"Saturn"],[30,"Mercury"]],
  [[8,"Jupiter"],[15,"Venus"],[21,"Saturn"],[26,"Mercury"],[30,"Mars"]],
  [[8,"Venus"],[15,"Saturn"],[21,"Mercury"],[26,"Mars"],[30,"Jupiter"]],
  [[8,"Saturn"],[15,"Mercury"],[21,"Mars"],[26,"Jupiter"],[30,"Venus"]],
  [[8,"Mars"],[15,"Jupiter"],[21,"Venus"],[26,"Saturn"],[30,"Mercury"]],
];
const CHALDEAN_BOUNDS_NIGHT_JS = [
  [[8,"Jupiter"],[15,"Venus"],[21,"Mercury"],[26,"Saturn"],[30,"Mars"]],
  [[8,"Venus"],[15,"Mercury"],[21,"Saturn"],[26,"Mars"],[30,"Jupiter"]],
  [[8,"Mercury"],[15,"Saturn"],[21,"Mars"],[26,"Jupiter"],[30,"Venus"]],
  [[8,"Mars"],[15,"Jupiter"],[21,"Venus"],[26,"Mercury"],[30,"Saturn"]],
  [[8,"Jupiter"],[15,"Venus"],[21,"Mercury"],[26,"Saturn"],[30,"Mars"]],
  [[8,"Venus"],[15,"Mercury"],[21,"Saturn"],[26,"Mars"],[30,"Jupiter"]],
  [[8,"Mercury"],[15,"Saturn"],[21,"Mars"],[26,"Jupiter"],[30,"Venus"]],
  [[8,"Mars"],[15,"Jupiter"],[21,"Venus"],[26,"Mercury"],[30,"Saturn"]],
  [[8,"Jupiter"],[15,"Venus"],[21,"Mercury"],[26,"Saturn"],[30,"Mars"]],
  [[8,"Venus"],[15,"Mercury"],[21,"Saturn"],[26,"Mars"],[30,"Jupiter"]],
  [[8,"Mercury"],[15,"Saturn"],[21,"Mars"],[26,"Jupiter"],[30,"Venus"]],
  [[8,"Mars"],[15,"Jupiter"],[21,"Venus"],[26,"Mercury"],[30,"Saturn"]],
];
function boundLordJS(lonDeg, sys="egyptian", isDay=true) {
  if (!Number.isFinite(lonDeg)) throw new Error(`Longitude must be finite (got ${lonDeg}).`);
  const l = norm360(lonDeg), s = Math.floor(l / 30) % 12, rem = l - 30*s;
  const key = String(sys || "egyptian").toLowerCase();
  let tbl;
  if (key === "ptolemaic") tbl = PTOLEMAIC_BOUNDS_JS;
  else if (key === "chaldean") tbl = isDay ? CHALDEAN_BOUNDS_JS : CHALDEAN_BOUNDS_NIGHT_JS;
  else if (key === "egyptian") tbl = EGYPTIAN_BOUNDS_JS;
  else throw new Error(`Unknown bound system "${sys}".`);
  for (const [endDeg, ruler] of tbl[s]) {
    if (rem < endDeg || endDeg === 30) return ruler;
  }
  return tbl[s][4][1];
}

const GREEK_UNITS_JS = ["","α","β","γ","δ","ε","ϛ","ζ","η","θ"];
const GREEK_TENS_JS = {0:"",10:"ι",20:"κ",30:"λ",40:"μ",50:"ν"};
function greekEncode(v) {
  if (!Number.isInteger(v) || v < 0 || v > 59) throw new Error(`Greek sexagesimal value must be in 0..59 (got ${v}).`);
  if (v === 0) return "ο̄";
  return `${GREEK_TENS_JS[Math.floor(v/10)*10]}${GREEK_UNITS_JS[v%10]}ʹ`;
}
function romanEncode(v) {
  if (!Number.isInteger(v) || v < 0 || v > 59) throw new Error(`Roman sexagesimal value must be in 0..59 (got ${v}).`);
  if (v === 0) return "0";
  const parts = [[50,"l"],[40,"xl"],[10,"x"],[9,"ix"],[5,"v"],[4,"iv"],[1,"i"]];
  let rem = v, out = "";
  for (const [n, s] of parts) { while (rem >= n) { out += s; rem -= n; } }
  return out;
}

const GREEK_UNIT_SLIPS_JS = [
  [1,4,"majuscule_papyrus","α ↔ δ (triangular majuscule / closed alpha)"],
  [5,9,"majuscule_papyrus","ε ↔ θ (lunate epsilon / theta crossbar)"],
  [5,6,"byzantine_minuscule","ε ↔ ϛ (minuscule epsilon / stigma loop)"],
  [6,7,"majuscule_papyrus","ϛ ↔ ζ (stigma / zeta diagonal stroke)"],
  [3,6,"byzantine_minuscule","γ ↔ ϛ (tall gamma / stigma)"],
  [3,7,"majuscule_papyrus","γ ↔ ζ (gamma / zeta top bar)"],
  [1,2,"byzantine_minuscule","α ↔ β (cursively looped alpha / beta)"],
  [2,8,"byzantine_minuscule","β ↔ η (minuscule beta / eta two-stroke body)"],
  [4,9,"byzantine_minuscule","δ ↔ θ (rounded minuscule delta / theta)"],
];
const GREEK_CROSS_SLIPS_JS = [
  [0,9,"majuscule_papyrus","ο ↔ θ (zero omicron / theta dot)"],
  [1,30,"majuscule_papyrus","α ↔ λ (1 vs 30: uncial alpha / lambda)"],
  [4,30,"majuscule_papyrus","δ ↔ λ (4 vs 30: uncial delta / lambda)"],
  [8,50,"majuscule_papyrus","η ↔ ν (8 vs 50: eta / nu upright stroke)"],
  [2,40,"byzantine_minuscule","β ↔ μ (2 vs 40: minuscule beta / mu)"],
  [10,20,"tens_or_dropped","ι ↔ κ (10 vs 20: tens-digit shift)"],
  [20,30,"tens_or_dropped","κ ↔ λ (20 vs 30: tens-digit shift)"],
  [40,50,"majuscule_papyrus","μ ↔ ν (40 vs 50: mu / nu in minuscule & papyri)"],
  [30,50,"majuscule_papyrus","λ ↔ ν (30 vs 50: diagonal stroke confusion)"],
];

function greekNeighborsJS(val, maxVal=59) {
  if (!Number.isInteger(val) || val < 0 || val > maxVal || maxVal > 59) throw new Error(`Expected 0 <= ${val} <= ${maxVal} <= 59`);
  const seen = new Map();
  const rank = { majuscule_papyrus: 0, byzantine_minuscule: 1, tens_or_dropped: 2 };
  const add = (cand, cls, mech) => {
    if (cand === val || cand < 0 || cand > maxVal) return;
    if (!seen.has(cand) || rank[cls] < rank[seen.get(cand).cls]) {
      seen.set(cand, { orig: val, cand, origG: greekEncode(val), candG: greekEncode(cand), cls, mech });
    }
  };
  const t = Math.floor(val / 10) * 10, u = val % 10;
  for (const [a,b,cls,mech] of GREEK_UNIT_SLIPS_JS) {
    if (u === a) add(t + b, cls, mech);
    else if (u === b) add(t + a, cls, mech);
  }
  for (const [a,b,cls,mech] of GREEK_CROSS_SLIPS_JS) {
    if (val === a) add(b, cls, mech);
    else if (val === b) add(a, cls, mech);
    if (a >= 10 && b >= 10 && u > 0) {
      if (t === a) add(b + u, cls, mech);
      else if (t === b) add(a + u, cls, mech);
    }
  }
  if (val >= 10 && val < 20) add(val - 10, "tens_or_dropped", "dropped iota (ι, −10)");
  else if (val >= 1 && val <= 9 && val + 10 <= maxVal) add(val + 10, "tens_or_dropped", "inserted iota (ι, +10)");
  for (const d of [-20,-10,10,20]) {
    if (val+d >= 0 && val+d <= maxVal && !seen.has(val+d)) add(val+d, "tens_or_dropped", `${d>0?"+":""}${d} tens-letter shift`);
  }
  return Array.from(seen.values()).sort((a,b) => rank[a.cls]-rank[b.cls] || Math.abs(a.cand-val)-Math.abs(b.cand-val) || a.cand-b.cand);
}

function latinNeighborsJS(val, maxVal=59) {
  if (!Number.isInteger(val) || val < 0 || val > maxVal || maxVal > 59) throw new Error(`Expected 0 <= ${val} <= ${maxVal} <= 59`);
  const seen = new Map();
  const rank = { inversion: 0, minim_stroke: 1, tens_or_five: 2 };
  const origG = romanEncode(val);
  const add = (cand, cls, mech) => {
    if (cand === val || cand < 0 || cand > maxVal) return;
    if (!seen.has(cand) || rank[cls] < rank[seen.get(cand).cls]) {
      seen.set(cand, { orig: val, cand, origG, candG: romanEncode(cand), cls, mech });
    }
  };
  const u = val % 10;
  if (u === 4 && val + 2 <= maxVal) add(val+2, "inversion", `${origG} ↔ ${romanEncode(val+2)} (iv/vi inversion)`);
  else if (u === 6 && val - 2 >= 0) add(val-2, "inversion", `${origG} ↔ ${romanEncode(val-2)} (vi/iv inversion)`);
  if (u === 9 && val + 2 <= maxVal) add(val+2, "inversion", `${origG} ↔ ${romanEncode(val+2)} (ix/xi inversion)`);
  else if (u === 1 && val >= 11 && val - 2 >= 0) add(val-2, "inversion", `${origG} ↔ ${romanEncode(val-2)} (xi/ix inversion)`);
  if (val >= 1) {
    for (const d of [-1, 1]) {
      if (val+d >= 1 && val+d <= maxVal) add(val+d, "minim_stroke", `${origG} ↔ ${romanEncode(val+d)} (minim stroke ±1)`);
    }
  }
  if (u === 2 && val + 3 <= maxVal) add(val+3, "minim_stroke", "ii ↔ v/u (Gothic two-minim / v confusion, +3)");
  else if (u === 5 && val - 3 >= 0) add(val-3, "minim_stroke", "v/u ↔ ii (Gothic v / two-minim confusion, −3)");
  for (const [d, lbl] of [[-5,"dropped v (−5)"],[5,"inserted v / v↔x (+5)"],[-10,"dropped x (−10)"],[10,"inserted x (+10)"]]) {
    if (val+d >= 0 && val+d <= maxVal) add(val+d, "tens_or_five", lbl);
  }
  return Array.from(seen.values()).sort((a,b) => rank[a.cls]-rank[b.cls] || Math.abs(a.cand-val)-Math.abs(b.cand-val) || a.cand-b.cand);
}

function palNeighborsByScript(degInt, script, maxVal=29) {
  if (script === "greek") return greekNeighborsJS(degInt, maxVal);
  if (script === "latin") return latinNeighborsJS(degInt, maxVal);
  return abjadNeighbors(degInt, maxVal).map(n => ({ orig: n.orig, cand: n.cand, origG: n.origAr, candG: n.candAr, cls: n.cls, mech: n.reason }));
}

/* --- SHARED HELPERS: PYTHON-STYLE ROUNDING, LOOSE ANGLES & SCHOLARLY FOOTNOTES --- */
function pyRound(x) {
  // Python's round(): halves go to the nearest even integer.
  if (Math.abs(x % 1) === 0.5) return 2 * Math.round(x / 2);
  return Math.round(x);
}

function fnum(x, d = 2) {
  return Number.isFinite(x) ? x.toFixed(d) : "n/a";
}
function fsgn(x, d = 2) {
  return Number.isFinite(x) ? `${x >= 0 ? "+" : "−"}${Math.abs(x).toFixed(d)}` : "n/a";
}
/* --- DISHAS SEXAGESIMAL (mirrors sidera.zij.parse_sexagesimal / format_sexagesimal / s60) --- */
function parseSexagJS(text) {
  const m = /^\s*([+-]?)\s*(\d+)(?:;(\d+(?:,\d+)*))?\s*$/.exec(String(text ?? ""));
  if (!m) throw new Error(`Invalid sexagesimal string "${String(text ?? "").trim()}" (expected e.g. 23;51,20 or 0;59,8,19).`);
  const sign = m[1] === "-" ? -1.0 : 1.0;
  let val = Number(m[2]);
  if (m[3]) {
    const parts = m[3].split(",").map(Number);
    parts.forEach((p, i) => {
      if (p >= 60) throw new Error(`Sexagesimal fractional digit must be below 60 (got ${p}).`);
      val += p / Math.pow(60.0, i + 1);
    });
  }
  return sign * val;
}

function formatSexagJS(value, places = 2, padFrac = false) {
  if (!Number.isInteger(places) || places < 0 || places > 8) throw new Error(`places must be 0–8 (got ${places}).`);
  if (!Number.isFinite(value)) throw new Error("Value must be finite.");
  let sign = value < 0 ? "-" : "";
  const scale = Math.pow(60, places);
  const total = pyRound(Math.abs(value) * scale);
  if (total === 0) sign = "";
  const digits = [];
  let rem = total;
  for (let i = 0; i < places; i++) { digits.push(rem % 60); rem = Math.floor(rem / 60); }
  const whole = rem;
  digits.reverse();
  if (places === 0) return `${sign}${whole}`;
  const frac = digits.map(d => padFrac ? String(d).padStart(2, "0") : String(d)).join(",");
  return `${sign}${whole};${frac}`;
}

function s60JS(whole, ...frac) {
  const sign = whole < 0 ? -1.0 : 1.0;
  let mag = Math.abs(whole);
  frac.forEach((p, i) => { mag += p / Math.pow(60.0, i + 1); });
  return sign * mag;
}

function parseAngleLoose(raw, label = "Angle") {
  const s = String(raw ?? "").trim().replace(/°/g, "");
  if (!s) throw new Error(`${label} cannot be empty.`);
  if (s.includes(";")) return parseSexagJS(s);
  return parseStrictFloat(s, label);
}

function parseTablePairs(text, label) {
  const lines = String(text ?? "").split(/\n+/).map(s => s.trim()).filter(Boolean);
  if (!lines.length) throw new Error(`Enter at least one ${label} row.`);
  return lines.map(l => {
    const i = l.indexOf("=");
    const parts = i >= 0 ? [l.slice(0, i), l.slice(i + 1)] : l.split(/\s+/);
    if (parts.length !== 2) throw new Error(`Expected "argument = value" in "${l}".`);
    return [parseAngleLoose(parts[0], `${label} argument`), parseAngleLoose(parts[1], `${label} value`)];
  });
}

/* --- v0.3 HISTORICAL HOUSES & J. D. NORTH INVERTER (mirrors sidera.houses) --- */
const HOUSE_SYSTEMS_JS = ["whole_sign", "equal", "porphyry", "alcabitius", "campanus", "regiomontanus", "placidus", "equatorial"];
const HOUSE_SYSTEM_LABELS_JS = {
  whole_sign: "Whole Sign (Hellenistic zodia)",
  equal: "Equal from Ascendant (Ptolemy / Firmicus)",
  porphyry: "Porphyry (Ecliptic Quadrant Trisection)",
  alcabitius: "Alcabitius (Declination / ASC Semi-Arc)",
  campanus: "Campanus (Prime-Vertical Trisection)",
  regiomontanus: "Regiomontanus (Rational / Equatorial Horizon)",
  placidus: "Placidus (Temporal-Hour Semi-Arc)",
  equatorial: "Equatorial / Meridian (Regiomontanus Prob. XV)",
};

function eclipticFromRaJS(raDeg, eps) { return mcFromRamc(raDeg, eps); }

function ascDiffJS(decDeg, latDeg) {
  let val = Math.tan(rad(decDeg)) * Math.tan(rad(latDeg));
  if (Math.abs(val) > 1.0) {
    if (Math.abs(val) <= 1.0 + 1e-12) val = Math.sign(val);
    else return null;
  }
  return deg(Math.asin(val));
}

function placidusCuspJS(ramc, lat, eps, frac, diurnal) {
  let ra = diurnal ? norm360(ramc + frac * 90.0) : norm360(ramc + 180.0 - frac * 90.0);
  for (let i = 0; i < 120; i++) {
    const lam = eclipticFromRaJS(ra, eps);
    const ad = ascDiffJS(decOf(lam, eps), lat);
    if (ad === null) throw new Error(`Placidus cusps are not defined at polar latitude ${lat.toFixed(2)}° (obliquity ${eps.toFixed(2)}°).`);
    const raNew = diurnal ? norm360(ramc + frac * (90.0 + ad)) : norm360(ramc + 180.0 - frac * (90.0 - ad));
    if (Math.abs(signedDiff(raNew, ra)) < 1e-13) { ra = raNew; break; }
    ra = raNew;
  }
  return eclipticFromRaJS(ra, eps);
}

function placidusCuspPoleJS(cuspLon, lat, eps, frac) {
  const dec = decOf(cuspLon, eps);
  if (Math.abs(dec) < 1e-6) return deg(Math.atan(frac * Math.tan(rad(lat))));
  const ad = ascDiffJS(dec, lat);
  if (ad === null) return null;
  return deg(Math.atan(Math.sin(rad(frac * ad)) / Math.tan(rad(dec))));
}

function computeHousesJS(ramcIn, lat, eps = 23.5, system = "regiomontanus") {
  if (!HOUSE_SYSTEMS_JS.includes(system)) throw new Error(`Unknown house system "${system}".`);
  if (!(lat >= -89.9 && lat <= 89.9)) throw new Error(`Latitude must be in [-89.9, 89.9], got ${lat}.`);
  if (!(eps >= 0.1 && eps <= 45.0)) throw new Error(`Obliquity must be in [0.1, 45.0], got ${eps}.`);
  if (!Number.isFinite(ramcIn)) throw new Error("RAMC must be finite.");
  const ramc = norm360(ramcIn);
  const mc = eclipticFromRaJS(ramc, eps);
  const ic = norm360(mc + 180.0);
  const asc = ascFromOa(ramc + 90.0, lat, eps);
  const dsc = norm360(asc + 180.0);
  let c = new Array(12).fill(0);
  const poles = { 1: lat, 7: lat, 4: 0.0, 10: 0.0 };
  const opp = () => {
    c[4] = norm360(c[10] + 180.0); c[5] = norm360(c[11] + 180.0);
    c[7] = norm360(c[1] + 180.0); c[8] = norm360(c[2] + 180.0);
  };
  if (system === "whole_sign") {
    const s0 = Math.floor(asc / 30.0) * 30.0;
    c = Array.from({ length: 12 }, (_, i) => norm360(s0 + 30.0 * i));
  } else if (system === "equal") {
    c = Array.from({ length: 12 }, (_, i) => norm360(asc + 30.0 * i));
  } else if (system === "porphyry") {
    const q1 = norm360(ic - asc), q4 = norm360(asc - mc);
    c[0] = asc; c[3] = ic; c[6] = dsc; c[9] = mc;
    c[1] = norm360(asc + q1 / 3.0); c[2] = norm360(asc + 2.0 * q1 / 3.0);
    c[10] = norm360(mc + q4 / 3.0); c[11] = norm360(mc + 2.0 * q4 / 3.0);
    opp();
  } else if (system === "equatorial") {
    c[9] = mc;
    for (let offset = 0; offset < 12; offset++) c[(9 + offset) % 12] = eclipticFromRaJS(ramc + 30.0 * offset, eps);
    for (let h = 1; h <= 12; h++) poles[h] = 0.0;
  } else if (system === "alcabitius") {
    const raAsc = raOf(asc, eps), decAsc = decOf(asc, eps);
    const adAsc = ascDiffJS(decAsc, lat);
    if (adAsc === null) throw new Error(`Alcabitius is not defined at polar latitude ${lat.toFixed(2)}°.`);
    const dsa = 90.0 + adAsc, nsa = 90.0 - adAsc;
    c[0] = asc; c[3] = ic; c[6] = dsc; c[9] = mc;
    c[10] = eclipticFromRaJS(ramc + dsa / 3.0, eps);
    c[11] = eclipticFromRaJS(ramc + 2.0 * dsa / 3.0, eps);
    c[1] = eclipticFromRaJS(raAsc + nsa / 3.0, eps);
    c[2] = eclipticFromRaJS(raAsc + 2.0 * nsa / 3.0, eps);
    opp();
  } else if (system === "regiomontanus") {
    c[0] = asc; c[3] = ic; c[6] = dsc; c[9] = mc;
    for (const [idx, hEq] of [[10, 30.0], [11, 60.0], [1, 120.0], [2, 150.0]]) {
      const phiH = deg(Math.atan(Math.sin(rad(hEq)) * Math.tan(rad(lat))));
      c[idx] = ascFromOa(ramc + hEq, phiH, eps);
      poles[idx + 1] = Math.abs(phiH);
      poles[((idx + 6) % 12) + 1] = Math.abs(phiH);
    }
    opp();
  } else if (system === "campanus") {
    c[0] = asc; c[3] = ic; c[6] = dsc; c[9] = mc;
    for (const [idx, hPv] of [[10, 30.0], [11, 60.0], [1, 120.0], [2, 150.0]]) {
      const aEq = deg(Math.atan2(Math.sin(rad(hPv)) * Math.cos(rad(lat)), Math.cos(rad(hPv))));
      const phiC = deg(Math.asin(Math.sin(rad(hPv)) * Math.sin(rad(lat))));
      c[idx] = ascFromOa(ramc + aEq, phiC, eps);
      poles[idx + 1] = Math.abs(phiC);
      poles[((idx + 6) % 12) + 1] = Math.abs(phiC);
    }
    opp();
  } else if (system === "placidus") {
    c[0] = asc; c[3] = ic; c[6] = dsc; c[9] = mc;
    c[10] = placidusCuspJS(ramc, lat, eps, 1.0 / 3.0, true);
    c[11] = placidusCuspJS(ramc, lat, eps, 2.0 / 3.0, true);
    c[1] = placidusCuspJS(ramc, lat, eps, 2.0 / 3.0, false);
    c[2] = placidusCuspJS(ramc, lat, eps, 1.0 / 3.0, false);
    opp();
    for (const [h, frac] of [[11, 1 / 3], [5, 1 / 3], [3, 1 / 3], [9, 1 / 3], [12, 2 / 3], [6, 2 / 3], [2, 2 / 3], [8, 2 / 3]]) {
      const pv = placidusCuspPoleJS(c[h - 1], lat, eps, frac);
      if (pv !== null) poles[h] = Math.abs(pv);
    }
  }
  return { system, ramc, lat, eps, asc, mc, cusps: c, poles };
}

function computeHousesFromAscMcJS(asc, mc, eps = 23.5, system = "regiomontanus") {
  const sol = solveLat(norm360(asc), norm360(mc), eps);
  if (!sol.feasible || sol.lat === null) throw new Error(`Cannot compute houses: (ASC=${fmtLon(asc)}, MC=${fmtLon(mc)}) is geometrically infeasible: ${sol.note}`);
  return computeHousesJS(sol.ramc, sol.lat, eps, system);
}

function goldenMinJS(fn, lo, hi, iters = 40) {
  const phi = (Math.sqrt(5.0) - 1.0) / 2.0;
  let a = lo, b = hi;
  let c = b - phi * (b - a), d = a + phi * (b - a);
  let fc = fn(c), fd = fn(d);
  for (let i = 0; i < iters; i++) {
    if (fc < fd) { b = d; d = c; fd = fc; c = b - phi * (b - a); fc = fn(c); }
    else { a = c; c = d; fc = fd; d = a + phi * (b - a); fd = fn(d); }
  }
  const x = 0.5 * (a + b);
  return [x, fn(x)];
}

function identifyHouseSystemJS(cuspsGiven, eps = 23.5, latitude = null, ramc = null, latBounds = [-64.0, 64.0], systems = null) {
  const parsed = {};
  for (const [k, v] of Object.entries(cuspsGiven)) {
    const h = Number(k);
    if (!Number.isInteger(h) || h < 1 || h > 12) throw new Error(`House number must be in 1..12, got ${k}.`);
    parsed[h] = typeof v === "string" ? parseLon(v) : norm360(Number(v));
  }
  const hs = Object.keys(parsed).map(Number).sort((x, y) => x - y);
  if (hs.length < 2) throw new Error("Provide at least 2 house cusps (ideally ASC, MC, and at least one intermediate cusp).");
  let baseRamc, ascMcLat = null;
  if (ramc !== null && ramc !== undefined) baseRamc = norm360(ramc);
  else if (10 in parsed) baseRamc = raOf(parsed[10], eps);
  else if (4 in parsed) baseRamc = norm360(raOf(parsed[4], eps) - 180.0);
  else throw new Error("Cannot infer RAMC without House 10 (MC), House 4 (IC), or an explicit RAMC.");
  if (1 in parsed && (10 in parsed || 4 in parsed)) {
    const mcVal = (10 in parsed) ? parsed[10] : norm360(parsed[4] + 180.0);
    const sol = solveLat(parsed[1], mcVal, eps);
    if (sol.feasible && sol.lat !== null) ascMcLat = sol.lat;
  }
  const targets = systems || HOUSE_SYSTEMS_JS;
  const fits = [];
  for (const sys of targets) {
    const evalAtLat = phiTry => {
      let hc;
      try { hc = computeHousesJS(baseRamc, phiTry, eps, sys); } catch (e) { return [1e9, null]; }
      const errs = hs.map(h => signedDiff(parsed[h], hc.cusps[h - 1]));
      return [Math.sqrt(errs.reduce((a, e) => a + e * e, 0) / errs.length), hc];
    };
    let bestLat, bestRms, bestHc, note;
    if (latitude !== null && latitude !== undefined) {
      bestLat = latitude;
      [bestRms, bestHc] = evalAtLat(bestLat);
      note = `Evaluated at fixed latitude ${latitude.toFixed(2)}°`;
    } else {
      const [lo, hi] = latBounds;
      let bestCoarseLat = ascMcLat !== null ? ascMcLat : 36.0;
      let bestCoarseRms = 1e9;
      const steps = Math.max(12, pyRound(hi - lo));
      for (let i = 0; i <= steps; i++) {
        const phiG = lo + (hi - lo) * i / steps;
        const [rG] = evalAtLat(phiG);
        if (rG < bestCoarseRms) { bestCoarseRms = rG; bestCoarseLat = phiG; }
      }
      if (ascMcLat !== null && lo <= ascMcLat && ascMcLat <= hi) {
        const [rExact] = evalAtLat(ascMcLat);
        if (rExact < bestCoarseRms) { bestCoarseRms = rExact; bestCoarseLat = ascMcLat; }
      }
      const winLo = Math.max(lo, bestCoarseLat - 2.0), winHi = Math.min(hi, bestCoarseLat + 2.0);
      [bestLat] = goldenMinJS(x => evalAtLat(x)[0], winLo, winHi, 36);
      [bestRms, bestHc] = evalAtLat(bestLat);
      note = `Best-fit latitude ${bestLat.toFixed(2)}°`;
      if (ascMcLat !== null) note += ` (ASC/MC exact: ${ascMcLat.toFixed(2)}°)`;
    }
    if (bestHc === null || bestRms >= 1e8) {
      fits.push({ system: sys, label: HOUSE_SYSTEM_LABELS_JS[sys], feasible: false, impliedLat: bestLat, impliedRamc: baseRamc, rms: 999.0, maxAbs: 999.0, residuals: {}, computed: {}, note: "Infeasible at target latitude (polar singularity)." });
      continue;
    }
    const residuals = {}, computed = {};
    hs.forEach(h => { residuals[h] = signedDiff(parsed[h], bestHc.cusps[h - 1]); computed[h] = bestHc.cusps[h - 1]; });
    const maxErr = Math.max(...hs.map(h => Math.abs(residuals[h])));
    fits.push({ system: sys, label: HOUSE_SYSTEM_LABELS_JS[sys], feasible: true, impliedLat: bestLat, impliedRamc: baseRamc, rms: bestRms, maxAbs: maxErr, residuals, computed, note });
  }
  fits.sort((a, b) => (a.feasible === b.feasible ? 0 : (a.feasible ? -1 : 1)) || a.rms - b.rms || a.maxAbs - b.maxAbs);
  return { givenCusps: parsed, eps, ascMcLat, ramc: baseRamc, rankings: fits };
}

function parseSexagOrNum(s) { return String(s).includes(";") ? parseSexagJS(s) : Number(s); }

/* --- v0.3 ZIJ SOLAR MODELS, DISHAS & van DALEN LNEC (mirrors sidera.zij) --- */
const ZIJ_MODEL_KEYS_JS = ["ptolemy_almagest", "ptolemy_handy_tables", "khwarizmi_sindhind", "battani_sabi", "alfonsine_toledo", "ilkhani_paradosis"];
const ZIJ_MODELS_JS = {
  ptolemy_almagest: {
    key: "ptolemy_almagest", name: "Ptolemy, Almagest (AD 150)", tradition: "Greek / Alexandrian",
    epochJdNoon: 1448638.0, meridianEast: 29.90, obliquity: s60JS(23, 51, 20), obliquitySexag: "23;51,20",
    meanSunEpoch: s60JS(330, 45), meanSunDaily: s60JS(0, 59, 8, 17, 13, 12, 31),
    apogeeEpoch: s60JS(65, 30), apogeePrec: 0.0, ecc: s60JS(2, 29, 30), maxEq: s60JS(2, 23),
    method: "eccentric", frame: "tropical", displacement: 0.0, trepAmp: 0.0, trepPeriod: 7000.0, trepZero: 16.0,
  },
  ptolemy_handy_tables: {
    key: "ptolemy_handy_tables", name: "Ptolemy, Handy Tables (Procheiroi Kanones)", tradition: "Greek / Byzantine",
    epochJdNoon: 1603398.0, meridianEast: 29.90, obliquity: s60JS(23, 51, 20), obliquitySexag: "23;51,20",
    meanSunEpoch: norm360(s60JS(330, 45) + 154760.0 * s60JS(0, 59, 8, 17, 13, 12, 31)), meanSunDaily: s60JS(0, 59, 8, 17, 13, 12, 31),
    apogeeEpoch: 66.0, apogeePrec: 0.0, ecc: s60JS(2, 29, 30), maxEq: s60JS(2, 23),
    method: "eccentric", frame: "tropical", displacement: 0.0, trepAmp: 0.0, trepPeriod: 7000.0, trepZero: 16.0,
  },
  khwarizmi_sindhind: {
    key: "khwarizmi_sindhind", name: "al-Khwarizmi, Zij al-Sindhind (Maslama Recension)", tradition: "Indo-Islamic / Andalusian",
    epochJdNoon: 1948439.0, meridianEast: 75.78, obliquity: s60JS(23, 51), obliquitySexag: "23;51",
    meanSunEpoch: s60JS(113, 25, 48), meanSunDaily: s60JS(0, 59, 8, 10, 21, 33, 30),
    apogeeEpoch: s60JS(82, 39), apogeePrec: 0.0, ecc: s60JS(2, 20, 15), maxEq: s60JS(2, 14),
    method: "sine", frame: "sidereal", displacement: 0.0, trepAmp: 0.0, trepPeriod: 7000.0, trepZero: 16.0,
  },
  battani_sabi: {
    key: "battani_sabi", name: "al-Battani, Zij al-Sabi (Raqqa, ca. AD 900)", tradition: "Abbasid / Ptolemaic Reform",
    epochJdNoon: 2042538.0, meridianEast: 39.01, obliquity: s60JS(23, 35), obliquitySexag: "23;35",
    meanSunEpoch: s60JS(343, 49), meanSunDaily: s60JS(0, 59, 8, 20, 46, 56, 14),
    apogeeEpoch: s60JS(82, 17), apogeePrec: 1.0 / (66.0 * 365.25), ecc: s60JS(2, 4, 45), maxEq: s60JS(1, 59, 10),
    method: "eccentric", frame: "tropical", displacement: 0.0, trepAmp: 0.0, trepPeriod: 7000.0, trepZero: 16.0,
  },
  alfonsine_toledo: {
    key: "alfonsine_toledo", name: "Alfonsine Tables (Toledo, AD 1252)", tradition: "Medieval & Renaissance Latin",
    epochJdNoon: 2178503.0, meridianEast: -4.02, obliquity: s60JS(23, 33, 30), obliquitySexag: "23;33,30",
    meanSunEpoch: s60JS(77, 25), meanSunDaily: s60JS(0, 59, 8, 19, 37, 19, 13, 56),
    apogeeEpoch: s60JS(88, 40), apogeePrec: 360.0 / (49000.0 * 365.25), ecc: s60JS(2, 16), maxEq: s60JS(2, 10),
    method: "eccentric", frame: "tropical", displacement: 0.0, trepAmp: 9.0, trepPeriod: 7000.0, trepZero: 16.0,
  },
  ilkhani_paradosis: {
    key: "ilkhani_paradosis", name: "Zij-i Ilkhani (Maragha 1272) / Byzantine Paradosis (1352)", tradition: "Ilkhanid Persian / Byzantine Greek",
    epochJdNoon: 2185656.0, meridianEast: 46.29, obliquity: s60JS(23, 30), obliquitySexag: "23;30",
    meanSunEpoch: s60JS(287, 37), meanSunDaily: s60JS(0, 59, 8, 19, 44, 10, 32),
    apogeeEpoch: s60JS(88, 40), apogeePrec: 1.0 / (70.0 * 365.25), ecc: s60JS(2, 6, 9), maxEq: s60JS(2, 0, 30),
    method: "eccentric", frame: "tropical", displacement: s60JS(2, 1), trepAmp: 0.0, trepPeriod: 7000.0, trepZero: 16.0,
  },
};

function zijModelJS(model) {
  const m = typeof model === "string" ? ZIJ_MODELS_JS[model] : model;
  if (!m) throw new Error(`Unknown zij model "${model}".`);
  return m;
}

function zijSolarEquationJS(anomalyDeg, model) {
  const m = zijModelJS(model);
  const k = rad(norm360(anomalyDeg));
  if (m.method === "sine") return -m.maxEq * Math.sin(k);
  const e = m.ecc;
  return -deg(Math.atan2(e * Math.sin(k), 60.0 + e * Math.cos(k)));
}

function zijDeclinationJS(lonDeg, obliquityDeg) {
  let val = Math.sin(rad(norm360(lonDeg))) * Math.sin(rad(obliquityDeg));
  val = Math.max(-1.0, Math.min(1.0, val));
  return deg(Math.asin(val));
}

function zijSolarPositionJS(jdUt, model = "ptolemy_almagest") {
  const m = zijModelJS(model);
  const jdLocal = jdUt + m.meridianEast / 360.0;
  const dt = jdLocal - m.epochJdNoon;
  const meanLon = norm360(m.meanSunEpoch + dt * m.meanSunDaily);
  let apogee = norm360(m.apogeeEpoch + dt * m.apogeePrec);
  if (m.trepAmp > 0.0) {
    const yrNow = 2000.0 + (jdUt - 2451545.0) / 365.25;
    const yrEp = 2000.0 + (m.epochJdNoon - 2451545.0) / 365.25;
    const trepNow = m.trepAmp * Math.sin(2.0 * Math.PI * (yrNow - m.trepZero) / m.trepPeriod);
    const trepEp = m.trepAmp * Math.sin(2.0 * Math.PI * (yrEp - m.trepZero) / m.trepPeriod);
    apogee = norm360(apogee + (trepNow - trepEp));
  }
  const anomaly = norm360(meanLon - apogee);
  const eq = zijSolarEquationJS(anomaly, m);
  const displaced = m.displacement > 0.0 ? eq + m.displacement : null;
  const trueLon = norm360(meanLon + eq);
  const dec = zijDeclinationJS(trueLon, m.obliquity);
  return { modelKey: m.key, modelName: m.name, jd: jdUt, meanLon, apogee, anomaly, equation: eq, displacedEquation: displaced, trueLon, declination: dec, frame: m.frame };
}

function compareZijSolarJS(jdUt, referenceSkyLon = null) {
  const rows = ZIJ_MODEL_KEYS_JS.map(k => {
    const r = zijSolarPositionJS(jdUt, k);
    if (referenceSkyLon !== null && referenceSkyLon !== undefined) r.diffVsSky = signedDiff(r.trueLon, referenceSkyLon);
    return r;
  });
  if (referenceSkyLon !== null && referenceSkyLon !== undefined) rows.sort((a, b) => Math.abs(a.diffVsSky) - Math.abs(b.diffVsSky));
  return rows;
}

function gauricoPrecession1530JS(ptolemyStarLon) { return norm360(ptolemyStarLon + s60JS(19, 50)); }

function classifyTableResidualJS(residualArcmin, quantumArcmin = 1.0, scribalThresholdArcmin = 15.0) {
  const a = Math.abs(residualArcmin);
  if (a <= 0.55 * quantumArcmin) return "exact";
  if (a <= 1.55 * quantumArcmin) return "rounding";
  if (a <= scribalThresholdArcmin) return "computational";
  return "scribal";
}

function fitObliquityFromDeclinationsJS(entries, quantumArcmin = 1.0, epsMin = 23.25, epsMax = 24.05, stepArcsec = 10.0) {
  if (entries.length < 2) throw new Error("Provide at least 2 (longitude, declination) entries.");
  if (!(quantumArcmin > 0)) throw new Error(`Table quantum must be above 0 (got ${quantumArcmin}).`);
  const qDeg = quantumArcmin / 60.0, stepDeg = stepArcsec / 3600.0;
  const nSteps = Math.max(2, pyRound((epsMax - epsMin) / stepDeg));
  const evalEps = eps => {
    let errCnt = 0, ss = 0.0;
    for (const [lam, textDec] of entries) {
      const pred = zijDeclinationJS(lam, eps);
      const predRounded = pyRound(pred / qDeg) * qDeg;
      const diff = textDec - pred;
      ss += diff * diff;
      if (Math.abs(textDec - predRounded) > 0.55 * qDeg) errCnt += 1;
    }
    return [errCnt, ss];
  };
  let bestLsqEps = epsMin, bestLsqSs = 1e18, bestLnecErr = entries.length + 1, lnecCandidates = [];
  for (let i = 0; i <= nSteps; i++) {
    const eps = epsMin + i * stepDeg;
    const [errCnt, ss] = evalEps(eps);
    if (ss < bestLsqSs) { bestLsqSs = ss; bestLsqEps = eps; }
    if (errCnt < bestLnecErr) { bestLnecErr = errCnt; lnecCandidates = [[eps, ss]]; }
    else if (errCnt === bestLnecErr) lnecCandidates.push([eps, ss]);
  }
  const lnecEps = lnecCandidates[Math.floor(lnecCandidates.length / 2)][0];
  const rows = [];
  const counts = { exact: 0, rounding: 0, computational: 0, scribal: 0 };
  let sqSum = 0.0;
  for (const [lam, textDec] of entries) {
    const pred = zijDeclinationJS(lam, lnecEps);
    const resArcmin = (textDec - pred) * 60.0;
    const cls = classifyTableResidualJS(resArcmin, quantumArcmin);
    counts[cls] += 1;
    sqSum += resArcmin * resArcmin;
    rows.push({ argument: lam, text: textDec, model: pred, residualArcmin: resArcmin, cls });
  }
  const ranks = [];
  const seen = new Set();
  for (const key of ZIJ_MODEL_KEYS_JS) {
    const m = ZIJ_MODELS_JS[key];
    if (seen.has(m.obliquitySexag)) continue;
    seen.add(m.obliquitySexag);
    const [errCnt] = evalEps(m.obliquity);
    ranks.push({ key, sexag: m.obliquitySexag, diffArcmin: Math.abs(m.obliquity - lnecEps) * 60.0, exact: entries.length - errCnt });
  }
  ranks.sort((a, b) => (b.exact - a.exact) || (a.diffArcmin - b.diffArcmin));
  return {
    nEntries: entries.length, quantumArcmin, lsqEps: bestLsqEps, lnecEps,
    lnecExact: entries.length - bestLnecErr, lnecErr: bestLnecErr,
    rmsArcmin: Math.sqrt(sqSum / entries.length), counts, nearest: ranks, rows,
  };
}

function fitSolarEquationTableJS(entries, quantumArcmin = 1.0) {
  if (entries.length < 3) throw new Error("Provide at least 3 (anomaly, value) entries.");
  const qDeg = quantumArcmin / 60.0;
  const vals = entries.map(e => e[1]);
  const minV = Math.min(...vals), maxV = Math.max(...vals);
  let disp = 0.0;
  if (minV >= -0.05 && maxV > 2.8) disp = 0.5 * (minV + maxV);
  const centered = entries.map(([k, v]) => [k, v - disp]);
  const predictAt = (method, qmax, eR60, kDeg) => {
    const kr = rad(norm360(kDeg));
    return method === "sine" ? -qmax * Math.sin(kr) : -deg(Math.atan2(eR60 * Math.sin(kr), 60.0 + eR60 * Math.cos(kr)));
  };
  let best = null;
  for (const method of ["eccentric", "sine"]) {
    const nStep = pyRound((2.6 - 1.5) * 360);
    for (let step = 0; step <= nStep; step++) {
      const qmax = 1.5 + step / 360.0;
      const eR60 = 60.0 * Math.sin(rad(qmax));
      let errCnt = 0, ss = 0.0;
      for (const [kDeg, y] of centered) {
        let pred = predictAt(method, qmax, eR60, kDeg);
        if (Math.abs(y - pred) > Math.abs(y + pred)) pred = -pred;
        const predR = pyRound(pred / qDeg) * qDeg;
        const d = y - pred;
        ss += d * d;
        if (Math.abs(y - predR) > 0.55 * qDeg) errCnt += 1;
      }
      if (best === null || errCnt < best.errCnt || (errCnt === best.errCnt && ss < best.ss)) best = { errCnt, ss, method, qmax };
    }
  }
  const eR60 = 60.0 * Math.sin(rad(best.qmax));
  const rows = [];
  const counts = { exact: 0, rounding: 0, computational: 0, scribal: 0 };
  for (const [kDeg, origV] of entries) {
    const y = origV - disp;
    let pred = predictAt(best.method, best.qmax, eR60, kDeg);
    if (Math.abs(y - pred) > Math.abs(y + pred)) pred = -pred;
    const resArcmin = (y - pred) * 60.0;
    const cls = classifyTableResidualJS(resArcmin, quantumArcmin);
    counts[cls] += 1;
    rows.push({ argument: kDeg, text: origV, model: pred + disp, residualArcmin: resArcmin, cls });
  }
  const ranks = ZIJ_MODEL_KEYS_JS.map(key => ({ key, sexag: formatSexagJS(ZIJ_MODELS_JS[key].maxEq, 2), diffArcmin: Math.abs(ZIJ_MODELS_JS[key].maxEq - best.qmax) * 60.0 }));
  ranks.sort((a, b) => a.diffArcmin - b.diffArcmin);
  return { nEntries: entries.length, displacement: disp, method: best.method, lnecMaxEq: best.qmax, lnecExact: entries.length - best.errCnt, lnecErr: best.errCnt, counts, nearest: ranks, rows };
}

const BYZANTINE_PERSIAN_GLOSSARY_JS = [
  { greek: "ἀλμανσοῦντα", arabic_persian: "al-mabsūṭa", meaning: "collected / single-year mean motion table" },
  { greek: "ἀλουασάτ", arabic_persian: "al-wasaṭ", meaning: "mean longitude / mean motion" },
  { greek: "ἀλουασὰτ μουαδάλ", arabic_persian: "al-wasaṭ al-muʿaddal", meaning: "adjusted / equated mean motion" },
  { greek: "αὔτζ", arabic_persian: "awj", meaning: "apogee" },
  { greek: "μαρκάζ", arabic_persian: "markaz", meaning: "centrum (argument from apogee)" },
  { greek: "χασσά", arabic_persian: "ḥiṣṣa", meaning: "anomaly (epicyclic argument)" },
  { greek: "ταδὶλ ἀουάλ", arabic_persian: "taʿdīl awwal", meaning: "first equation (equation of center)" },
  { greek: "ταδὶλ ἀχήρ", arabic_persian: "taʿdīl al-ākhir", meaning: "second equation (equation of anomaly)" },
  { greek: "δακάϊκ ἀλνισπά", arabic_persian: "daqāʾiq al-nisba", meaning: "proportional minutes (interpolation factor)" },
  { greek: "τακουήμ", arabic_persian: "taqwīm", meaning: "true longitude / ephemeris" },
  { greek: "μπουχτ", arabic_persian: "buht", meaning: "true daily velocity" },
  { greek: "ἀρτζ", arabic_persian: "ʿarḍ", meaning: "celestial latitude" },
  { greek: "μέϊλ", arabic_persian: "mayl", meaning: "solar declination" },
  { greek: "ματάλε", arabic_persian: "maṭāliʿ", meaning: "ascensions (right / oblique)" },
  { greek: "ἰκτιλάφ", arabic_persian: "ikhtilāf", meaning: "parallax / discrepancy" },
  { greek: "ἰτζτιμά", arabic_persian: "ijtimāʿ", meaning: "conjunction (new moon / syzygy)" },
  { greek: "ἰστικπάλ", arabic_persian: "istiqbāl", meaning: "opposition (full moon)" },
  { greek: "τζαζάϊρ χαλιδάτ", arabic_persian: "jazāʾir khālidāt", meaning: "Fortunate Isles (prime meridian 0°)" },
  { greek: "Τυβήνη", arabic_persian: "Dvin / Tabrīz (72° E)", meaning: "Paradosis reference meridian (72° E of Fortunate Isles)" },
  { greek: "ζήτζ", arabic_persian: "zīj", meaning: "astronomical handbook with numerical tables" },
];

/* --- v0.4 PRIMARY DIRECTIONS (mirrors sidera.directions) --- */
const OMEGA_EARTH_DEG_PER_MIN_JS = 360.985647366 / 1440.0;
const TROPICAL_YEAR_DAYS_JS = 365.24219;
const JULIAN_YEAR_DAYS_JS = 365.25;
const NAIBOD_DEG_PER_YEAR_JS = 360.0 / TROPICAL_YEAR_DAYS_JS;
const CARDANO_DEG_PER_YEAR_JS = 59.0 / 60.0 + 12.0 / 3600.0;
const ANGLE_OFFSETS_JS = { ASC: 90.0, MC: 0.0, DSC: 270.0, IC: 180.0 };
const PTOLEMAIC_ASPECTS_JS = [0.0, 60.0, -60.0, 90.0, -90.0, 120.0, -120.0, 180.0];
const ASPECT_NAMES_JS = {
  0: "conjunction", 30: "semisextile", 45: "semisquare", 60: "sextile",
  72: "quintile", 90: "square", 120: "trine", 135: "sesquiquadrate",
  144: "biquintile", 150: "quincunx", 180: "opposition",
};
const POLE_SYSTEM_LABELS_JS = {
  cardinal: "Cardinal ascensional times",
  semi_arc: "Ptolemy–Placidus semi-arc",
  regiomontanus: "Regiomontanus circles of position",
};
const MOTION_LABELS_JS = {
  direct: "Direct",
  converse_true: "True converse",
  converse_prenatal: "Naive converse (negated arc)",
};
const TIME_KEY_LABELS_JS = {
  naibod: "Naibod (0°59′08.33″/yr)",
  ptolemy_equatorial: "Ptolemy (1°/tropical yr)",
  ptolemy_julian: "Ptolemy (1°/Julian yr)",
  ptolemy_360: "Ptolemy (1°/360 d)",
  cardano: "Cardano (0°59′12″/yr)",
  placidus_solar_rate: "Placidus solar RA rate",
  custom: "Custom key",
};

function fmtDmsJS(degVal, signed = false) {
  if (!Number.isFinite(degVal)) return "n/a";
  let sign = "";
  if (signed) sign = degVal >= 0 ? "+" : "−";
  else if (degVal < 0) sign = "−";
  const totMin = pyRound(Math.abs(degVal) * 60.0);
  const d = Math.floor(totMin / 60), m = totMin % 60;
  return `${sign}${d}°${String(m).padStart(2, "0")}′`;
}

function makeCircumpolarErr(msg) {
  const err = new Error(msg);
  err.isCircumpolar = true;
  return err;
}

function makeChartCtxJS(opts = {}) {
  const ramc = Number(opts.ramc);
  const lat = Number(opts.lat);
  const eps = opts.eps === undefined ? 23.4392911 : Number(opts.eps);
  const ayanamsa = opts.ayanamsa === undefined ? 0.0 : Number(opts.ayanamsa);
  if (!Number.isFinite(ramc)) throw new Error("RAMC must be finite.");
  if (!Number.isFinite(lat) || !(lat > -89.9 && lat < 89.9)) throw new Error(`Latitude must lie strictly inside (-89.9, 89.9), got ${lat}.`);
  if (!Number.isFinite(eps) || !(eps > 0.0 && eps < 45.0)) throw new Error(`Obliquity must lie in (0, 45), got ${eps}.`);
  if (!Number.isFinite(ayanamsa)) throw new Error("Ayanamsa must be finite.");
  return {
    ramc: norm360(ramc),
    lat,
    eps,
    ayanamsa,
    jdUt: opts.jdUt ?? null,
    sunLon: opts.sunLon ?? null,
    sunSpeed: opts.sunSpeed ?? NAIBOD_DEG_PER_YEAR_JS,
    label: String(opts.label || ""),
  };
}

function makeAngleBodyJS(name) {
  const key = String(name || "").trim().toUpperCase();
  if (!(key in ANGLE_OFFSETS_JS)) throw new Error(`Unknown angle "${name}"; expected ASC, MC, DSC, or IC.`);
  return { name: key, lon: 0.0, lat: 0.0, ra: null, dec: null, isAngle: true };
}

function makeBodyPosJS(name, lon = 0.0, lat = 0.0, ra = null, dec = null, isAngle = false) {
  if (!Number.isFinite(lon) || !Number.isFinite(lat)) throw new Error(`Coordinates for ${name} must be finite.`);
  if (lat < -90.0 || lat > 90.0) throw new Error(`Latitude for ${name} must lie in [-90, 90], got ${lat}.`);
  const hasRa = ra !== null && ra !== undefined;
  const hasDec = dec !== null && dec !== undefined;
  if (hasRa !== hasDec) throw new Error(`RA and Dec for ${name} must be given together.`);
  return { name: String(name), lon: norm360(lon), lat, ra: hasRa ? norm360(ra) : null, dec: hasDec ? dec : null, isAngle: !!isAngle };
}

function angleLonInCtxJS(ctx, name) {
  const key = String(name || "").toUpperCase();
  const mcLon = norm360(mcFromRamc(ctx.ramc, ctx.eps) - (ctx.ayanamsa || 0.0));
  const ascLon = norm360(ascFromRamc(ctx.ramc, ctx.lat, ctx.eps) - (ctx.ayanamsa || 0.0));
  if (key === "ASC") return ascLon;
  if (key === "DSC") return norm360(ascLon + 180.0);
  if (key === "MC") return mcLon;
  if (key === "IC") return norm360(mcLon + 180.0);
  throw new Error(`Unknown angle "${name}".`);
}

function eclipticToEquatorialJS(lonDeg, latDeg, epsDeg) {
  const lam = rad(norm360(lonDeg)), bet = rad(latDeg), eps = rad(epsDeg);
  const cb = Math.cos(bet);
  const x = cb * Math.cos(lam);
  const y = cb * Math.sin(lam) * Math.cos(eps) - Math.sin(bet) * Math.sin(eps);
  const z = cb * Math.sin(lam) * Math.sin(eps) + Math.sin(bet) * Math.cos(eps);
  const rxy = Math.hypot(x, y);
  const ra = rxy < 1e-15 ? 0.0 : norm360(deg(Math.atan2(y, x)));
  const dec = deg(Math.atan2(z, rxy));
  return [ra, dec];
}

function equatorialToEclipticJS(raDeg, decDeg, epsDeg) {
  const a = rad(norm360(raDeg)), d = rad(decDeg), eps = rad(epsDeg);
  const cd = Math.cos(d);
  const x = cd * Math.cos(a);
  const y = cd * Math.sin(a) * Math.cos(eps) + Math.sin(d) * Math.sin(eps);
  const z = -cd * Math.sin(a) * Math.sin(eps) + Math.sin(d) * Math.cos(eps);
  const rxy = Math.hypot(x, y);
  const lon = rxy < 1e-15 ? 0.0 : norm360(deg(Math.atan2(y, x)));
  const lat = deg(Math.atan2(z, rxy));
  return [lon, lat];
}

function ascensionalDifferencePD(decDeg, poleDeg) {
  const x = Math.tan(rad(poleDeg)) * Math.tan(rad(decDeg));
  if (Math.abs(x) >= 1.0) {
    throw makeCircumpolarErr(`Circumpolar point: |tan(${poleDeg.toFixed(4)}°) tan(${decDeg.toFixed(4)}°)| = ${Math.abs(x).toFixed(6)} ≥ 1.`);
  }
  return deg(Math.asin(x));
}

function semiArcsJS(decDeg, latDeg) {
  const x = Math.tan(rad(latDeg)) * Math.tan(rad(decDeg));
  if (x >= 1.0) return [180.0, 0.0];
  if (x <= -1.0) return [0.0, 180.0];
  const ad = deg(Math.asin(x));
  return [90.0 + ad, 90.0 - ad];
}

function obliqueAscensionEqJS(raDeg, decDeg, poleDeg) {
  return norm360(raDeg - ascensionalDifferencePD(decDeg, poleDeg));
}

function obliqueDescensionEqJS(raDeg, decDeg, poleDeg) {
  return norm360(raDeg + ascensionalDifferencePD(decDeg, poleDeg));
}

function bodyLonInCtxJS(body, ctx) {
  return body.isAngle ? angleLonInCtxJS(ctx, body.name) : norm360(body.lon);
}

function bodyHasOverrideJS(body) {
  return body.ra !== null && body.ra !== undefined && body.dec !== null && body.dec !== undefined;
}

function equatorialOfJS(body, ctx, useLat = true) {
  if (body.isAngle) return [norm360(ctx.ramc + ANGLE_OFFSETS_JS[body.name.toUpperCase()]), 0.0];
  if (bodyHasOverrideJS(body)) return [norm360(body.ra), body.dec];
  const lonTrop = norm360(body.lon + (ctx.ayanamsa || 0.0));
  return eclipticToEquatorialJS(lonTrop, useLat ? (body.lat || 0.0) : 0.0, ctx.eps);
}

function promEqJS(prom, ctx, useLat = true) {
  if (prom.isAngle) {
    const lonTrop = norm360(angleLonInCtxJS(ctx, prom.name) + (ctx.ayanamsa || 0.0));
    return eclipticToEquatorialJS(lonTrop, 0.0, ctx.eps);
  }
  return equatorialOfJS(prom, ctx, useLat);
}

function mundanePhaseJS(raDeg, decDeg, ctx, ramcOverride = null) {
  const ramc = (ramcOverride === null || ramcOverride === undefined) ? ctx.ramc : ramcOverride;
  const [dsa, nsa] = semiArcsJS(decDeg, ctx.lat);
  if (dsa <= 0.0 || nsa <= 0.0) throw makeCircumpolarErr("Mundane phase is not defined for a circumpolar point.");
  const hu = signedDiff(ramc, raDeg);
  if (Math.abs(hu) <= dsa) return norm360(90.0 * hu / dsa);
  const hl = signedDiff(ramc + 180.0, raDeg);
  return norm360(180.0 + 90.0 * hl / nsa);
}

function dthetaToPhaseJS(raDeg, decDeg, psiTargetDeg, ctx) {
  const [dsa, nsa] = semiArcsJS(decDeg, ctx.lat);
  if (dsa <= 0.0 || nsa <= 0.0) throw makeCircumpolarErr("Mundane phase is not defined for a circumpolar point.");
  const psi = norm360(psiTargetDeg);
  if (psi <= 90.0 || psi >= 270.0) {
    const s = psi <= 90.0 ? psi : psi - 360.0;
    return norm360(raDeg + (s / 90.0) * dsa - ctx.ramc);
  }
  return norm360(raDeg + ((psi - 180.0) / 90.0) * nsa - norm360(ctx.ramc + 180.0));
}

function regioPoleJS(offsetDeg, latDeg) {
  return deg(Math.atan(Math.tan(rad(latDeg)) * Math.sin(rad(offsetDeg))));
}

function regioPositionJS(raDeg, decDeg, ctx, ramcOverride = null) {
  const ramc = (ramcOverride === null || ramcOverride === undefined) ? ctx.ramc : ramcOverride;
  const da = rad(signedDiff(raDeg, ramc));
  const phi = rad(ctx.lat), d = rad(decDeg);
  const y = Math.cos(phi) * Math.cos(d) * Math.sin(da);
  const x = Math.cos(phi) * Math.cos(d) * Math.cos(da) + Math.sin(phi) * Math.sin(d);
  const deq = deg(Math.atan2(y, x));
  const pole = regioPoleJS(deq, ctx.lat);
  return [norm360(ramc + deq), pole, deq];
}

function aspectNameJS(aspectDeg) {
  const a = signedDiff(aspectDeg, 0.0);
  const mag = pyRound(Math.abs(a));
  const base = ASPECT_NAMES_JS[mag] || `${Number(Math.abs(a).toPrecision(6))}°`;
  if (mag === 0 || mag === 180) return base;
  return `${a > 0 ? "sinister" : "dexter"} ${base}`;
}

function aspectPointJS(body, aspectDeg, rayMode = "body_lat_zero_rays", oppMode = "zero", ctx = null) {
  const mode = String(rayMode || "body_lat_zero_rays").toLowerCase();
  const opp = String(oppMode || "zero").toLowerCase();
  if (mode === "in_mundo") throw new Error("In-mundo aspects are not ecliptic points; use mundaneAspectArcJS.");
  const a = signedDiff(aspectDeg, 0.0);
  let baseLon, beta;
  if (body.isAngle) {
    if (!ctx) throw new Error("Aspects of an angle need the chart context.");
    baseLon = angleLonInCtxJS(ctx, body.name);
    beta = 0.0;
  } else {
    baseLon = body.lon;
    beta = body.lat || 0.0;
  }
  const isConj = Math.abs(a) < 1e-9;
  if (isConj && bodyHasOverrideJS(body) && !body.isAngle) {
    if (mode === "ecliptic_zero") return makeBodyPosJS(body.name, norm360(baseLon), 0.0);
    return body;
  }
  let lat;
  if (mode === "ecliptic_zero") {
    lat = 0.0;
  } else if (mode === "body_lat_zero_rays") {
    if (isConj) lat = beta;
    else if (Math.abs(Math.abs(a) - 180.0) < 1e-9) lat = opp === "negated" ? -beta : 0.0;
    else lat = 0.0;
  } else if (mode === "bianchini") {
    lat = beta * Math.cos(rad(a));
  } else {
    throw new Error(`Unknown ray latitude mode "${rayMode}".`);
  }
  const name = isConj ? body.name : `${aspectNameJS(a)} ${body.name}`;
  return makeBodyPosJS(name, norm360(baseLon + a), lat);
}

function zodiacalParallelLongitudesJS(decDeg, epsDeg, contra = false) {
  const target = contra ? -decDeg : decDeg;
  let s = Math.sin(rad(target)) / Math.sin(rad(epsDeg));
  if (Math.abs(s) > 1.0 + 1e-15) return [];
  s = Math.max(-1.0, Math.min(1.0, s));
  const l1 = norm360(deg(Math.asin(s)));
  const l2 = norm360(180.0 - deg(Math.asin(s)));
  return Math.abs(signedDiff(l1, l2)) < 1e-9 ? [l1] : [l1, l2].sort((a, b) => a - b);
}

function directKernelJS(sEq, pEq, ctx, system, sAngle = null) {
  const [sRa, sDec] = sEq, [pRa, pDec] = pEq;
  if (system === "cardinal") {
    if (sAngle === "MC" || sAngle === "IC") return norm360(pRa - sRa);
    if (sAngle === "ASC") return norm360(obliqueAscensionEqJS(pRa, pDec, ctx.lat) - sRa);
    if (sAngle === "DSC") return norm360(obliqueDescensionEqJS(pRa, pDec, ctx.lat) - sRa);
    return norm360(obliqueAscensionEqJS(pRa, pDec, ctx.lat) - obliqueAscensionEqJS(sRa, sDec, ctx.lat));
  }
  if (system === "semi_arc") {
    return dthetaToPhaseJS(pRa, pDec, mundanePhaseJS(sRa, sDec, ctx), ctx);
  }
  if (system === "regiomontanus") {
    const [foot, pole] = regioPositionJS(sRa, sDec, ctx);
    return norm360(obliqueAscensionEqJS(pRa, pDec, pole) - foot);
  }
  throw new Error(`Unknown pole system "${system}".`);
}

function directionArcJS(sig, prom, ctx, system = "semi_arc", motion = "direct", sigUseLat = true, promUseLat = true) {
  const sys = String(system).toLowerCase();
  const mot = String(motion).toLowerCase();
  const sEq = equatorialOfJS(sig, ctx, sigUseLat);
  const sAngle = sig.isAngle ? sig.name.toUpperCase() : null;
  const pEq = promEqJS(prom, ctx, promUseLat);
  if (mot === "direct") return directKernelJS(sEq, pEq, ctx, sys, sAngle);
  if (mot === "converse_true") return directKernelJS(pEq, sEq, ctx, sys, null);
  if (mot === "converse_prenatal") return norm360(-directKernelJS(sEq, pEq, ctx, sys, sAngle));
  throw new Error(`Unknown motion "${motion}".`);
}

function mundaneAspectArcJS(sig, prom, aspectDeg, ctx, system = "semi_arc", motion = "direct") {
  const sys = String(system).toLowerCase();
  const mot = String(motion).toLowerCase();
  const sEq = equatorialOfJS(sig, ctx, true);
  const pEq = promEqJS(prom, ctx, true);
  const a = signedDiff(aspectDeg, 0.0);
  const kernel = (mover, fixed, asp) => {
    if (sys === "regiomontanus") {
      const [, , dFixed] = regioPositionJS(fixed[0], fixed[1], ctx);
      const dT = dFixed - asp;
      const poleT = regioPoleJS(dT, ctx.lat);
      return norm360(obliqueAscensionEqJS(mover[0], mover[1], poleT) - (ctx.ramc + dT));
    }
    return dthetaToPhaseJS(mover[0], mover[1], mundanePhaseJS(fixed[0], fixed[1], ctx) + asp, ctx);
  };
  if (mot === "direct") return kernel(pEq, sEq, a);
  if (mot === "converse_true") return kernel(sEq, pEq, -a);
  if (mot === "converse_prenatal") return norm360(-kernel(pEq, sEq, a));
  throw new Error(`Unknown motion "${motion}".`);
}

function mundaneParallelArcJS(sig, prom, ctx, motion = "direct", contra = false) {
  const mot = String(motion).toLowerCase();
  const sEq = equatorialOfJS(sig, ctx, true);
  const pEq = promEqJS(prom, ctx, true);
  const mirror = psi => norm360(contra ? (180.0 - psi) : -psi);
  if (mot === "direct") return dthetaToPhaseJS(pEq[0], pEq[1], mirror(mundanePhaseJS(sEq[0], sEq[1], ctx)), ctx);
  if (mot === "converse_true") return dthetaToPhaseJS(sEq[0], sEq[1], mirror(mundanePhaseJS(pEq[0], pEq[1], ctx)), ctx);
  if (mot === "converse_prenatal") return norm360(-dthetaToPhaseJS(pEq[0], pEq[1], mirror(mundanePhaseJS(sEq[0], sEq[1], ctx)), ctx));
  throw new Error(`Unknown motion "${motion}".`);
}

function raptParallelHitsJS(b1, b2, ctx, includeContra = true) {
  const e1 = promEqJS(b1, ctx, true);
  const e2 = promEqJS(b2, ctx, true);
  const arcs = [e1, e2].map(e => {
    const [dsa, nsa] = semiArcsJS(e[1], ctx.lat);
    if (dsa <= 0.0 || nsa <= 0.0) throw makeCircumpolarErr("Rapt parallels are not defined for a circumpolar body.");
    return [dsa, nsa];
  });
  const bps = [0.0, 360.0];
  for (const e of [e1, e2]) {
    for (const psi of [90.0, 270.0]) {
      const t = dthetaToPhaseJS(e[0], e[1], psi, ctx);
      if (t > 0.0 && t < 360.0) bps.push(t);
    }
  }
  bps.sort((a, b) => a - b);
  const targets = [["parallel", 0.0]];
  if (includeContra) targets.push(["contraparallel", 180.0]);
  const hits = [];
  const seen = [];
  for (let i = 0; i < bps.length - 1; i++) {
    const t0 = bps[i], t1 = bps[i + 1];
    if (t1 - t0 < 1e-12) continue;
    const mid = 0.5 * (t0 + t1);
    const slopes = [], psis = [];
    for (let j = 0; j < 2; j++) {
      const e = j === 0 ? e1 : e2;
      const [dsa, nsa] = arcs[j];
      const psi = mundanePhaseJS(e[0], e[1], ctx, ctx.ramc + mid);
      const upper = psi <= 90.0 || psi >= 270.0;
      slopes.push(90.0 / (upper ? dsa : nsa));
      psis.push(psi);
    }
    const s = slopes[0] + slopes[1];
    const sumMid = psis[0] + psis[1];
    for (const [kind, tgt] of targets) {
      const lo = sumMid + s * (t0 - mid);
      const hi = sumMid + s * (t1 - mid);
      const nLo = Math.ceil((lo - tgt) / 360.0 - 1e-12);
      const nHi = Math.floor((hi - tgt) / 360.0 + 1e-12);
      for (let n = nLo; n <= nHi; n++) {
        let t = mid + (tgt + 360.0 * n - sumMid) / s;
        if (t < t0 - 1e-9 || t >= t1 - 1e-12 || t >= 360.0) continue;
        t = Math.max(0.0, t);
        if (seen.some(([k, tt]) => k === kind && Math.abs(t - tt) < 1e-7)) continue;
        seen.push([kind, t]);
        const p1 = mundanePhaseJS(e1[0], e1[1], ctx, ctx.ramc + t);
        const p2 = mundanePhaseJS(e2[0], e2[1], ctx, ctx.ramc + t);
        const axis = kind === "parallel"
          ? ((p1 <= 90.0 || p1 >= 270.0) ? "MC" : "IC")
          : (p1 >= 180.0 ? "ASC" : "DSC");
        hits.push({ body1: b1.name, body2: b2.name, kind, axis, arcDeg: t, psi1Deg: p1, psi2Deg: p2 });
      }
    }
  }
  hits.sort((a, b) => a.arcDeg - b.arcDeg);
  return hits;
}

function solarRaRateJS(sunLonDeg, epsDeg, lonSpeed = NAIBOD_DEG_PER_YEAR_JS) {
  const [, dec] = eclipticToEquatorialJS(sunLonDeg, 0.0, epsDeg);
  return Math.cos(rad(epsDeg)) / Math.pow(Math.cos(rad(dec)), 2) * lonSpeed;
}

function staticDaysPerDegreeJS(key, ctx = null, customDegPerYr = null) {
  const k = String(key || "naibod").toLowerCase();
  if (k === "ptolemy_equatorial") return TROPICAL_YEAR_DAYS_JS;
  if (k === "ptolemy_julian") return JULIAN_YEAR_DAYS_JS;
  if (k === "ptolemy_360") return 360.0;
  if (k === "naibod") return TROPICAL_YEAR_DAYS_JS / NAIBOD_DEG_PER_YEAR_JS;
  if (k === "cardano") return TROPICAL_YEAR_DAYS_JS / CARDANO_DEG_PER_YEAR_JS;
  if (k === "custom") {
    if (!Number.isFinite(customDegPerYr) || customDegPerYr <= 0) throw new Error("Custom time key requires a positive degrees-per-year rate.");
    return TROPICAL_YEAR_DAYS_JS / customDegPerYr;
  }
  if (k === "placidus_solar_rate") {
    if (!ctx || ctx.sunLon === null || ctx.sunLon === undefined) throw new Error("Placidus solar rate key requires a Sun position in the body list.");
    const lonTrop = norm360(ctx.sunLon + (ctx.ayanamsa || 0.0));
    return TROPICAL_YEAR_DAYS_JS / solarRaRateJS(lonTrop, ctx.eps, ctx.sunSpeed ?? NAIBOD_DEG_PER_YEAR_JS);
  }
  throw new Error(`Time key "${key}" requires ephemeris solar motion (available via the Python CLI).`);
}

function arcToDaysJS(arcDeg, key = "naibod", ctx = null, customDegPerYr = null) {
  return arcDeg * staticDaysPerDegreeJS(key, ctx, customDegPerYr);
}
function arcToYearsJS(arcDeg, key = "naibod", ctx = null, customDegPerYr = null) {
  return arcToDaysJS(arcDeg, key, ctx, customDegPerYr) / TROPICAL_YEAR_DAYS_JS;
}
function daysToArcJS(days, key = "naibod", ctx = null, customDegPerYr = null) {
  return days / staticDaysPerDegreeJS(key, ctx, customDegPerYr);
}
function yearsToArcJS(years, key = "naibod", ctx = null, customDegPerYr = null) {
  return daysToArcJS(years * TROPICAL_YEAR_DAYS_JS, key, ctx, customDegPerYr);
}

function safeYearsJS(arcDeg, spec, ctx) {
  try { return arcToYearsJS(arcDeg, spec.key || "naibod", ctx, spec.customDegPerYr ?? null); }
  catch (e) { return null; }
}

function directPairJS(sig, prom, ctx, spec = {}) {
  const system = String(spec.system || "semi_arc").toLowerCase();
  const motion = String(spec.motion || "direct").toLowerCase();
  const rayMode = String(spec.rayMode || "body_lat_zero_rays").toLowerCase();
  const oppMode = String(spec.oppMode || "zero").toLowerCase();
  const key = String(spec.key || "naibod").toLowerCase();
  const asp = signedDiff(spec.aspectDeg ?? 0.0, 0.0);
  let arc, label, pLon = null, pLat = null, note;
  if (rayMode === "in_mundo") {
    arc = mundaneAspectArcJS(sig, prom, asp, ctx, system, motion);
    label = Math.abs(asp) < 1e-9 ? prom.name : `${aspectNameJS(asp)} ${prom.name}`;
    note = "in mundo";
  } else {
    const pt = aspectPointJS(prom, asp, rayMode, oppMode, ctx);
    const useLat = rayMode !== "ecliptic_zero";
    arc = directionArcJS(sig, pt, ctx, system, motion, useLat, true);
    label = pt.name;
    pLon = pt.lon;
    pLat = pt.lat;
    note = "in zodiaco";
  }
  return {
    significator: sig.name, promissor: label, aspectDeg: asp,
    system, motion, rayMode, arcDeg: arc,
    years: safeYearsJS(arc, { key, customDegPerYr: spec.customDegPerYr }, ctx),
    key, promissorLon: pLon, promissorLat: pLat, note,
  };
}

function compareDirectionMethodsJS(sig, prom, ctx, spec = {}) {
  const out = {};
  for (const sys of ["cardinal", "semi_arc", "regiomontanus"]) {
    out[sys] = directPairJS(sig, prom, ctx, { ...spec, system: sys });
  }
  return out;
}

function eclipticFromOaPD(oaDeg, poleDeg, epsDeg) {
  let lon = ascFromRamc(norm360(oaDeg - 90.0), poleDeg, epsDeg);
  const [ra, dec] = eclipticToEquatorialJS(lon, 0.0, epsDeg);
  if (Math.abs(signedDiff(obliqueAscensionEqJS(ra, dec, poleDeg), oaDeg)) > 1e-6) {
    lon = norm360(lon + 180.0);
  }
  return lon;
}

function regiomontanusInverseJS(sig, arcDeg, ctx, motion = "converse_true") {
  const mot = String(motion || "converse_true").toLowerCase();
  const [sRa, sDec] = equatorialOfJS(sig, ctx, true);
  const [dsa, nsa] = semiArcsJS(sDec, ctx.lat);
  let pole, deq, oaS, target, shiftedRa;
  if (mot === "converse_true") {
    const movedRamc = norm360(ctx.ramc + arcDeg);
    [, pole, deq] = regioPositionJS(sRa, sDec, ctx, movedRamc);
    oaS = obliqueAscensionEqJS(sRa, sDec, pole);
    target = norm360(oaS - arcDeg);
    shiftedRa = norm360(sRa - arcDeg);
  } else if (mot === "direct") {
    let foot;
    [foot, pole, deq] = regioPositionJS(sRa, sDec, ctx);
    oaS = foot;
    target = norm360(foot + arcDeg);
    shiftedRa = sRa;
  } else {
    throw new Error("Regiomontanus inversion supports direct and converse_true motions.");
  }
  const lonTrop = eclipticFromOaPD(target, pole, ctx.eps);
  return {
    dsaDeg: dsa, nsaDeg: nsa, sigRaDeg: sRa, sigDecDeg: sDec,
    shiftedRaDeg: shiftedRa, meridianDistanceDeg: deq, poleDeg: pole,
    oaSigUnderPoleDeg: oaS, targetOaDeg: target, lonDeg: norm360(lonTrop - (ctx.ayanamsa || 0.0)),
  };
}

function birthTimeSensitivityJS(sig, prom, ctx, spec = {}, minutes = 4.0) {
  const d = OMEGA_EARTH_DEG_PER_MIN_JS * minutes;
  const base = directPairJS(sig, prom, ctx, spec);
  const early = directPairJS(sig, prom, { ...ctx, ramc: norm360(ctx.ramc - d) }, spec);
  const late = directPairJS(sig, prom, { ...ctx, ramc: norm360(ctx.ramc + d) }, spec);
  const slope = minutes ? signedDiff(late.arcDeg, early.arcDeg) / (2.0 * minutes) : 0.0;
  return {
    minutes, dramcDeg: d, arcDeg: base.arcDeg, arcEarlyDeg: early.arcDeg, arcLateDeg: late.arcDeg,
    dArcPerMin: slope, years: base.years, yearsEarly: early.years, yearsLate: late.years,
  };
}

function scanDirectionsJS(sigs, proms, ctx, spec = {}, aspects = PTOLEMAIC_ASPECTS_JS, maxArcDeg = 90.0, motions = null) {
  const motList = motions ? motions.map(m => String(m).toLowerCase()) : [String(spec.motion || "direct").toLowerCase()];
  const hits = [];
  for (const sig of sigs) {
    for (const prom of proms) {
      if (prom.name === sig.name) continue;
      for (const asp of aspects) {
        for (const mot of motList) {
          let h;
          try { h = directPairJS(sig, prom, ctx, { ...spec, aspectDeg: asp, motion: mot }); }
          catch (e) { if (e && e.isCircumpolar) continue; throw e; }
          if (h.arcDeg <= maxArcDeg) hits.push(h);
        }
      }
    }
  }
  hits.sort((a, b) => (a.arcDeg - b.arcDeg) || a.significator.localeCompare(b.significator) || a.promissor.localeCompare(b.promissor));
  return hits;
}

function boundSpanAtJS(lonDeg, sys = "egyptian", isDay = true) {
  const l = norm360(lonDeg), s = Math.floor(l / 30) % 12, rem = l - 30 * s;
  const key = String(sys || "egyptian").toLowerCase();
  let tbl;
  if (key === "ptolemaic") tbl = PTOLEMAIC_BOUNDS_JS;
  else if (key === "chaldean") tbl = isDay ? CHALDEAN_BOUNDS_JS : CHALDEAN_BOUNDS_NIGHT_JS;
  else if (key === "egyptian") tbl = EGYPTIAN_BOUNDS_JS;
  else throw new Error(`Unknown bound system "${sys}".`);
  let prev = 0;
  for (const [endDeg, lord] of tbl[s]) {
    if (rem < endDeg || endDeg === 30) {
      return { lord, sign: SIGNS[s], startLon: norm360(30 * s + prev), endLon: norm360(30 * s + endDeg) };
    }
    prev = endDeg;
  }
  const last = tbl[s][4];
  return { lord: last[1], sign: SIGNS[s], startLon: norm360(30 * s + tbl[s][3][0]), endLon: norm360(30 * s + 30) };
}

function distributeThroughBoundsJS(sig, ctx, boundSys = "egyptian", spec = {}, maxArcDeg = 90.0, isDay = true, partners = [], partnerAspects = PTOLEMAIC_ASPECTS_JS) {
  const system = String(spec.system || "semi_arc").toLowerCase();
  const rayMode = String(spec.rayMode || "body_lat_zero_rays").toLowerCase();
  const useLat = rayMode !== "ecliptic_zero";
  const lamS = bodyLonInCtxJS(sig, ctx);
  const arcTo = lon => directionArcJS(sig, makeBodyPosJS("b", norm360(lon), 0.0), ctx, system, "direct", useLat, true);
  const partnerHits = [];
  for (const body of partners) {
    if (body.name === sig.name) continue;
    for (const asp of partnerAspects) {
      let h;
      try { h = directPairJS(sig, body, ctx, { ...spec, aspectDeg: asp, motion: "direct" }); }
      catch (e) { if (e && e.isCircumpolar) continue; throw e; }
      if (h.arcDeg <= maxArcDeg) partnerHits.push([h.promissor, h.arcDeg]);
    }
  }
  partnerHits.sort((a, b) => a[1] - b[1]);
  const eras = [];
  let span = boundSpanAtJS(lamS, boundSys, isDay);
  let arcStart = 0.0, curLon = lamS, travelled = 0.0;
  while (travelled < 360.0) {
    const endLon = norm360(span.endLon);
    let arcEnd;
    try { arcEnd = arcTo(endLon); }
    catch (e) { if (e && e.isCircumpolar) break; throw e; }
    if (arcEnd < arcStart - 1e-9) break;
    const cap = Math.min(arcEnd, maxArcDeg);
    const inside = partnerHits.filter(([, a]) => a >= arcStart && a < cap);
    eras.push({
      lord: span.lord, sign: span.sign,
      startLon: eras.length ? norm360(span.startLon) : lamS,
      endLon, arcStartDeg: arcStart, arcEndDeg: arcEnd,
      yearsStart: safeYearsJS(arcStart, spec, ctx),
      yearsEnd: safeYearsJS(arcEnd, spec, ctx),
      partners: inside,
    });
    if (arcEnd >= maxArcDeg) break;
    travelled += norm360(endLon - curLon) || 30.0;
    curLon = endLon;
    arcStart = arcEnd;
    span = boundSpanAtJS(endLon + 1e-9, boundSys, isDay);
  }
  return eras;
}

/* >>> v0.5 PHASIS & COURTS KERNELS (mirrors sidera.phasis, sidera.courts) >>> */
/* ==========================================================================
   PHASIS + COURTS — browser kernels ported from sidera v0.5
   (src/sidera/phasis.py, src/sidera/courts.py, core.mean_obliquity).

   Classic script, pure ES2020, no DOM, no network. Depends on these globals
   already defined by the page: norm360, signedDiff, rad, deg, julianToJd,
   gregorianToJd, historicalToJd, jdToCal.

   Two layers:
   (1) Deterministic kernels. These match the Python to < 1e-6 deg (or exactly).
   (2) An offline approximate ephemeris that stands in for the Swiss Ephemeris,
       which the browser does not have: Espenak–Meeus Delta T, VSOP87 Sun (Meeus App. III truncation),
       Meeus ch. 47 Moon (full tables 47.A/47.B), IAU 1980 main nutation terms,
       and Meeus 12.4 sidereal time. Heliacal events, sunrise/sunset, planetary
       hours and decumbiture station times built on it agree with the
       Swiss-Ephemeris Python to the tolerances stated in the parity tests.

   Dict-like results keep the Python key names (snake_case), so they can be
   compared field by field. The planetary-hour record is camelCase.
   ========================================================================== */

/* ---------- constants ---------- */
const PHASIS_J2000_JD_JS = 2451545.0;
const PHASIS_JULIAN_YEAR_DAYS_JS = 365.25;
const PHASIS_TROPICAL_YEAR_DAYS_JS = 365.24219;
const SIDEREAL_RATE_DEG_PER_DAY_JS = 360.98564736629;
const ALMAGEST_EPOCH_YEAR_JS = 137.0;
const ALMAGEST_EPOCH_JD_JS = julianToJd(137, 7, 20, 12);  // AD 137 Jul 20 (Julian), Thoth 1 of Antoninus 1
const PARAN_ANGLES_JS = ["rising", "culminating", "setting", "anti-culminating"];
const APPARENT_HORIZON_DEG_JS = -0.5667;
const SUN_APPARENT_HORIZON_DEG_JS = -0.8333;
const SEVEN_CLASSICAL_JS = ["Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn"];

/* ---------- star catalogue (values generated from phasis._STAR_ROWS) ---------- */
const PHASIS_STARS_JS = [
  {"name": "Aldebaran", "designation": "alpha Tau", "ra": 68.98016666666666, "dec": 16.509305555555557, "mag": 0.85, "pm_ra": 63.0, "pm_dec": -190.0, "almagest_lon": 42.666666666666664, "almagest_lat": -5.166666666666667, "almagest_mag": 1.0, "almagest_verified": true, "temperament": ["Mars"], "tetrabiblos_group": "the bright star of the Hyades", "note": "Almagest XXIII.14 (Toomer p. 362): Tau 12;40, -5;10, mag 1."},
  {"name": "Regulus", "designation": "alpha Leo", "ra": 152.09295833333334, "dec": 11.967194444444445, "mag": 1.35, "pm_ra": -249.0, "pm_dec": 5.0, "almagest_lon": 122.5, "almagest_lat": 0.16666666666666666, "almagest_mag": 1.0, "almagest_verified": true, "temperament": ["Mars", "Jupiter"], "tetrabiblos_group": "the bright star on the heart of the Lion", "note": "Almagest XXVI.8 (Toomer p. 367): Leo 2;30, +0;10, mag 1."},
  {"name": "Spica", "designation": "alpha Vir", "ra": 201.29825, "dec": -11.161333333333333, "mag": 0.97, "pm_ra": -43.0, "pm_dec": -32.0, "almagest_lon": 176.66666666666666, "almagest_lat": -2.0, "almagest_mag": 1.0, "almagest_verified": true, "temperament": ["Venus", "Mars"], "tetrabiblos_group": "Spica: Venus, and to a lesser degree Mars", "note": "Almagest XXVII.14 (Toomer p. 369): Vir 26;40, -2;00, mag 1."},
  {"name": "Antares", "designation": "alpha Sco", "ra": 247.35191666666668, "dec": -26.432000000000002, "mag": 1.06, "pm_ra": -12.0, "pm_dec": -23.0, "almagest_lon": 222.66666666666666, "almagest_lat": -4.0, "almagest_mag": 2.0, "almagest_verified": true, "temperament": ["Mars", "Jupiter"], "tetrabiblos_group": "the bright star in the body of the Scorpion", "note": "Almagest XXIX.8 (Toomer p. 372): Sco 12;40, -4;00, mag 2."},
  {"name": "Sirius", "designation": "alpha CMa", "ra": 101.28716666666666, "dec": -16.71611111111111, "mag": -1.46, "pm_ra": -546.0, "pm_dec": -1223.0, "almagest_lon": 77.66666666666667, "almagest_lat": -39.166666666666664, "almagest_mag": 1.0, "almagest_verified": true, "temperament": ["Jupiter", "Mars"], "tetrabiblos_group": "the Dog: Jupiter, and to a lesser degree Mars", "note": "Almagest XXXVIII.1 (Toomer p. 387): Gem 17;40, -39;10, mag 1."},
  {"name": "Fomalhaut", "designation": "alpha PsA", "ra": 344.4127083333333, "dec": -29.62225, "mag": 1.16, "pm_ra": 329.0, "pm_dec": -164.0, "almagest_lon": 307.0, "almagest_lat": -20.333333333333332, "almagest_mag": 1.0, "almagest_verified": true, "temperament": ["Venus", "Mercury"], "tetrabiblos_group": "the bright star at the mouth of the Southern Fish", "note": "Almagest XXXII.42 / XLVIII.1 (Toomer pp. 378, 398): Aqr 7;00, -20;20, mag 1 (Greek ms. D and Arabic tradition give -23;00)."},
  {"name": "Vega", "designation": "alpha Lyr", "ra": 279.23475, "dec": 38.78369444444444, "mag": 0.03, "pm_ra": 201.0, "pm_dec": 286.0, "almagest_lon": 257.3333333333333, "almagest_lat": 62.0, "almagest_mag": 1.0, "almagest_verified": true, "temperament": ["Venus", "Mercury"], "tetrabiblos_group": "the bright star of the Lyre", "note": "Almagest VIII.1 (Toomer p. 349): Sgr 17;20, +62;00, mag 1."},
  {"name": "Arcturus", "designation": "alpha Boo", "ra": 213.91529166666666, "dec": 19.18241666666667, "mag": -0.05, "pm_ra": -1093.0, "pm_dec": -2000.0, "almagest_lon": 177.0, "almagest_lat": 31.5, "almagest_mag": 1.0, "almagest_verified": true, "temperament": ["Jupiter", "Mars"], "tetrabiblos_group": "Arcturus", "note": "Almagest V.23 outside Bootes (Toomer p. 347): Vir 27;00, +31;30, mag 1."},
  {"name": "Procyon", "designation": "alpha CMi", "ra": 114.8255, "dec": 5.2250000000000005, "mag": 0.34, "pm_ra": -716.0, "pm_dec": -1035.0, "almagest_lon": 89.16666666666667, "almagest_lat": -16.166666666666668, "almagest_mag": 1.0, "almagest_verified": true, "temperament": ["Mercury", "Mars"], "tetrabiblos_group": "Procyon: Mercury, and to a lesser degree Mars", "note": "Almagest XXXIX.2 (Toomer p. 388): Gem 29;10 (D, Ar; other Greek mss. 29;30), -16;10, mag 1."},
  {"name": "Pollux", "designation": "beta Gem", "ra": 116.32895833333333, "dec": 28.026194444444442, "mag": 1.14, "pm_ra": -626.0, "pm_dec": -46.0, "almagest_lon": 86.66666666666667, "almagest_lat": 6.25, "almagest_mag": 2.0, "almagest_verified": true, "temperament": ["Mars"], "tetrabiblos_group": "the star on the head of the following Twin", "note": "Almagest XXIV.2 (Toomer p. 364): Gem 26;40, +6;15, mag 2."},
  {"name": "Castor", "designation": "alpha Gem", "ra": 113.64945833333333, "dec": 31.888277777777777, "mag": 1.58, "pm_ra": -191.0, "pm_dec": -145.0, "almagest_lon": 83.33333333333333, "almagest_lat": 9.5, "almagest_mag": 2.0, "almagest_verified": true, "temperament": ["Mercury"], "tetrabiblos_group": "the star on the head of the preceding Twin", "note": "Almagest XXIV.1 (Toomer p. 364): Gem 23;20, +9;30 (D, Ar variant +9;40), mag 2."},
  {"name": "Capella", "designation": "alpha Aur", "ra": 79.17233333333333, "dec": 45.998, "mag": 0.08, "pm_ra": 75.0, "pm_dec": -427.0, "almagest_lon": 55.0, "almagest_lat": 22.5, "almagest_mag": 1.0, "almagest_verified": true, "temperament": ["Mars", "Mercury"], "tetrabiblos_group": "the bright stars of the Charioteer", "note": "Almagest XII.3 (Toomer p. 353): Tau 25;00, +22;30, mag 1."},
  {"name": "Betelgeuse", "designation": "alpha Ori", "ra": 88.79295833333335, "dec": 7.407055555555556, "mag": 0.5, "pm_ra": 27.0, "pm_dec": 11.0, "almagest_lon": 62.0, "almagest_lat": -17.0, "almagest_mag": 1.0, "almagest_verified": true, "temperament": ["Mars", "Mercury"], "tetrabiblos_group": "the stars in the shoulders of Orion", "note": "Almagest XXXV.2 (Toomer p. 382): Gem 2;00, -17;00, mag <1."},
  {"name": "Rigel", "designation": "beta Ori", "ra": 78.63445833333334, "dec": -8.201638888888889, "mag": 0.13, "pm_ra": 1.0, "pm_dec": 0.0, "almagest_lon": 49.833333333333336, "almagest_lat": -31.5, "almagest_mag": 1.0, "almagest_verified": true, "temperament": ["Jupiter", "Saturn"], "tetrabiblos_group": "the other bright stars of Orion", "note": "Almagest XXXV.35 (Toomer p. 384): Tau 19;50, -31;30, mag 1."},
  {"name": "Altair", "designation": "alpha Aql", "ra": 297.69579166666665, "dec": 8.868333333333334, "mag": 0.76, "pm_ra": 537.0, "pm_dec": 386.0, "almagest_lon": 273.8333333333333, "almagest_lat": 29.166666666666668, "almagest_mag": 2.0, "almagest_verified": true, "temperament": ["Mars", "Jupiter"], "tetrabiblos_group": "the stars of the Eagle", "note": "Almagest XVI.3 (Toomer p. 356): Cap 3;50, +29;10, mag >2."},
  {"name": "Deneb", "designation": "alpha Cyg", "ra": 310.358, "dec": 45.28033333333333, "mag": 1.25, "pm_ra": 2.0, "pm_dec": 2.0, "almagest_lon": 309.1666666666667, "almagest_lat": 60.0, "almagest_mag": 2.0, "almagest_verified": true, "temperament": ["Venus", "Mercury"], "tetrabiblos_group": "the bright stars of the Swan", "note": "Almagest IX.5 (Toomer p. 350): Aqr 9;10, +60;00, mag 2 (tail of the Bird)."},
  {"name": "Algol", "designation": "beta Per", "ra": 47.042208333333335, "dec": 40.95563888888889, "mag": 2.12, "pm_ra": 3.0, "pm_dec": -2.0, "almagest_lon": 29.666666666666668, "almagest_lat": 23.0, "almagest_mag": 2.0, "almagest_verified": true, "temperament": ["Saturn", "Jupiter"], "tetrabiblos_group": "the stars in the Gorgon's head of Perseus", "note": "Almagest XI.12 (Toomer p. 352): Ari 29;40, +23;00, mag 2."},
  {"name": "Alcyone", "designation": "eta Tau", "ra": 56.87116666666667, "dec": 24.10513888888889, "mag": 2.87, "pm_ra": 19.0, "pm_dec": -43.0, "almagest_lon": 32.5, "almagest_lat": 3.6666666666666665, "almagest_mag": 5.0, "almagest_verified": true, "temperament": ["Moon", "Mars"], "tetrabiblos_group": "the Pleiades", "note": "Almagest XXIII.31 (Toomer p. 363): Tau 2;30, +3;40, mag 5. Ptolemy catalogues the Pleiades outline rather than eta Tau alone (XXIII.30: Tau 2;10, +4;30; XXIII.31: Tau 2;30, +3;40; XXIII.32: Tau 3;40, +3;20)."},
  {"name": "Vindemiatrix", "designation": "epsilon Vir", "ra": 195.54416666666668, "dec": 10.959138888888889, "mag": 2.83, "pm_ra": -275.0, "pm_dec": 20.0, "almagest_lon": 162.16666666666666, "almagest_lat": 15.166666666666666, "almagest_mag": 3.0, "almagest_verified": true, "temperament": ["Saturn", "Mercury"], "tetrabiblos_group": "the star called Vindemiator (the Grape-Gatherer)", "note": "Almagest XXVII.13 (Toomer p. 369): Vir 12;10, +15;10 (D, Ar; other Greek mss. +20;15), mag >3."},
  {"name": "Denebola", "designation": "beta Leo", "ra": 177.26491666666666, "dec": 14.572055555555556, "mag": 2.13, "pm_ra": -499.0, "pm_dec": -114.0, "almagest_lon": 144.5, "almagest_lat": 11.833333333333334, "almagest_mag": 1.0, "almagest_verified": true, "temperament": ["Saturn", "Venus"], "tetrabiblos_group": "the stars in the tail of the Lion", "note": "Almagest XXVI.27 (Toomer p. 368): Leo 24;30, +11;50, mag <1."},
  {"name": "Canopus", "designation": "alpha Car", "ra": 95.98795833333334, "dec": -52.69566666666666, "mag": -0.74, "pm_ra": 20.0, "pm_dec": 24.0, "almagest_lon": 77.16666666666667, "almagest_lat": -75.0, "almagest_mag": 1.0, "almagest_verified": true, "temperament": ["Saturn", "Jupiter"], "tetrabiblos_group": "the bright star of the Ship Argo", "note": "Almagest XL.44 (Toomer p. 391): Gem 17;10, -75;00, mag 1."},
  {"name": "Achernar", "designation": "alpha Eri", "ra": 24.428541666666668, "dec": -57.23675, "mag": 0.46, "pm_ra": 88.0, "pm_dec": -40.0, "almagest_lon": null, "almagest_lat": null, "almagest_mag": null, "almagest_verified": true, "temperament": ["Jupiter"], "tetrabiblos_group": "the last bright star of the River", "note": "Absent from the Almagest catalogue: Ptolemy's last star of Eridanus (XXXVI.34, Toomer p. 386, Ari 0;10, -53;30) is theta Eridani (Acamar); alpha Eri lay below the Alexandrian horizon."},
  {"name": "Bellatrix", "designation": "gamma Ori", "ra": 81.28275, "dec": 6.349694444444444, "mag": 1.64, "pm_ra": -9.0, "pm_dec": -13.0, "almagest_lon": 54.0, "almagest_lat": -17.5, "almagest_mag": 2.0, "almagest_verified": true, "temperament": ["Mars", "Mercury"], "tetrabiblos_group": "the stars in the shoulders of Orion", "note": "Almagest XXXV.3 (Toomer p. 383): Tau 24;00, -17;30, mag 2."},
  {"name": "Alphard", "designation": "alpha Hya", "ra": 141.89683333333332, "dec": -8.658611111111112, "mag": 1.98, "pm_ra": -15.0, "pm_dec": 34.0, "almagest_lon": 120.0, "almagest_lat": -20.5, "almagest_mag": 2.0, "almagest_verified": true, "temperament": ["Saturn", "Venus"], "tetrabiblos_group": "the bright stars of the Hydra", "note": "Almagest XLI.12 (Toomer p. 392): Leo 0;00, -20;30 (P-K emend -23;00), mag 2."},
  {"name": "Alphecca", "designation": "alpha CrB", "ra": 233.67195833333332, "dec": 26.714694444444444, "mag": 2.23, "pm_ra": 120.0, "pm_dec": -89.0, "almagest_lon": 194.66666666666666, "almagest_lat": 44.5, "almagest_mag": 2.0, "almagest_verified": true, "temperament": ["Venus", "Mercury"], "tetrabiblos_group": "the stars of the Northern Crown", "note": "Almagest VI.1 (Toomer p. 347): Lib 14;40, +44;30, mag >2."},
  {"name": "Zubenelgenubi", "designation": "alpha2 Lib", "ra": 222.719625, "dec": -16.041777777777778, "mag": 2.75, "pm_ra": -106.0, "pm_dec": -69.0, "almagest_lon": 198.0, "almagest_lat": 0.6666666666666666, "almagest_mag": 2.0, "almagest_verified": true, "temperament": ["Jupiter", "Mercury"], "tetrabiblos_group": "the stars at the tips of the Claws", "note": "Almagest XXVIII.1 (Toomer p. 371): Lib 18;00, +0;40, mag 2."},
  {"name": "Zubeneschamali", "designation": "beta Lib", "ra": 229.25170833333334, "dec": -9.382916666666667, "mag": 2.61, "pm_ra": -96.0, "pm_dec": -20.0, "almagest_lon": 202.16666666666666, "almagest_lat": 8.833333333333334, "almagest_mag": 2.0, "almagest_verified": true, "temperament": ["Jupiter", "Mercury"], "tetrabiblos_group": "the stars at the tips of the Claws", "note": "Almagest XXVIII.3 (Toomer p. 371): Lib 22;10, +8;50, mag 2."},
  {"name": "Scheat", "designation": "beta Peg", "ra": 345.9435833333333, "dec": 28.08277777777778, "mag": 2.42, "pm_ra": 188.0, "pm_dec": 137.0, "almagest_lon": 332.1666666666667, "almagest_lat": 31.0, "almagest_mag": 2.0, "almagest_verified": true, "temperament": ["Mars", "Mercury"], "tetrabiblos_group": "the bright stars of Pegasus", "note": "Almagest XIX.3 (Toomer p. 358): Psc 2;10, +31;00, mag <2."},
  {"name": "Markab", "designation": "alpha Peg", "ra": 346.1902083333333, "dec": 15.205277777777777, "mag": 2.49, "pm_ra": 61.0, "pm_dec": -43.0, "almagest_lon": 326.6666666666667, "almagest_lat": 19.666666666666668, "almagest_mag": 2.0, "almagest_verified": true, "temperament": ["Mars", "Mercury"], "tetrabiblos_group": "the bright stars of Pegasus", "note": "Almagest XIX.4 (Toomer p. 358): Aqr 26;40, +19;40, mag <2."},
  {"name": "Rasalhague", "designation": "alpha Oph", "ra": 263.73362499999996, "dec": 12.560027777777778, "mag": 2.07, "pm_ra": 110.0, "pm_dec": -222.0, "almagest_lon": 234.83333333333334, "almagest_lat": 36.0, "almagest_mag": 3.0, "almagest_verified": true, "temperament": ["Saturn", "Venus"], "tetrabiblos_group": "the stars of the Serpent-Bearer", "note": "Almagest XIII.1 (Toomer p. 354): Sco 24;50, +36;00, mag >3."},
];

const PHASIS_STAR_ALIASES_JS = {
  "pleiades": "Alcyone",
  "alcyone": "Alcyone",
  "dog star": "Sirius",
  "cor leonis": "Regulus",
  "basiliscus": "Regulus",
};

function getStarJS(name) {
  if (name && typeof name === "object") return name;
  const key = String(name).trim().toLowerCase();
  if (Object.prototype.hasOwnProperty.call(PHASIS_STAR_ALIASES_JS, key)) {
    const target = PHASIS_STAR_ALIASES_JS[key];
    return PHASIS_STARS_JS.find(s => s.name === target);
  }
  const hit = PHASIS_STARS_JS.find(s => s.name.toLowerCase() === key);
  if (!hit) throw new Error(`Unknown star: '${name}'`);
  return hit;
}

/* ---------- obliquity and precession ---------- */
function meanObliquityJS(year) {
  const u = (year - 2000.0) / 10000.0;
  const eps = 84381.448
    - 4680.93 * u
    - 1.55 * u ** 2
    + 1999.25 * u ** 3
    - 51.38 * u ** 4
    - 249.67 * u ** 5
    - 39.05 * u ** 6
    + 7.12 * u ** 7
    + 27.87 * u ** 8
    + 5.79 * u ** 9
    + 2.45 * u ** 10;
  return eps / 3600.0;
}

function _phasisYearOfJdJS(jd) { return 2000.0 + (jd - PHASIS_J2000_JD_JS) / PHASIS_JULIAN_YEAR_DAYS_JS; }

/* Python-form conversions used inside the phasis kernels (atan2/asin form of phasis.py). */
function _phasisEqToEclJS(raDeg, decDeg, epsDeg) {
  const a = rad(raDeg), d = rad(decDeg), e = rad(epsDeg);
  const sinB = Math.sin(d) * Math.cos(e) - Math.cos(d) * Math.sin(e) * Math.sin(a);
  const lam = Math.atan2(Math.sin(a) * Math.cos(e) * Math.cos(d) + Math.sin(d) * Math.sin(e), Math.cos(a) * Math.cos(d));
  return [norm360(deg(lam)), deg(Math.asin(Math.max(-1, Math.min(1, sinB))))];
}
function _phasisEclToEqJS(lonDeg, latDeg, epsDeg) {
  const l = rad(lonDeg), b = rad(latDeg), e = rad(epsDeg);
  const sinD = Math.sin(b) * Math.cos(e) + Math.cos(b) * Math.sin(e) * Math.sin(l);
  const ra = Math.atan2(Math.sin(l) * Math.cos(e) * Math.cos(b) - Math.sin(b) * Math.sin(e), Math.cos(l) * Math.cos(b));
  return [norm360(deg(ra)), deg(Math.asin(Math.max(-1, Math.min(1, sinD))))];
}

/* IAU 1976 (Lieske) precession, Meeus 21.2-21.4, J2000 mean -> mean equator of jd. Returns [ra, dec]. */
function precessEquatorialFromJ2000JS(raDeg, decDeg, jd) {
  const t = (jd - PHASIS_J2000_JD_JS) / 36525.0;
  const zeta = (2306.2181 * t + 0.30188 * t ** 2 + 0.017998 * t ** 3) / 3600.0;
  const z = (2306.2181 * t + 1.09468 * t ** 2 + 0.018203 * t ** 3) / 3600.0;
  const theta = (2004.3109 * t - 0.42665 * t ** 2 - 0.041833 * t ** 3) / 3600.0;
  const a0 = rad(raDeg), d0 = rad(decDeg), ze = rad(zeta), th = rad(theta);
  const A = Math.cos(d0) * Math.sin(a0 + ze);
  const B = Math.cos(th) * Math.cos(d0) * Math.cos(a0 + ze) - Math.sin(th) * Math.sin(d0);
  const C = Math.sin(th) * Math.cos(d0) * Math.cos(a0 + ze) + Math.cos(th) * Math.sin(d0);
  const ra = norm360(deg(Math.atan2(A, B)) + z);
  const dec = deg(Math.asin(Math.max(-1, Math.min(1, C))));
  return [ra, dec];
}

function precessStarToJdJS(star, jd, applyProperMotion = true) {
  const s = getStarJS(star);
  let ra0 = s.ra, dec0 = s.dec;
  if (applyProperMotion) {
    const yrs = (jd - PHASIS_J2000_JD_JS) / PHASIS_JULIAN_YEAR_DAYS_JS;
    const cosD = Math.max(1e-6, Math.cos(rad(dec0)));
    ra0 = ra0 + (s.pm_ra / 3.6e6) * yrs / cosD;
    dec0 = dec0 + (s.pm_dec / 3.6e6) * yrs;
  }
  const [ra, dec] = precessEquatorialFromJ2000JS(ra0, dec0, jd);
  const eps = meanObliquityJS(_phasisYearOfJdJS(jd));
  const [lon, lat] = _phasisEqToEclJS(ra, dec, eps);
  return { name: s.name, jd, ra, dec, lon, lat, obliquity: eps, mag: s.mag };
}

function starLonAtYearJS(star, year) {
  const jd = PHASIS_J2000_JD_JS + (year - 2000.0) * PHASIS_JULIAN_YEAR_DAYS_JS;
  return precessStarToJdJS(star, jd).lon;
}

const ALFONSINE_INCREMENT_1252_DEG_JS = 17.0 + 8.0 / 60.0;
const ALFONSINE_EPOCH_YEAR_JS = 1252.0;
const ALFONSINE_MEAN_RATE_DEG_PER_YR_JS = 360.0 / 49000.0;
const PTOLEMAIC_RATE_DEG_PER_YR_JS = 1.0 / 100.0;

function gauricoStarPrecessionJS(star, year = 1530.0) {
  const s = getStarJS(star);
  const modern = starLonAtYearJS(s, year);
  const out = {
    star: s.name, year, modern_lon: modern,
    almagest_lon: s.almagest_lon, almagest_verified: s.almagest_verified,
  };
  if (s.almagest_lon === null || s.almagest_lon === undefined) {
    return Object.assign(out, { ptolemaic_rate_lon: null, alfonsine_frozen_lon: null, alfonsine_mean_lon: null, errors_deg: {}, note: s.note });
  }
  const ptol = norm360(s.almagest_lon + (year - ALMAGEST_EPOCH_YEAR_JS) * PTOLEMAIC_RATE_DEG_PER_YR_JS);
  const alfFrozen = norm360(s.almagest_lon + ALFONSINE_INCREMENT_1252_DEG_JS);
  const alfMean = norm360(alfFrozen + (year - ALFONSINE_EPOCH_YEAR_JS) * ALFONSINE_MEAN_RATE_DEG_PER_YR_JS);
  return Object.assign(out, {
    ptolemaic_rate_lon: ptol,
    alfonsine_frozen_lon: alfFrozen,
    alfonsine_mean_lon: alfMean,
    errors_deg: {
      ptolemaic_rate: signedDiff(ptol, modern),
      alfonsine_frozen: signedDiff(alfFrozen, modern),
      alfonsine_mean: signedDiff(alfMean, modern),
    },
    note: s.note,
  });
}

function almagestOffsetAuditJS() {
  const rows = [];
  for (const s of PHASIS_STARS_JS) {
    if (s.almagest_lon === null || s.almagest_lon === undefined) continue;
    const pos = precessStarToJdJS(s, ALMAGEST_EPOCH_JD_JS);
    rows.push({
      star: s.name,
      verified: s.almagest_verified,
      modern_lon_ad137: pos.lon,
      almagest_lon: s.almagest_lon,
      offset_deg: signedDiff(pos.lon, s.almagest_lon),
      modern_lat_ad137: pos.lat,
      almagest_lat: s.almagest_lat,
      lat_offset_deg: pos.lat - (s.almagest_lat || 0.0),
    });
  }
  const mean = rows.reduce((acc, r) => acc + r.offset_deg, 0) / rows.length;
  for (const r of rows) r.flag = Math.abs(r.offset_deg - mean) > 1.5;
  return rows;
}

/* ---------- horizon geometry ---------- */
function semiArcDegJS(decDeg, latDeg, h0Deg = 0.0) {
  const phi = rad(latDeg), d = rad(decDeg), h0 = rad(h0Deg);
  const den = Math.cos(phi) * Math.cos(d);
  if (Math.abs(den) < 1e-12) return null;
  const c = (Math.sin(h0) - Math.sin(phi) * Math.sin(d)) / den;
  if (c <= -1.0 || c >= 1.0) return null;
  return deg(Math.acos(c));
}

function angleRamcsJS(raDeg, decDeg, latDeg, h0Deg = 0.0) {
  const h = semiArcDegJS(decDeg, latDeg, h0Deg);
  return {
    "rising": h !== null ? norm360(raDeg - h) : null,
    "culminating": norm360(raDeg),
    "setting": h !== null ? norm360(raDeg + h) : null,
    "anti-culminating": norm360(raDeg + 180.0),
  };
}

const ARCUS_VISIONIS_PLANETS_JS = {
  ptolemy: { Saturn: 11.0, Jupiter: 10.0, Mars: 11.5, Venus: 5.0, Mercury: 10.0 },
};

function arcusVisionisJS(target, override = null, model = "ptolemy") {
  if (override !== null && override !== undefined) return Number(override);
  const tbl = ARCUS_VISIONIS_PLANETS_JS[model] || {};
  if (typeof target === "string" && Object.prototype.hasOwnProperty.call(tbl, target)) return tbl[target];
  const s = getStarJS(target);
  return Math.max(8.0, Math.min(17.0, 11.0 + s.mag));
}

/* ---------- Babylonian Goal-Year periods ---------- */
const GOAL_YEAR_PERIODS_JS = {
  Saturn: [{ body: "Saturn", years: 59, synodic_periods: 57, sidereal_revolutions: 2, note: "" }],
  Jupiter: [
    { body: "Jupiter", years: 71, synodic_periods: 65, sidereal_revolutions: 6, note: "" },
    { body: "Jupiter", years: 83, synodic_periods: 76, sidereal_revolutions: 7, note: "" },
  ],
  Mars: [
    { body: "Mars", years: 47, synodic_periods: 22, sidereal_revolutions: 25, note: "" },
    { body: "Mars", years: 79, synodic_periods: 37, sidereal_revolutions: 42, note: "" },
  ],
  Venus: [{ body: "Venus", years: 8, synodic_periods: 5, sidereal_revolutions: 8, note: "" }],
  Mercury: [{ body: "Mercury", years: 46, synodic_periods: 145, sidereal_revolutions: 46, note: "" }],
  Moon: [{ body: "Moon", years: 18, synodic_periods: 223, sidereal_revolutions: 241, note: "Saros: 223 synodic months = 6585.32 d; 241 sidereal months" }],
};
const MEAN_SYNODIC_DAYS_JS = { Saturn: 378.09, Jupiter: 398.88, Mars: 779.94, Venus: 583.92, Mercury: 115.88, Moon: 29.530589 };
const MEAN_SIDEREAL_DAYS_JS = { Saturn: 10759.22, Jupiter: 4332.59, Mars: 686.98, Venus: 365.2564, Mercury: 365.2564, Moon: 27.321662 };

function goalYearSpanDaysJS(period) {
  if (period.body === "Moon") return period.synodic_periods * MEAN_SYNODIC_DAYS_JS.Moon;
  return period.years * PHASIS_TROPICAL_YEAR_DAYS_JS;
}

function goalYearResidualsJS(body) {
  if (!Object.prototype.hasOwnProperty.call(GOAL_YEAR_PERIODS_JS, body)) throw new Error(`No Goal-Year period for '${body}'`);
  return GOAL_YEAR_PERIODS_JS[body].map(gp => {
    const span = goalYearSpanDaysJS(gp);
    return {
      body, years: gp.years, span_days: span,
      synodic_periods: gp.synodic_periods, sidereal_revolutions: gp.sidereal_revolutions,
      synodic_residual_cycles: span / MEAN_SYNODIC_DAYS_JS[body] - gp.synodic_periods,
      sidereal_residual_cycles: span / MEAN_SIDEREAL_DAYS_JS[body] - gp.sidereal_revolutions,
      note: gp.note,
    };
  });
}

/* ---------- parans (planet positions supplied by the caller) ---------- */
/* planetLonLat: {name: {lon, lat}} in ecliptic coordinates of date, in the order wanted.
   lonDeg (optional) adds jd_ut using the offline sidereal time below. */
function computeStarParansFromPlanetsJS(jd, latDeg, obliquityDeg, orbDeg, planetLonLat, starNames = null, lonDeg = null) {
  const eps = (obliquityDeg !== null && obliquityDeg !== undefined) ? obliquityDeg : meanObliquityJS(_phasisYearOfJdJS(jd));
  const orb = (orbDeg !== null && orbDeg !== undefined) ? orbDeg : 1.0;
  const names = starNames !== null && starNames !== undefined ? starNames : PHASIS_STARS_JS.map(s => s.name);
  const planetRamcs = [];
  for (const p of Object.keys(planetLonLat)) {
    const st = planetLonLat[p];
    const [ra, dec] = _phasisEclToEqJS(st.lon, st.lat || 0.0, eps);
    planetRamcs.push([p, angleRamcsJS(ra, dec, latDeg)]);
  }
  const lst0 = (lonDeg !== null && lonDeg !== undefined) ? localSiderealDegJS(jd, lonDeg) : null;
  const out = [];
  for (const sname of names) {
    const pos = precessStarToJdJS(sname, jd);
    const [ra, dec] = _phasisEclToEqJS(pos.lon, pos.lat, eps);
    const sr = angleRamcsJS(ra, dec, latDeg);
    for (const [p, pr] of planetRamcs) {
      for (const sa of PARAN_ANGLES_JS) {
        if (sr[sa] === null) continue;
        for (const pa of PARAN_ANGLES_JS) {
          if (pr[pa] === null) continue;
          const d = signedDiff(sr[sa], pr[pa]);
          if (Math.abs(d) <= orb) {
            const ramc = norm360(pr[pa] + d / 2.0);
            const rec = {
              star: sname, star_angle: sa, planet: p, planet_angle: pa,
              ramc_star: sr[sa], ramc_planet: pr[pa], ramc,
              orb_deg: Math.abs(d),
              orb_minutes_time: Math.abs(d) * 4.0 * 360.0 / 360.98564736629,
            };
            if (lst0 !== null) rec.jd_ut = jd + norm360(ramc - lst0) / SIDEREAL_RATE_DEG_PER_DAY_JS;
            out.push(rec);
          }
        }
      }
    }
  }
  out.sort((a, b) => a.orb_deg - b.orb_deg);  // stable, as Python's sort
  return out;
}

/* ==========================================================================
   COURTS — calendar, planetary hours, decumbiture, cosmology
   ========================================================================== */
const WEEKDAYS_JS = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"];
const DAY_RULERS_JS = ["Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn"];
const CHALDEAN_ORDER_JS = ["Saturn", "Jupiter", "Mars", "Sun", "Venus", "Mercury", "Moon"];
const CRISIS_STATIONS_JS = [
  [45, "indicative", "first octant (about day 3-4)"],
  [90, "crisis", "first quarter: crisis of the 7th day"],
  [135, "indicative", "second octant (about day 10-11)"],
  [180, "crisis", "opposition: major crisis of the 14th day"],
  [225, "indicative", "third octant (about day 17)"],
  [270, "crisis", "last quarter: crisis of the 20th-21st day"],
  [315, "indicative", "fourth octant (about day 24)"],
  [360, "return", "lunar return to the decumbiture place (about day 27-28)"],
];
const COURTS_MALEFICS_JS = ["Saturn", "Mars"];
const COURTS_BENEFICS_JS = ["Jupiter", "Venus"];
const COURTS_ASPECTS_JS = [[0, "conjunction"], [60, "sextile"], [90, "square"], [120, "trine"], [180, "opposition"]];

function _courtsCalToJdJS(year, month, day, hour, calendar = "historical") {
  const c = String(calendar).toLowerCase();
  if (c === "julian") return julianToJd(year, month, day, hour);
  if (c === "gregorian") return gregorianToJd(year, month, day, hour);
  if (c === "historical") return historicalToJd(year, month, day, hour);
  throw new Error(`Unknown calendar mode: '${calendar}'`);
}

function jdFromLocalMeanTimeJS(year, month, day, hourLocal, lonDeg, calendar = "historical") {
  return _courtsCalToJdJS(year, month, day, hourLocal - lonDeg / 15.0, calendar);
}

function weekdayIndexJS(jdLocal) {
  const n = Math.floor(jdLocal + 0.5) + 1;
  return ((n % 7) + 7) % 7;
}

function civilWeekdayJS(jdUt, lonDeg) { return WEEKDAYS_JS[weekdayIndexJS(jdUt + lonDeg / 360.0)]; }

/* Python format_jd: "YYYY-MM-DD HH:MM:SS UT+hh:mm (Jul|Greg)". */
function formatJdUtJS(jdUt, calendar = "historical", tzHours = 0.0) {
  let shifted = jdUt + tzHours / 24.0;
  let c = jdToCal(shifted, calendar);
  let totalSec = Math.round(c.hour * 3600.0);
  if (totalSec >= 86400) {
    shifted = _courtsCalToJdJS(c.year, c.month, c.day, 0.0, calendar) + 1.0;
    c = jdToCal(shifted, calendar);
    totalSec -= 86400;
  }
  const hh = Math.floor(totalSec / 3600), mm = Math.floor((totalSec % 3600) / 60), ss = totalSec % 60;
  const cl = String(calendar).toLowerCase();
  const calTag = (cl === "julian" || (cl === "historical" && shifted < 2299160.5)) ? "Jul" : "Greg";
  let tzStr = "UT";
  if (tzHours !== 0.0) {
    const sign = tzHours >= 0 ? "+" : "-";
    const tot = Math.round(Math.abs(tzHours) * 60.0);
    tzStr = `UT${sign}${String(Math.floor(tot / 60)).padStart(2, "0")}:${String(tot % 60).padStart(2, "0")}`;
  }
  const p2 = v => String(v).padStart(2, "0");
  const ys = c.year <= 0 ? (c.year < 0 ? "-" : "+") + String(Math.abs(c.year)).padStart(4, "0") : String(c.year).padStart(4, "0");
  return `${ys}-${p2(c.month)}-${p2(c.day)} ${p2(hh)}:${p2(mm)}:${p2(ss)} ${tzStr} (${calTag})`;
}

function _courtsDateStrJS(y, m, d) {
  const p2 = v => String(v).padStart(2, "0");
  const ys = y > 0 ? String(y).padStart(4, "0") : (y < 0 ? "-" : "+") + String(Math.abs(y)).padStart(4, "0");
  return `${ys}-${p2(m)}-${p2(d)}`;
}

/* Seasonal + Chaldean planetary hour from given sunrise / sunset / next-sunrise UT JDs. */
function planetaryHourFromCrossingsJS(jdUt, prevRise, sunset, nextRise, lonDeg) {
  if (!(prevRise <= jdUt) || !(sunset > prevRise) || !(nextRise > jdUt) || sunset > nextRise) {
    throw new Error("Sun does not rise and set normally on this date at this latitude");
  }
  const dayLen = (sunset - prevRise) / 12.0;
  const nightLen = (nextRise - sunset) / 12.0;
  let isDay, start, hl;
  if (jdUt < sunset) { isDay = true; start = prevRise; hl = dayLen; }
  else { isDay = false; start = sunset; hl = nightLen; }
  const elapsed = (jdUt - start) / hl;
  const idx = Math.min(12, Math.floor(elapsed) + 1);
  const hourOfDay = isDay ? idx : 12 + idx;
  const wd = weekdayIndexJS(prevRise + lonDeg / 360.0);
  const dayRuler = DAY_RULERS_JS[wd];
  const startI = CHALDEAN_ORDER_JS.indexOf(dayRuler);
  const hourRuler = CHALDEAN_ORDER_JS[(startI + hourOfDay - 1) % 7];
  const hStart = start + (idx - 1) * hl;
  return {
    jdUt, isDay, seasonalHour: idx, hourOfPlanetaryDay: hourOfDay,
    hourFraction: elapsed - (idx - 1), seasonalHoursElapsed: elapsed,
    hourLengthMinutes: hl * 1440.0, dayHourLengthMinutes: dayLen * 1440.0, nightHourLengthMinutes: nightLen * 1440.0,
    sunriseJd: prevRise, sunsetJd: sunset, nextSunriseJd: nextRise,
    planetaryDayRuler: dayRuler, planetaryDayName: WEEKDAYS_JS[wd],
    civilWeekday: civilWeekdayJS(jdUt, lonDeg), hourRuler,
    hourStartJd: hStart, hourEndJd: hStart + hl,
  };
}

function planetaryHourTableFromCrossingsJS(jdUt, prevRise, sunset, nextRise, lonDeg) {
  const ph = planetaryHourFromCrossingsJS(jdUt, prevRise, sunset, nextRise, lonDeg);
  const dl = (ph.sunsetJd - ph.sunriseJd) / 12.0;
  const nl = (ph.nextSunriseJd - ph.sunsetJd) / 12.0;
  const startI = CHALDEAN_ORDER_JS.indexOf(ph.planetaryDayRuler);
  const rows = [];
  for (let n = 1; n <= 24; n++) {
    let s, e;
    if (n <= 12) { s = ph.sunriseJd + (n - 1) * dl; e = s + dl; }
    else { s = ph.sunsetJd + (n - 13) * nl; e = s + nl; }
    rows.push({ hour: n, isDay: n <= 12, seasonalHour: n <= 12 ? n : n - 12, ruler: CHALDEAN_ORDER_JS[(startI + n - 1) % 7], startJd: s, endJd: e });
  }
  return rows;
}

/* Ptolemaic aspects of the Moon to other bodies; lons = {planet: lon}. */
function moonAspectsFromLonsJS(moonLon, lons, orbDeg = 6.0) {
  const order = ["Sun", "Mercury", "Venus", "Mars", "Jupiter", "Saturn"];
  const keys = order.filter(k => Object.prototype.hasOwnProperty.call(lons, k))
    .concat(Object.keys(lons).filter(k => !order.includes(k) && k !== "Moon"));
  const out = [];
  for (const p of keys) {
    const sep = Math.abs(signedDiff(moonLon, lons[p]));
    for (const [ang, name] of COURTS_ASPECTS_JS) {
      if (Math.abs(sep - ang) <= orbDeg) {
        out.push({
          planet: p, aspect: name, orb_deg: Math.abs(sep - ang),
          nature: COURTS_MALEFICS_JS.includes(p) ? "malefic" : COURTS_BENEFICS_JS.includes(p) ? "benefic" : "neutral",
        });
      }
    }
  }
  out.sort((a, b) => a.orb_deg - b.orb_deg);
  return out;
}

/* ---------- cosmological comparator ---------- */
const EARTH_RADIUS_KM_JS = 6378.137;
const AU_KM_JS = 149597870.7;
const AU_IN_EARTH_RADII_JS = AU_KM_JS / EARTH_RADIUS_KM_JS;
const PTOLEMY_SPHERES_RE_JS = {
  Moon: [33.0 + 33.0 / 60.0, 64.0 + 10.0 / 60.0],
  Mercury: [64.0 + 10.0 / 60.0, 166.0],
  Venus: [166.0, 1079.0],
  Sun: [1160.0, 1260.0],
  Mars: [1260.0, 8820.0],
  Jupiter: [8820.0, 14187.0],
  Saturn: [14187.0, 19865.0],
};
const PTOLEMY_FIXED_STARS_RE_JS = 20000.0;
const COPERNICUS_RADII_AU_JS = { Mercury: 0.3763, Venus: 0.7193, Earth: 1.0, Mars: 1.5198, Jupiter: 5.2192, Saturn: 9.1743 };
const COPERNICUS_SUN_DISTANCE_RE_JS = 1142.0;
const MODERN_RADII_AU_JS = { Mercury: 0.3871, Venus: 0.7233, Earth: 1.0, Mars: 1.5237, Jupiter: 5.2034, Saturn: 9.5371 };
const MODERN_MOON_DISTANCE_RE_JS = 60.27;

const COSMOLOGICAL_MODELS_JS = {
  ptolemy: {
    label: "Ptolemy, Planetary Hypotheses (2nd c.)", centre: "Earth",
    order: ["Moon", "Mercury", "Venus", "Sun", "Mars", "Jupiter", "Saturn", "fixed stars"],
    solid_spheres: true, spheres_contiguous: true, sun_distance_re: 1210.0, universe_radius_re: PTOLEMY_FIXED_STARS_RE_JS,
    note: "Each planet's thick shell spans its least to greatest distance; shells nest without gaps.",
  },
  copernicus: {
    label: "Copernicus, De revolutionibus (1543)", centre: "Sun (mean Sun)",
    order: ["Mercury", "Venus", "Earth+Moon", "Mars", "Jupiter", "Saturn", "fixed stars"],
    solid_spheres: true, spheres_contiguous: false, sun_distance_re: COPERNICUS_SUN_DISTANCE_RE_JS, universe_radius_re: null,
    note: "Relative radii fixed by geometry; absence of annual stellar parallax requires an immense star sphere.",
  },
  tycho: {
    label: "Tycho Brahe, geoheliocentric system (1588)", centre: "Earth (planets circle the Sun, the Sun circles the Earth)",
    order: ["Moon", "Sun with Mercury, Venus, Mars, Jupiter, Saturn", "fixed stars"],
    solid_spheres: false, spheres_contiguous: false, sun_distance_re: 1150.0, universe_radius_re: 14000.0,
    note: "Mars's path round the Sun intersects the Sun's path round the Earth, ruling out solid orbs.",
  },
  bruno: {
    label: "Giordano Bruno, La cena de le ceneri / De l'infinito (1584)", centre: "none (infinite universe of many suns)",
    order: ["heliocentric planetary system", "stars as suns at all distances"],
    solid_spheres: false, spheres_contiguous: false, sun_distance_re: null, universe_radius_re: Infinity,
    note: "Rejects both crystalline spheres and a bounding sphere of fixed stars.",
  },
};

function ptolemaicSphereContiguityJS() {
  const names = Object.keys(PTOLEMY_SPHERES_RE_JS);
  const rows = [];
  for (let i = 0; i + 1 < names.length; i++) {
    const a = names[i], b = names[i + 1];
    const gap = PTOLEMY_SPHERES_RE_JS[b][0] - PTOLEMY_SPHERES_RE_JS[a][1];
    rows.push({ inner: a, outer: b, gap_re: gap, contiguous: Math.abs(gap) < 1.0 });
  }
  return rows;
}

function tychonicGeocentricRangeAuJS(planet, radiusAu = null) {
  const r = (radiusAu !== null && radiusAu !== undefined) ? radiusAu : COPERNICUS_RADII_AU_JS[planet];
  return [Math.abs(r - 1.0), r + 1.0];
}

function marsSunOrbitIntersectionJS(rMarsAu = COPERNICUS_RADII_AU_JS.Mars, rSunAu = 1.0) {
  const least = Math.abs(rMarsAu - rSunAu);
  const intersects = rMarsAu < 2.0 * rSunAu && least < rSunAu;
  return {
    r_mars_au: rMarsAu, r_sun_au: rSunAu, mars_least_distance_au: least,
    mars_nearer_than_sun_at_opposition: least < rSunAu,
    orbits_intersect: intersects, solid_spheres_possible: !intersects,
    ptolemaic_mars_least_re: PTOLEMY_SPHERES_RE_JS.Mars[0],
    ptolemaic_sun_greatest_re: PTOLEMY_SPHERES_RE_JS.Sun[1],
  };
}

function compareCosmologicalDistancesJS() {
  const rows = [];
  for (const p of ["Moon", "Mercury", "Venus", "Sun", "Mars", "Jupiter", "Saturn"]) {
    const [pmin, pmax] = PTOLEMY_SPHERES_RE_JS[p];
    const row = { body: p, ptolemy_min_re: pmin, ptolemy_max_re: pmax, ptolemy_mean_re: 0.5 * (pmin + pmax) };
    if (p === "Moon") {
      Object.assign(row, { copernicus_radius_au: null, modern_radius_au: null, copernicus_geo_min_re: null, copernicus_geo_max_re: null, modern_mean_re: MODERN_MOON_DISTANCE_RE_JS });
    } else if (p === "Sun") {
      Object.assign(row, { copernicus_radius_au: 1.0, modern_radius_au: 1.0, copernicus_geo_min_re: COPERNICUS_SUN_DISTANCE_RE_JS, copernicus_geo_max_re: COPERNICUS_SUN_DISTANCE_RE_JS, modern_mean_re: AU_IN_EARTH_RADII_JS });
    } else {
      const [lo, hi] = tychonicGeocentricRangeAuJS(p);
      const [mlo, mhi] = tychonicGeocentricRangeAuJS(p, MODERN_RADII_AU_JS[p]);
      Object.assign(row, {
        copernicus_radius_au: COPERNICUS_RADII_AU_JS[p],
        modern_radius_au: MODERN_RADII_AU_JS[p],
        copernicus_ratio_error: COPERNICUS_RADII_AU_JS[p] / MODERN_RADII_AU_JS[p] - 1.0,
        copernicus_geo_min_re: lo * COPERNICUS_SUN_DISTANCE_RE_JS,
        copernicus_geo_max_re: hi * COPERNICUS_SUN_DISTANCE_RE_JS,
        modern_geo_min_re: mlo * AU_IN_EARTH_RADII_JS,
        modern_geo_max_re: mhi * AU_IN_EARTH_RADII_JS,
        modern_mean_re: MODERN_RADII_AU_JS[p] * AU_IN_EARTH_RADII_JS,
      });
    }
    rows.push(row);
  }
  return rows;
}

function distanceFromParallaxReJS(horizontalParallaxArcmin) {
  const p = rad(horizontalParallaxArcmin / 60.0);
  if (p <= 0) return Infinity;
  return 1.0 / Math.sin(p);
}

function ptolemaicShellAtJS(distanceRe) {
  if (distanceRe < PTOLEMY_SPHERES_RE_JS.Moon[0]) return "sublunar (below the lunar shell)";
  for (const [p, [lo, hi]] of Object.entries(PTOLEMY_SPHERES_RE_JS)) {
    if (lo <= distanceRe && distanceRe <= hi) return p;
  }
  if (PTOLEMY_SPHERES_RE_JS.Venus[1] < distanceRe && distanceRe < PTOLEMY_SPHERES_RE_JS.Sun[0]) return "gap between Venus and Sun shells";
  if (distanceRe <= PTOLEMY_FIXED_STARS_RE_JS) return "beyond Saturn, below the fixed stars";
  return "beyond the sphere of fixed stars";
}

/* Python f"{x:.0f}": round half to even on the binary value; inf -> "inf". */
function _courtsFmt0JS(x) {
  if (x === Infinity) return "inf";
  if (x === -Infinity) return "-inf";
  if (Number.isNaN(x)) return "nan";
  const f = Math.floor(x), diff = x - f;
  let r;
  if (diff > 0.5) r = f + 1;
  else if (diff < 0.5) r = f;
  else r = (f % 2 === 0) ? f : f + 1;
  return (r === 0 && (x < 0 || Object.is(x, -0))) ? "-0" : String(r);
}

function cometParallaxSphereTestJS(horizontalParallaxArcmin, isUpperBound = true) {
  const d = distanceFromParallaxReJS(horizontalParallaxArcmin);
  const moonTop = PTOLEMY_SPHERES_RE_JS.Moon[1];
  const moonTopParallax = deg(Math.asin(1.0 / moonTop)) * 60.0;
  const supra = d > moonTop;
  const shell = ptolemaicShellAtJS(d);
  const ds = _courtsFmt0JS(d);
  let verdict;
  if (supra && isUpperBound) {
    verdict = `Supralunar: at least ${ds} Earth radii, within the ${shell} region; a comet there crosses planetary shells, which is incompatible with solid crystalline spheres.`;
  } else if (supra) {
    verdict = `Supralunar at about ${ds} Earth radii (${shell}).`;
  } else {
    verdict = `Sublunar or lunar distance (${ds} Earth radii); consistent with an atmospheric comet.`;
  }
  return {
    horizontal_parallax_arcmin: horizontalParallaxArcmin, is_upper_bound: isUpperBound,
    distance_re: d, distance_kind: isUpperBound ? "lower bound" : "estimate",
    moon_shell_top_re: moonTop, moon_shell_top_parallax_arcmin: moonTopParallax,
    supralunar: supra, ptolemaic_region: shell, verdict,
  };
}

function annualStellarParallaxBoundJS(limitArcmin = 1.0, earthOrbitRe = COPERNICUS_SUN_DISTANCE_RE_JS) {
  const p = rad(limitArcmin / 60.0);
  const dAu = 1.0 / Math.tan(p);
  return {
    limit_arcmin: limitArcmin,
    min_star_distance_au: dAu,
    min_star_distance_re: dAu * earthOrbitRe,
    ratio_to_ptolemy_star_sphere: dAu * earthOrbitRe / PTOLEMY_FIXED_STARS_RE_JS,
    ratio_to_copernican_saturn: dAu / COPERNICUS_RADII_AU_JS.Saturn,
  };
}

/* ==========================================================================
   OFFLINE APPROXIMATE EPHEMERIS (no Swiss Ephemeris in the browser)
   ========================================================================== */

/* Delta T = TT - UT in seconds, Espenak & Meeus (NASA, 2006) polynomials. */
function deltaTSecondsJS(jdUt) {
  const y = 2000.0 + (jdUt - PHASIS_J2000_JD_JS) / 365.25;
  let u, t;
  if (y < -500) { u = (y - 1820) / 100; return -20 + 32 * u * u; }
  if (y < 500) {
    u = y / 100;
    return 10583.6 - 1014.41 * u + 33.78311 * u ** 2 - 5.952053 * u ** 3 - 0.1798452 * u ** 4 + 0.022174192 * u ** 5 + 0.0090316521 * u ** 6;
  }
  if (y < 1600) {
    u = (y - 1000) / 100;
    return 1574.2 - 556.01 * u + 71.23472 * u ** 2 + 0.319781 * u ** 3 - 0.8503463 * u ** 4 - 0.005050998 * u ** 5 + 0.0083572073 * u ** 6;
  }
  if (y < 1700) { t = y - 1600; return 120 - 0.9808 * t - 0.01532 * t ** 2 + t ** 3 / 7129; }
  if (y < 1800) { t = y - 1700; return 8.83 + 0.1603 * t - 0.0059285 * t ** 2 + 0.00013336 * t ** 3 - t ** 4 / 1174000; }
  if (y < 1860) {
    t = y - 1800;
    return 13.72 - 0.332447 * t + 0.0068612 * t ** 2 + 0.0041116 * t ** 3 - 0.00037436 * t ** 4 + 0.0000121272 * t ** 5 - 0.0000001699 * t ** 6 + 0.000000000875 * t ** 7;
  }
  if (y < 1900) { t = y - 1860; return 7.62 + 0.5737 * t - 0.251754 * t ** 2 + 0.01680668 * t ** 3 - 0.0004473624 * t ** 4 + t ** 5 / 233174; }
  if (y < 1920) { t = y - 1900; return -2.79 + 1.494119 * t - 0.0598939 * t ** 2 + 0.0061966 * t ** 3 - 0.000197 * t ** 4; }
  if (y < 1941) { t = y - 1920; return 21.20 + 0.84493 * t - 0.076100 * t ** 2 + 0.0020936 * t ** 3; }
  if (y < 1961) { t = y - 1950; return 29.07 + 0.407 * t - t ** 2 / 233 + t ** 3 / 2547; }
  if (y < 1986) { t = y - 1975; return 45.45 + 1.067 * t - t ** 2 / 260 - t ** 3 / 718; }
  if (y < 2005) { t = y - 2000; return 63.86 + 0.3345 * t - 0.060374 * t ** 2 + 0.0017275 * t ** 3 + 0.000651814 * t ** 4 + 0.00002373599 * t ** 5; }
  if (y < 2050) { t = y - 2000; return 62.92 + 0.32217 * t + 0.005589 * t ** 2; }
  u = (y - 1820) / 100;
  if (y < 2150) return -20 + 32 * u * u - 0.5628 * (2150 - y);
  return -20 + 32 * u * u;
}

/* Nutation in longitude and obliquity (degrees), IAU 1980 main terms (Meeus ch. 22, ~0.5"). */
function _ephNutationJS(T) {
  const om = rad(125.04452 - 1934.136261 * T);
  const L = rad(280.4665 + 36000.7698 * T);
  const Lp = rad(218.3165 + 481267.8813 * T);
  const dpsi = (-17.20 * Math.sin(om) - 1.32 * Math.sin(2 * L) - 0.23 * Math.sin(2 * Lp) + 0.21 * Math.sin(2 * om)) / 3600.0;
  const deps = (9.20 * Math.cos(om) + 0.57 * Math.cos(2 * L) + 0.10 * Math.cos(2 * Lp) - 0.09 * Math.cos(2 * om)) / 3600.0;
  return [dpsi, deps];
}

function _ephMeanObliquityTJS(T) { return meanObliquityJS(2000.0 + T * 100.0); }

/* Earth heliocentric longitude / radius, VSOP87 truncated as in Meeus Appendix III
   (A, B, C per term; tau in Julian millennia from J2000 TT). */
const _EPH_VSOP_L_JS = [
  [[175347046,0,0],[3341656,4.6692568,6283.07585],[34894,4.6261,12566.1517],[3497,2.7441,5753.3849],
   [3418,2.8289,3.5231],[3136,3.6277,77713.7715],[2676,4.4181,7860.4194],[2343,6.1352,3930.2097],
   [1324,0.7425,11506.7698],[1273,2.0371,529.691],[1199,1.1096,1577.3435],[990,5.233,5884.927],
   [902,2.045,26.298],[857,3.508,398.149],[780,1.179,5223.694],[753,2.533,5507.553],
   [505,4.583,18849.228],[492,4.205,775.523],[357,2.92,0.067],[317,5.849,11790.629],
   [284,1.899,796.298],[271,0.315,10977.079],[243,0.345,5486.778],[206,4.806,2544.314],
   [205,1.869,5573.143],[202,2.458,6069.777],[156,0.833,213.299],[132,3.411,2942.463],
   [126,1.083,20.775],[115,0.645,0.98],[103,0.636,4694.003],[102,0.976,15720.839],
   [102,4.267,7.114],[99,6.21,2146.17],[98,0.68,155.42],[86,5.98,161000.69],
   [85,1.3,6275.96],[85,3.67,71430.7],[80,1.81,17260.15],[79,3.04,12036.46],
   [75,1.76,5088.63],[74,3.5,3154.69],[74,4.68,801.82],[70,0.83,9437.76],
   [62,3.98,8827.39],[61,1.82,7084.9],[57,2.78,6286.6],[56,4.39,14143.5],
   [56,3.47,6279.55],[52,0.19,12139.55],[52,1.33,1748.02],[51,0.28,5856.48],
   [49,0.49,1194.45],[41,5.37,8429.24],[41,2.4,19651.05],[39,6.17,10447.39],
   [37,6.04,10213.29],[37,2.57,1059.38],[36,1.71,2352.87],[36,1.78,6812.77],
   [33,0.59,17789.85],[30,0.44,83996.85],[30,2.74,1349.87],[25,3.16,4690.48]],
  [[628331966747,0,0],[206059,2.678235,6283.07585],[4303,2.6351,12566.1517],[425,1.59,3.523],
   [119,5.796,26.298],[109,2.966,1577.344],[93,2.59,18849.23],[72,1.14,529.69],
   [68,1.87,398.15],[67,4.41,5507.55],[59,2.89,5223.69],[56,2.17,155.42],
   [45,0.4,796.3],[36,0.47,775.52],[29,2.65,7.11],[21,5.34,0.98],
   [19,1.85,5486.78],[19,4.97,213.3],[17,2.99,6275.96],[16,0.03,2544.31],
   [16,1.43,2146.17],[15,1.21,10977.08],[12,2.83,1748.02],[12,3.26,5088.63],
   [12,5.27,1194.45],[12,2.08,4694],[11,0.77,553.57],[10,1.3,6286.6],
   [10,4.24,1349.87],[9,2.7,242.73],[9,5.64,951.72],[8,5.3,2352.87],
   [6,2.65,9437.76],[6,4.67,4690.48]],
  [[52919,0,0],[8720,1.0721,6283.0758],[309,0.867,12566.152],[27,0.05,3.52],
   [16,5.19,26.3],[16,3.68,155.42],[10,0.76,18849.23],[9,2.06,77713.77],
   [7,0.83,775.52],[5,4.66,1577.34],[4,1.03,7.11],[4,3.44,5573.14],
   [3,5.14,796.3],[3,6.05,5507.55],[3,1.19,242.73],[3,6.12,529.69],
   [3,0.31,398.15],[3,2.28,553.57],[2,4.38,5223.69],[2,3.75,0.98]],
  [[289,5.844,6283.076],[35,0,0],[17,5.49,12566.15],[3,5.2,155.42],
   [1,4.72,3.52],[1,5.3,18849.23],[1,5.97,242.73]],
  [[114,3.142,0],[8,4.13,6283.08],[1,3.84,12566.15]],
  [[1,3.14,0]],
];
const _EPH_VSOP_R_JS = [
  [[100013989,0,0],[1670700,3.0984635,6283.07585],[13956,3.05525,12566.1517],[3084,5.1985,77713.7715],
   [1628,1.1739,5753.3849],[1576,2.8469,7860.4194],[925,5.453,11506.77],[542,4.564,3930.21],
   [472,3.661,5884.927],[346,0.964,5507.553],[329,5.9,5223.694],[307,0.299,5573.143],
   [243,4.273,11790.629],[212,5.847,1577.344],[186,5.022,10977.079],[175,3.012,18849.228],
   [110,5.055,5486.778],[98,0.89,6069.78],[86,5.69,15720.84],[86,1.27,161000.69],
   [65,0.27,17260.15],[63,0.92,529.69],[57,2.01,83996.85],[56,5.24,71430.7],
   [49,3.25,2544.31],[47,2.58,775.52],[45,5.54,9437.76],[43,6.01,6275.96],
   [39,5.36,4694],[38,2.39,8827.39],[37,0.83,19651.05],[37,4.9,12139.55],
   [36,1.67,12036.46],[35,1.84,2942.46],[33,0.24,7084.9],[32,0.18,5088.63],
   [32,1.78,398.15],[28,1.21,6286.6],[28,1.9,6279.55],[26,4.59,10447.39]],
  [[103019,1.10749,6283.07585],[1721,1.0644,12566.1517],[702,3.142,0],[32,1.02,18849.23],
   [31,2.84,5507.55],[25,1.32,5223.69],[18,1.42,1577.34],[10,5.91,10977.08],
   [9,1.42,6275.96],[9,0.27,5486.78]],
  [[4359,5.7846,6283.0758],[124,5.579,12566.152],[12,3.14,0],[9,3.63,77713.77],
   [6,1.87,5573.14],[3,5.47,18849.23]],
  [[145,4.273,6283.076],[7,3.92,12566.15]],
  [[4,2.56,6283.08]],
];

function _ephVsopSumJS(series, tau) {
  let total = 0, tp = 1;
  for (const block of series) {
    let s = 0;
    for (const [a, b, c] of block) s += a * Math.cos(b + c * tau);
    total += s * tp;
    tp *= tau;
  }
  return total / 1e8;
}

/* Apparent geocentric Sun (true equinox of date): VSOP87 (Meeus App. III truncation),
   FK5 correction, IAU 1980 main nutation terms, annual aberration (Meeus ch. 25 "higher accuracy"). */
function sunApparentJS(jdUt) {
  const jde = jdUt + deltaTSecondsJS(jdUt) / 86400.0;
  const T = (jde - PHASIS_J2000_JD_JS) / 36525.0;
  const tau = T / 10.0;
  const L = deg(_ephVsopSumJS(_EPH_VSOP_L_JS, tau));
  const R = _ephVsopSumJS(_EPH_VSOP_R_JS, tau);
  const theta = norm360(L + 180.0) - 0.09033 / 3600.0;  // FK5 correction in longitude
  const [dpsi, deps] = _ephNutationJS(T);
  const lon = norm360(theta + dpsi - 20.4898 / 3600.0 / R);
  const eps = _ephMeanObliquityTJS(T) + deps;
  const [ra, dec] = _phasisEclToEqJS(lon, 0.0, eps);
  return { lon, lat: 0.0, ra, dec, eps, r: R };
}

/* Meeus Table 47.A: D, M, M', F, sum-l coefficient (1e-6 deg). */
const _EPH_MOON_LR_JS = [
  [0, 0, 1, 0, 6288774], [2, 0, -1, 0, 1274027], [2, 0, 0, 0, 658314], [0, 0, 2, 0, 213618],
  [0, 1, 0, 0, -185116], [0, 0, 0, 2, -114332], [2, 0, -2, 0, 58793], [2, -1, -1, 0, 57066],
  [2, 0, 1, 0, 53322], [2, -1, 0, 0, 45758], [0, 1, -1, 0, -40923], [1, 0, 0, 0, -34720],
  [0, 1, 1, 0, -30383], [2, 0, 0, -2, 15327], [0, 0, 1, 2, -12528], [0, 0, 1, -2, 10980],
  [4, 0, -1, 0, 10675], [0, 0, 3, 0, 10034], [4, 0, -2, 0, 8548], [2, 1, -1, 0, -7888],
  [2, 1, 0, 0, -6766], [1, 0, -1, 0, -5163], [1, 1, 0, 0, 4987], [2, -1, 1, 0, 4036],
  [2, 0, 2, 0, 3994], [4, 0, 0, 0, 3861], [2, 0, -3, 0, 3665], [0, 1, -2, 0, -2689],
  [2, 0, -1, 2, -2602], [2, -1, -2, 0, 2390], [1, 0, 1, 0, -2348], [2, -2, 0, 0, 2236],
  [0, 1, 2, 0, -2120], [0, 2, 0, 0, -2069], [2, -2, -1, 0, 2048], [2, 0, 1, -2, -1773],
  [2, 0, 0, 2, -1595], [4, -1, -1, 0, 1215], [0, 0, 2, 2, -1110], [3, 0, -1, 0, -892],
  [2, 1, 1, 0, -810], [4, -1, -2, 0, 759], [0, 2, -1, 0, -713], [2, 2, -1, 0, -700],
  [2, 1, -2, 0, 691], [2, -1, 0, -2, 596], [4, 0, 1, 0, 549], [0, 0, 4, 0, 537],
  [4, -1, 0, 0, 520], [1, 0, -2, 0, -487], [2, 1, 0, -2, -399], [0, 0, 2, -2, -381],
  [1, 1, 1, 0, 351], [3, 0, -2, 0, -340], [4, 0, -3, 0, 330], [2, -1, 2, 0, 327],
  [0, 2, 1, 0, -323], [1, 1, -1, 0, 299], [2, 0, 3, 0, 294],
];
/* Meeus Table 47.B: D, M, M', F, sum-b coefficient (1e-6 deg). */
const _EPH_MOON_B_JS = [
  [0, 0, 0, 1, 5128122], [0, 0, 1, 1, 280602], [0, 0, 1, -1, 277693], [2, 0, 0, -1, 173237],
  [2, 0, -1, 1, 55413], [2, 0, -1, -1, 46271], [2, 0, 0, 1, 32573], [0, 0, 2, 1, 17198],
  [2, 0, 1, -1, 9266], [0, 0, 2, -1, 8822], [2, -1, 0, -1, 8216], [2, 0, -2, -1, 4324],
  [2, 0, 1, 1, 4200], [2, 1, 0, -1, -3359], [2, -1, -1, 1, 2463], [2, -1, 0, 1, 2211],
  [2, -1, -1, -1, 2065], [0, 1, -1, -1, -1870], [4, 0, -1, -1, 1828], [0, 1, 0, 1, -1794],
  [0, 0, 0, 3, -1749], [0, 1, -1, 1, -1565], [1, 0, 0, 1, -1491], [0, 1, 1, 1, -1475],
  [0, 1, 1, -1, -1410], [0, 1, 0, -1, -1344], [1, 0, 0, -1, -1335], [0, 0, 3, 1, 1107],
  [4, 0, 0, -1, 1021], [4, 0, -1, 1, 833], [0, 0, 1, -3, 777], [4, 0, -2, 1, 671],
  [2, 0, 0, -3, 607], [2, 0, 2, -1, 596], [2, -1, 1, -1, 491], [2, 0, -2, 1, -451],
  [0, 0, 3, -1, 439], [2, 0, 2, 1, 422], [2, 0, -3, -1, 421], [2, 1, -1, 1, -366],
  [2, 1, 0, 1, -351], [4, 0, 0, 1, 331], [2, -1, 1, 1, 315], [2, -2, 0, -1, 302],
  [0, 0, 1, 3, -283], [2, 1, 1, -1, -229], [1, 1, 0, -1, 223], [1, 1, 0, 1, 223],
  [0, 1, -2, -1, -220], [2, 1, -1, -1, -220], [1, 0, 1, 1, -185], [2, -1, -2, -1, 181],
  [0, 1, 2, 1, -177], [4, 0, -2, -1, 176], [4, -1, -1, -1, 166], [1, 0, 1, -1, -164],
  [4, 0, 1, -1, 132], [1, 0, -1, -1, -119], [4, -1, 0, -1, 115], [2, -2, 0, 1, 107],
];

/* Apparent geocentric Moon longitude/latitude (true equinox of date) at a TT instant. */
function _ephMoonAtJdeJS(jde) {
  const T = (jde - PHASIS_J2000_JD_JS) / 36525.0;
  const T2 = T * T, T3 = T2 * T, T4 = T3 * T;
  const Lp = 218.3164477 + 481267.88123421 * T - 0.0015786 * T2 + T3 / 538841 - T4 / 65194000;
  const D = 297.8501921 + 445267.1114034 * T - 0.0018819 * T2 + T3 / 545868 - T4 / 113065000;
  const M = 357.5291092 + 35999.0502909 * T - 0.0001536 * T2 + T3 / 24490000;
  const Mp = 134.9633964 + 477198.8675055 * T + 0.0087414 * T2 + T3 / 69699 - T4 / 14712000;
  const F = 93.2720950 + 483202.0175233 * T - 0.0036539 * T2 - T3 / 3526000 + T4 / 863310000;
  const A1 = 119.75 + 131.849 * T, A2 = 53.09 + 479264.290 * T, A3 = 313.45 + 481266.484 * T;
  const E = 1 - 0.002516 * T - 0.0000074 * T2;
  const Dr = rad(D), Mr = rad(M), Mpr = rad(Mp), Fr = rad(F);
  let sl = 0, sb = 0;
  for (const [d, m, mp, f, c] of _EPH_MOON_LR_JS) {
    const ef = m === 0 ? 1 : (Math.abs(m) === 1 ? E : E * E);
    sl += c * ef * Math.sin(d * Dr + m * Mr + mp * Mpr + f * Fr);
  }
  for (const [d, m, mp, f, c] of _EPH_MOON_B_JS) {
    const ef = m === 0 ? 1 : (Math.abs(m) === 1 ? E : E * E);
    sb += c * ef * Math.sin(d * Dr + m * Mr + mp * Mpr + f * Fr);
  }
  sl += 3958 * Math.sin(rad(A1)) + 1962 * Math.sin(rad(Lp - F)) + 318 * Math.sin(rad(A2));
  sb += -2235 * Math.sin(rad(Lp)) + 382 * Math.sin(rad(A3)) + 175 * Math.sin(rad(A1 - F))
    + 175 * Math.sin(rad(A1 + F)) + 127 * Math.sin(rad(Lp - Mp)) - 115 * Math.sin(rad(Lp + Mp));
  const [dpsi] = _ephNutationJS(T);
  return [norm360(Lp + sl / 1e6 + dpsi), sb / 1e6];
}

/* Apparent Moon (Meeus ch. 47, full 47.A/47.B tables) at a UT instant; speed in deg/day. */
function moonApparentJS(jdUt) {
  const jde = jdUt + deltaTSecondsJS(jdUt) / 86400.0;
  const [lon, lat] = _ephMoonAtJdeJS(jde);
  const h = 0.01;
  const [l1] = _ephMoonAtJdeJS(jde - h), [l2] = _ephMoonAtJdeJS(jde + h);
  return { lon, lat, speed: signedDiff(l2, l1) / (2 * h) };
}

/* Greenwich apparent sidereal time (degrees), Meeus 12.4 + equation of the equinoxes. */
function gastDegJS(jdUt) {
  const T = (jdUt - PHASIS_J2000_JD_JS) / 36525.0;
  const gmst = 280.46061837 + 360.98564736629 * (jdUt - PHASIS_J2000_JD_JS) + 0.000387933 * T * T - T * T * T / 38710000.0;
  const Tt = (jdUt + deltaTSecondsJS(jdUt) / 86400.0 - PHASIS_J2000_JD_JS) / 36525.0;
  const [dpsi, deps] = _ephNutationJS(Tt);
  const eps = _ephMeanObliquityTJS(Tt) + deps;
  return norm360(gmst + dpsi * Math.cos(rad(eps)));
}

function localSiderealDegJS(jdUt, lonDeg) { return norm360(gastDegJS(jdUt) + lonDeg); }

function altitudeDegJS(raDeg, decDeg, jdUt, latDeg, lonDeg) {
  const h = rad(localSiderealDegJS(jdUt, lonDeg) - raDeg);
  const phi = rad(latDeg), d = rad(decDeg);
  const s = Math.sin(phi) * Math.sin(d) + Math.cos(phi) * Math.cos(d) * Math.cos(h);
  return deg(Math.asin(Math.max(-1, Math.min(1, s))));
}

function sunAltitudeJS(jdUt, latDeg, lonDeg) {
  const s = sunApparentJS(jdUt);
  return altitudeDegJS(s.ra, s.dec, jdUt, latDeg, lonDeg);
}

function _phasisNextHourAngleTimeJS(jdStart, raDeg, lonDeg, targetHaDeg) {
  const haNow = norm360(localSiderealDegJS(jdStart, lonDeg) - raDeg);
  const delta = norm360(targetHaDeg - haNow);
  return jdStart + delta / SIDEREAL_RATE_DEG_PER_DAY_JS;
}

function nextEventFixedJS(jdStart, raDeg, decDeg, latDeg, lonDeg, event, h0Deg = APPARENT_HORIZON_DEG_JS) {
  if (event === "culminating") return _phasisNextHourAngleTimeJS(jdStart, raDeg, lonDeg, 0.0);
  if (event === "anti-culminating") return _phasisNextHourAngleTimeJS(jdStart, raDeg, lonDeg, 180.0);
  const h = semiArcDegJS(decDeg, latDeg, h0Deg);
  if (h === null) return null;
  if (event === "rising") return _phasisNextHourAngleTimeJS(jdStart, raDeg, lonDeg, -h);
  if (event === "setting") return _phasisNextHourAngleTimeJS(jdStart, raDeg, lonDeg, h);
  throw new Error(`Unknown event '${event}'`);
}

function _phasisLocalNoonJdJS(jdDay, lonDeg) {
  const local = jdDay + lonDeg / 360.0;
  return Math.floor(local) - lonDeg / 360.0;
}

/* Sun's depression when a catalogue star rises or sets (stars only). */
function solarDepressionAtRiseSetJS(jdDay, star, latDeg, lonDeg, event = "rising") {
  const noon = _phasisLocalNoonJdJS(jdDay, lonDeg);
  const pos = precessStarToJdJS(star, noon + 0.5);
  const t = nextEventFixedJS(noon, pos.ra, pos.dec, latDeg, lonDeg, event);
  if (t === null) return null;
  const sunAlt = sunAltitudeJS(t, latDeg, lonDeg);
  return { jd_event: t, sun_altitude_deg: sunAlt, depression_deg: -sunAlt, half: (t - noon) < 0.5 ? "evening" : "morning" };
}

const _PHASIS_PHASE_NAMES_JS = {
  "rising|true|morning": "heliacal_rising",
  "rising|false|morning": "morning_last",
  "rising|false|evening": "acronychal_rising",
  "rising|true|evening": "evening_rising_first",
  "setting|true|evening": "evening_first",
  "setting|false|evening": "heliacal_setting",
  "setting|true|morning": "cosmical_setting",
  "setting|false|morning": "morning_setting_last",
};

function findHeliacalEventsInYearJS(star, year, latDeg, lonDeg, avOverride = null, calendar = "historical") {
  const av = arcusVisionisJS(star, avOverride);
  const jd0 = _courtsCalToJdJS(year, 1, 1, 12.0, calendar);
  const jd1 = _courtsCalToJdJS(year + 1, 1, 1, 12.0, calendar);
  const nDays = Math.round(jd1 - jd0);
  const events = [];
  for (const ev of ["rising", "setting"]) {
    let prev = null;
    const first = solarDepressionAtRiseSetJS(jd0 - 1.0, star, latDeg, lonDeg, ev);
    if (first !== null) prev = [first.depression_deg >= av, first];
    for (let k = 0; k < nDays; k++) {
      const r = solarDepressionAtRiseSetJS(jd0 + k, star, latDeg, lonDeg, ev);
      if (r === null) { prev = null; continue; }
      const vis = r.depression_deg >= av;
      if (prev !== null && vis !== prev[0]) {
        const rec = vis ? r : prev[1];
        const phase = _PHASIS_PHASE_NAMES_JS[`${ev}|${vis}|${rec.half}`];
        const c = jdToCal(rec.jd_event, calendar);
        events.push({
          phase, event: ev, jd_event: rec.jd_event,
          date: _courtsDateStrJS(c.year, c.month, c.day),
          ut_hour: c.hour, depression_deg: rec.depression_deg,
        });
      }
      prev = [vis, r];
    }
  }
  events.sort((a, b) => a.jd_event - b.jd_event);
  return {
    target: getStarJS(star).name, year, lat_deg: latDeg, lon_deg: lonDeg,
    arcus_visionis_deg: av, events,
    circumpolar_or_hidden: events.length === 0 && solarDepressionAtRiseSetJS(jd0, star, latDeg, lonDeg) === null,
  };
}

/* ---------- sunrise / sunset and planetary hours on the offline Sun ---------- */
function _courtsSunCrossingJS(a, b, lat, lon, h0) {
  let fa = sunAltitudeJS(a, lat, lon) - h0;
  for (let i = 0; i < 50; i++) {
    const mid = 0.5 * (a + b);
    const fm = sunAltitudeJS(mid, lat, lon) - h0;
    if ((fm > 0) === (fa > 0)) { a = mid; fa = fm; } else { b = mid; }
    if (b - a < 1e-7) break;
  }
  return 0.5 * (a + b);
}

function sunHorizonCrossingsJS(jdStart, jdEnd, latDeg, lonDeg, h0Deg = SUN_APPARENT_HORIZON_DEG_JS) {
  const step = 1.0 / 72.0;
  const out = [];
  let t = jdStart;
  let fPrev = sunAltitudeJS(t, latDeg, lonDeg) - h0Deg;
  while (t < jdEnd) {
    const t2 = Math.min(t + step, jdEnd);
    const f2 = sunAltitudeJS(t2, latDeg, lonDeg) - h0Deg;
    if ((fPrev <= 0) !== (f2 <= 0)) {
      out.push([_courtsSunCrossingJS(t, t2, latDeg, lonDeg, h0Deg), f2 > 0 ? "rise" : "set"]);
    }
    t = t2; fPrev = f2;
  }
  return out;
}

function planetaryHoursAtJS(jdUt, latDeg, lonDeg, h0Deg = SUN_APPARENT_HORIZON_DEG_JS) {
  const events = sunHorizonCrossingsJS(jdUt - 1.5, jdUt + 1.5, latDeg, lonDeg, h0Deg);
  const rises = events.filter(e => e[1] === "rise").map(e => e[0]);
  const sets = events.filter(e => e[1] === "set").map(e => e[0]);
  const before = rises.filter(t => t <= jdUt);
  if (!before.length) throw new Error("No sunrise found within 36 h (polar day/night?)");
  const prevRise = Math.max(...before);
  const after = rises.filter(t => t > jdUt);
  const setsAfter = sets.filter(t => t > prevRise);
  const nextRise = after.length ? Math.min(...after) : null;
  const sunset = setsAfter.length ? Math.min(...setsAfter) : null;
  if (nextRise === null || sunset === null || sunset > nextRise) {
    throw new Error("Sun does not rise and set normally on this date at this latitude");
  }
  return planetaryHourFromCrossingsJS(jdUt, prevRise, sunset, nextRise, lonDeg);
}

function planetaryHourTableJS(jdUt, latDeg, lonDeg) {
  const ph = planetaryHoursAtJS(jdUt, latDeg, lonDeg);
  return planetaryHourTableFromCrossingsJS(jdUt, ph.sunriseJd, ph.sunsetJd, ph.nextSunriseJd, lonDeg);
}

/* ---------- decumbiture ---------- */
function _courtsMoonTimeAtLonJS(jdGuess, targetLon) {
  let t = jdGuess;
  for (let i = 0; i < 30; i++) {
    const m = moonApparentJS(t);
    const d = signedDiff(m.lon, targetLon);
    t -= d / Math.max(m.speed, 10.0);
    if (Math.abs(d) < 1e-7) break;
  }
  return t;
}

/* Galenic critical-day schedule. The Sun is computed; other planets enter the
   aspect tally only when the caller supplies fixed longitudes {planet: lon}. */
function computeDecumbitureCrisesJS(jdOnset, latDeg, lonDeg, aspectOrbDeg = 6.0, planetLons = null, tzHours = null) {
  const tz = (tzHours === null || tzHours === undefined) ? lonDeg / 15.0 : tzHours;
  const lonsAt = t => Object.assign({}, planetLons || {}, { Sun: sunApparentJS(t).lon });
  const moon0 = moonApparentJS(jdOnset);
  let hour;
  try { hour = planetaryHoursAtJS(jdOnset, latDeg, lonDeg); } catch (e) { hour = null; }
  const stations = [];
  for (const [arc, kind, label] of CRISIS_STATIONS_JS) {
    const target = norm360(moon0.lon + arc);
    const t = _courtsMoonTimeAtLonJS(jdOnset + arc / 13.18, target);
    const mt = moonApparentJS(t);
    const asp = moonAspectsFromLonsJS(mt.lon, lonsAt(t), aspectOrbDeg);
    const mal = asp.filter(a => a.nature === "malefic").length;
    const ben = asp.filter(a => a.nature === "benefic").length;
    stations.push({
      arc_deg: arc, kind, label, jd_ut: t, days_after_onset: t - jdOnset,
      date_local: formatJdUtJS(t, "historical", tz), moon_lon: mt.lon,
      aspects: asp, malefic_contacts: mal, benefic_contacts: ben, tally: ben - mal,
    });
  }
  return {
    jd_onset: jdOnset,
    date_onset_local: formatJdUtJS(jdOnset, "historical", tz),
    moon_lon_onset: moon0.lon,
    moon_speed_onset: moon0.speed,
    onset_aspects: moonAspectsFromLonsJS(moon0.lon, lonsAt(jdOnset), aspectOrbDeg),
    planetary_hour_onset: hour,
    stations,
  };
}
/* <<< END v0.5 PHASIS & COURTS KERNELS <<< */

/* --- LaTeX EXPORT (Copy LaTeX beside Copy Footnote) --- */
const LATEX_SPECIALS_JS = { "\\": "\\textbackslash{}", "&": "\\&", "%": "\\%", "$": "\\$", "#": "\\#", "_": "\\_", "{": "\\{", "}": "\\}", "~": "\\textasciitilde{}", "^": "\\textasciicircum{}" };
const LATEX_UNICODE_JS = { "°": "\\textdegree{}", "′": "$'$", "″": "$''$", "−": "$-$", "±": "$\\pm$", "×": "$\\times$" };
function latexEscapeJS(text) {
  return String(text ?? "")
    .replace(/[\\&%$#_{}~^]/g, ch => LATEX_SPECIALS_JS[ch])
    // Function replacements: "$'" in a replacement string would mean "text after the match".
    .replace(/[°′″−±×]/g, ch => LATEX_UNICODE_JS[ch])
    .replace(/[\r\n\t]+/g, " ");
}
/* rows: array of arrays of cell strings; first row is the header. Returns a booktabs tabular. */
function tableToLatexJS(rows) {
  const clean = (rows || []).filter(r => Array.isArray(r) && r.length);
  if (!clean.length) return "";
  const ncol = Math.max(...clean.map(r => r.length));
  const pad = r => r.concat(Array(ncol - r.length).fill(""));
  const line = r => pad(r).map(latexEscapeJS).join(" & ") + " \\\\";
  const out = [`\\begin{tabular}{${"l".repeat(ncol)}}`, "\\toprule", line(clean[0]), "\\midrule"];
  clean.slice(1).forEach(r => out.push(line(r)));
  out.push("\\bottomrule", "\\end{tabular}");
  return out.join("\n");
}
/* All result tables of one instrument output plus its scholarly footnote, ready to paste into a paper. */
function resultLatexJS(tables, footnote) {
  const parts = ["% Sidera v1.0-rc1 (offline browser workbench) -- requires \\usepackage{booktabs,textcomp}"];
  (tables || []).forEach(rows => {
    const tab = tableToLatexJS(rows);
    if (tab) parts.push("\\begin{table}[ht]\n\\centering\n" + tab + "\n\\end{table}");
  });
  const fn = String(footnote || "").trim();
  if (fn) parts.push(`\\footnote{${latexEscapeJS(fn)}}`);
  return parts.join("\n\n") + "\n";
}
