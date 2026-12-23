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
  const parts = ["% Sidera v1.3.0 (offline browser workbench) -- requires \\usepackage{booktabs,textcomp}"];
  (tables || []).forEach(rows => {
    const tab = tableToLatexJS(rows);
    if (tab) parts.push("\\begin{table}[ht]\n\\centering\n" + tab + "\n\\end{table}");
  });
  const fn = String(footnote || "").trim();
  if (fn) parts.push(`\\footnote{${latexEscapeJS(fn)}}`);
  return parts.join("\n\n") + "\n";
}

/* ==========================================================================
   v1.1 TABLE FORENSICS, MULTI-SCRIPT PARSER, SYSTEM B ZIGZAG & DISHAS JSON
   ========================================================================== */

const _GREEK_VAL_MAP_JS = {
  "α": 1, "β": 2, "γ": 3, "δ": 4, "ε": 5, "ϛ": 6, "ς": 6, "ϝ": 6, "ζ": 7, "η": 8, "θ": 9,
  "ι": 10, "κ": 20, "λ": 30, "μ": 40, "ν": 50, "ξ": 60, "ο": 70, "π": 80, "ϟ": 90, "ϙ": 90,
  "ρ": 100, "σ": 200, "τ": 300, "υ": 400, "φ": 500, "χ": 600, "ψ": 700, "ω": 800, "ϡ": 900,
};
const _ABJAD_VAL_MAP_JS = {
  "٠": 0, "ا": 1, "أ": 1, "إ": 1, "آ": 1, "ب": 2, "ج": 3, "د": 4, "ه": 5, "ة": 5,
  "و": 6, "ز": 7, "ح": 8, "ط": 9, "ي": 10, "ى": 10, "ك": 20, "ک": 20, "ل": 30,
  "م": 40, "ن": 50, "س": 60, "ع": 70, "ف": 80, "ص": 90, "ق": 100, "ر": 200, "ش": 300,
};

function parseGreekMilesianIntJS(raw, isFrac = false) {
  const orig = String(raw ?? "").trim();
  if (!orig) throw new Error("Empty Greek numeral token.");
  const hasOverline = /[\u0304\u0305\u00AF]/.test(orig);
  const hasPrime = /[ʹʹ'’′]/.test(orig);
  const s = orig.normalize("NFD").replace(/[\u0300-\u036f\u00AFʹʹ'’′\s]/g, "").toLowerCase();
  if (!s) throw new Error(`Invalid Greek numeral "${orig}".`);
  if (s === "0") return 0;
  if (s === "ο") return (hasOverline || isFrac || !hasPrime) ? 0 : 70;
  let sum = 0;
  for (const ch of s) {
    if (!(ch in _GREEK_VAL_MAP_JS)) throw new Error(`Unrecognized Greek numeral character "${ch}" in "${orig}".`);
    sum += _GREEK_VAL_MAP_JS[ch];
  }
  if (isFrac && sum >= 60) throw new Error(`Greek sexagesimal fractional digit must be below 60 (got "${orig}" = ${sum}).`);
  return sum;
}

function parseAbjadIntJS(raw, isFrac = false) {
  const orig = String(raw ?? "").trim();
  if (!orig) throw new Error("Empty Arabic abjad token.");
  const s = orig.replace(/[\u0640\u064B-\u065F\u0670\s]/g, "");
  if (!s) throw new Error(`Invalid Arabic abjad numeral "${orig}".`);
  if (s === "0" || s === "٠") return 0;
  let sum = 0;
  for (const ch of s) {
    if (!(ch in _ABJAD_VAL_MAP_JS)) throw new Error(`Unrecognized Arabic abjad character "${ch}" in "${orig}".`);
    sum += _ABJAD_VAL_MAP_JS[ch];
  }
  if (isFrac && sum >= 60) throw new Error(`Arabic abjad fractional digit must be below 60 (got "${orig}" = ${sum}).`);
  return sum;
}

function _parseSexagMultiIntJS(s) {
  const m = /^\s*([+-]?)\s*(\d+(?:,\d+)*)(?:;(\d+(?:,\d+)*))?\s*$/.exec(s);
  if (!m) return null;
  const sign = m[1] === "-" ? -1.0 : 1.0;
  const intParts = m[2].split(",").map(Number);
  let whole = 0;
  for (let i = 0; i < intParts.length; i++) {
    if (i > 0 && intParts[i] >= 60) throw new Error(`Sexagesimal integer digit must be below 60 (got ${intParts[i]}).`);
    whole = whole * 60 + intParts[i];
  }
  let val = whole;
  if (m[3]) {
    const fracParts = m[3].split(",").map(Number);
    fracParts.forEach((p, i) => {
      if (p >= 60) throw new Error(`Sexagesimal fractional digit must be below 60 (got ${p}).`);
      val += p / Math.pow(60.0, i + 1);
    });
  }
  return sign * val;
}

function parseManuscriptValueJS(raw, label = "Value") {
  const s0 = String(raw ?? "").trim();
  if (!s0) throw new Error(`${label} cannot be empty.`);
  const s = s0.replace(/−/g, "-");
  // 1. Plain decimal
  if (/^[+-]?(?:\d+\.?\d*|\.\d+)°?$/.test(s)) return Number(s.replace(/°$/, ""));
  // 2. DISHAS / Babylonian base-60 sexagesimal (including multi-place integer e.g. 1,15;30 or 23;51,20)
  if (s.includes(";") && /^[\s+-]*\d/.test(s)) {
    const v = _parseSexagMultiIntJS(s);
    if (v !== null) return v;
  }
  // 3. Degree-minute-second notation (e.g. 23°51′20″ or -2° 01')
  const dms = /^([+-]?)\s*(\d+)\s*°\s*(\d+)(?:\s*[′']\s*(?:(\d+(?:\.\d+)?)\s*[″"]?)?)?$/.exec(s);
  if (dms) {
    const sign = dms[1] === "-" ? -1.0 : 1.0;
    const d = Number(dms[2]), mi = Number(dms[3]), sc = dms[4] ? Number(dms[4]) : 0;
    if (mi >= 60 || sc >= 60) throw new Error(`Out-of-bounds minute/second in "${s0}".`);
    return sign * (d + mi / 60.0 + sc / 3600.0);
  }
  // 4. Optional leading sign for Greek Milesian or Arabic abjad (scalar or sexagesimal a;b,c)
  const sm = /^([+-]?)\s*(.+)$/.exec(s);
  const sign = sm[1] === "-" ? -1.0 : 1.0;
  const body = sm[2].trim();
  const hasGreek = /[\u0370-\u03FF]/.test(body);
  const hasArabic = /[\u0600-\u06FF]/.test(body);
  if (hasGreek && !hasArabic) {
    const parts = body.split(";");
    if (parts.length > 2) throw new Error(`Invalid Greek sexagesimal "${s0}".`);
    let val = parseGreekMilesianIntJS(parts[0], false);
    if (parts.length === 2 && parts[1].trim() !== "") {
      parts[1].split(",").forEach((fp, i) => {
        val += parseGreekMilesianIntJS(fp, true) / Math.pow(60.0, i + 1);
      });
    }
    return sign * val;
  }
  if (hasArabic && !hasGreek) {
    const parts = body.split(";");
    if (parts.length > 2) throw new Error(`Invalid Arabic abjad sexagesimal "${s0}".`);
    let val = parseAbjadIntJS(parts[0], false);
    if (parts.length === 2 && parts[1].trim() !== "") {
      parts[1].split(",").forEach((fp, i) => {
        val += parseAbjadIntJS(fp, true) / Math.pow(60.0, i + 1);
      });
    }
    return sign * val;
  }
  throw new Error(`Unrecognized ${label.toLowerCase()} "${s0}" (use decimal, DISHAS 23;51,20, Greek Milesian, or Arabic abjad).`);
}

function parseForensicsTableJS(text) {
  const lines = String(text ?? "").split(/\r?\n/).map(s => s.trim()).filter(l => l && !l.startsWith("#") && !l.startsWith("%"));
  if (lines.length < 3) throw new Error("Paste at least 3 table rows (arg, value or arg = value).");
  return lines.map((line, idx) => {
    let left, right;
    if (line.includes("=")) {
      const i = line.indexOf("=");
      left = line.slice(0, i); right = line.slice(i + 1);
    } else if (line.includes("\t")) {
      const p = line.split(/\t+/).filter(Boolean);
      if (p.length !== 2) throw new Error(`Row ${idx + 1}: expected two columns in "${line}".`);
      [left, right] = p;
    } else if (/,\s+/.test(line)) {
      const m = /^(.+?),\s+(.+)$/.exec(line);
      left = m[1]; right = m[2];
    } else if (/\s+/.test(line)) {
      const p = line.split(/\s+/);
      if (p.length !== 2) throw new Error(`Row ${idx + 1}: expected "arg, value" or "arg = value" in "${line}".`);
      [left, right] = p;
    } else if (line.includes(",") && !line.slice(0, line.indexOf(",")).includes(";")) {
      const i = line.indexOf(",");
      left = line.slice(0, i); right = line.slice(i + 1);
    } else {
      throw new Error(`Row ${idx + 1}: expected "arg, value" or "arg = value" in "${line}".`);
    }
    return [
      parseManuscriptValueJS(left, `Row ${idx + 1} argument`),
      parseManuscriptValueJS(right, `Row ${idx + 1} value`),
    ];
  });
}

function fitObliquityLnecJS(entries, quantumArcmin = 1.0, epsMin = 23.25, epsMax = 24.05, stepArcsec = 10.0) {
  return fitObliquityFromDeclinationsJS(entries, quantumArcmin, epsMin, epsMax, stepArcsec);
}

function _medianJS(arr) {
  if (!arr.length) return 0.0;
  const s = [...arr].sort((a, b) => a - b);
  const m = Math.floor(s.length / 2);
  return s.length % 2 === 1 ? s[m] : 0.5 * (s[m - 1] + s[m]);
}

function systemBZigzagStepJS(val, dir, m, M, d) {
  if (dir !== 1 && dir !== -1) throw new Error(`Direction must be +1 or -1 (got ${dir}).`);
  if (!(M > m && d > 0)) throw new Error("System B zigzag requires M > m and d > 0.");
  let cur = val + dir * d;
  let dCur = dir;
  while (cur > M || cur < m) {
    if (cur > M) { cur = 2.0 * M - cur; dCur = -1; }
    else if (cur < m) { cur = 2.0 * m - cur; dCur = 1; }
  }
  if (Math.abs(cur - M) < 1e-13) { cur = M; dCur = -1; }
  else if (Math.abs(cur - m) < 1e-13) { cur = m; dCur = 1; }
  return [cur, dCur];
}

function systemBZigzagSeriesJS(v0, dir0, m, M, d, nSteps) {
  if (!(M > m && d > 0)) throw new Error("System B zigzag requires M > m and d > 0.");
  const out = [];
  let v = v0, dir = dir0 >= 0 ? 1 : -1;
  for (let i = 0; i < nSteps; i++) {
    out.push({ index: i, value: v, direction: dir });
    [v, dir] = systemBZigzagStepJS(v, dir, m, M, d);
  }
  return out;
}

function fitSystemBZigzagJS(entries, quantumArcmin = 1.0) {
  if (!Array.isArray(entries) || entries.length < 4) throw new Error("Provide at least 4 rows to fit a System B zigzag.");
  const pairs = entries.map((e, i) => Array.isArray(e)
    ? [Number(e[0]), typeof e[1] === "string" ? parseManuscriptValueJS(e[1]) : Number(e[1])]
    : [i + 1, typeof e === "string" ? parseManuscriptValueJS(e) : Number(e)]);
  const vals = pairs.map(p => p[1]);
  const n = vals.length;
  const d1 = [];
  for (let i = 1; i < n; i++) d1.push(vals[i] - vals[i - 1]);
  const absD1 = d1.map(Math.abs).filter(x => x > 1e-9);
  if (!absD1.length) throw new Error("Constant column has zero step; cannot fit a System B zigzag.");

  // LNEC clustering of |Δ¹| to recover exact linear step d despite turning points & scribal slips
  const medAbs = _medianJS(absD1);
  const tolD = Math.max(1e-4, 0.002 * medAbs);
  let bestCluster = [];
  for (const c of absD1) {
    const cl = absD1.filter(x => Math.abs(x - c) <= tolD);
    if (cl.length > bestCluster.length || (cl.length === bestCluster.length && _medianJS(cl) > _medianJS(bestCluster))) {
      bestCluster = cl;
    }
  }
  const d = _medianJS(bestCluster);
  const edgeTol = Math.max(1e-4, 0.01 * d);

  // Build maximal clean linear branches (bridging isolated corrupted rows that share intercept b = y - dir*d*k)
  const rawRuns = [];
  for (let i = 0; i < d1.length; i++) {
    if (Math.abs(Math.abs(d1[i]) - d) <= edgeTol) {
      const dir = d1[i] >= 0 ? 1 : -1;
      const bEdge = vals[i] - dir * d * i;
      const last = rawRuns[rawRuns.length - 1];
      if (last && last.dir === dir && Math.abs(last.b - bEdge) <= 2.5 * edgeTol) {
        last.end = i + 1;
        last.bs.push(bEdge, vals[i + 1] - dir * d * (i + 1));
        last.b = _medianJS(last.bs);
      } else {
        rawRuns.push({ dir, start: i, end: i + 1, bs: [bEdge, vals[i + 1] - dir * d * (i + 1)], b: bEdge });
      }
    }
  }

  // Extract peaks (M = (b_up + b_dn)/2) and troughs (m = (b_dn + b_up)/2) across alternating branches
  const peaks = [], troughs = [];
  for (let r = 0; r + 1 < rawRuns.length; r++) {
    const a = rawRuns[r], b = rawRuns[r + 1];
    if (a.dir === 1 && b.dir === -1) peaks.push(0.5 * (a.b + b.b));
    else if (a.dir === -1 && b.dir === 1) troughs.push(0.5 * (a.b + b.b));
  }
  const cleanVals = [];
  rawRuns.forEach(r => { for (let k = r.start; k <= r.end; k++) cleanVals.push(vals[k]); });
  const M = peaks.length ? _medianJS(peaks) : Math.max(...(cleanVals.length ? cleanVals : vals));
  const m = troughs.length ? _medianJS(troughs) : Math.min(...(cleanVals.length ? cleanVals : vals));
  if (!(M > m)) throw new Error("Could not bracket distinct zigzag extrema (M > m).");
  const amplitude = M - m;
  const mean = 0.5 * (M + m);
  const period = 2.0 * amplitude / d;

  // Propagate forward & backward from every clean run anchor and pick the LNEC-optimal trajectory
  const propagateFrom = (idx0, vAnchor, dirAnchor) => {
    const pred = new Array(n);
    pred[idx0] = vAnchor;
    let v = vAnchor, dir = dirAnchor;
    for (let k = idx0 + 1; k < n; k++) {
      [v, dir] = systemBZigzagStepJS(v, dir, m, M, d);
      pred[k] = v;
    }
    v = vAnchor; dir = -dirAnchor;
    for (let k = idx0 - 1; k >= 0; k--) {
      [v, dir] = systemBZigzagStepJS(v, dir, m, M, d);
      pred[k] = v;
    }
    return pred;
  };
  const anchors = [];
  rawRuns.forEach(r => anchors.push([r.start, r.b + r.dir * d * r.start, r.dir]));
  if (!anchors.length) anchors.push([0, vals[0], d1[0] >= 0 ? 1 : -1]);

  const qDeg = Math.max(quantumArcmin / 60.0, 1e-4);
  let best = null;
  for (const [idx0, vA, dA] of anchors) {
    const pred = propagateFrom(idx0, vA, dA);
    let errCnt = 0, trimSs = 0.0;
    for (let k = 0; k < n; k++) {
      const diff = Math.abs(vals[k] - pred[k]);
      if (diff > 0.55 * qDeg) errCnt += 1;
      else trimSs += diff * diff;
    }
    if (!best || errCnt < best.errCnt || (errCnt === best.errCnt && trimSs < best.trimSs)) {
      best = { errCnt, trimSs, pred, idx0, vA, dA };
    }
  }

  const rows = [];
  const counts = { exact: 0, rounding: 0, computational: 0, scribal: 0 };
  let sqSum = 0.0;
  for (let k = 0; k < n; k++) {
    const resArcmin = (vals[k] - best.pred[k]) * 60.0;
    const cls = classifyTableResidualJS(resArcmin, quantumArcmin);
    counts[cls] += 1;
    sqSum += resArcmin * resArcmin;
    rows.push({ argument: pairs[k][0], text: vals[k], model: best.pred[k], residualArcmin: resArcmin, cls });
  }
  return {
    nEntries: n, m, M, d, amplitude, mean, period,
    hasBothExtrema: peaks.length > 0 && troughs.length > 0,
    lnecExact: n - best.errCnt, lnecErr: best.errCnt,
    rmsArcmin: Math.sqrt(sqSum / n), counts, rows,
  };
}

function computeFiniteDifferencesJS(entries) {
  const n = entries.length;
  const d1 = new Array(n).fill(null);
  const d2 = new Array(n).fill(null);
  for (let i = 1; i < n; i++) d1[i] = entries[i][1] - entries[i - 1][1];
  for (let i = 1; i + 1 < n; i++) d2[i] = entries[i + 1][1] - 2.0 * entries[i][1] + entries[i - 1][1];
  return { d1, d2 };
}

function analyzeTableForensicsJS(entries, opts = {}) {
  if (!Array.isArray(entries) || entries.length < 3) throw new Error("Provide at least 3 table rows for forensic analysis.");
  const quantumArcmin = opts.quantumArcmin ?? 1.0;
  const outlierThresholdArcmin = opts.outlierThresholdArcmin ?? 2.0;
  let mode = String(opts.mode || "auto").toLowerCase();
  const { d1, d2 } = computeFiniteDifferencesJS(entries);

  if (mode === "auto") {
    const args = entries.map(e => e[0]), vals = entries.map(e => e[1]);
    const minA = Math.min(...args), maxA = Math.max(...args);
    const minV = Math.min(...vals), maxV = Math.max(...vals);
    const absD1 = d1.slice(1).map(Math.abs).filter(x => x > 1e-9);
    const medD1 = _medianJS(absD1);
    const tol = Math.max(1e-4, 0.01 * medD1);
    const constFrac = absD1.length ? absD1.filter(x => Math.abs(x - medD1) <= tol).length / absD1.length : 0;
    const signChanges = d1.slice(2).filter((v, idx) => v * d1[idx + 1] < 0).length;
    if (entries.length >= 6 && constFrac >= 0.45 && signChanges >= 1) mode = "zigzag";
    else if (minA >= 0 && maxA <= 95 && minV >= -0.5 && maxV >= 8.0 && maxV <= 25.0) mode = "declination";
    else mode = "equation";
  }

  let fit, summaryLine, modelLabel, fittedParams;
  if (mode === "declination") {
    fit = fitObliquityLnecJS(entries, quantumArcmin);
    modelLabel = "Obliquity Declination (van Dalen LNEC)";
    const best = fit.nearest[0];
    fittedParams = {
      obliquity_deg: fit.lnecEps, obliquity_sexag: formatSexagJS(fit.lnecEps, 2),
      lsq_obliquity_deg: fit.lsqEps, nearest_zij: ZIJ_MODELS_JS[best.key].name,
      nearest_obliquity_sexag: best.sexag,
    };
    summaryLine = `LNEC ε = ${formatSexagJS(fit.lnecEps, 2)} (${fnum(fit.lnecEps, 4)}°) · LSQ ${formatSexagJS(fit.lsqEps, 2)} · nearest ${ZIJ_MODELS_JS[best.key].name} (${best.sexag})`;
  } else if (mode === "zigzag") {
    fit = fitSystemBZigzagJS(entries, quantumArcmin);
    modelLabel = "Babylonian System B Zigzag";
    fittedParams = {
      m: fit.m, M: fit.M, d: fit.d, period: fit.period, amplitude: fit.amplitude, mean: fit.mean,
      m_sexag: formatSexagJS(fit.m, 2), M_sexag: formatSexagJS(fit.M, 2),
      d_sexag: formatSexagJS(fit.d, 2), period_sexag: formatSexagJS(fit.period, 2),
    };
    summaryLine = `m = ${formatSexagJS(fit.m, 2)}, M = ${formatSexagJS(fit.M, 2)}, d = ${formatSexagJS(fit.d, 2)}, P = ${formatSexagJS(fit.period, 2)} (${fnum(fit.period, 4)})`;
  } else if (mode === "equation") {
    fit = fitSolarEquationTableJS(entries, quantumArcmin);
    modelLabel = "Solar Equation Table (LNEC)";
    const best = fit.nearest[0];
    fittedParams = {
      method: fit.method, max_eq_deg: fit.lnecMaxEq, max_eq_sexag: formatSexagJS(fit.lnecMaxEq, 2),
      displacement_deg: fit.displacement, displacement_sexag: formatSexagJS(fit.displacement, 2),
      nearest_zij: ZIJ_MODELS_JS[best.key].name,
    };
    summaryLine = `${fit.method} max ${formatSexagJS(fit.lnecMaxEq, 2)}${fit.displacement > 0 ? ` · displaced +${formatSexagJS(fit.displacement, 2)}` : ""} · nearest ${ZIJ_MODELS_JS[best.key].name} (${best.sexag})`;
  } else {
    throw new Error(`Unknown table forensics model "${mode}".`);
  }

  // Second-difference robust scale for spike detection
  const absD2Arcmin = d2.filter(v => v !== null).map(v => Math.abs(v) * 60.0);
  const medD2 = absD2Arcmin.length ? _medianJS(absD2Arcmin) : 0.0;
  const madD2 = absD2Arcmin.length ? _medianJS(absD2Arcmin.map(x => Math.abs(x - medD2))) : 0.0;
  const d2SpikeFloor = Math.max(medD2 + 6.0 * Math.max(madD2, 0.5), 10.0);

  const rows = fit.rows.map((r, i) => {
    const d1Arc = d1[i] === null ? null : d1[i] * 60.0;
    const d2Arc = d2[i] === null ? null : d2[i] * 60.0;
    const resFlag = Math.abs(r.residualArcmin) > outlierThresholdArcmin;
    const prevD2 = i > 1 && d2[i - 1] !== null ? Math.abs(d2[i - 1]) * 60.0 : 0.0;
    const nextD2 = i + 2 < entries.length && d2[i + 1] !== null ? Math.abs(d2[i + 1]) * 60.0 : 0.0;
    const d2Peak = d2Arc !== null && Math.abs(d2Arc) > d2SpikeFloor && Math.abs(d2Arc) > prevD2 && Math.abs(d2Arc) > nextD2;
    const isOutlier = resFlag || (d2Peak && Math.abs(r.residualArcmin) > 0.75 * quantumArcmin);
    return {
      index: i, argument: r.argument, text: r.text, model: r.model,
      residualArcmin: r.residualArcmin, cls: r.cls,
      d1: d1[i], d2: d2[i], d1Arcmin: d1Arc, d2Arcmin: d2Arc,
      isOutlier, d2Spike: d2Peak,
    };
  });
  const outliers = rows.filter(r => r.isOutlier);
  const rmsArcmin = Math.sqrt(rows.reduce((s, r) => s + r.residualArcmin * r.residualArcmin, 0) / rows.length);
  return {
    mode, modelLabel, title: opts.title || modelLabel,
    nEntries: rows.length, quantumArcmin, outlierThresholdArcmin,
    lnecExact: fit.lnecExact, lnecErr: fit.lnecErr, rmsArcmin,
    counts: fit.counts, fittedParams, summaryLine,
    outlierCount: outliers.length, outliers, rows, fit,
  };
}

function forensicsLatexJS(report, opts = {}) {
  const title = opts.title || report.title || report.modelLabel;
  const lines = [
    "% Sidera v1.3.0 (offline browser workbench) -- requires \\usepackage{booktabs,textcomp}",
    "\\begin{table}[ht]",
    "\\centering",
    `\\caption{${latexEscapeJS(title)} --- ${latexEscapeJS(report.summaryLine)}}`,
    "\\begin{tabular}{lrrrrrl}",
    "\\toprule",
    "Arg. & Manuscript & Model & Residual ($'$) & $\\Delta^1$ & $\\Delta^2$ & Status \\\\",
    "\\midrule",
  ];
  for (const r of report.rows) {
    const argStr = Number.isInteger(r.argument) ? String(r.argument) : formatSexagJS(r.argument, 1);
    const msStr = latexEscapeJS(formatSexagJS(r.text, 2)) + (r.isOutlier ? "$\\dagger$" : "");
    const modStr = latexEscapeJS(formatSexagJS(r.model, 2));
    const resStr = latexEscapeJS(fsgn(r.residualArcmin, 2));
    const d1Str = r.d1 === null ? "--" : latexEscapeJS(formatSexagJS(r.d1, 2));
    const d2Str = r.d2 === null ? "--" : latexEscapeJS(formatSexagJS(r.d2, 2));
    const stStr = r.isOutlier ? `${latexEscapeJS(r.cls)} ($\\dagger$)` : latexEscapeJS(r.cls);
    lines.push(`${latexEscapeJS(argStr)} & ${msStr} & ${modStr} & ${resStr} & ${d1Str} & ${d2Str} & ${stStr} \\\\`);
  }
  lines.push("\\bottomrule", "\\end{tabular}");
  const appBits = report.outliers.map(o =>
    `arg ${Number.isInteger(o.argument) ? o.argument : fnum(o.argument, 2)}: MS ${formatSexagJS(o.text, 2)} vs. model ${formatSexagJS(o.model, 2)} (${fsgn(o.residualArcmin, 2)}')`
  );
  const noteText = report.outliers.length
    ? `$\\dagger$ Flagged scribal outlier${report.outliers.length === 1 ? "" : "s"} ($|r| > ${fnum(report.outlierThresholdArcmin, 1)}'$): ${latexEscapeJS(appBits.join("; "))}.`
    : `No rows exceed the $|r| > ${fnum(report.outlierThresholdArcmin, 1)}'$ scribal-outlier threshold.`;
  lines.push("\\par\\smallskip", `{\\footnotesize ${noteText}}`, "\\end{table}");
  return lines.join("\n") + "\n";
}

function exportDishasTableJsonJS(report, opts = {}) {
  const allIntArgs = report.rows.every(r => Math.abs(r.argument - Math.round(r.argument)) < 1e-9);
  const argPlaces = opts.argPlaces ?? (allIntArgs ? 0 : 2);
  const entryPlaces = opts.entryPlaces ?? 2;
  const argName = opts.argName || (report.mode === "declination" ? "longitude" : report.mode === "equation" ? "anomaly" : "index");
  const entryName = opts.entryName || (report.mode === "declination" ? "declination" : report.mode === "equation" ? "equation" : "entry");
  const payload = {
    format: "sidera-dishas-table",
    format_version: "1.0",
    title: opts.title || report.title || report.modelLabel,
    argument: { name: argName, type_of_number: "sexagesimal", fractional_places: argPlaces },
    entry: { name: entryName, type_of_number: "sexagesimal", fractional_places: entryPlaces },
    values: report.rows.map(r => ({
      argument: formatSexagJS(r.argument, argPlaces),
      argument_decimal: r.argument,
      entry: formatSexagJS(r.text, entryPlaces),
      entry_decimal: r.text,
    })),
    metadata: {
      generator: "Sidera v1.3.0",
      forensics_mode: report.mode,
      model_label: report.modelLabel,
      fitted_parameters: report.fittedParams,
      outlier_threshold_arcmin: report.outlierThresholdArcmin,
      outlier_count: report.outlierCount,
      outlier_arguments: report.outliers.map(o => o.argument),
    },
  };
  return JSON.stringify(payload, null, 2);
}

/* ==========================================================================
   v1.1 DE SPHAERA, NOTEWORTHY CITIES & GNOMONICS (mirrors sidera.sphaera)
   ========================================================================== */

const PTOLEMY_OBLIQUITY_DEG_JS = 23.0 + 51.0 / 60.0 + 20.0 / 3600.0;
const SACROBOSCO_OBLIQUITY_DEG_JS = 23.56;
const AL_MAMUN_OBLIQUITY_DEG_JS = 23.0 + 33.0 / 60.0;
const ALFRAGANUS_MILES_PER_DEG_JS = 56.0 + 2.0 / 3.0;

function _sphClampJS(v, lo, hi) { return v < lo ? lo : (v > hi ? hi : v); }

function formatTimeOffsetJS(deltaLonDeg) {
  const sign = deltaLonDeg >= 0.0 ? "+" : "-";
  const totalSec = pyRound(Math.abs(deltaLonDeg) * 240.0);
  if (totalSec === 0) return "+00:00:00";
  const h = Math.floor(totalSec / 3600), rem = totalSec % 3600;
  const mi = Math.floor(rem / 60), sc = rem % 60;
  return `${sign}${String(h).padStart(2, "0")}:${String(mi).padStart(2, "0")}:${String(sc).padStart(2, "0")}`;
}

function _sphFormatHmJS(hours) {
  const totalMin = pyRound(hours * 60.0);
  return `${String(Math.floor(totalMin / 60)).padStart(2, "0")}h${String(totalMin % 60).padStart(2, "0")}m`;
}

function daylightHoursJS(latDeg, decDeg) {
  if (!(latDeg >= -90.0 && latDeg <= 90.0)) throw new Error(`lat_deg must lie in [-90, 90], got ${latDeg}`);
  if (!(decDeg >= -90.0 && decDeg <= 90.0)) throw new Error(`dec_deg must lie in [-90, 90], got ${decDeg}`);
  if (Math.abs(decDeg) === 0.0) return 12.0;
  if (Math.abs(latDeg) === 90.0) return (latDeg * decDeg) > 0.0 ? 24.0 : 0.0;
  if (latDeg * decDeg > 0.0 && Math.abs(latDeg) + Math.abs(decDeg) >= 90.0) return 24.0;
  if (latDeg * decDeg < 0.0 && Math.abs(latDeg) + Math.abs(decDeg) >= 90.0) return 0.0;
  const cosH0 = -Math.tan(rad(latDeg)) * Math.tan(rad(decDeg));
  if (cosH0 <= -1.0) return 24.0;
  if (cosH0 >= 1.0) return 0.0;
  return (2.0 * deg(Math.acos(cosH0))) / 15.0;
}

function maxDaylightHoursJS(latDeg, obliquityDeg = PTOLEMY_OBLIQUITY_DEG_JS) {
  if (!(latDeg >= -90.0 && latDeg <= 90.0)) throw new Error(`lat_deg must lie in [-90, 90], got ${latDeg}`);
  if (!(obliquityDeg > 0.0 && obliquityDeg < 90.0)) throw new Error(`obliquity_deg must lie in (0, 90), got ${obliquityDeg}`);
  return daylightHoursJS(Math.abs(latDeg), obliquityDeg);
}

function minDaylightHoursJS(latDeg, obliquityDeg = PTOLEMY_OBLIQUITY_DEG_JS) {
  if (!(latDeg >= -90.0 && latDeg <= 90.0)) throw new Error(`lat_deg must lie in [-90, 90], got ${latDeg}`);
  if (!(obliquityDeg > 0.0 && obliquityDeg < 90.0)) throw new Error(`obliquity_deg must lie in (0, 90), got ${obliquityDeg}`);
  return daylightHoursJS(Math.abs(latDeg), -obliquityDeg);
}

function latFromMaxDaylightJS(hours, obliquityDeg = PTOLEMY_OBLIQUITY_DEG_JS) {
  if (!(hours >= 12.0 && hours <= 24.0)) throw new Error(`Longest-day duration must lie in [12.0, 24.0] hours, got ${hours}`);
  if (!(obliquityDeg > 0.0 && obliquityDeg < 90.0)) throw new Error(`obliquity_deg must lie in (0, 90), got ${obliquityDeg}`);
  if (hours === 12.0) return 0.0;
  if (hours === 24.0) return 90.0 - obliquityDeg;
  const tanPhi = -Math.cos(rad(hours * 7.5)) / Math.tan(rad(obliquityDeg));
  const phi = deg(Math.atan(tanPhi));
  return Math.abs(phi) < 1e-15 ? 0.0 : phi;
}

function gnomonShadowsJS(altitudeDeg, gnomonParts = 12.0) {
  if (!(altitudeDeg >= 0.0 && altitudeDeg <= 90.0)) throw new Error(`altitude_deg must lie in [0, 90], got ${altitudeDeg}`);
  if (!(gnomonParts > 0.0)) throw new Error(`gnomon_parts must be positive, got ${gnomonParts}`);
  if (altitudeDeg === 0.0) return { umbra_recta: null, umbra_versa: 0.0 };
  if (altitudeDeg === 90.0) return { umbra_recta: 0.0, umbra_versa: null };
  const t = Math.tan(rad(altitudeDeg));
  return { umbra_recta: gnomonParts / t, umbra_versa: gnomonParts * t };
}

function solstitialEquinoctialShadowsJS(latDeg, obliquityDeg = PTOLEMY_OBLIQUITY_DEG_JS, gnomonParts = 60.0) {
  if (!(latDeg >= -90.0 && latDeg <= 90.0)) throw new Error(`lat_deg must lie in [-90, 90], got ${latDeg}`);
  if (!(obliquityDeg > 0.0 && obliquityDeg < 90.0)) throw new Error(`obliquity_deg must lie in (0, 90), got ${obliquityDeg}`);
  if (!(gnomonParts > 0.0)) throw new Error(`gnomon_parts must be positive, got ${gnomonParts}`);
  const phi = Math.abs(latDeg);
  const zone = phi >= (90.0 - obliquityDeg) - 1e-9 ? "periskios" : (phi < obliquityDeg - 1e-9 ? "amphiskios" : "heteroskios");
  const zSs = phi - obliquityDeg;
  const altSs = 90.0 - Math.abs(zSs);
  let ssShadow, ssDir;
  if (Math.abs(zSs) <= 1e-9) { ssShadow = 0.0; ssDir = "none"; }
  else {
    ssShadow = gnomonShadowsJS(altSs, gnomonParts).umbra_recta;
    ssDir = latDeg >= 0.0 ? (zSs < 0.0 ? "S" : "N") : (zSs < 0.0 ? "N" : "S");
  }
  const altEq = 90.0 - phi;
  const eqShadow = altEq > 0.0 ? gnomonShadowsJS(altEq, gnomonParts).umbra_recta : null;
  const altWs = 90.0 - (phi + obliquityDeg);
  const wsShadow = altWs > 0.0 ? gnomonShadowsJS(altWs, gnomonParts).umbra_recta : null;
  return {
    latitude_deg: latDeg, obliquity_deg: obliquityDeg, gnomon_parts: gnomonParts, shadow_zone: zone,
    summer_solstice_altitude_deg: altSs, summer_solstice_shadow: ssShadow, summer_solstice_shadow_dir: ssDir,
    equinox_altitude_deg: altEq, equinox_shadow: eqShadow,
    winter_solstice_altitude_deg: altWs, winter_solstice_shadow: wsShadow,
  };
}

const _ALMAGEST_II6_TABLE_JS = [
  [1, "Equator", 12.00, null, null, 0.0],
  [2, "Taprobane", 12.25, null, null, 4 + 15/60],
  [3, "Avalitic Gulf", 12.50, null, null, 8 + 25/60],
  [4, "Adulitic Gulf", 12.75, null, null, 12 + 30/60],
  [5, "Meroe", 13.00, null, null, 16 + 27/60],
  [6, "Napata", 13.25, null, null, 20 + 14/60],
  [7, "Syene", 13.50, null, null, 23 + 51/60],
  [8, "Ptolemais Hermiou", 13.75, null, null, 27 + 12/60],
  [9, "Lower Egypt (Alexandria)", 14.00, null, null, 30 + 22/60],
  [10, "Mid-Phoenicia", 14.25, null, null, 33 + 18/60],
  [11, "Rhodes", 14.50, null, null, 36.0],
  [12, "Smyrna", 14.75, null, null, 38 + 35/60],
  [13, "Hellespont", 15.00, null, null, 40 + 56/60],
  [14, "Massalia", 15.25, null, null, 43 + 4/60],
  [15, "Mid-Pontus", 15.50, null, null, 45 + 1/60],
  [16, "Sources of the Ister", 15.75, null, null, 46 + 51/60],
  [17, "Mouths of the Borysthenes", 16.00, null, null, 48 + 32/60],
  [18, "Mid-Maeotic Lake", 16.25, null, null, 50 + 4/60],
  [19, "Southern Great Britain", 16.50, null, null, 51 + 30/60],
  [20, "Mouths of the Rhine", 16.75, null, null, 52 + 50/60],
  [21, "Mouths of the Tanais", 17.00, null, null, 54 + 1/60],
  [22, "Brigantium (Great Britain)", 17.25, null, null, 55.0],
  [23, "Mid-Great Britain", 17.50, null, null, 56.0],
  [24, "Caturactonium (Britain)", 17.75, null, null, 57.0],
  [25, "Southern Little Britain", 18.00, null, null, 58.0],
  [26, "Mid-Little Britain", 18.50, null, null, 59 + 30/60],
  [27, "Northern Little Britain", 19.00, null, null, 61.0],
  [28, "Ebudae (Hebrides)", 19.50, null, null, 62.0],
  [29, "Thule", 20.00, null, null, 63.0],
  [30, "Unknown Scythians (21h)", 21.00, null, null, 64 + 30/60],
  [31, "Parallel 31 (22h)", 22.00, null, null, 65 + 30/60],
  [32, "Parallel 32 (23h)", 23.00, null, null, 66.0],
  [33, "Arctic Circle (24h)", 24.00, null, null, 66 + 8/60 + 40/3600],
  [34, "Polar Day 1 Month (±15°)", null, 1, 15.0, 67.0],
  [35, "Polar Day 2 Months (±30°)", null, 2, 30.0, 69 + 30/60],
  [36, "Polar Day 3 Months (±45°)", null, 3, 45.0, 73 + 20/60],
  [37, "Polar Day 4 Months (±60°)", null, 4, 60.0, 78 + 20/60],
  [38, "Polar Day 5 Months (±75°)", null, 5, 75.0, 84.0],
  [39, "North Pole (6 Months)", null, 6, 90.0, 90.0],
];

function ptolemyAlmagestParallelsJS(obliquityDeg = PTOLEMY_OBLIQUITY_DEG_JS) {
  if (!(obliquityDeg > 0.0 && obliquityDeg < 90.0)) throw new Error(`obliquity_deg must lie in (0, 90), got ${obliquityDeg}`);
  const epsRad = rad(obliquityDeg);
  return _ALMAGEST_II6_TABLE_JS.map(([idx, name, hoursOpt, polarMonths, halfArc, almLat]) => {
    let lat, maxH;
    if (hoursOpt !== null) { lat = latFromMaxDaylightJS(hoursOpt, obliquityDeg); maxH = hoursOpt; }
    else {
      const decDeg = deg(Math.asin(Math.sin(rad(90.0 - halfArc)) * Math.sin(epsRad)));
      lat = 90.0 - decDeg; maxH = 24.0;
    }
    const zone = lat >= (90.0 - obliquityDeg) - 1e-9 ? "periskios" : (lat < obliquityDeg - 0.15 ? "amphiskios" : "heteroskios");
    const sh = solstitialEquinoctialShadowsJS(lat, obliquityDeg, 60.0);
    return {
      index: idx, name, max_daylight_hours: maxH,
      daylight_hm: polarMonths === null ? _sphFormatHmJS(maxH) : `${polarMonths}mo`,
      latitude_deg: lat, almagest_latitude_deg: almLat, shadow_zone: zone,
      summer_solstice_shadow_60: sh.summer_solstice_shadow,
      summer_solstice_shadow_dir: zone === "periskios" ? "periskios" : sh.summer_solstice_shadow_dir,
      equinox_shadow_60: sh.equinox_shadow, winter_solstice_shadow_60: sh.winter_solstice_shadow,
      almagest_reported_shadows: idx <= 25,
      polar_day_months: polarMonths, polar_circumpolar_half_arc_deg: halfArc,
    };
  });
}

const _SACROBOSCO_CLIME_SPECS_JS = [
  [1, "I", "Dia Meroes", "Meroe", 13.0],
  [2, "II", "Dia Syenes", "Syene", 13.5],
  [3, "III", "Dia Alexandrias", "Alexandria", 14.0],
  [4, "IV", "Dia Rhodou", "Rhodes", 14.5],
  [5, "V", "Dia Romes", "Rome", 15.0],
  [6, "VI", "Dia Boristhenis", "Borysthenes", 15.5],
  [7, "VII", "Dia Ripheorum", "Riphaean Mountains", 16.0],
];

function computeSacroboscoClimesJS(obliquityDeg = SACROBOSCO_OBLIQUITY_DEG_JS, milesPerDeg = ALFRAGANUS_MILES_PER_DEG_JS) {
  if (!(obliquityDeg > 0.0 && obliquityDeg < 90.0)) throw new Error(`obliquity_deg must lie in (0, 90), got ${obliquityDeg}`);
  return _SACROBOSCO_CLIME_SPECS_JS.map(([number, roman, name, landmark, midH]) => {
    const southH = midH - 0.25, northH = midH + 0.25;
    const southLat = latFromMaxDaylightJS(southH, obliquityDeg);
    const midLat = latFromMaxDaylightJS(midH, obliquityDeg);
    const northLat = latFromMaxDaylightJS(northH, obliquityDeg);
    const widthDeg = northLat - southLat;
    return {
      number, roman, name, landmark,
      south_hours: southH, mid_hours: midH, north_hours: northH,
      south_lat_deg: southLat, mid_lat_deg: midLat, north_lat_deg: northLat,
      width_deg: widthDeg, width_alfraganus_miles: widthDeg * milesPerDeg,
    };
  });
}

const SACROBOSCO_SEVEN_CLIMES_JS = computeSacroboscoClimesJS(SACROBOSCO_OBLIQUITY_DEG_JS);

function classifyClimeJS(latDeg, obliquityDeg = SACROBOSCO_OBLIQUITY_DEG_JS) {
  if (!(latDeg >= -90.0 && latDeg <= 90.0)) throw new Error(`lat_deg must lie in [-90, 90], got ${latDeg}`);
  const maxH = maxDaylightHoursJS(latDeg, obliquityDeg);
  if (latDeg < 0.0) {
    return { latitude_deg: latDeg, obliquity_deg: obliquityDeg, max_daylight_hours: maxH, clime: null, clime_number: null, clime_name: null, zone: "southern_hemisphere" };
  }
  const bands = computeSacroboscoClimesJS(obliquityDeg);
  if (latDeg < bands[0].south_lat_deg) {
    return { latitude_deg: latDeg, obliquity_deg: obliquityDeg, max_daylight_hours: maxH, clime: null, clime_number: null, clime_name: null, zone: "sub_climatic" };
  }
  for (const band of bands) {
    if ((band.south_lat_deg <= latDeg && latDeg < band.north_lat_deg) || (band.number === 7 && Math.abs(latDeg - band.north_lat_deg) <= 1e-9)) {
      return { latitude_deg: latDeg, obliquity_deg: obliquityDeg, max_daylight_hours: maxH, clime: band, clime_number: band.number, clime_name: band.name, zone: `clime_${band.roman}` };
    }
  }
  const zone = latDeg >= (90.0 - obliquityDeg) - 1e-9 ? "polar" : "ultra_climatic";
  return { latitude_deg: latDeg, obliquity_deg: obliquityDeg, max_daylight_hours: maxH, clime: null, clime_number: null, clime_name: null, zone };
}

function _mkCityJS(name, historical_name, era, tradition, region, hLon, hLat, prime_meridian, mLat, mLon, source_citation, aliases = [], notes = "", oblHm = PTOLEMY_OBLIQUITY_DEG_JS) {
  return {
    name, historical_name, era, tradition, region,
    historical_lon_deg: hLon, historical_lat_deg: hLat, prime_meridian,
    max_daylight_hm: _sphFormatHmJS(maxDaylightHoursJS(hLat, oblHm)),
    modern_lat_deg: mLat, modern_lon_deg: mLon, source_citation, aliases, notes,
  };
}

const NOTEWORTHY_CITIES_JS = [
  _mkCityJS("Alexandria", "Ἀλεξάνδρεια", "antiquity", "ptolemy_handy_tables", "mediterranean", 60.5, 31.0, "fortunate_isles", 31.2001, 29.9187, "Ptolemy Handy Tables (Halma 1822 Pt. 1 p. 119)", ["Alexandrie", "Clime III"]),
  _mkCityJS("Babylon", "Βαβυλών", "antiquity", "ptolemy_handy_tables", "near_east", 79.0, 35.0, "fortunate_isles", 32.5364, 44.4208, "Ptolemy Handy Tables (Halma 1822 Pt. 1 p. 125)", ["Babylone"]),
  _mkCityJS("Syene", "Συήνη", "antiquity", "ptolemy_handy_tables", "north_africa", 62.0, 23 + 50/60, "fortunate_isles", 24.0889, 32.8998, "Ptolemy Handy Tables (Halma 1822 Pt. 1 p. 119); Geog. IV.5.73", ["Aswan", "Clime II"]),
  _mkCityJS("Meroe", "Μερόη", "antiquity", "ptolemy_handy_tables", "north_africa", 61 + 50/60, 16 + 25/60, "fortunate_isles", 16.9380, 33.7488, "Ptolemy Handy Tables (Halma 1822 Pt. 1 p. 120)", ["Meroë", "Clime I"]),
  _mkCityJS("Rhodes", "Ῥόδος νῆσος", "antiquity", "ptolemy_handy_tables", "mediterranean", 58 + 40/60, 36.0, "fortunate_isles", 36.4412, 28.2225, "Ptolemy Handy Tables (Halma 1822 Pt. 1 p. 121)", ["Rhodos", "Clime IV"]),
  _mkCityJS("Athens", "Ἀθῆναι", "antiquity", "ptolemy_handy_tables", "mediterranean", 52.75, 37.25, "fortunate_isles", 37.9838, 23.7275, "Ptolemy Handy Tables (Halma 1822 Pt. 1 p. 116)", ["Athenae", "Athènes"]),
  _mkCityJS("Byzantium", "Βυζάντιον", "antiquity", "ptolemy_handy_tables", "mediterranean", 56.0, 43 + 5/60, "fortunate_isles", 41.0082, 28.9784, "Ptolemy Handy Tables (Halma 1822 Pt. 1 p. 115)", ["Constantinople", "Istanbul", "Byzance"]),
  _mkCityJS("Rome", "Ῥώμη", "antiquity", "ptolemy_handy_tables", "mediterranean", 36 + 40/60, 41 + 40/60, "fortunate_isles", 41.9028, 12.4964, "Ptolemy Handy Tables (Halma 1822 Pt. 1 p. 113); Geog. III.1.61", ["Roma", "Clime V"]),
  _mkCityJS("Carthage", "Καρχηδών", "antiquity", "ptolemy_handy_tables", "mediterranean", 34 + 50/60, 32 + 40/60, "fortunate_isles", 36.8529, 10.3233, "Ptolemy Handy Tables (Halma 1822 Pt. 1 p. 118)", ["Carthago"]),
  _mkCityJS("Massalia", "Μασσαλία", "antiquity", "ptolemy_handy_tables", "mediterranean", 24.5, 43 + 5/60, "fortunate_isles", 43.2965, 5.3698, "Ptolemy Handy Tables (Halma 1822 Pt. 1 p. 111)", ["Marseille", "Massilia"]),
  _mkCityJS("Cordoba", "Κορδύβη", "antiquity", "ptolemy_handy_tables", "mediterranean", 9 + 20/60, 38 + 5/60, "fortunate_isles", 37.8882, -4.7794, "Ptolemy Handy Tables (Halma 1822 Pt. 1 p. 110)", ["Corduba", "Cordoue", "Córdoba"]),
  _mkCityJS("Gades", "Γάδειρα", "antiquity", "ptolemy_handy_tables", "mediterranean", 5 + 10/60, 36 + 10/60, "fortunate_isles", 36.5271, -6.2886, "Ptolemy Handy Tables (Halma 1822 Pt. 1 p. 110); Geog. II.4.16", ["Cadiz", "Cádiz", "Gadeira"]),
  _mkCityJS("Londinium", "Λονδίνιον", "antiquity", "ptolemy_handy_tables", "europe", 20.0, 54.0, "fortunate_isles", 51.5074, -0.1278, "Ptolemy Geog. II.3.27; Handy Tables (Halma 1822 Pt. 1 p. 109)", ["London", "Londres"]),
  _mkCityJS("Syracuse", "Συρακούσαι", "antiquity", "ptolemy_handy_tables", "mediterranean", 39 + 40/60, 37.0, "fortunate_isles", 37.0755, 15.2866, "Ptolemy Handy Tables (Halma 1822 Pt. 1 p. 114)", ["Syracusae", "Siracusa"]),
  _mkCityJS("Smyrna", "Σμύρνη", "antiquity", "ptolemy_handy_tables", "mediterranean", 57 + 25/60, 38 + 35/60, "fortunate_isles", 38.4237, 27.1428, "Ptolemy Handy Tables (Halma 1822 Pt. 1 p. 121)", ["Izmir", "Smyrne"]),
  _mkCityJS("Jerusalem", "Ἱεροσόλυμα", "antiquity", "ptolemy_handy_tables", "mediterranean", 63.0, 31 + 40/60, "fortunate_isles", 31.7683, 35.2137, "Ptolemy Handy Tables (Halma 1822 Pt. 1 p. 124)", ["Hierosolyma", "Aelia Capitolina"], "Halma 1822 prints ξγ (63°00′), a classic γ↔ϛ scribal slip for Geog. V.16.8 ξϛ (66°00′)."),
  _mkCityJS("Damascus", "Δαμασκός", "antiquity", "ptolemy_handy_tables", "near_east", 69.0, 33.0, "fortunate_isles", 33.5138, 36.2765, "Ptolemy Handy Tables (Halma 1822 Pt. 1 p. 124)", ["Damas", "Damascum"]),
  _mkCityJS("Antioch", "Ἀντιόχεια", "antiquity", "ptolemy_handy_tables", "mediterranean", 69.0, 35.5, "fortunate_isles", 36.2021, 36.1606, "Ptolemy Handy Tables (Halma 1822 Pt. 1 p. 124)", ["Antioche", "Antakya"]),
  _mkCityJS("Ujjain", "Ὀζήνη βασίλειον / Arin", "antiquity", "ptolemy_handy_tables", "india", 117.0, 20.0, "fortunate_isles", 23.1765, 75.7885, "Ptolemy Handy Tables (Halma 1822 Pt. 1 p. 130)", ["Ozene", "Arin", "Arim", "Ujjayini"]),
  _mkCityJS("Baghdad", "Madinat al-Salam / Baldach", "islamic_byzantine", "islamic_zij", "near_east", 70.0, 33 + 25/60, "occidente_habitato", 33.3152, 44.3661, "Al-Ma'mun Mumtahan / al-Battani; Ratdolt 1483 f. 93v", ["Baldach"], "", AL_MAMUN_OBLIQUITY_DEG_JS),
  _mkCityJS("Raqqa", "al-Raqqa", "islamic_byzantine", "islamic_zij", "near_east", 73.25, 36 + 1/60, "fortunate_isles", 35.9506, 39.0079, "Al-Battani, Zij al-Sabi (ca. AD 900)", ["Ar-Raqqah", "Callinicum"], "", AL_MAMUN_OBLIQUITY_DEG_JS),
  _mkCityJS("Cairo", "al-Qahira / Fustat", "islamic_byzantine", "islamic_zij", "north_africa", 65.0, 30.0, "fortunate_isles", 30.0444, 31.2357, "Ibn Yunus, al-Zij al-Kabir al-Hakimi (ca. AD 1000)", ["Fustat", "al-Fustat"], "", AL_MAMUN_OBLIQUITY_DEG_JS),
  _mkCityJS("Mecca", "Makka / Mecha", "islamic_byzantine", "islamic_zij", "near_east", 67.0, 21.0, "occidente_habitato", 21.4225, 39.8262, "Alfonso X / Ratdolt 1483 f. 93v", ["Mecha", "Makkah"], "", AL_MAMUN_OBLIQUITY_DEG_JS),
  _mkCityJS("Tabriz", "Tabriz / Τυβήνη", "islamic_byzantine", "islamic_zij", "near_east", 82.0, 38.0, "fortunate_isles", 38.0962, 46.2738, "Zij-i Ilkhani & Byzantine Persian Syntaxis", ["Tybene", "Tauris"], "", AL_MAMUN_OBLIQUITY_DEG_JS),
  _mkCityJS("Samarkand", "Samarqand / Μαρακάνδα", "islamic_byzantine", "islamic_zij", "central_asia", 99 + 16/60, 39 + 37/60, "fortunate_isles", 39.6542, 66.9597, "Ulugh Beg, Zij-i Sultani (1437)", ["Samarqand", "Maracanda"], "", AL_MAMUN_OBLIQUITY_DEG_JS),
  _mkCityJS("Toledo", "Toletum", "early_modern", "alfonsine_ratdolt_1483", "europe", 11.0, 41.0, "occidente_habitato", 39.8628, -4.0273, "Alfonso X, Tabulae Astronomicae (Venice: Ratdolt 1483, f. 93r)", ["Toletum"], "", SACROBOSCO_OBLIQUITY_DEG_JS),
  _mkCityJS("Paris", "Parisius", "early_modern", "alfonsine_ratdolt_1483", "europe", 22 + 20/60, 48.0, "occidente_habitato", 48.8566, 2.3522, "Alfonso X, Tabulae Astronomicae (Venice: Ratdolt 1483, f. 93r)", ["Parisius", "Lutetia"], "", SACROBOSCO_OBLIQUITY_DEG_JS),
  _mkCityJS("Genoa", "Genua", "early_modern", "alfonsine_ratdolt_1483", "europe", 29.0, 43.5, "occidente_habitato", 44.4056, 8.9463, "Alfonso X, Tabulae Astronomicae (Venice: Ratdolt 1483, f. 93r)", ["Genua", "Genova"], "", SACROBOSCO_OBLIQUITY_DEG_JS),
  _mkCityJS("Milan", "Mediolanum", "early_modern", "alfonsine_ratdolt_1483", "europe", 30 + 20/60, 44 + 50/60, "occidente_habitato", 45.4642, 9.1900, "Alfonso X, Tabulae Astronomicae (Venice: Ratdolt 1483, f. 93r)", ["Mediolanum", "Milano"], "", SACROBOSCO_OBLIQUITY_DEG_JS),
  _mkCityJS("Nuremberg", "Nurenberga", "early_modern", "alfonsine_ratdolt_1483", "europe", 30 + 20/60, 49.0, "occidente_habitato", 49.4521, 11.0767, "Alfonso X, Tabulae Astronomicae (Venice: Ratdolt 1483, f. 93r)", ["Nurenberga", "Norimberga", "Nürnberg"], "", SACROBOSCO_OBLIQUITY_DEG_JS),
  _mkCityJS("Padua", "Patauium", "early_modern", "alfonsine_ratdolt_1483", "europe", 33 + 20/60, 45.0, "occidente_habitato", 45.4064, 11.8768, "Alfonso X, Tabulae Astronomicae (Venice: Ratdolt 1483, f. 93r)", ["Patavium", "Padova"], "", SACROBOSCO_OBLIQUITY_DEG_JS),
  _mkCityJS("Bologna", "Bononia", "early_modern", "alfonsine_ratdolt_1483", "europe", 33 + 20/60, 44.5, "occidente_habitato", 44.4949, 11.3426, "Alfonso X, Tabulae Astronomicae (Venice: Ratdolt 1483, f. 93r)", ["Bononia"], "", SACROBOSCO_OBLIQUITY_DEG_JS),
  _mkCityJS("Venice", "Uenetie", "early_modern", "alfonsine_ratdolt_1483", "europe", 33.5, 45.0, "occidente_habitato", 45.4408, 12.3155, "Alfonso X, Tabulae Astronomicae (Venice: Ratdolt 1483, f. 93r)", ["Venetiae", "Venezia"], "", SACROBOSCO_OBLIQUITY_DEG_JS),
  _mkCityJS("Ferrara", "Ferraria", "early_modern", "alfonsine_ratdolt_1483", "europe", 33.5, 44.0, "occidente_habitato", 44.8381, 11.6198, "Alfonso X, Tabulae Astronomicae (Venice: Ratdolt 1483, f. 93r)", ["Ferraria"], "", SACROBOSCO_OBLIQUITY_DEG_JS),
  _mkCityJS("Florence", "Florentia", "early_modern", "alfonsine_ratdolt_1483", "europe", 33 + 50/60, 43 + 10/60, "occidente_habitato", 43.7696, 11.2558, "Alfonso X, Tabulae Astronomicae (Venice: Ratdolt 1483, f. 93v)", ["Florentia", "Firenze"], "", SACROBOSCO_OBLIQUITY_DEG_JS),
  _mkCityJS("Vienna", "Vienna Pannonie", "early_modern", "alfonsine_ratdolt_1483", "europe", 34 + 5/60, 48.0, "occidente_habitato", 48.2082, 16.3738, "Alfonso X, Tabulae Astronomicae (Venice: Ratdolt 1483, f. 93v)", ["Vindobona", "Wien"], "", SACROBOSCO_OBLIQUITY_DEG_JS),
  _mkCityJS("Cracow", "Cracouia", "early_modern", "alfonsine_ratdolt_1483", "europe", 44 + 20/60, 50.0, "occidente_habitato", 50.0647, 19.9450, "Alfonso X, Tabulae Astronomicae (Venice: Ratdolt 1483, f. 93v)", ["Krakow", "Kraków", "Cracovia"], "", SACROBOSCO_OBLIQUITY_DEG_JS),
  _mkCityJS("Tübingen", "Tubinga", "early_modern", "prutenic_early_modern", "europe", 29.5, 48 + 32/60, "occidente_habitato", 48.5216, 9.0576, "Johannes Stöffler, Almanach Nova (1499) & Michael Maestlin", ["Tubingen", "Tubinga"], "", SACROBOSCO_OBLIQUITY_DEG_JS),
  _mkCityJS("Wittenberg", "Witteberga", "early_modern", "prutenic_early_modern", "europe", 31.0, 51 + 54/60, "occidente_habitato", 51.8661, 12.6497, "Erasmus Reinhold, Prutenicae Tabulae (Tübingen 1551)", ["Witteberga", "Lutherstadt Wittenberg"], "", SACROBOSCO_OBLIQUITY_DEG_JS),
  _mkCityJS("Uraniborg", "Uraniburgum (Hven)", "early_modern", "prutenic_early_modern", "europe", 36.75, 55 + 54/60 + 30/3600, "canary_ferro", 55.9078, 12.6967, "Tycho Brahe, Progymnasmata (1602); Rudolphine Tables (1627)", ["Hven", "Ven", "Uraniburgum"], "", 23.525),
];

const _CITY_LOOKUP_JS = {};
NOTEWORTHY_CITIES_JS.forEach(c => {
  _CITY_LOOKUP_JS[c.name.toLowerCase()] = c;
  _CITY_LOOKUP_JS[c.historical_name.toLowerCase()] = c;
  (c.aliases || []).forEach(a => { _CITY_LOOKUP_JS[a.toLowerCase()] = c; });
});

function getCityJS(city) {
  if (city && typeof city === "object" && city.name) return city;
  const key = String(city ?? "").trim().toLowerCase();
  if (key in _CITY_LOOKUP_JS) return _CITY_LOOKUP_JS[key];
  throw new Error(`Unknown city "${city}"; available: ${NOTEWORTHY_CITIES_JS.length} curated cities.`);
}

function cityMeridianOffsetJS(cityA, cityB, mode = "historical") {
  if (mode !== "historical" && mode !== "modern") throw new Error(`mode must be 'historical' or 'modern', got "${mode}"`);
  const recA = getCityJS(cityA), recB = getCityJS(cityB);
  const lonA = mode === "modern" ? recA.modern_lon_deg : recA.historical_lon_deg;
  const lonB = mode === "modern" ? recB.modern_lon_deg : recB.historical_lon_deg;
  const pmA = mode === "modern" ? "iers_greenwich" : recA.prime_meridian;
  const pmB = mode === "modern" ? "iers_greenwich" : recB.prime_meridian;
  const samePm = pmA === pmB;
  const deltaLon = lonB - lonA;
  const hms = formatTimeOffsetJS(deltaLon);
  const dir = deltaLon >= 0.0 ? "east" : "west";
  const note = samePm
    ? `${recB.name} is ${Math.abs(deltaLon).toFixed(2)}° ${dir} of ${recA.name} (${hms} noon shift; shared prime meridian '${pmA}').`
    : `Warning: different historical prime meridians ('${pmA}' vs '${pmB}'); raw difference ${deltaLon >= 0 ? "+" : ""}${deltaLon.toFixed(2)}° (${hms}) should be adjusted for the origin offset.`;
  return {
    city_a: recA.name, city_b: recB.name, mode, lon_a_deg: lonA, lon_b_deg: lonB,
    delta_lon_deg: deltaLon, delta_hours: deltaLon / 15.0, time_offset_hms: hms,
    same_prime_meridian: samePm, prime_meridian_a: pmA, prime_meridian_b: pmB, note,
  };
}

function analyzePtolemaicLongitudeStretchJS(anchor = "Alexandria", includeIndia = false) {
  const anchorRec = getCityJS(anchor);
  const pool = NOTEWORTHY_CITIES_JS.filter(c => c.tradition === "ptolemy_handy_tables" && (includeIndia || c.region !== "india"));
  if (pool.length < 3) throw new Error("Need at least 3 cities for regression.");
  const xs = pool.map(c => c.modern_lon_deg - anchorRec.modern_lon_deg);
  const ys = pool.map(c => c.historical_lon_deg - anchorRec.historical_lon_deg);
  const n = pool.length;
  const meanX = xs.reduce((a, b) => a + b, 0) / n;
  const meanY = ys.reduce((a, b) => a + b, 0) / n;
  let sxx = 0, sxy = 0, syy = 0, sumX2 = 0, sumXY = 0;
  for (let i = 0; i < n; i++) {
    const dx = xs[i] - meanX, dy = ys[i] - meanY;
    sxx += dx * dx; sxy += dx * dy; syy += dy * dy;
    sumX2 += xs[i] * xs[i]; sumXY += xs[i] * ys[i];
  }
  const slope = sxy / sxx;
  const intercept = meanY - slope * meanX;
  const rSquared = syy > 0.0 ? (sxy * sxy) / (sxx * syy) : 1.0;
  const anchoredSlope = sumX2 > 0.0 ? sumXY / sumX2 : slope;
  let sqErr = 0;
  const residuals = pool.map((c, i) => {
    const pred = slope * xs[i] + intercept;
    const res = ys[i] - pred;
    sqErr += res * res;
    return {
      city: c.name, modern_delta_lon_deg: xs[i], ptolemaic_delta_lon_deg: ys[i],
      predicted_ptolemaic_delta_deg: pred, residual_deg: res,
      local_stretch_ratio: Math.abs(xs[i]) >= 1.0 ? ys[i] / xs[i] : null,
    };
  });
  const rms = Math.sqrt(sqErr / n);
  return {
    anchor: anchorRec.name, n_cities: n, slope, intercept_deg: intercept,
    anchored_slope: anchoredSlope, r_squared: rSquared, rms_residual_deg: rms, residuals,
    note: `Ptolemaic longitude stretch anchored at ${anchorRec.name} over ${n} Handy Tables cities: OLS slope = ${slope.toFixed(4)}x (origin-anchored ${anchoredSlope.toFixed(4)}x), R² = ${rSquared.toFixed(5)}, RMS residual = ${rms.toFixed(2)}°.`,
  };
}

function analemmaAnglesJS(hourAngleDeg, decDeg, latDeg) {
  if (!(decDeg >= -90.0 && decDeg <= 90.0)) throw new Error(`dec_deg must lie in [-90, 90], got ${decDeg}`);
  if (!(latDeg >= -90.0 && latDeg <= 90.0)) throw new Error(`lat_deg must lie in [-90, 90], got ${latDeg}`);
  const hR = rad(hourAngleDeg), dR = rad(decDeg), pR = rad(latDeg);
  let uZ = Math.sin(pR) * Math.sin(dR) + Math.cos(pR) * Math.cos(dR) * Math.cos(hR);
  let uS = Math.sin(pR) * Math.cos(dR) * Math.cos(hR) - Math.cos(pR) * Math.sin(dR);
  let uE = -Math.cos(dR) * Math.sin(hR);
  const nm = Math.hypot(uS, uE, uZ);
  uS /= nm; uE /= nm; uZ /= nm;
  const alt = deg(Math.asin(_sphClampJS(uZ, -1.0, 1.0)));
  const az = norm360(deg(Math.atan2(uE, -uS)));
  const aS = Math.abs(uS), aE = Math.abs(uE);
  const ze = deg(Math.acos(_sphClampJS(aE, 0.0, 1.0))), ah = deg(Math.atan2(uZ, aS));
  const za = deg(Math.acos(_sphClampJS(aS, 0.0, 1.0))), gk = deg(Math.atan2(aE, uZ));
  const zg = deg(Math.acos(_sphClampJS(uZ, -1.0, 1.0))), el = deg(Math.atan2(aS, aE));
  const antiskios = deg(Math.atan2(aE, aS));
  const dcos = Math.cos(rad(ze)) ** 2 + Math.cos(rad(za)) ** 2 + Math.cos(rad(zg)) ** 2;
  const tanProd = (aS > 1e-12 && aE > 1e-12 && Math.abs(uZ) > 1e-12) ? Math.tan(rad(ah)) * Math.tan(rad(gk)) * Math.tan(rad(el)) : null;
  return {
    hour_angle_deg: hourAngleDeg, dec_deg: decDeg, lat_deg: latDeg,
    altitude_deg: alt, zenith_distance_deg: 90.0 - alt, azimuth_deg: az,
    u_south: uS, u_east: uE, u_zenith: uZ,
    hectemoros_deg: ah, hectemoros_ray_arc_deg: ze,
    horarius_deg: za, horarius_plane_deg: gk,
    descensivus_deg: zg, descensivus_plane_deg: el,
    ancient_descensivus_deg: alt, antiskios_deg: antiskios,
    direction_cosine_sum: dcos, tangent_product: tanProd,
  };
}

/* ==========================================================================
   v1.1 BABYLONIAN ZODIAC: SYSTEM A/B, ANAPHORA RISING TIMES & DODEKATEMORIA
   (mirrors sidera.babylonian)
   ========================================================================== */

function isRegularSexagesimalJS(n) {
  if (!Number.isInteger(n) || n <= 0) return false;
  let rem = n;
  for (const p of [2, 3, 5]) { while (rem % p === 0) rem /= p; }
  return rem === 1;
}

const SYSTEM_A_MODELS_JS = {
  solar_column_b: {
    key: "solar_column_b", name: "Babylonian Solar System A (Column B)", body: "Sun",
    period_fraction: "2783/225", period_sexag: "12;22,8",
    zones: [
      { start_deg: 163, end_deg: 357, rate_deg: 30, label: "Fast arc (Vir 13 to Psc 27, 194°)" },
      { start_deg: 357, end_deg: 163, rate_deg: s60JS(28, 7, 30), label: "Slow arc (Psc 27 to Vir 13, 166°)" },
    ],
  },
  jupiter_2zone: {
    key: "jupiter_2zone", name: "Babylonian Jupiter System A (2-Zone)", body: "Jupiter",
    period_fraction: "391/36", period_sexag: "10;51,40",
    zones: [
      { start_deg: 85, end_deg: 240, rate_deg: 30, label: "Slow arc (Gem 25 to Sgr 0, 155°)" },
      { start_deg: 240, end_deg: 85, rate_deg: 36, label: "Fast arc (Sgr 0 to Gem 25, 205°)" },
    ],
  },
  saturn_2zone: {
    key: "saturn_2zone", name: "Babylonian Saturn System A (2-Zone)", body: "Saturn",
    period_fraction: "256/9", period_sexag: "28;26,40",
    zones: [
      { start_deg: 130, end_deg: 330, rate_deg: s60JS(11, 43, 7, 30), label: "Slow arc (Leo 10 to Psc 0, 200°)" },
      { start_deg: 330, end_deg: 130, rate_deg: s60JS(14, 3, 45), label: "Fast arc (Psc 0 to Leo 10, 160°)" },
    ],
  },
  mars_6zone: {
    key: "mars_6zone", name: "Babylonian Mars System A (6-Zone)", body: "Mars",
    period_fraction: "133/18", period_sexag: "7;23,20",
    zones: [
      { start_deg: 270, end_deg: 330, rate_deg: 90, label: "Cap + Aqr (60°)" },
      { start_deg: 330, end_deg: 30, rate_deg: 67.5, label: "Psc + Ari (60°)" },
      { start_deg: 30, end_deg: 90, rate_deg: 45, label: "Tau + Gem (60°)" },
      { start_deg: 90, end_deg: 150, rate_deg: 30, label: "Cnc + Leo (60°)" },
      { start_deg: 150, end_deg: 210, rate_deg: 40, label: "Vir + Lib (60°)" },
      { start_deg: 210, end_deg: 270, rate_deg: 60, label: "Sco + Sgr (60°)" },
    ],
  },
};

const ZIGZAG_SPECS_JS = {
  solar_b_velocity: {
    key: "solar_b_velocity", name: "Babylonian Solar System B (Column A, Monthly Velocity)", unit: "°/synodic month",
    m: s60JS(28, 10, 39, 40), M: s60JS(30, 1, 59), d: s60JS(0, 18), period_fraction: "10019/810",
  },
  lunar_b_velocity: {
    key: "lunar_b_velocity", name: "Babylonian Lunar System B (Column F, Daily Velocity)", unit: "°/day",
    m: s60JS(11, 5, 5), M: s60JS(15, 16, 5), d: s60JS(0, 36), period_fraction: "251/18",
  },
  lunar_a_velocity: {
    key: "lunar_a_velocity", name: "Babylonian Lunar System A (Column F, Daily Velocity)", unit: "°/day",
    m: s60JS(11, 4, 5, 9, 22, 30), M: s60JS(15, 56, 54, 50, 37, 30), d: s60JS(0, 42), period_fraction: "6247/448",
  },
  babylon_daylight_schematic: {
    key: "babylon_daylight_schematic", name: "Babylonian Daylight Length Zigzag (3:2 Schematic Year)", unit: "UŠ",
    m: 144.0, M: 216.0, d: 12.0, period_fraction: "12/1",
  },
};

function _zoneSpanJS(z) {
  const d = norm360(z.end_deg - z.start_deg);
  return d === 0 ? 360.0 : d;
}

function _zoneContainsJS(z, lon) {
  const off = norm360(lon - z.start_deg);
  return off < _zoneSpanJS(z) - 1e-12;
}

function systemAPeriodJS(zones) {
  const list = typeof zones === "string" ? SYSTEM_A_MODELS_JS[zones].zones : zones;
  return list.reduce((acc, z) => acc + _zoneSpanJS(z) / z.rate_deg, 0.0);
}

function systemAStepAdvanceJS(lonDeg, zones, steps = 1) {
  const chain = typeof zones === "string" ? SYSTEM_A_MODELS_JS[zones].zones : zones;
  let cur = norm360(lonDeg);
  if (steps === 0) return cur;
  const n = chain.length, dir = steps > 0 ? 1 : -1, count = Math.abs(steps);
  const locate = l => {
    for (let i = 0; i < n; i++) if (_zoneContainsJS(chain[i], l)) return i;
    return 0;
  };
  for (let s = 0; s < count; s++) {
    let tRem = 1.0;
    let idx = locate(cur);
    if (dir > 0) {
      while (tRem > 1e-13) {
        const z = chain[idx];
        const remArc = _zoneSpanJS(z) - norm360(cur - z.start_deg);
        const dtZone = remArc / z.rate_deg;
        if (tRem < dtZone - 1e-13) { cur = norm360(cur + tRem * z.rate_deg); tRem = 0.0; }
        else if (Math.abs(tRem - dtZone) <= 1e-13) { cur = norm360(z.end_deg); tRem = 0.0; }
        else { tRem -= dtZone; cur = norm360(z.end_deg); idx = (idx + 1) % n; }
      }
    } else {
      while (tRem > 1e-13) {
        let z = chain[idx];
        let remArc = norm360(cur - z.start_deg);
        if (remArc <= 1e-13) { idx = (idx - 1 + n) % n; z = chain[idx]; remArc = _zoneSpanJS(z); }
        const dtZone = remArc / z.rate_deg;
        if (tRem <= dtZone + 1e-13) { cur = norm360(cur - tRem * z.rate_deg); tRem = 0.0; }
        else { tRem -= dtZone; cur = norm360(z.start_deg); idx = (idx - 1 + n) % n; }
      }
    }
  }
  return cur;
}

function systemASeriesJS(lon0, zones, nSteps) {
  if (!Number.isInteger(nSteps) || nSteps < 0) throw new Error(`nSteps must be a non-negative integer, got ${nSteps}`);
  const chain = typeof zones === "string" ? SYSTEM_A_MODELS_JS[zones].zones : zones;
  let cur = norm360(lon0);
  const out = [cur];
  for (let i = 0; i < nSteps; i++) { cur = systemAStepAdvanceJS(cur, chain, 1); out.push(cur); }
  return out;
}

function _buildRisingSchemeJS(key, name, system, longestDayHours, referenceLatDeg, ratioLabel) {
  if (!(longestDayHours > 12.0 && longestDayHours < 24.0)) throw new Error(`longest_day_hours must lie strictly between 12 and 24, got ${longestDayHours}`);
  const MUs = longestDayHours * 15.0, mUs = 360.0 - MUs;
  const sys = String(system || "system_a").toLowerCase();
  let d, half, doubleStep, sysTag;
  if (sys === "system_a" || sys === "a") {
    d = (MUs - mUs) / 18.0;
    const a1 = 30.0 - 2.5 * d;
    half = Array.from({ length: 6 }, (_, i) => a1 + i * d);
    doubleStep = d; sysTag = "system_a";
  } else if (sys === "system_b" || sys === "b") {
    d = (MUs - mUs) / 24.0;
    const a1 = 30.0 - 3.0 * d;
    half = [a1, a1 + d, a1 + 2 * d, a1 + 4 * d, a1 + 5 * d, a1 + 6 * d];
    doubleStep = 2.0 * d; sysTag = "system_b";
  } else {
    throw new Error(`Unknown rising-time system "${system}".`);
  }
  const times = half.concat([...half].reverse());
  return {
    key, name, system: sysTag, ratio_label: ratioLabel || `${fnum(MUs / mUs, 3)}:1`,
    longest_day_us: MUs, shortest_day_us: mUs, longest_day_hours: longestDayHours, shortest_day_hours: 24.0 - longestDayHours,
    step_us: d, double_step_us: doubleStep, sign_times_us: times, total_us: times.reduce((a, b) => a + b, 0.0),
    reference_lat_deg: referenceLatDeg,
  };
}

const BABYLONIAN_RISING_SCHEMES_JS = {
  babylon_system_a: _buildRisingSchemeJS("babylon_system_a", "Babylon System A (3:2, Constant Step 4 UŠ)", "system_a", 14.4, 32.54, "3:2"),
  babylon_system_b: _buildRisingSchemeJS("babylon_system_b", "Babylon System B (3:2, Double-Step 6 UŠ at Solstices)", "system_b", 14.4, 32.54, "3:2"),
  alexandria_system_a: _buildRisingSchemeJS("alexandria_system_a", "Alexandria Clime 3 System A (7:5, M = 14h, Step 3;20 UŠ)", "system_a", 14.0, 31.20, "7:5"),
  alexandria_system_b: _buildRisingSchemeJS("alexandria_system_b", "Alexandria Clime 3 System B (7:5, M = 14h, Step 2;30 UŠ)", "system_b", 14.0, 31.20, "7:5"),
  rome_system_a: _buildRisingSchemeJS("rome_system_a", "Clime 5 / Rome System A (5:3, M = 15h, Step 5 UŠ)", "system_a", 15.0, 41.90, "5:3"),
};

function babylonianRisingTimesJS(scheme = "babylon_system_a", longestDayHours = null, system = "system_a", referenceLatDeg = 32.54) {
  if (longestDayHours !== null && longestDayHours !== undefined) {
    return _buildRisingSchemeJS(`custom_${system}_${longestDayHours}h`, `Custom ${system} (${longestDayHours}h)`, system, longestDayHours, referenceLatDeg);
  }
  const key = String(scheme || "babylon_system_a").trim().toLowerCase();
  if (!(key in BABYLONIAN_RISING_SCHEMES_JS)) throw new Error(`Unknown rising-time scheme "${scheme}".`);
  return BABYLONIAN_RISING_SCHEMES_JS[key];
}

function _anaphOaUsJS(sch, lonDeg) {
  const l = norm360(lonDeg), sIdx = Math.floor(l / 30.0), degIn = l - 30.0 * sIdx;
  let cum = 0.0;
  for (let i = 0; i < sIdx; i++) cum += sch.sign_times_us[i];
  return cum + sch.sign_times_us[sIdx] * degIn / 30.0;
}

function _anaphLonFromOaUsJS(sch, oaUs) {
  const target = norm360(oaUs);
  let cum = 0.0;
  for (let i = 0; i < 12; i++) {
    const span = sch.sign_times_us[i];
    if (target < cum + span - 1e-12) return 30.0 * i + (target - cum) * 30.0 / span;
    cum += span;
  }
  return 0.0;
}

function ascendantFromAnaphoraJS(sunLonDeg, timeSinceSunriseHours, scheme = "babylon_system_a", seasonalHours = false, latDeg = null, epsDeg = 23.855556) {
  const sch = typeof scheme === "string" ? babylonianRisingTimesJS(scheme) : scheme;
  const sun = norm360(sunLonDeg);
  const sunOa = _anaphOaUsJS(sch, sun);
  const daylightUs = norm360(_anaphOaUsJS(sch, sun + 180.0) - sunOa);
  const elapsedUs = seasonalHours ? timeSinceSunriseHours * (daylightUs / 12.0) : timeSinceSunriseHours * 15.0;
  const ascOa = norm360(sunOa + elapsedUs);
  const ascDeg = _anaphLonFromOaUsJS(sch, ascOa);
  const phi = (latDeg === null || latDeg === undefined) ? sch.reference_lat_deg : latDeg;
  const sphOaSun = oaOf(sun, phi, epsDeg);
  const sphElapsed = seasonalHours
    ? timeSinceSunriseHours * (norm360(oaOf(sun + 180.0, phi, epsDeg) - sphOaSun) / 12.0)
    : timeSinceSunriseHours * 15.0;
  const sphAsc = ascFromOa(norm360(sphOaSun + sphElapsed), phi, epsDeg);
  return {
    scheme_key: sch.key, sun_lon_deg: sun, time_since_sunrise_hours: timeSinceSunriseHours,
    seasonal_hours: !!seasonalHours, elapsed_us: elapsedUs, sun_oa_us: sunOa, asc_oa_us: ascOa,
    asc_lon_deg: ascDeg, asc_formatted: fmtLon(ascDeg),
    spherical_lat_deg: phi, spherical_eps_deg: epsDeg, spherical_asc_deg: sphAsc,
    spherical_asc_formatted: fmtLon(sphAsc), residual_deg: signedDiff(ascDeg, sphAsc),
  };
}

function compareAnaphoraToSphericalJS(scheme = "babylon_system_a", latDeg = null, epsDeg = 23.855556) {
  const sch = typeof scheme === "string" ? babylonianRisingTimesJS(scheme) : scheme;
  const phi = (latDeg === null || latDeg === undefined) ? sch.reference_lat_deg : latDeg;
  const oas = Array.from({ length: 12 }, (_, i) => oaOf(30.0 * i, phi, epsDeg));
  let sqSum = 0.0, maxAbs = 0.0;
  const signs = Array.from({ length: 12 }, (_, i) => {
    const sph = norm360(oas[(i + 1) % 12] - oas[i]);
    const lin = sch.sign_times_us[i];
    const res = lin - sph;
    sqSum += res * res; maxAbs = Math.max(maxAbs, Math.abs(res));
    return { sign: SIGNS[i], anaphora_us: lin, spherical_us: sph, residual_us: res };
  });
  return { scheme_key: sch.key, lat_deg: phi, eps_deg: epsDeg, max_abs_residual_us: maxAbs, rms_residual_us: Math.sqrt(sqSum / 12.0), signs };
}

function dodekatemoria12JS(lonDeg) {
  const l = norm360(lonDeg), sIdx = Math.floor(l / 30.0), degIn = l - 30.0 * sIdx;
  return norm360(30.0 * sIdx + 12.0 * degIn);
}

function dodekatemoria13JS(lonDeg) {
  const l = norm360(lonDeg), sIdx = Math.floor(l / 30.0), degIn = l - 30.0 * sIdx;
  return norm360(l + 12.0 * degIn);
}

function identifyDodekatemoriaSchemeJS(baseLonDeg, targetLonDeg, orbDeg = 2.0) {
  if (!(orbDeg >= 0.0)) throw new Error(`orb_deg must be >= 0, got ${orbDeg}`);
  const base = norm360(baseLonDeg), targ = norm360(targetLonDeg);
  const sIdx = Math.floor(base / 30.0), degIn = base - 30.0 * sIdx;
  const p12 = dodekatemoria12JS(base), p13 = dodekatemoria13JS(base);
  const r12 = signedDiff(targ, p12), r13 = signedDiff(targ, p13);
  const sep = Math.abs(signedDiff(p13, p12));
  const hit12 = Math.abs(r12) <= orbDeg + 1e-9, hit13 = Math.abs(r13) <= orbDeg + 1e-9;
  const ambigZone = sep <= 2.0 * orbDeg + 1e-9;
  let verdict, note;
  if (hit12 && hit13) {
    verdict = "ambiguous";
    note = `Both ×12 (${fsgn(r12, 2)}°) and ×13 (${fsgn(r13, 2)}°) match within ${fnum(orbDeg, 2)}°; separation at ${fnum(degIn, 2)}° of sign is only ${fnum(sep, 2)}°.`;
  } else if (hit12) {
    verdict = "x12";
    note = `Matches Hellenistic ×12 rule (residual ${fsgn(r12, 2)}° vs ×13 ${fsgn(r13, 2)}°; separation ${fnum(sep, 2)}°).`;
  } else if (hit13) {
    verdict = "x13";
    note = `Matches Babylonian/Kalendartext ×13 rule (residual ${fsgn(r13, 2)}° vs ×12 ${fsgn(r12, 2)}°; separation ${fnum(sep, 2)}°).`;
  } else {
    verdict = "neither";
    note = `Neither ×12 (${fsgn(r12, 2)}°) nor ×13 (${fsgn(r13, 2)}°) fits within ${fnum(orbDeg, 2)}° orb.`;
  }
  return {
    base_lon_deg: base, target_lon_deg: targ, deg_in_sign: degIn,
    pred_12_deg: p12, pred_13_deg: p13, residual_12_deg: r12, residual_13_deg: r13,
    scheme_separation_deg: sep, orb_deg: orbDeg, verdict, ambiguous_zone: ambigZone || (hit12 && hit13), note,
  };
}

function cubitsFingersToDegJS(cubits, fingers = 0, cubitDeg = 2.0) {
  if (!(cubitDeg > 0.0)) throw new Error(`cubit_deg must be > 0, got ${cubitDeg}`);
  return (cubits + fingers / 24.0) * cubitDeg;
}

/* ==========================================================================
   v1.2 STEREOGRAPHIC PLANISPHERIC ASTROLABE & MERCATOR CARTOGRAPHY
   (mirrors sidera.mercator)
   ========================================================================== */

function _circleThroughThreePointsJS(p1, p2, p3) {
  const [x1, y1] = p1, [x2, y2] = p2, [x3, y3] = p3;
  const det = 2.0 * (x1 * (y2 - y3) + x2 * (y3 - y1) + x3 * (y1 - y2));
  if (Math.abs(det) < 1e-11) return { is_line: true, center_x: null, center_y: null, radius: null };
  const s1 = x1 * x1 + y1 * y1, s2 = x2 * x2 + y2 * y2, s3 = x3 * x3 + y3 * y3;
  const ux = (s1 * (y2 - y3) + s2 * (y3 - y1) + s3 * (y1 - y2)) / det;
  const uy = (s1 * (x3 - x2) + s2 * (x1 - x3) + s3 * (x2 - x1)) / det;
  return { is_line: false, center_x: ux, center_y: uy, radius: Math.hypot(x1 - ux, y1 - uy) };
}

function astrolabeParallelRadiiJS(equatorRadius = 100.0, obliquityDeg = 23.5) {
  if (!(equatorRadius > 0)) throw new Error(`equator_radius must be > 0, got ${equatorRadius}`);
  if (!(obliquityDeg > 0 && obliquityDeg < 90)) throw new Error(`obliquity_deg must lie in (0, 90), got ${obliquityDeg}`);
  const rCancer = equatorRadius * Math.tan(rad(90.0 - obliquityDeg) / 2.0);
  const rEquator = equatorRadius;
  const rCapricorn = equatorRadius * Math.tan(rad(90.0 + obliquityDeg) / 2.0);
  const prod = rCancer * rCapricorn;
  const residual = Math.abs(prod - rEquator * rEquator);
  return {
    equator_radius: rEquator, obliquity_deg: obliquityDeg,
    r_cancer: rCancer, r_equator: rEquator, r_capricorn: rCapricorn,
    geometric_mean_product: prod, geometric_mean_residual: residual, product_identity_err: residual,
  };
}

function astrolabeEclipticCircleJS(equatorRadius = 100.0, obliquityDeg = 23.5) {
  const p = astrolabeParallelRadiiJS(equatorRadius, obliquityDeg);
  const yc = 0.5 * (p.r_capricorn - p.r_cancer);
  return {
    equator_radius: p.r_equator, obliquity_deg: p.obliquity_deg,
    center_x: 0.0, center_y: yc, center_offset_y: yc,
    radius: 0.5 * (p.r_capricorn + p.r_cancer),
    r_cancer: p.r_cancer, r_equator: p.r_equator, r_capricorn: p.r_capricorn,
  };
}

function astrolabeAlmucantarCircleJS(altDeg, latDeg, equatorRadius = 100.0) {
  if (!(equatorRadius > 0)) throw new Error(`equator_radius must be > 0, got ${equatorRadius}`);
  if (!(latDeg > -90 && latDeg <= 90)) throw new Error(`lat_deg must lie in (-90, 90], got ${latDeg}`);
  if (!(altDeg >= -90 && altDeg <= 90)) throw new Error(`alt_deg must lie in [-90, 90], got ${altDeg}`);
  const phi = rad(latDeg), h = rad(altDeg);
  const zenithY = equatorRadius * Math.tan(rad(90.0 - latDeg) / 2.0);
  const northY = equatorRadius * Math.tan(rad(altDeg - latDeg) / 2.0);
  const denom = Math.sin(phi) + Math.sin(h);
  if (Math.abs(denom) < 1e-12) {
    return {
      alt_deg: altDeg, lat_deg: latDeg, equator_radius: equatorRadius,
      is_line: true, center_x: 0.0, center_y: null, radius: null,
      line_y: northY, zenith_y: zenithY, south_meridian_y: null, north_meridian_y: northY,
    };
  }
  return {
    alt_deg: altDeg, lat_deg: latDeg, equator_radius: equatorRadius,
    is_line: false, center_x: 0.0,
    center_y: equatorRadius * Math.cos(phi) / denom,
    radius: equatorRadius * Math.cos(h) / Math.abs(denom),
    line_y: null, zenith_y: zenithY,
    south_meridian_y: equatorRadius / Math.tan(rad(latDeg + altDeg) / 2.0),
    north_meridian_y: northY,
  };
}

function astrolabeAzimuthCircleJS(azDeg, latDeg, equatorRadius = 100.0) {
  if (!(equatorRadius > 0)) throw new Error(`equator_radius must be > 0, got ${equatorRadius}`);
  if (!(latDeg > -90 && latDeg <= 90)) throw new Error(`lat_deg must lie in (-90, 90], got ${latDeg}`);
  const a = norm360(azDeg), phi = rad(latDeg), cosPhi = Math.cos(phi);
  const yZenith = equatorRadius * Math.tan(rad(90.0 - latDeg) / 2.0);
  if (cosPhi < 1e-12) {
    return {
      az_deg: a, lat_deg: latDeg, equator_radius: equatorRadius,
      is_line: true, center_x: null, center_y: null, radius: null, zenith_y: 0.0, nadir_y: null,
    };
  }
  const yNadir = -equatorRadius / Math.tan(rad(90.0 - latDeg) / 2.0);
  const yCenterLine = -equatorRadius * Math.tan(phi);
  const sinA = Math.sin(rad(a));
  if (Math.abs(sinA) < 1e-12) {
    return {
      az_deg: a, lat_deg: latDeg, equator_radius: equatorRadius,
      is_line: true, center_x: null, center_y: yCenterLine, radius: null, zenith_y: yZenith, nadir_y: yNadir,
    };
  }
  const halfZN = equatorRadius / cosPhi;
  return {
    az_deg: a, lat_deg: latDeg, equator_radius: equatorRadius,
    is_line: false,
    center_x: halfZN * (Math.cos(rad(a)) / sinA),
    center_y: yCenterLine,
    radius: Math.abs(halfZN / sinA),
    zenith_y: yZenith, nadir_y: yNadir,
  };
}

function _nocturnalHourAngleJS(hourIndex, decDeg, latDeg) {
  const x = Math.tan(rad(latDeg)) * Math.tan(rad(decDeg));
  if (Math.abs(x) >= 1.0) throw new Error(`Latitude ${latDeg}° is inside polar circle for dec ${decDeg}°.`);
  const semiNoc = deg(Math.acos(x));
  return 180.0 + ((hourIndex - 6.0) / 6.0) * semiNoc;
}

function astrolabeUnequalHourCircleJS(hourIndex, latDeg = 36.0, equatorRadius = 100.0, obliquityDeg = 23.5) {
  if (!Number.isInteger(hourIndex) || hourIndex < 1 || hourIndex > 11) {
    throw new Error(`hour_index must be an integer in 1..11, got ${hourIndex}`);
  }
  if (!(equatorRadius > 0)) throw new Error(`equator_radius must be > 0, got ${equatorRadius}`);
  if (!(obliquityDeg > 0 && obliquityDeg < 90)) throw new Error(`obliquity_deg must lie in (0, 90), got ${obliquityDeg}`);
  if (Math.abs(latDeg) >= 90.0 - obliquityDeg - 1e-9) {
    throw new Error(`Unequal hour curves require |lat_deg| < 90° - ε (got ${latDeg}°).`);
  }
  const pt = d => {
    const r = equatorRadius * Math.tan(rad(90.0 - d) / 2.0);
    const hRad = rad(_nocturnalHourAngleJS(hourIndex, d, latDeg));
    return [r * Math.sin(hRad), r * Math.cos(hRad)];
  };
  const pCan = pt(obliquityDeg), pEq = pt(0.0), pCap = pt(-obliquityDeg);
  if (hourIndex === 6 || Math.abs(latDeg) < 1e-12) {
    return {
      hour_index: hourIndex, lat_deg: latDeg, equator_radius: equatorRadius, obliquity_deg: obliquityDeg,
      is_line: true, center_x: null, center_y: null, radius: null,
      cancer_point: pCan, equator_point: pEq, capricorn_point: pCap,
      p_cancer: pCan, p_equator: pEq, p_capricorn: pCap,
      max_hour_angle_error_deg: 0.0, max_hour_angle_error_arcmin: 0.0, max_error_dec_deg: 0.0,
    };
  }
  const circ = _circleThroughThreePointsJS(pCan, pEq, pCap);
  const dCenter = Math.hypot(circ.center_x, circ.center_y);
  const angCenter = deg(Math.atan2(circ.center_x, circ.center_y));
  let maxErrDeg = 0.0, maxErrDec = 0.0;
  for (let i = 0; i <= 96; i++) {
    const dec = -obliquityDeg + (2.0 * obliquityDeg) * (i / 96.0);
    const r = equatorRadius * Math.tan(rad(90.0 - dec) / 2.0);
    const hTrue = _nocturnalHourAngleJS(hourIndex, dec, latDeg);
    const cVal = Math.max(-1.0, Math.min(1.0, (r * r + dCenter * dCenter - circ.radius * circ.radius) / (2.0 * r * dCenter)));
    const da = deg(Math.acos(cVal));
    const err = Math.min(Math.abs(signedDiff(norm360(angCenter + da), hTrue)), Math.abs(signedDiff(norm360(angCenter - da), hTrue)));
    if (err > maxErrDeg) { maxErrDeg = err; maxErrDec = dec; }
  }
  return {
    hour_index: hourIndex, lat_deg: latDeg, equator_radius: equatorRadius, obliquity_deg: obliquityDeg,
    is_line: false, center_x: circ.center_x, center_y: circ.center_y, radius: circ.radius,
    cancer_point: pCan, equator_point: pEq, capricorn_point: pCap,
    p_cancer: pCan, p_equator: pEq, p_capricorn: pCap,
    max_hour_angle_error_deg: maxErrDeg, max_hour_angle_error_arcmin: maxErrDeg * 60.0, max_error_dec_deg: maxErrDec,
  };
}

function astrolabeReteStarXyJS(raDeg, decDeg, equatorRadius = 100.0, lstDeg = 270.0, obliquityDeg = 23.5) {
  const r = equatorRadius * Math.tan(rad(90.0 - decDeg) / 2.0);
  const raN = norm360(raDeg), lstN = norm360(lstDeg), haDeg = norm360(lstN - raN);
  const haRad = rad(haDeg), rCap = equatorRadius * Math.tan(rad(90.0 + obliquityDeg) / 2.0);
  return {
    ra_deg: raN, dec_deg: decDeg, lst_deg: lstN, hour_angle_deg: haDeg, equator_radius: equatorRadius,
    x: r * Math.sin(haRad), y: r * Math.cos(haRad), r, inside_capricorn: r <= rCap + 1e-9,
  };
}

function mercatorIsometricLatJS(latDeg) {
  if (!(latDeg > -90.0 && latDeg < 90.0)) throw new Error(`lat_deg must lie strictly inside (-90, 90), got ${latDeg}`);
  const phi = rad(latDeg);
  const psiRad = Math.asinh(Math.tan(phi));
  const parts = psiRad * (10800.0 / Math.PI);
  return {
    lat_deg: latDeg, psi_rad: psiRad, psi_deg: deg(psiRad),
    meridional_parts: parts, meridional_parts_arcmin: parts, scale_factor: 1.0 / Math.cos(phi),
  };
}

function wrightMeridionalPartsJS(latDeg, stepArcmin = 1.0) {
  if (!(latDeg > -90.0 && latDeg < 90.0)) throw new Error(`lat_deg must lie strictly inside (-90, 90), got ${latDeg}`);
  if (!(stepArcmin > 0)) throw new Error(`step_arcmin must be positive, got ${stepArcmin}`);
  const sign = latDeg < 0 ? -1.0 : 1.0;
  const absLat = Math.abs(latDeg);
  const exact = mercatorIsometricLatJS(latDeg).meridional_parts_arcmin;
  if (absLat === 0.0) {
    return {
      lat_deg: 0.0, step_arcmin: stepArcmin, num_steps: 0, n_steps: 0,
      wright_parts_arcmin: 0.0, wright_parts: 0.0, exact_parts_arcmin: 0.0, exact_parts: 0.0,
      error_arcmin: 0.0, diff_parts: 0.0, trapezoidal_parts_arcmin: 0.0, trapezoidal_error_arcmin: 0.0,
    };
  }
  const totalMin = absLat * 60.0;
  const nFull = Math.floor(totalMin / stepArcmin + 1e-12);
  const rem = Math.max(0.0, totalMin - nFull * stepArcmin);
  const stepRad = rad(stepArcmin / 60.0);
  let runRight = 0.0, runTrap = 0.0, prevSec = 1.0;
  for (let k = 1; k <= nFull; k++) {
    const secK = 1.0 / Math.cos(k * stepRad);
    runRight += stepArcmin * secK;
    runTrap += 0.5 * stepArcmin * (prevSec + secK);
    prevSec = secK;
  }
  let numSteps = nFull;
  if (rem > 1e-11) {
    const secEnd = 1.0 / Math.cos(rad(absLat));
    runRight += rem * secEnd;
    runTrap += 0.5 * rem * (prevSec + secEnd);
    numSteps += 1;
  }
  const wSigned = sign * runRight, tSigned = sign * runTrap;
  const err = wSigned - exact, tErr = tSigned - exact;
  return {
    lat_deg: latDeg, step_arcmin: stepArcmin, num_steps: numSteps, n_steps: numSteps,
    wright_parts_arcmin: wSigned, wright_parts: wSigned,
    exact_parts_arcmin: exact, exact_parts: exact,
    error_arcmin: err, diff_parts: err,
    trapezoidal_parts_arcmin: tSigned, trapezoidal_error_arcmin: tErr,
  };
}

function loxodromeCourseJS(lat1, lon1, lat2, lon2, earthRadiusKm = 6371.0088) {
  if (!(lat1 > -90 && lat1 < 90) || !(lat2 > -90 && lat2 < 90)) {
    throw new Error("Loxodrome endpoints must lie strictly inside (-90°, 90°).");
  }
  if (!(earthRadiusKm > 0)) throw new Error(`earth_radius_km must be positive, got ${earthRadiusKm}`);
  const iso1 = mercatorIsometricLatJS(lat1), iso2 = mercatorIsometricLatJS(lat2);
  const dLatDeg = lat2 - lat1, dLonDeg = signedDiff(lon2, lon1);
  const dPhi = rad(dLatDeg), dLam = rad(dLonDeg), dPsi = iso2.psi_rad - iso1.psi_rad;
  let bearingDeg = 0.0, distanceKm = 0.0;
  if (Math.abs(dPhi) >= 1e-15 || Math.abs(dLam) >= 1e-15) {
    bearingDeg = norm360(deg(Math.atan2(dLam, dPsi)));
    const q = Math.abs(dPsi) > 1e-12 ? dPhi / dPsi : Math.cos(rad(lat1));
    distanceKm = earthRadiusKm * Math.hypot(dPhi, q * dLam);
  }
  const dMP = iso2.meridional_parts_arcmin - iso1.meridional_parts_arcmin;
  return {
    lat1_deg: lat1, lon1_deg: lon1, lat2_deg: lat2, lon2_deg: lon2, earth_radius_km: earthRadiusKm,
    bearing_deg: bearingDeg, distance_km: distanceKm, distance_nm: distanceKm / 1.852,
    delta_lat_deg: dLatDeg, delta_lon_deg: dLonDeg, delta_psi_rad: dPsi,
    delta_meridional_parts: dMP, delta_meridional_parts_arcmin: dMP,
  };
}

function orthodromeCourseJS(lat1, lon1, lat2, lon2, earthRadiusKm = 6371.0088) {
  const p1 = rad(lat1), p2 = rad(lat2);
  const dPhi = p2 - p1, dLam = rad(signedDiff(lon2, lon1));
  const a = Math.sin(dPhi / 2.0) ** 2 + Math.cos(p1) * Math.cos(p2) * Math.sin(dLam / 2.0) ** 2;
  const sigma = 2.0 * Math.atan2(Math.sqrt(a), Math.sqrt(Math.max(0.0, 1.0 - a)));
  const distanceKm = earthRadiusKm * sigma;
  const initBearing = sigma < 1e-15 ? 0.0 : norm360(deg(Math.atan2(
    Math.sin(dLam) * Math.cos(p2),
    Math.cos(p1) * Math.sin(p2) - Math.sin(p1) * Math.cos(p2) * Math.cos(dLam),
  )));
  const revBearing = sigma < 1e-15 ? 0.0 : norm360(deg(Math.atan2(
    Math.sin(-dLam) * Math.cos(p1),
    Math.cos(p2) * Math.sin(p1) - Math.sin(p2) * Math.cos(p1) * Math.cos(dLam),
  )));
  const finalBearing = sigma < 1e-15 ? 0.0 : norm360(revBearing + 180.0);
  const rhumb = (Math.abs(lat1) < 89.999 && Math.abs(lat2) < 89.999)
    ? loxodromeCourseJS(lat1, lon1, lat2, lon2, earthRadiusKm) : null;
  const excessKm = rhumb ? rhumb.distance_km - distanceKm : 0.0;
  return {
    lat1_deg: lat1, lon1_deg: lon1, lat2_deg: lat2, lon2_deg: lon2, earth_radius_km: earthRadiusKm,
    initial_bearing_deg: initBearing, final_bearing_deg: finalBearing,
    bearing_change_deg: signedDiff(finalBearing, initBearing),
    central_angle_deg: deg(sigma), distance_km: distanceKm, distance_nm: distanceKm / 1.852,
    loxodrome_bearing_deg: rhumb ? rhumb.bearing_deg : null,
    loxodrome_distance_km: rhumb ? rhumb.distance_km : null,
    loxodrome_excess_km: excessKm, rhumb_excess_km: excessKm,
    rhumb_excess_pct: distanceKm > 0 ? (100.0 * excessKm / distanceKm) : 0.0,
  };
}

/* ==========================================================================
   v1.2 MAGINI (1607) DIES CRITICI, AL-KINDI 2^k DEGREES, JABIR MIZAN AL-HURUF
   & CLASSICAL MELOTHESIA (mirrors sidera.iatro)
   ========================================================================== */

const MEAN_LUNAR_RATE_DEG_PER_DAY_JS = 13.176358;
const GALEN_MEDICINAL_MONTH_DAYS_JS = 323.0 / 12.0;          // 26d 22h 00m (Magini 1607 ff. 32r-33r)
const GALEN_MEDICINAL_MONTH_26D22H30M_DAYS_JS = 1293.0 / 48.0; // 26d 22h 30m

const MAGINI_16_STATIONS_JS = [
  { index: 1,  arc_deg: 22.5,  kind: "intercident", latin: "Intercidens I (semi-octilis)", nominal_day: 1.7 },
  { index: 2,  arc_deg: 45.0,  kind: "indicative",  latin: "Semitetragonus I sinister (Indicativus I)", nominal_day: 3.5 },
  { index: 3,  arc_deg: 67.5,  kind: "intercident", latin: "Intercidens II (tri-semi-octilis)", nominal_day: 5.1 },
  { index: 4,  arc_deg: 90.0,  kind: "radical",     latin: "Tetragonus sinister (Decretorius I)", nominal_day: 7.0 },
  { index: 5,  arc_deg: 112.5, kind: "intercident", latin: "Intercidens III", nominal_day: 8.5 },
  { index: 6,  arc_deg: 135.0, kind: "indicative",  latin: "Semitetragonus II sinister (Indicativus II)", nominal_day: 10.5 },
  { index: 7,  arc_deg: 157.5, kind: "intercident", latin: "Intercidens IV", nominal_day: 12.0 },
  { index: 8,  arc_deg: 180.0, kind: "radical",     latin: "Diameter seu oppositus (Decretorius II)", nominal_day: 14.0 },
  { index: 9,  arc_deg: 202.5, kind: "intercident", latin: "Intercidens V", nominal_day: 15.4 },
  { index: 10, arc_deg: 225.0, kind: "indicative",  latin: "Semitetragonus I dexter (Indicativus III)", nominal_day: 17.5 },
  { index: 11, arc_deg: 247.5, kind: "intercident", latin: "Intercidens VI", nominal_day: 18.8 },
  { index: 12, arc_deg: 270.0, kind: "radical",     latin: "Tetragonus dexter (Decretorius III)", nominal_day: 20.5 },
  { index: 13, arc_deg: 292.5, kind: "intercident", latin: "Intercidens VII", nominal_day: 22.2 },
  { index: 14, arc_deg: 315.0, kind: "indicative",  latin: "Semitetragonus II dexter (Indicativus IV)", nominal_day: 24.0 },
  { index: 15, arc_deg: 337.5, kind: "intercident", latin: "Intercidens VIII", nominal_day: 25.6 },
  { index: 16, arc_deg: 360.0, kind: "radical",     latin: "Reditus ad Epocham (Decretorius IV)", nominal_day: 27.3 },
];

function _iatroAnomalyRegimeJS(speedDegPerDay) {
  if (speedDegPerDay >= 13.8) return "perigee_fast";
  if (speedDegPerDay <= 12.6) return "apogee_slow";
  return "mean";
}

function _solveUnwrappedLunarArcsJS(jdOnset, targetArcs, synodic = false) {
  const angleAt = t => {
    const m = moonApparentJS(t).lon;
    if (!synodic) return m;
    return norm360(m - sunApparentJS(t).lon);
  };
  let tPrev = jdOnset;
  const a0 = angleAt(jdOnset);
  let aPrev = a0, acc = 0.0;
  const stepDays = 0.25;
  const jds = [], residuals = [];
  for (const target of targetArcs) {
    while (acc < target - 1e-12) {
      const tNext = tPrev + stepDays;
      const aNext = angleAt(tNext);
      let dStep = signedDiff(aNext, aPrev);
      if (dStep < 0.0) dStep += 360.0;
      if (acc + dStep >= target) {
        const rem = target - acc;
        let lo = tPrev, hi = tNext;
        for (let it = 0; it < 64; it++) {
          const mid = 0.5 * (lo + hi);
          const dMid = signedDiff(angleAt(mid), aPrev);
          if (dMid < rem) lo = mid; else hi = mid;
          if (hi - lo < 1e-12) break;
        }
        const tHit = 0.5 * (lo + hi);
        const aHit = angleAt(tHit);
        const hitArc = acc + signedDiff(aHit, aPrev);
        jds.push(tHit);
        residuals.push(signedDiff(aHit, norm360(a0 + target)));
        tPrev = tHit; aPrev = aHit; acc = hitArc;
        break;
      }
      acc += dStep; tPrev = tNext; aPrev = aNext;
    }
  }
  return { jds, residuals };
}

function computeMaginiDiesCriticiJS(jdOnset, opts = {}) {
  const tzHours = Number.isFinite(opts.tzHours) ? opts.tzHours : 0.0;
  const galenDays = Number.isFinite(opts.galenMonthDays) ? opts.galenMonthDays : GALEN_MEDICINAL_MONTH_DAYS_JS;
  const calendar = opts.calendar || "historical";
  if (!(galenDays > 0)) throw new Error(`galen_month_days must be positive, got ${galenDays}`);
  const moon0 = moonApparentJS(jdOnset);
  const sun0 = sunApparentJS(jdOnset);
  const arcs = MAGINI_16_STATIONS_JS.map(s => s.arc_deg);
  const trueSol = _solveUnwrappedLunarArcsJS(jdOnset, arcs, false);
  const synSol = _solveUnwrappedLunarArcsJS(jdOnset, arcs, true);
  const stations = MAGINI_16_STATIONS_JS.map((spec, idx) => {
    const tTrue = trueSol.jds[idx], resDeg = trueSol.residuals[idx], tSyn = synSol.jds[idx];
    const mSt = moonApparentJS(tTrue);
    const dTrue = tTrue - jdOnset;
    const dMean = spec.arc_deg / MEAN_LUNAR_RATE_DEG_PER_DAY_JS;
    const dGalen = (spec.index / 16.0) * galenDays;
    const dGalenAlt = (spec.index / 16.0) * GALEN_MEDICINAL_MONTH_26D22H30M_DAYS_JS;
    const dSyn = tSyn - jdOnset;
    return {
      index: spec.index, arc_deg: spec.arc_deg, kind: spec.kind, latin_label: spec.latin,
      jd_true: tTrue, date_local: formatJdUtJS(tTrue, calendar, tzHours), days_true: dTrue,
      moon_lon: mSt.lon, moon_lon_formatted: fmtLon(mSt.lon), moon_speed_deg_per_day: mSt.speed,
      anomaly_regime: _iatroAnomalyRegimeJS(mSt.speed), angular_residual_deg: resDeg,
      jd_mean: jdOnset + dMean, days_mean: dMean, shift_vs_mean_hours: (dTrue - dMean) * 24.0,
      days_galen: dGalen, shift_vs_galen_hours: (dTrue - dGalen) * 24.0,
      days_galen_26d22h30m: dGalenAlt, shift_vs_galen_26d22h30m_hours: (dTrue - dGalenAlt) * 24.0,
      jd_synodic: tSyn, days_synodic: dSyn, synodic_minus_true_hours: (dSyn - dTrue) * 24.0,
    };
  });
  const q1 = stations[3], opp = stations[7], q3 = stations[11], ret = stations[15];
  return {
    jd_onset: jdOnset, date_onset_local: formatJdUtJS(jdOnset, calendar, tzHours),
    moon_lon_onset: moon0.lon, moon_lon_onset_formatted: fmtLon(moon0.lon),
    sun_lon_onset: sun0.lon, moon_speed_onset: moon0.speed,
    onset_anomaly_regime: _iatroAnomalyRegimeJS(moon0.speed),
    galen_month_days: galenDays, galen_month_26d22h30m_days: GALEN_MEDICINAL_MONTH_26D22H30M_DAYS_JS,
    stations,
    first_quarter_days: q1.days_true, first_quarter_shift_vs_mean_hours: q1.shift_vs_mean_hours,
    first_quarter_shift_vs_galen_hours: q1.shift_vs_galen_hours, first_quarter_shift_vs_7d_hours: (q1.days_true - 7.0) * 24.0,
    opposition_days: opp.days_true, opposition_shift_vs_14d_hours: (opp.days_true - 14.0) * 24.0,
    third_quarter_days: q3.days_true, return_days: ret.days_true, synodic_return_days: ret.days_synodic,
    max_abs_shift_vs_mean_hours: Math.max(...stations.map(s => Math.abs(s.shift_vs_mean_hours))),
  };
}

function alkindiRatioFromDegreeJS(degree) {
  if (!Number.isInteger(degree) || degree < -4 || degree > 4) {
    throw new Error(`al-Kindī degree must be an integer in -4..4, got ${degree}`);
  }
  return degree >= 0 ? (1 << degree) : 1.0 / (1 << (-degree));
}

function alkindiDegreeFromPartsJS(hotParts, coldParts, positiveLabel = "hot", negativeLabel = "cold") {
  const h = Number(hotParts), c = Number(coldParts);
  if (!Number.isFinite(h) || !Number.isFinite(c) || h <= 0 || c <= 0) {
    throw new Error(`Both qualitative part counts must be strictly positive, got (${hotParts}, ${coldParts}).`);
  }
  const ratio = h / c;
  const signedLog2 = Math.log2(ratio);
  const absDeg = Math.abs(signedLog2);
  let dominant, domRatio, degInt, subDeg, exceeds, summary;
  if (absDeg < 1e-12) {
    dominant = "temperate"; domRatio = 1.0; degInt = 0; subDeg = "temperate"; exceeds = false;
    summary = `Temperate (1:1 ${positiveLabel}:${negativeLabel})`;
  } else {
    dominant = h > c ? positiveLabel : negativeLabel;
    domRatio = h > c ? ratio : c / h;
    degInt = Math.max(1, Math.ceil(absDeg - 1e-12));
    const fracInDeg = absDeg - (degInt - 1);
    if (fracInDeg <= (1.0 / 3.0) + 1e-12) subDeg = "inizio";
    else if (fracInDeg <= (2.0 / 3.0) + 1e-12) subDeg = "medio";
    else subDeg = "fine";
    exceeds = absDeg > 4.0 + 1e-12;
    const capDom = dominant.charAt(0).toUpperCase() + dominant.slice(1);
    summary = `${capDom} in the ${ordinal(degInt)} degree (${subDeg}; ratio ${fnum(domRatio, 4)}:1, log2=${absDeg.toFixed(4)})`;
  }
  return {
    positive_parts: h, negative_parts: c, positive_label: positiveLabel, negative_label: negativeLabel,
    dominant_quality: dominant, ratio_float: ratio, dominant_ratio_float: domRatio,
    signed_log2_degree: signedLog2, abs_degree_continuous: absDeg,
    degree: degInt, sub_degree: subDeg, exceeds_fourth_degree: exceeds, summary,
  };
}

const JABIR_MARTABA_WEIGHTS_JS = [1, 3, 5, 8];
const JABIR_CANONICAL_BASE_JS = 17;
const JABIR_SCHEMES_JS = {
  kraus: ["Hot", "Cold", "Dry", "Moist"],
  elemental: ["Hot", "Dry", "Cold", "Moist"],
};
const _EASTERN_ABJAD_28_JS = [
  ["ا","alif",1],["ب","bāʾ",2],["ج","jīm",3],["د","dāl",4],["ه","hāʾ",5],["و","wāw",6],["ز","zāy",7],
  ["ح","ḥāʾ",8],["ط","ṭāʾ",9],["ي","yāʾ",10],["ك","kāf",20],["ل","lām",30],["م","mīm",40],["ن","nūn",50],
  ["س","sīn",60],["ع","ʿayn",70],["ف","fāʾ",80],["ص","ṣād",90],["ق","qāf",100],["ر","rāʾ",200],["ش","shīn",300],
  ["ت","tāʾ",400],["ث","thāʾ",500],["خ","khāʾ",600],["ذ","dhāl",700],["ض","ḍād",800],["ظ","ẓāʾ",900],["غ","ghayn",1000],
];
const _JABIR_ROW_INTENSITIES_JS = [0.5, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0];
const JABIR_ELEMENTAL_LETTERS_JS = Object.fromEntries(_EASTERN_ABJAD_28_JS.map(([ch, name, val], idx) => [
  ch, {
    letter: ch, name, abjad_order: idx + 1, abjad_value: val,
    column_mod4: idx % 4, degree_row: Math.floor(idx / 4) + 1,
    row_intensity: _JABIR_ROW_INTENSITIES_JS[Math.floor(idx / 4)],
    quality_kraus: JABIR_SCHEMES_JS.kraus[idx % 4],
    quality_elemental: JABIR_SCHEMES_JS.elemental[idx % 4],
  },
]));

function normalizeArabicMizanJS(arabicText, opts = {}) {
  const stripAl = opts.stripAl !== undefined ? !!opts.stripAl : true;
  const dedup = !!opts.deduplicateRepeats;
  const taMode = opts.taMarbutaAs || "ha";
  if (taMode !== "ha" && taMode !== "ta") throw new Error(`ta_marbuta_as must be "ha" or "ta", got "${taMode}".`);
  const ignored = new Set(["\u0640","\u064b","\u064c","\u064d","\u064e","\u064f","\u0650","\u0651","\u0652","\u0653","\u0654","\u0655","\u0656","\u0670","\u0621"]);
  const charMap = { "أ":"ا","إ":"ا","آ":"ا","ٱ":"ا","ؤ":"و","ئ":"ي","ى":"ي","ة": taMode === "ha" ? "ه" : "ت" };
  let letters = [];
  for (const ch of String(arabicText || "")) {
    if (ignored.has(ch) || /\s/.test(ch) || "-_.,;:!?()[]«»".includes(ch)) continue;
    const mapped = charMap[ch] || ch;
    if (Object.prototype.hasOwnProperty.call(JABIR_ELEMENTAL_LETTERS_JS, mapped)) letters.push(mapped);
  }
  if (stripAl && letters.length > 2 && letters[0] === "ا" && letters[1] === "ل") letters = letters.slice(2);
  if (dedup) {
    const seen = new Set();
    letters = letters.filter(ch => { if (seen.has(ch)) return false; seen.add(ch); return true; });
  }
  return letters;
}

function analyzeMizanWordJS(arabicText, opts = {}) {
  const scheme = String(opts.scheme || "kraus").trim().toLowerCase();
  if (!Object.prototype.hasOwnProperty.call(JABIR_SCHEMES_JS, scheme)) {
    throw new Error(`Unknown mīzān scheme "${scheme}".`);
  }
  const stripAl = opts.stripAl !== undefined ? !!opts.stripAl : true;
  const dedup = !!opts.deduplicateRepeats;
  const taMode = opts.taMarbutaAs || "ha";
  const letters = normalizeArabicMizanJS(arabicText, { stripAl, deduplicateRepeats: dedup, taMarbutaAs: taMode });
  if (!letters.length) throw new Error(`No valid Arabic abjad letters found in "${arabicText}".`);
  const nCycles = Math.floor((letters.length + 3) / 4);
  const baseTotal = JABIR_CANONICAL_BASE_JS * nCycles;
  const manifest = { Hot: 0, Cold: 0, Dry: 0, Moist: 0 };
  const breakdowns = letters.map((ch, idx) => {
    const entry = JABIR_ELEMENTAL_LETTERS_JS[ch];
    const qual = scheme === "kraus" ? entry.quality_kraus : entry.quality_elemental;
    const rank = (idx % 4) + 1;
    const weight = JABIR_MARTABA_WEIGHTS_JS[idx % 4];
    manifest[qual] += weight;
    return {
      position: idx + 1, letter: ch, name: entry.name, quality: qual,
      martaba_rank: rank, martaba_weight: weight, degree_row: entry.degree_row, row_intensity: entry.row_intensity,
    };
  });
  const manifestTotal = manifest.Hot + manifest.Cold + manifest.Dry + manifest.Moist;
  const rankDeficit = baseTotal - manifestTotal;
  const latent = { Hot: 0, Cold: 0, Dry: 0, Moist: 0 };
  for (const [posQ, negQ] of [["Hot", "Cold"], ["Dry", "Moist"]]) {
    const axisDeficit = baseTotal - (manifest[posQ] + manifest[negQ]);
    if (manifest[posQ] > manifest[negQ]) latent[negQ] = axisDeficit;
    else if (manifest[negQ] > manifest[posQ]) latent[posQ] = axisDeficit;
    else { latent[posQ] = axisDeficit / 2.0; latent[negQ] = axisDeficit / 2.0; }
  }
  const latentTotal = latent.Hot + latent.Cold + latent.Dry + latent.Moist;
  const maxM = Math.max(manifest.Hot, manifest.Cold, manifest.Dry, manifest.Moist);
  const dom = ["Hot", "Cold", "Dry", "Moist"].filter(q => manifest[q] === maxM && maxM > 0);
  return {
    input_text: String(arabicText), normalized_letters: letters, scheme, strip_al: stripAl,
    deduplicate_repeats: dedup, base_total: baseTotal, manifest, latent,
    manifest_total: manifestTotal, latent_total: latentTotal, rank_deficit_to_base: rankDeficit,
    hot_cold_axis_total: manifest.Hot + manifest.Cold + latent.Hot + latent.Cold,
    dry_moist_axis_total: manifest.Dry + manifest.Moist + latent.Dry + latent.Moist,
    dominant_manifest_qualities: dom, letters: breakdowns,
  };
}

const ZODIACAL_MELOTHESIA_JS = {
  Aries:       { sign: "Aries", sign_index: 0, latin_name: "Aries", element: "Fire", humor: "choleric", qualities: ["hot", "dry"], house_correspondence: 1, body_parts: ["head", "face", "eyes", "ears", "brain"], contraindicated_veins: ["cephalic vein", "head veins"] },
  Taurus:      { sign: "Taurus", sign_index: 1, latin_name: "Taurus", element: "Earth", humor: "melancholic", qualities: ["cold", "dry"], house_correspondence: 2, body_parts: ["neck", "throat", "gullet", "cervical spine"], contraindicated_veins: ["jugular veins", "throat veins"] },
  Gemini:      { sign: "Gemini", sign_index: 2, latin_name: "Gemini", element: "Air", humor: "sanguine", qualities: ["hot", "moist"], house_correspondence: 3, body_parts: ["shoulders", "arms", "hands", "shoulder blades", "lungs"], contraindicated_veins: ["basilic vein", "median cubital vein", "brachial veins"] },
  Cancer:      { sign: "Cancer", sign_index: 3, latin_name: "Cancer", element: "Water", humor: "phlegmatic", qualities: ["cold", "moist"], house_correspondence: 4, body_parts: ["chest", "breasts", "lungs", "ribs", "liver", "spleen", "upper stomach"], contraindicated_veins: ["pulmonary veins", "cardiac veins", "thoracic veins"] },
  Leo:         { sign: "Leo", sign_index: 4, latin_name: "Leo", element: "Fire", humor: "choleric", qualities: ["hot", "dry"], house_correspondence: 5, body_parts: ["heart", "stomach", "back", "sides", "diaphragm", "spine"], contraindicated_veins: ["cardiac vessels", "dorsal veins"] },
  Virgo:       { sign: "Virgo", sign_index: 5, latin_name: "Virgo", element: "Earth", humor: "melancholic", qualities: ["cold", "dry"], house_correspondence: 6, body_parts: ["belly", "abdomen", "intestines", "bowels"], contraindicated_veins: ["mesenteric vessels", "abdominal veins"] },
  Libra:       { sign: "Libra", sign_index: 6, latin_name: "Libra", element: "Air", humor: "sanguine", qualities: ["hot", "moist"], house_correspondence: 7, body_parts: ["loins", "kidneys", "buttocks", "navel", "bladder", "lower belly"], contraindicated_veins: ["gluteal veins", "lumbar veins"] },
  Scorpio:     { sign: "Scorpio", sign_index: 7, latin_name: "Scorpius", element: "Water", humor: "phlegmatic", qualities: ["cold", "moist"], house_correspondence: 8, body_parts: ["groin", "genitals", "bladder", "anus", "pelvis"], contraindicated_veins: ["pudendal veins", "inguinal veins"] },
  Sagittarius: { sign: "Sagittarius", sign_index: 8, latin_name: "Sagittarius", element: "Fire", humor: "choleric", qualities: ["hot", "dry"], house_correspondence: 9, body_parts: ["thighs", "hips", "femora"], contraindicated_veins: ["femoral veins", "thigh veins"] },
  Capricorn:   { sign: "Capricorn", sign_index: 9, latin_name: "Capricornus", element: "Earth", humor: "melancholic", qualities: ["cold", "dry"], house_correspondence: 10, body_parts: ["knees", "hams", "patellae"], contraindicated_veins: ["popliteal veins", "knee veins"] },
  Aquarius:    { sign: "Aquarius", sign_index: 10, latin_name: "Aquarius", element: "Air", humor: "sanguine", qualities: ["hot", "moist"], house_correspondence: 11, body_parts: ["shins", "calves", "ankles", "lower legs", "tibiae"], contraindicated_veins: ["saphenous vein", "tibial veins"] },
  Pisces:      { sign: "Pisces", sign_index: 11, latin_name: "Pisces", element: "Water", humor: "phlegmatic", qualities: ["cold", "moist"], house_correspondence: 12, body_parts: ["feet", "toes", "soles"], contraindicated_veins: ["pedal veins", "foot veins"] },
};

function zodiacalMelothesiaJS(signOrLon) {
  if (typeof signOrLon === "number" && Number.isFinite(signOrLon)) {
    if (Number.isInteger(signOrLon) && signOrLon >= 0 && signOrLon < 12) return ZODIACAL_MELOTHESIA_JS[SIGNS[signOrLon]];
    return ZODIACAL_MELOTHESIA_JS[SIGNS[Math.floor(norm360(signOrLon) / 30) % 12]];
  }
  const s = String(signOrLon ?? "").trim();
  if (!s) throw new Error("Zodiac sign or longitude cannot be empty.");
  if (Object.prototype.hasOwnProperty.call(ZODIACAL_MELOTHESIA_JS, s)) return ZODIACAL_MELOTHESIA_JS[s];
  const low = s.toLowerCase();
  for (let i = 0; i < 12; i++) {
    const rec = ZODIACAL_MELOTHESIA_JS[SIGNS[i]];
    if (low === SIGNS[i].toLowerCase() || low === SIGNS_SHORT[i].toLowerCase() || low === rec.latin_name.toLowerCase() || s === SVG_SIGN_GLYPHS_STR[i]) {
      return rec;
    }
  }
  // Allow full longitude strings like "15° Aries"
  const lon = parseLon(s);
  return ZODIACAL_MELOTHESIA_JS[SIGNS[Math.floor(norm360(lon) / 30) % 12]];
}
const SVG_SIGN_GLYPHS_STR = ["♈","♉","♊","♋","♌","♍","♎","♏","♐","♑","♒","♓"];

/* --- v1.3 REVOLUTIONS, EXCESS OF REVOLUTION, PROFECTIONS, FIRDARIA & VALENS DECENNIALS (mirrors sidera.revolutions) --- */
const REV_SEVEN_CLASSICAL_JS = ["Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn"];
const REV_DOMICILE_LORDS_JS = ["Mars", "Venus", "Mercury", "Moon", "Sun", "Mercury", "Venus", "Mars", "Jupiter", "Saturn", "Saturn", "Jupiter"];

function revFmtDmsSecJS(val, precision = 2) {
  const sign = val < 0 ? "−" : "";
  const scale = Math.pow(10, precision);
  let totalSec = Math.round(Math.abs(val) * 3600.0 * scale) / scale;
  let d = Math.floor(totalSec / 3600.0);
  let rem = totalSec - d * 3600.0;
  let m = Math.floor(rem / 60.0);
  let s = rem - m * 60.0;
  if (Math.round(s * scale) / scale >= 60.0) {
    s = 0.0; m += 1;
    if (m >= 60) { m = 0; d += 1; }
  }
  const secStr = precision > 0 ? s.toFixed(precision).padStart(3 + precision, "0") : String(Math.round(s)).padStart(2, "0");
  return `${sign}${d}°${String(m).padStart(2, "0")}′${secStr}″`;
}

function _revCanonMake(key, name, tradition, sexag, source) {
  let fracDays = 0.0;
  for (let i = 1; i < sexag.length; i++) fracDays += sexag[i] / Math.pow(60, i);
  const yearDays = sexag[0] + fracDays;
  const excessDeg = fracDays * 360.0;
  const fracStr = sexag.slice(1).map(x => String(x).padStart(2, "0")).join(",");
  return {
    key, name, tradition,
    year_length_sexagesimal: sexag,
    year_length_sexagesimal_str: `${sexag[0]};${fracStr}`,
    year_length_days: yearDays,
    excess_deg: excessDeg,
    excess_dms: revFmtDmsSecJS(excessDeg, 2),
    source,
  };
}

const EXCESS_OF_REVOLUTION_CANONS_JS = {
  ptolemy_almagest: _revCanonMake("ptolemy_almagest", "Ptolemy (Almagest III.1)", "tropical", [365, 14, 48], "Ptolemy, Almagest III.1 (365;14,48 d)"),
  julian_quarter: _revCanonMake("julian_quarter", "Julian / Babylonian System B & Valens (365 1/4 d)", "julian", [365, 15], "Sosigenes Julian / Vettius Valens (365;15 d)"),
  al_battani: _revCanonMake("al_battani", "al-Battānī (Zīj al-Ṣābiʾ, Raqqa ca. 900)", "tropical", [365, 14, 26], "al-Battānī, Zīj al-Ṣābiʾ Cap. XXVII (365;14,26 d)"),
  alfonsine_1483: _revCanonMake("alfonsine_1483", "Parisian Alfonsine Tables (Ratdolt, Venice 1483)", "tropical", [365, 14, 33, 9, 57], "Alfonsine Tables, Venice 1483 fol. d5r (365;14,33,09,57 d)"),
  prutenic_mean: _revCanonMake("prutenic_mean", "Prutenic Mean Tropical Year (Copernicus 1543 / Reinhold 1551)", "tropical", [365, 14, 33, 9, 25], "Reinhold, Prutenicae Tabulae 1551 (365;14,33,09,25 d)"),
  persian_shah_sindhind: _revCanonMake("persian_shah_sindhind", "Persian Zīj al-Shāh / al-Khwārizmī Sindhind", "sidereal", [365, 15, 30, 22, 30], "Brahmagupta / Zīj al-Shāh / al-Khwārizmī (365;15,30,22,30 d)"),
  suryasiddhanta_tajika: _revCanonMake("suryasiddhanta_tajika", "Sūryasiddhānta & Sanskrit Tājika Varṣaphala (Dhruvaka)", "sidereal", [365, 15, 31, 30], "Sūryasiddhānta & Tājikanīlakaṇṭhī (365;15,31,30 d)"),
};
const REV_CANON_KEYS_JS = Object.keys(EXCESS_OF_REVOLUTION_CANONS_JS);

function getRevolutionCanonJS(canon) {
  const k = String(canon ?? "").trim().toLowerCase();
  if (!Object.prototype.hasOwnProperty.call(EXCESS_OF_REVOLUTION_CANONS_JS, k)) {
    throw new Error(`Unknown excess-of-revolution canon "${canon}".`);
  }
  return EXCESS_OF_REVOLUTION_CANONS_JS[k];
}

function tabulatedRevolutionRamcJS(natalRamcDeg, yearsElapsed, canon = "alfonsine_1483", opts = {}) {
  const yrs = Number(yearsElapsed);
  if (!Number.isInteger(yrs) || yrs < 0) throw new Error(`years_elapsed must be a non-negative integer, got ${yearsElapsed}.`);
  const rIn = Number(natalRamcDeg);
  if (!Number.isFinite(rIn)) throw new Error(`natal_ramc_deg must be finite, got ${natalRamcDeg}.`);
  const spec = getRevolutionCanonJS(canon);
  const ramc0 = norm360(rIn);
  const eps = Number(opts.obliquityDeg ?? opts.obliquity_deg ?? 23.5);
  const lat = opts.latDeg !== undefined ? opts.latDeg : (opts.lat_deg !== undefined ? opts.lat_deg : null);
  const houseSystem = opts.houseSystem || opts.house_system || "regiomontanus";
  const totalEx = spec.excess_deg * yrs;
  const wrapped = norm360(totalEx);
  const retRamc = norm360(ramc0 + totalEx);
  const mc = mcFromRamc(retRamc, eps);
  let houses = null, asc = null, ascStr = null;
  if (lat !== null && lat !== undefined) {
    houses = computeHousesJS(retRamc, Number(lat), eps, houseSystem);
    asc = houses.asc;
    ascStr = fmtLon(asc);
  }
  return {
    canon: spec.key, canon_name: spec.name, tradition: spec.tradition,
    natal_ramc_deg: ramc0, years_elapsed: yrs,
    excess_per_year_deg: spec.excess_deg, excess_per_year_dms: spec.excess_dms,
    total_excess_deg: totalEx, wrapped_delta_ramc_deg: wrapped,
    return_ramc_deg: retRamc, return_ramc_dms: revFmtDmsSecJS(retRamc, 2),
    total_days_elapsed: spec.year_length_days * yrs,
    obliquity_deg: eps, mc_deg: mc, mc_str: fmtLon(mc),
    lat_deg: lat === null || lat === undefined ? null : Number(lat),
    asc_deg: asc, asc_str: ascStr, houses,
  };
}

function classifyRevolutionCanonJS(natalRamcDeg, returnRamcDeg, yearsElapsed, canons = null) {
  const yrs = Number(yearsElapsed);
  if (!Number.isInteger(yrs) || yrs <= 0) throw new Error(`years_elapsed must be a positive integer >= 1, got ${yearsElapsed}.`);
  const r0In = Number(natalRamcDeg), r1In = Number(returnRamcDeg);
  if (!Number.isFinite(r0In) || !Number.isFinite(r1In)) throw new Error("natal_ramc_deg and return_ramc_deg must be finite.");
  const ramc0 = norm360(r0In), ramc1 = norm360(r1In);
  const obsDelta = norm360(ramc1 - ramc0);
  const keys = Array.isArray(canons) ? canons : REV_CANON_KEYS_JS;
  if (!keys.length) throw new Error("Provide at least one canon key to classify.");
  const scores = keys.map(k => {
    const spec = getRevolutionCanonJS(k);
    const pred = norm360(ramc0 + spec.excess_deg * yrs);
    const res = signedDiff(ramc1, pred);
    const absRes = Math.abs(res);
    const resPerYr = res / yrs;
    return {
      canon: spec.key, canon_name: spec.name, tradition: spec.tradition,
      expected_excess_per_year_deg: spec.excess_deg,
      predicted_ramc_deg: pred, residual_deg: res, abs_residual_deg: absRes,
      residual_per_year_deg: resPerYr, implied_excess_per_year_deg: spec.excess_deg + resPerYr,
    };
  });
  scores.sort((a, b) => (a.abs_residual_deg - b.abs_residual_deg) || a.canon.localeCompare(b.canon));
  const best = scores[0];
  const runnerSep = scores.length > 1 ? scores[1].abs_residual_deg - best.abs_residual_deg : 0.0;
  const otherTrad = scores.filter(r => r.tradition !== best.tradition);
  const otherSep = otherTrad.length ? otherTrad[0].abs_residual_deg - best.abs_residual_deg : 180.0;
  const aliasing = !!(otherTrad.length && otherTrad[0].abs_residual_deg < 3.0 && best.abs_residual_deg < 3.0);
  const note = aliasing
    ? `Best fit ${best.canon} (${best.tradition}, |res|=${best.abs_residual_deg.toFixed(2)}°), but modulo-360° aliasing at N=${yrs} yr brings ${otherTrad[0].canon} (${otherTrad[0].tradition}, |res|=${otherTrad[0].abs_residual_deg.toFixed(2)}°) within 3°.`
    : `Best fit ${best.canon} (${best.tradition}, |res|=${best.abs_residual_deg.toFixed(3)}°, implied ${best.implied_excess_per_year_deg.toFixed(4)}°/yr)${otherTrad.length ? `; nearest other-tradition canon is ${otherTrad[0].canon} (${otherTrad[0].tradition}) at |res|=${otherTrad[0].abs_residual_deg.toFixed(2)}°` : ""}.`;
  return {
    natal_ramc_deg: ramc0, return_ramc_deg: ramc1, observed_delta_ramc_deg: obsDelta,
    years_elapsed: yrs, best_canon: best.canon, best_tradition: best.tradition,
    best_abs_residual_deg: best.abs_residual_deg,
    separation_to_runner_up_deg: runnerSep, separation_to_other_tradition_deg: otherSep,
    ambiguous_aliasing: aliasing, rankings: scores, note,
  };
}

const PROFECTION_MONTHLY_JS = {
  "30.4375d": { signs_per_year: 12, step_days: 365.25 / 12.0, description: "12 signs/yr (30.4375 d/sign; Abū Maʿshar / Alcabitius / Renaissance)." },
  "28d":      { signs_per_year: 13, step_days: 28.0,          description: "13 signs/yr (28 d/sign; Ptolemy Tetrabiblos IV.10 / Valens / Paulus)." },
  "28.096d":  { signs_per_year: 13, step_days: 365.25 / 13.0, description: "13 equal signs/yr (365.25/13 ≈ 28.09615 d/sign; Abū Maʿshar 13-month exact)." },
};
const PROFECTION_MONTHLY_ALIASES_JS = {
  "30.4375d": "30.4375d", "12_per_year": "30.4375d", "twelve_per_year": "30.4375d", "arabic": "30.4375d",
  "28d": "28d", "13_per_year": "28d", "thirteen_per_year": "28d", "ptolemy": "28d", "ptolemy_28d": "28d",
  "28.096d": "28.096d", "13_exact": "28.096d",
};
const PROFECTION_DAILY_JS = {
  "2.5d":         { step_days: 2.5,       mode: "sign_step",         description: "1 sign per 2.5 days (12 signs per 30-day month; Abū Maʿshar / medieval)." },
  "2.333d":       { step_days: 28.0 / 12, mode: "sign_step",         description: "1 sign per 2 1/3 days (12 signs per 28-day month; Ptolemy Tetrabiblos IV.10)." },
  "1deg_per_day": { step_days: 1.0,       mode: "degree_continuous", description: "1° per day continuous from annual profected degree (Abū Maʿshar small daily profection)." },
};
const PROFECTION_DAILY_ALIASES_JS = {
  "2.5d": "2.5d", "sign_2.5d": "2.5d",
  "2.333d": "2.333d", "ptolemy": "2.333d", "ptolemy_2_1_3d": "2.333d",
  "1deg_per_day": "1deg_per_day", "1deg": "1deg_per_day", "degree_per_day": "1deg_per_day",
};

function _revParseAngleJS(val) {
  if (typeof val === "string") return parseLon(val);
  const n = Number(val);
  if (!Number.isFinite(n)) throw new Error(`Angle must be finite, got ${val}.`);
  return norm360(n);
}

function computeProfectionJS(natalLonDeg, ageYears, opts = {}) {
  const age = Number(ageYears);
  if (!Number.isFinite(age) || age < 0.0) throw new Error(`age_years must be finite and >= 0, got ${ageYears}.`);
  const yearDays = Number(opts.yearDays ?? opts.year_days ?? 365.25);
  if (!Number.isFinite(yearDays) || yearDays <= 0.0) throw new Error(`year_days must be positive, got ${yearDays}.`);
  const mKey = PROFECTION_MONTHLY_ALIASES_JS[String(opts.monthlyScheme ?? opts.monthly_scheme ?? "30.4375d").trim().toLowerCase()];
  if (!mKey) throw new Error(`Unknown monthly_scheme "${opts.monthlyScheme ?? opts.monthly_scheme}".`);
  const dKey = PROFECTION_DAILY_ALIASES_JS[String(opts.dailyScheme ?? opts.daily_scheme ?? "2.5d").trim().toLowerCase()];
  if (!dKey) throw new Error(`Unknown daily_scheme "${opts.dailyScheme ?? opts.daily_scheme}".`);
  const natalLon = _revParseAngleJS(natalLonDeg);
  const ascOpt = opts.ascDeg !== undefined ? opts.ascDeg : opts.asc_deg;
  const ascLon = (ascOpt === null || ascOpt === undefined || ascOpt === "") ? natalLon : _revParseAngleJS(ascOpt);
  const natalSidx = Math.floor(natalLon / 30.0) % 12;
  const degInSign = natalLon - 30.0 * natalSidx;
  const ascSidx = Math.floor(ascLon / 30.0) % 12;
  const completedYears = Math.floor(age + 1e-12);
  const fracYear = Math.max(0.0, age - completedYears);
  const daysIntoYear = fracYear * yearDays;
  const houseOf = s => (((s - ascSidx) % 12) + 12) % 12 + 1;

  const annSidx = (natalSidx + completedYears) % 12;
  const annLon = norm360(annSidx * 30.0 + degInSign);
  const annual = {
    level: "annual_discrete", sign_index: annSidx, sign: SIGNS[annSidx], house: houseOf(annSidx),
    lord: REV_DOMICILE_LORDS_JS[annSidx], lon_deg: annLon, lon_str: fmtLon(annLon),
    step_index: completedYears, rate_description: "1 sign (30°) per completed solar year",
  };
  const contLon = norm360(natalLon + 30.0 * age);
  const contSidx = Math.floor(contLon / 30.0) % 12;
  const annual_continuous = {
    level: "annual_continuous", sign_index: contSidx, sign: SIGNS[contSidx], house: houseOf(contSidx),
    lord: REV_DOMICILE_LORDS_JS[contSidx], lon_deg: contLon, lon_str: fmtLon(contLon),
    step_index: completedYears, rate_description: "30°/yr continuous ecliptic advancement",
  };
  const mSpec = PROFECTION_MONTHLY_JS[mKey];
  const monthIdx = Math.min(mSpec.signs_per_year - 1, Math.floor((daysIntoYear + 1e-12) / mSpec.step_days));
  const monSidx = (annSidx + monthIdx) % 12;
  const monLon = norm360(monSidx * 30.0 + degInSign);
  const monthly = {
    level: "monthly", sign_index: monSidx, sign: SIGNS[monSidx], house: houseOf(monSidx),
    lord: REV_DOMICILE_LORDS_JS[monSidx], lon_deg: monLon, lon_str: fmtLon(monLon),
    step_index: monthIdx, rate_description: mSpec.description,
  };
  const dSpec = PROFECTION_DAILY_JS[dKey];
  const daysIntoMonth = Math.max(0.0, daysIntoYear - monthIdx * mSpec.step_days);
  let dayStep, daySidx, dayLon;
  if (dSpec.mode === "sign_step") {
    dayStep = Math.floor((daysIntoMonth + 1e-12) / dSpec.step_days);
    daySidx = (monSidx + dayStep) % 12;
    dayLon = norm360(daySidx * 30.0 + degInSign);
  } else {
    dayStep = Math.floor(daysIntoYear + 1e-12);
    dayLon = norm360(annLon + daysIntoYear);
    daySidx = Math.floor(dayLon / 30.0) % 12;
  }
  const daily = {
    level: "daily", sign_index: daySidx, sign: SIGNS[daySidx], house: houseOf(daySidx),
    lord: REV_DOMICILE_LORDS_JS[daySidx], lon_deg: dayLon, lon_str: fmtLon(dayLon),
    step_index: dayStep, rate_description: dSpec.description,
  };
  return {
    natal_lon_deg: natalLon, natal_sign: SIGNS[natalSidx], natal_lord: REV_DOMICILE_LORDS_JS[natalSidx],
    asc_deg: ascLon, asc_sign: SIGNS[ascSidx], age_years: age, completed_years: completedYears,
    days_into_year: daysIntoYear, year_days: yearDays, monthly_scheme: mKey, daily_scheme: dKey,
    annual, annual_continuous, monthly, daily,
  };
}

const FIRDARIA_CHALDEAN_JS = ["Sun", "Venus", "Mercury", "Moon", "Saturn", "Jupiter", "Mars"];
const FIRDARIA_SEQUENCES_JS = {
  diurnal: [["Sun",10],["Venus",8],["Mercury",13],["Moon",9],["Saturn",11],["Jupiter",12],["Mars",7],["NorthNode",3],["SouthNode",2]],
  nocturnal_deferred_nodes: [["Moon",9],["Saturn",11],["Jupiter",12],["Mars",7],["Sun",10],["Venus",8],["Mercury",13],["NorthNode",3],["SouthNode",2]],
  nocturnal_embedded_nodes: [["Moon",9],["Saturn",11],["Jupiter",12],["Mars",7],["NorthNode",3],["SouthNode",2],["Sun",10],["Venus",8],["Mercury",13]],
};
const FIRDARIA_ALIASES_JS = {
  diurnal: "diurnal", day: "diurnal",
  nocturnal: "nocturnal_deferred_nodes", night: "nocturnal_deferred_nodes",
  nocturnal_deferred_nodes: "nocturnal_deferred_nodes", alcabitius: "nocturnal_deferred_nodes", abu_mashar: "nocturnal_deferred_nodes",
  nocturnal_embedded_nodes: "nocturnal_embedded_nodes", bonatti: "nocturnal_embedded_nodes",
};
const FIRDARIA_AUTHORITIES_JS = {
  diurnal: "Abū Maʿshar (On Solar Revolutions IV) / al-Qabīṣī / Guido Bonatti (diurnal nativities).",
  nocturnal_deferred_nodes: "Abū Maʿshar (Book IV) & al-Qabīṣī / Alcabitius (Libellus Isagogicus IV): nocturnal nativities with Nodes deferred to years 70–75.",
  nocturnal_embedded_nodes: "Guido Bonatti (Liber Astronomiae) & late Latin tradition: nocturnal nativities with Nodes embedded after Mars (years 39–44).",
};

function computeFirdariaJS(sect = "diurnal", ageYears = null, opts = {}) {
  const scheme = FIRDARIA_ALIASES_JS[String(sect ?? "").trim().toLowerCase()];
  if (!scheme) throw new Error(`Unknown firdaria sect/variant "${sect}".`);
  const yearDays = Number(opts.yearDays ?? opts.year_days ?? 365.25);
  if (!Number.isFinite(yearDays) || yearDays <= 0.0) throw new Error(`year_days must be positive, got ${yearDays}.`);
  if (ageYears !== null && ageYears !== undefined) {
    const a = Number(ageYears);
    if (!Number.isFinite(a) || a < 0.0) throw new Error(`age_years must be finite and >= 0, got ${ageYears}.`);
  }
  const seq = FIRDARIA_SEQUENCES_JS[scheme];
  const periods = [];
  let cursor = 0;
  seq.forEach(([lord, dur], idx) => {
    const startYr = cursor, endYr = cursor + dur;
    const isNode = lord === "NorthNode" || lord === "SouthNode";
    const subs = [];
    if (!isNode) {
      const chIdx = FIRDARIA_CHALDEAN_JS.indexOf(lord);
      const subDur = dur / 7.0;
      for (let sI = 0; sI < 7; sI++) {
        const sLord = FIRDARIA_CHALDEAN_JS[(chIdx + sI) % 7];
        const sStart = startYr + subDur * sI;
        const sEnd = startYr + subDur * (sI + 1);
        subs.push({
          index: sI + 1, major_lord: lord, sub_lord: sLord,
          start_year: sStart, end_year: sEnd, duration_years: subDur, duration_days: subDur * yearDays,
        });
      }
    }
    periods.push({
      index: idx + 1, lord, is_node: isNode, start_year: startYr, end_year: endYr,
      duration_years: dur, duration_days: dur * yearDays, sub_periods: subs,
    });
    cursor = endYr;
  });
  let active = null;
  if (ageYears !== null && ageYears !== undefined) {
    const ageF = Number(ageYears);
    let cycleIdx = Math.floor((ageF + 1e-12) / 75.0);
    let cycleOffset = cycleIdx * 75.0;
    let ageInCycle = Math.max(0.0, ageF - cycleOffset);
    if (ageInCycle >= 75.0) { cycleIdx += 1; cycleOffset += 75.0; ageInCycle = 0.0; }
    let chosenMajor = periods[periods.length - 1];
    for (const mp of periods) {
      if (mp.start_year - 1e-12 <= ageInCycle && ageInCycle < mp.end_year - 1e-12) { chosenMajor = mp; break; }
    }
    let subLord = null, subS = null, subE = null;
    if (!chosenMajor.is_node) {
      let chosenSub = chosenMajor.sub_periods[chosenMajor.sub_periods.length - 1];
      for (const sp of chosenMajor.sub_periods) {
        if (sp.start_year - 1e-12 <= ageInCycle && ageInCycle < sp.end_year - 1e-12) { chosenSub = sp; break; }
      }
      subLord = chosenSub.sub_lord;
      subS = cycleOffset + chosenSub.start_year;
      subE = cycleOffset + chosenSub.end_year;
    }
    active = {
      age_years: ageF, cycle_number: cycleIdx + 1, age_in_cycle_years: ageInCycle,
      major_lord: chosenMajor.lord, sub_lord: subLord, is_node_period: chosenMajor.is_node,
      major_start_year: cycleOffset + chosenMajor.start_year, major_end_year: cycleOffset + chosenMajor.end_year,
      sub_start_year: subS, sub_end_year: subE,
    };
  }
  return {
    scheme, sect: scheme === "diurnal" ? "diurnal" : "nocturnal",
    authority: FIRDARIA_AUTHORITIES_JS[scheme], cycle_years: 75, year_days: yearDays,
    periods, active,
  };
}

const VALENS_MINOR_MONTHS_JS = { Sun: 19, Moon: 25, Mercury: 20, Venus: 8, Mars: 15, Jupiter: 12, Saturn: 30 };
const VALENS_DECENNIAL_MONTHS_JS = 129;
const VALENS_FULL_CYCLE_MONTHS_JS = 903;
const VALENS_YEAR_BASES_JS = {
  egyptian_360: { year_days: 360.0, month_days: 30.0 },
  julian_365_25: { year_days: 365.25, month_days: 1461.0 / 48.0 },
  egyptian_365: { year_days: 365.0, month_days: 365.0 / 12.0 },
};
const VALENS_BASIS_ALIASES_JS = {
  egyptian_360: "egyptian_360", egyptian: "egyptian_360", "360": "egyptian_360",
  julian_365_25: "julian_365_25", julian: "julian_365_25", "365.25": "julian_365_25",
  egyptian_365: "egyptian_365", vague_365: "egyptian_365", "365": "egyptian_365",
};
const VALENS_PLANET_ALIASES_JS = {
  sun: "Sun", sol: "Sun", moon: "Moon", luna: "Moon", mercury: "Mercury", mercurius: "Mercury",
  venus: "Venus", mars: "Mars", jupiter: "Jupiter", iuppiter: "Jupiter", saturn: "Saturn", saturnus: "Saturn",
  asc: "ASC", ascendant: "ASC", horoskopos: "ASC",
};

function computeValensDecennialsJS(planetLongitudes, opts = {}) {
  const ageYears = opts.ageYears !== undefined ? opts.ageYears : opts.age_years;
  const ageDays = opts.ageDays !== undefined ? opts.ageDays : opts.age_days;
  if (ageYears !== undefined && ageYears !== null && ageDays !== undefined && ageDays !== null) {
    throw new Error("Provide either age_years or age_days, not both.");
  }
  const basisKey = VALENS_BASIS_ALIASES_JS[String(opts.yearBasis ?? opts.year_basis ?? "egyptian_360").trim().toLowerCase()];
  if (!basisKey) throw new Error(`Unknown year_basis "${opts.yearBasis ?? opts.year_basis}".`);
  const normLons = {};
  for (const [rawK, rawV] of Object.entries(planetLongitudes || {})) {
    const ck = VALENS_PLANET_ALIASES_JS[String(rawK).trim().toLowerCase().replace(/[\s_-]+/g, "")];
    if (ck && Object.prototype.hasOwnProperty.call(VALENS_MINOR_MONTHS_JS, ck)) {
      normLons[ck] = _revParseAngleJS(rawV);
    }
  }
  const missing = REV_SEVEN_CLASSICAL_JS.filter(p => !(p in normLons));
  if (missing.length) throw new Error(`planet_longitudes must supply all 7 classical planets; missing: ${missing.join(", ")}.`);

  const starterRaw = String(opts.starter ?? "Sun").trim().toLowerCase().replace(/[\s_-]+/g, "");
  const starterCanon = VALENS_PLANET_ALIASES_JS[starterRaw];
  if (!starterCanon) throw new Error(`Invalid starter "${opts.starter}".`);

  let ordered;
  if (starterCanon === "ASC") {
    const ascOpt = opts.ascDeg !== undefined ? opts.ascDeg : opts.asc_deg;
    if (ascOpt === null || ascOpt === undefined || ascOpt === "") throw new Error("asc_deg must be provided when starter='ASC'.");
    const startLon = _revParseAngleJS(ascOpt);
    ordered = [...REV_SEVEN_CLASSICAL_JS].sort((a, b) => (norm360(normLons[a] - startLon) - norm360(normLons[b] - startLon)) || (REV_SEVEN_CLASSICAL_JS.indexOf(a) - REV_SEVEN_CLASSICAL_JS.indexOf(b)));
  } else {
    const startLon = normLons[starterCanon];
    const others = REV_SEVEN_CLASSICAL_JS.filter(p => p !== starterCanon)
      .sort((a, b) => (norm360(normLons[a] - startLon) - norm360(normLons[b] - startLon)) || (REV_SEVEN_CLASSICAL_JS.indexOf(a) - REV_SEVEN_CLASSICAL_JS.indexOf(b)));
    ordered = [starterCanon, ...others];
  }
  const bSpec = VALENS_YEAR_BASES_JS[basisKey];
  const yearDays = bSpec.year_days, monthDays = bSpec.month_days;
  const generalPeriods = [];
  ordered.forEach((gLord, gIdx) => {
    const gStartM = gIdx * VALENS_DECENNIAL_MONTHS_JS;
    const gEndM = gStartM + VALENS_DECENNIAL_MONTHS_JS;
    const subPeriods = [];
    let subCursor = gStartM;
    for (let sOff = 0; sOff < 7; sOff++) {
      const sIdx = (gIdx + sOff) % 7;
      const sLord = ordered[sIdx];
      const mI = VALENS_MINOR_MONTHS_JS[sLord];
      const sStartM = subCursor, sEndM = subCursor + mI;
      const subSubs = [];
      let ssNumer = sStartM * VALENS_DECENNIAL_MONTHS_JS;
      for (let ssOff = 0; ssOff < 7; ssOff++) {
        const ssIdx = (sIdx + ssOff) % 7;
        const ssLord = ordered[ssIdx];
        const mJ = VALENS_MINOR_MONTHS_JS[ssLord];
        const durNumer = mI * mJ;
        const ssStartM = ssNumer / VALENS_DECENNIAL_MONTHS_JS;
        const ssEndM = (ssNumer + durNumer) / VALENS_DECENNIAL_MONTHS_JS;
        const durM = durNumer / VALENS_DECENNIAL_MONTHS_JS;
        subSubs.push({
          index: ssOff + 1, general_lord: gLord, sub_lord: sLord, sub_sub_lord: ssLord,
          duration_months: durM, duration_days: durM * monthDays,
          start_days: ssStartM * monthDays, end_days: ssEndM * monthDays,
        });
        ssNumer += durNumer;
      }
      subPeriods.push({
        index: sOff + 1, general_lord: gLord, sub_lord: sLord,
        duration_months: mI, duration_days: mI * monthDays,
        start_months: sStartM, end_months: sEndM,
        start_days: sStartM * monthDays, end_days: sEndM * monthDays,
        sub_sub_periods: subSubs,
      });
      subCursor = sEndM;
    }
    generalPeriods.push({
      index: gIdx + 1, general_lord: gLord, minor_months: VALENS_MINOR_MONTHS_JS[gLord],
      duration_months: VALENS_DECENNIAL_MONTHS_JS, duration_years: VALENS_DECENNIAL_MONTHS_JS / 12.0,
      duration_days: VALENS_DECENNIAL_MONTHS_JS * monthDays,
      start_months: gStartM, end_months: gEndM,
      start_days: gStartM * monthDays, end_days: gEndM * monthDays,
      sub_periods: subPeriods,
    });
  });
  const generalDays = VALENS_DECENNIAL_MONTHS_JS * monthDays;
  const fullCycleDays = VALENS_FULL_CYCLE_MONTHS_JS * monthDays;
  let active = null;
  if ((ageYears !== undefined && ageYears !== null) || (ageDays !== undefined && ageDays !== null)) {
    let qDays, qYears;
    if (ageYears !== undefined && ageYears !== null) {
      qYears = Number(ageYears);
      if (!Number.isFinite(qYears) || qYears < 0.0) throw new Error(`age_years must be finite and >= 0, got ${ageYears}.`);
      qDays = qYears * yearDays;
    } else {
      qDays = Number(ageDays);
      if (!Number.isFinite(qDays) || qDays < 0.0) throw new Error(`age_days must be finite and >= 0, got ${ageDays}.`);
      qYears = qDays / yearDays;
    }
    let cycleIdx = Math.floor((qDays + 1e-12) / fullCycleDays);
    let cycleOffsetD = cycleIdx * fullCycleDays;
    let inCycleD = Math.max(0.0, qDays - cycleOffsetD);
    if (inCycleD >= fullCycleDays) { cycleIdx += 1; cycleOffsetD += fullCycleDays; inCycleD = 0.0; }
    let chosenG = generalPeriods[generalPeriods.length - 1];
    for (const gp of generalPeriods) { if (gp.start_days - 1e-9 <= inCycleD && inCycleD < gp.end_days - 1e-9) { chosenG = gp; break; } }
    let chosenS = chosenG.sub_periods[chosenG.sub_periods.length - 1];
    for (const sp of chosenG.sub_periods) { if (sp.start_days - 1e-9 <= inCycleD && inCycleD < sp.end_days - 1e-9) { chosenS = sp; break; } }
    let chosenSS = chosenS.sub_sub_periods[chosenS.sub_sub_periods.length - 1];
    for (const ssp of chosenS.sub_sub_periods) { if (ssp.start_days - 1e-9 <= inCycleD && inCycleD < ssp.end_days - 1e-9) { chosenSS = ssp; break; } }
    active = {
      age_days: qDays, age_years: qYears, cycle_number: cycleIdx + 1,
      general_lord: chosenG.general_lord, sub_lord: chosenS.sub_lord, sub_sub_lord: chosenSS.sub_sub_lord,
      general_start_days: cycleOffsetD + chosenG.start_days, general_end_days: cycleOffsetD + chosenG.end_days,
      sub_start_days: cycleOffsetD + chosenS.start_days, sub_end_days: cycleOffsetD + chosenS.end_days,
      sub_sub_start_days: cycleOffsetD + chosenSS.start_days, sub_sub_end_days: cycleOffsetD + chosenSS.end_days,
    };
  }
  return {
    starter: starterCanon, zodiacal_sequence: ordered, year_basis: basisKey,
    year_days: yearDays, month_days: monthDays,
    general_period_months: VALENS_DECENNIAL_MONTHS_JS, general_period_days: generalDays,
    full_cycle_months: VALENS_FULL_CYCLE_MONTHS_JS, full_cycle_days: fullCycleDays,
    periods: generalPeriods, active,
  };
}

/* --- v1.3 TUSI COUPLE, BRUNO DE IMMENSO, TYCHO STAR PARADOX & GALILEO 1610 (mirrors sidera.bruno_galileo) --- */
const BG_AU_KM_JS = 149597870.7;
const BG_JUPITER_EQ_RADIUS_KM_JS = 71492.0;
const BG_JUPITER_FLATTENING_JS = 0.06487;
const BG_JUPITER_POLAR_RATIO_JS = 1.0 - BG_JUPITER_FLATTENING_JS;
const BG_MOON_IAU_RADIUS_KM_JS = 1737.4;
const BG_GALILEO_MOON_RADIUS_MI_JS = 1000.0;
const BG_ITALIAN_MILE_KM_JS = 1.6536;
const BG_SOLAR_RADIUS_KM_JS = 695700.0;
const BG_EARTH_RADIUS_KM_JS = 6371.0088;
const BG_PARSEC_AU_JS = 648000.0 / Math.PI;
const BG_LIGHT_YEAR_AU_JS = 63241.07708426628;

const MEDICEAN_SATELLITES_JS = [
  { name: "Io", roman_numeral: "I", sidereal_period_days: 1.769138, synodic_period_days: 360.0 / 203.4058646, mean_radius_rj: 5.9057, j2000_u0_deg: 163.8069, synodic_rate_deg_per_day: 203.4058646 },
  { name: "Europa", roman_numeral: "II", sidereal_period_days: 3.551181, synodic_period_days: 360.0 / 101.2916335, mean_radius_rj: 9.3966, j2000_u0_deg: 358.4140, synodic_rate_deg_per_day: 101.2916335 },
  { name: "Ganymede", roman_numeral: "III", sidereal_period_days: 7.154553, synodic_period_days: 360.0 / 50.2345180, mean_radius_rj: 14.9883, j2000_u0_deg: 5.7176, synodic_rate_deg_per_day: 50.2345180 },
  { name: "Callisto", roman_numeral: "IV", sidereal_period_days: 16.689018, synodic_period_days: 360.0 / 21.4879800, mean_radius_rj: 26.3627, j2000_u0_deg: 224.8092, synodic_rate_deg_per_day: 21.4879800 },
];

const SIDEREUS_NUNCIUS_1610_LOG_JS = [
  { entry_id: "sn_1610_01_07_h1", date_iso: "1610-01-07T17:00:00Z", label: "1610-01-07 17h", jd_ut: gregorianToJd(1610, 1, 7, 17.0), folio: "fol. 17r-17v", galileo_east_count: 2, galileo_west_count: 1, padua_time_note: "hora 1 noctis" },
  { entry_id: "sn_1610_01_08_h1", date_iso: "1610-01-08T17:00:00Z", label: "1610-01-08 17h", jd_ut: gregorianToJd(1610, 1, 8, 17.0), folio: "fol. 17v", galileo_east_count: 0, galileo_west_count: 3, padua_time_note: "hora 1 noctis" },
  { entry_id: "sn_1610_01_10_h1", date_iso: "1610-01-10T17:00:00Z", label: "1610-01-10 17h", jd_ut: gregorianToJd(1610, 1, 10, 17.0), folio: "fol. 17v", galileo_east_count: 2, galileo_west_count: 0, padua_time_note: "hora 1 noctis" },
  { entry_id: "sn_1610_01_11_h1", date_iso: "1610-01-11T17:00:00Z", label: "1610-01-11 17h", jd_ut: gregorianToJd(1610, 1, 11, 17.0), folio: "fol. 18r", galileo_east_count: 2, galileo_west_count: 0, padua_time_note: "hora 1 noctis" },
  { entry_id: "sn_1610_01_12_h1", date_iso: "1610-01-12T17:00:00Z", label: "1610-01-12 17h", jd_ut: gregorianToJd(1610, 1, 12, 17.0), folio: "fol. 18r-18v", galileo_east_count: 2, galileo_west_count: 1, padua_time_note: "hora 1 noctis" },
  { entry_id: "sn_1610_01_13_h2", date_iso: "1610-01-13T18:00:00Z", label: "1610-01-13 18h", jd_ut: gregorianToJd(1610, 1, 13, 18.0), folio: "fol. 18v", galileo_east_count: 1, galileo_west_count: 3, padua_time_note: "hora 2 noctis" },
  { entry_id: "sn_1610_01_15_h3", date_iso: "1610-01-15T19:00:00Z", label: "1610-01-15 19h", jd_ut: gregorianToJd(1610, 1, 15, 19.0), folio: "fol. 18v-19r", galileo_east_count: 0, galileo_west_count: 4, padua_time_note: "hora 3 noctis" },
  { entry_id: "sn_1610_01_15_h7", date_iso: "1610-01-15T23:00:00Z", label: "1610-01-15 23h", jd_ut: gregorianToJd(1610, 1, 15, 23.0), folio: "fol. 19r", galileo_east_count: 0, galileo_west_count: 3, padua_time_note: "hora 7 noctis" },
];

function tusiCoupleStateJS(thetaDeg, r1 = 1.0, r2 = null) {
  const r1Val = Number(r1);
  if (!Number.isFinite(r1Val) || r1Val < 0.0) throw new Error(`r1 must be non-negative, got ${r1}.`);
  const r2Val = (r2 === null || r2 === undefined) ? r1Val : Number(r2);
  if (!Number.isFinite(r2Val) || r2Val < 0.0) throw new Error(`r2 must be non-negative, got ${r2}.`);
  const thetaF = Number(thetaDeg);
  if (!Number.isFinite(thetaF)) throw new Error(`theta_deg must be finite, got ${thetaDeg}.`);
  const innerRelDeg = -2.0 * thetaF;
  const arm2AbsDeg = thetaF + innerRelDeg;
  const thetaRad = rad(thetaF), arm2Rad = rad(arm2AbsDeg);
  const cx = r1Val * Math.cos(thetaRad), cy = r1Val * Math.sin(thetaRad);
  const x = cx + r2Val * Math.cos(arm2Rad), y = cy + r2Val * Math.sin(arm2Rad);
  const xExp = (r1Val + r2Val) * Math.cos(thetaRad);
  const yExp = (r1Val - r2Val) * Math.sin(thetaRad);
  const scale = Math.max(1.0, r1Val, r2Val);
  const isRect = Math.abs(r1Val - r2Val) <= 1e-15 * scale;
  return {
    theta_deg: thetaF, inner_relative_deg: innerRelDeg, arm2_absolute_deg: arm2AbsDeg,
    r1: r1Val, r2: r2Val, center_x: cx, center_y: cy, x, y,
    x_expected: xExp, y_expected: yExp,
    lateral_error: isRect ? Math.abs(y) : Math.abs(y - yExp),
    is_rectilinear: isRect, semi_major_axis: r1Val + r2Val, semi_minor_axis: Math.abs(r1Val - r2Val),
  };
}

function tychoStarDiameterParadoxJS(maxParallaxArcsec = 60.0, apparentDiameterArcsec = 120.0, opts = {}) {
  const pi = Number(maxParallaxArcsec), th = Number(apparentDiameterArcsec);
  const solarRadiusKm = Number(opts.solarRadiusKm ?? opts.solar_radius_km ?? BG_SOLAR_RADIUS_KM_JS);
  if (!Number.isFinite(pi) || pi <= 0.0 || pi >= 324000.0) throw new Error(`max_parallax_arcsec must be in (0, 324000), got ${maxParallaxArcsec}.`);
  if (!Number.isFinite(th) || th <= 0.0 || th >= 648000.0) throw new Error(`apparent_diameter_arcsec must be in (0, 648000), got ${apparentDiameterArcsec}.`);
  if (!Number.isFinite(solarRadiusKm) || solarRadiusKm <= 0.0) throw new Error(`solar_radius_km must be positive, got ${solarRadiusKm}.`);
  const piRad = rad(pi / 3600.0), thRad = rad(th / 3600.0);
  const dAu = 1.0 / Math.sin(piRad);
  const dPc = dAu / BG_PARSEC_AU_JS;
  const dLy = dAu / BG_LIGHT_YEAR_AU_JS;
  const rStarAu = dAu * Math.tan(thRad / 2.0);
  const diamStarAu = 2.0 * rStarAu;
  const rStarSolar = rStarAu / (solarRadiusKm / BG_AU_KM_JS);
  const volStarSolar = rStarSolar * rStarSolar * rStarSolar;
  const exceedsRadius = rStarAu >= 1.0, exceedsDiam = diamStarAu >= 2.0;
  const verdict = exceedsRadius
    ? `Giant-star paradox triggered: at π_max=${pi.toFixed(2)}″ and θ_app=${th.toFixed(2)}″, D ≥ ${dAu.toFixed(1)} AU implies R_star ≥ ${rStarAu.toFixed(3)} AU (${rStarSolar.toFixed(1)} R☉), exceeding Earth's orbital radius.`
    : `Paradox resolved (irradiation stripped): at π_max=${pi.toFixed(2)}″ and θ_app=${th.toFixed(4)}″, D ≥ ${dAu.toFixed(1)} AU implies R_star ≥ ${rStarAu.toFixed(4)} AU (${rStarSolar.toFixed(2)} R☉), consistent with Sun-like stars (soles).`;
  return {
    max_parallax_arcsec: pi, apparent_diameter_arcsec: th,
    min_distance_au: dAu, min_distance_pc: dPc, min_distance_ly: dLy,
    implied_star_radius_au: rStarAu, implied_star_diameter_au: diamStarAu,
    implied_star_radius_solar: rStarSolar, implied_star_volume_solar: volStarSolar,
    exceeds_earth_orbit_radius: exceedsRadius, exceeds_earth_orbit_diameter: exceedsDiam,
    paradox_verdict: verdict,
  };
}

function lambertPhaseFunctionJS(phaseAngleDeg) {
  const aDeg = Number(phaseAngleDeg);
  if (!Number.isFinite(aDeg) || aDeg < 0.0 || aDeg > 180.0) throw new Error(`phase_angle_deg must be in [0, 180], got ${phaseAngleDeg}.`);
  if (aDeg === 0.0) return 1.0;
  if (aDeg === 180.0) return 0.0;
  const alpha = rad(aDeg);
  return Math.max(0.0, (Math.sin(alpha) + (Math.PI - alpha) * Math.cos(alpha)) / Math.PI);
}

function brunoExoplanetVisibilityJS(distancePc = 1.34, opts = {}) {
  const distAuOpt = opts.distanceAu !== undefined ? opts.distanceAu : opts.distance_au;
  let dPc, dAu;
  if (distAuOpt !== undefined && distAuOpt !== null) {
    dAu = Number(distAuOpt);
    if (!Number.isFinite(dAu) || dAu <= 0.0) throw new Error(`distance_au must be positive, got ${distAuOpt}.`);
    dPc = dAu / BG_PARSEC_AU_JS;
  } else {
    dPc = Number(distancePc);
    if (!Number.isFinite(dPc) || dPc <= 0.0) throw new Error(`distance_pc must be positive, got ${distancePc}.`);
    dAu = dPc * BG_PARSEC_AU_JS;
  }
  const aAu = Number(opts.semiMajorAxisAu ?? opts.semi_major_axis_au ?? 1.0);
  const rEarth = Number(opts.planetRadiusEarth ?? opts.planet_radius_earth ?? 1.0);
  const albedo = Number(opts.geometricAlbedo ?? opts.geometric_albedo ?? 0.367);
  const phaseDeg = Number(opts.phaseAngleDeg ?? opts.phase_angle_deg ?? 90.0);
  const rStarSolar = Number(opts.starRadiusSolar ?? opts.star_radius_solar ?? 1.0);
  const nakedDiam = Number(opts.nakedEyeGlareDiameterArcsec ?? opts.naked_eye_glare_diameter_arcsec ?? 120.0);
  const galDiam = Number(opts.galileoDiskDiameterArcsec ?? opts.galileo_disk_diameter_arcsec ?? 5.0);
  if (!Number.isFinite(aAu) || aAu <= 0.0) throw new Error(`semi_major_axis_au must be positive.`);
  if (!Number.isFinite(rEarth) || rEarth <= 0.0) throw new Error(`planet_radius_earth must be positive.`);
  if (!Number.isFinite(albedo) || albedo < 0.0) throw new Error(`geometric_albedo must be non-negative.`);
  if (!Number.isFinite(rStarSolar) || rStarSolar <= 0.0) throw new Error(`star_radius_solar must be positive.`);
  if (!Number.isFinite(nakedDiam) || nakedDiam <= 0.0) throw new Error(`naked_eye_glare_diameter_arcsec must be positive.`);
  if (!Number.isFinite(galDiam) || galDiam <= 0.0) throw new Error(`galileo_disk_diameter_arcsec must be positive.`);

  const phi = lambertPhaseFunctionJS(phaseDeg);
  const dLy = dAu / BG_LIGHT_YEAR_AU_JS;
  const sepExact = deg(Math.atan(aAu / dAu)) * 3600.0;
  const sepSmall = aAu / dPc;
  const starTrueDiam = 2.0 * deg(Math.atan((rStarSolar * BG_SOLAR_RADIUS_KM_JS) / (dAu * BG_AU_KM_JS))) * 3600.0;
  const rRatio = (rEarth * BG_EARTH_RADIUS_KM_JS) / (aAu * BG_AU_KM_JS);
  const contrast = rRatio * rRatio * albedo * phi;
  const deltaMag = contrast > 0.0 ? (-2.5 * Math.log10(contrast)) : null;
  const nakedRad = nakedDiam / 2.0, galRad = galDiam / 2.0;
  const mergedNaked = sepExact <= nakedRad, mergedGal = sepExact <= galRad;
  const contrastUnres = (deltaMag === null) || (deltaMag > 10.0);
  return {
    distance_pc: dPc, distance_au: dAu, distance_ly: dLy,
    semi_major_axis_au: aAu, planet_radius_earth: rEarth, geometric_albedo: albedo,
    phase_angle_deg: phaseDeg, lambert_phase: phi, star_radius_solar: rStarSolar,
    max_angular_separation_arcsec: sepExact, small_angle_separation_arcsec: sepSmall,
    star_true_angular_diameter_arcsec: starTrueDiam,
    naked_eye_glare_radius_arcsec: nakedRad, galileo_disk_radius_arcsec: galRad,
    flux_contrast: contrast, delta_mag: deltaMag,
    merged_in_naked_eye_glare: mergedNaked, merged_in_galileo_telescope: mergedGal,
    contrast_below_visual_limit: contrastUnres,
    naked_eye_visible: (!mergedNaked) && (!contrastUnres),
    galileo_telescope_visible: (!mergedGal) && (!contrastUnres),
    verdict: `Invisible to naked eye and early telescopes: separation ${sepExact.toFixed(4)}″ (vs ${nakedRad.toFixed(1)}″ naked-eye glare, ${galRad.toFixed(1)}″ Galileo disk) and contrast ${contrast.toExponential(2)} (${deltaMag !== null ? `+${deltaMag.toFixed(2)} mag` : "dark phase"}); true sol disk ${starTrueDiam.toFixed(5)}″.`,
  };
}

function galileoLunarMountainHeightJS(illuminatedOffsetFraction = 0.05, moonRadiusMiles = BG_GALILEO_MOON_RADIUS_MI_JS, opts = {}) {
  const frac = Number(illuminatedOffsetFraction), rMi = Number(moonRadiusMiles);
  const rKm = Number(opts.moonRadiusKm ?? opts.moon_radius_km ?? BG_MOON_IAU_RADIUS_KM_JS);
  const ref = String(opts.reference ?? "diameter").trim().toLowerCase();
  const phaseDeg = Number(opts.phaseAngleDeg ?? opts.phase_angle_deg ?? 90.0);
  const apennineMi = Number(opts.terrestrialApennineMiles ?? opts.terrestrial_apennine_miles ?? 1.0);
  if (!Number.isFinite(frac) || frac < 0.0) throw new Error(`illuminated_offset_fraction must be non-negative.`);
  if (!Number.isFinite(rMi) || rMi <= 0.0) throw new Error(`moon_radius_miles must be positive.`);
  if (!Number.isFinite(rKm) || rKm <= 0.0) throw new Error(`moon_radius_km must be positive.`);
  if (!Number.isFinite(phaseDeg) || phaseDeg <= 0.0 || phaseDeg >= 180.0) throw new Error(`phase_angle_deg must be in (0, 180).`);
  if (!Number.isFinite(apennineMi) || apennineMi <= 0.0) throw new Error(`terrestrial_apennine_miles must be positive.`);
  if (ref !== "diameter" && ref !== "radius") throw new Error(`reference must be 'diameter' or 'radius', got "${ref}".`);
  const factor = ref === "diameter" ? 2.0 : 1.0;
  const sinPhase = Math.sin(rad(phaseDeg));
  const dMi = (frac * factor * rMi) / sinPhase;
  const edMi = Math.hypot(rMi, dMi);
  const hMi = edMi - rMi;
  const hParaxialMi = (dMi * dMi) / (2.0 * rMi);
  const dKm = (frac * factor * rKm) / sinPhase;
  const hKm = Math.hypot(rKm, dKm) - rKm;
  return {
    illuminated_offset_fraction: frac, reference: ref, phase_angle_deg: phaseDeg,
    moon_radius_miles: rMi, moon_diameter_miles: 2.0 * rMi,
    terminator_offset_miles: dMi, secant_ed_miles: edMi,
    height_italian_miles: hMi, height_paraxial_miles: hParaxialMi,
    exceeds_four_italian_miles: hMi > 4.0, ratio_to_terrestrial_apennines: hMi / apennineMi,
    moon_radius_km: rKm, terminator_offset_km: dKm, height_iau_km: hKm,
    height_florentine_mile_km: hMi * BG_ITALIAN_MILE_KM_JS,
    selenocentric_angle_deg: deg(Math.atan2(dMi, rMi)),
  };
}

function mediceanMoonsElongationsJS(jdUt, opts = {}) {
  const jdF = Number(jdUt);
  if (!Number.isFinite(jdF)) throw new Error(`jd_ut must be finite, got ${jdUt}.`);
  const dtSec = Number(opts.deltaTSeconds ?? opts.delta_t_seconds ?? 0.0);
  const jde = jdF + dtSec / 86400.0;
  const d = jde - 2451545.0;

  const vDeg = norm360(172.74 + 0.00111588 * d);
  const mDeg = norm360(357.529 + 0.9856003 * d);
  const nDeg = norm360(20.020 + 0.0830853 * d + 0.329 * Math.sin(rad(vDeg)));
  const jDeg = norm360(66.115 + 0.9025179 * d - 0.329 * Math.sin(rad(vDeg)));

  const mRad = rad(mDeg), nRad = rad(nDeg);
  const aDeg = 1.915 * Math.sin(mRad) + 0.020 * Math.sin(2.0 * mRad);
  const bDeg = 5.555 * Math.sin(nRad) + 0.168 * Math.sin(2.0 * nRad);
  const kRad = rad(jDeg + aDeg - bDeg);

  const rEarth = 1.00014 - 0.01671 * Math.cos(mRad) - 0.00014 * Math.cos(2.0 * mRad);
  const rJup = 5.20872 - 0.25208 * Math.cos(nRad) - 0.00611 * Math.cos(2.0 * nRad);
  const deltaAu = Math.sqrt(rJup * rJup + rEarth * rEarth - 2.0 * rJup * rEarth * Math.cos(kRad));

  const sinPsi = Math.max(-1.0, Math.min(1.0, (rEarth / deltaAu) * Math.sin(kRad)));
  const psiDeg = deg(Math.asin(sinPsi));
  const dt = d - deltaAu / 173.0;

  const u1 = norm360(163.8069 + 203.4058646 * dt + psiDeg - bDeg);
  const u2 = norm360(358.4140 + 101.2916335 * dt + psiDeg - bDeg);
  const u3 = norm360(5.7176 + 50.2345180 * dt + psiDeg - bDeg);
  const u4 = norm360(224.8092 + 21.4879800 * dt + psiDeg - bDeg);

  const laplaceAngle = norm360(u1 - 3.0 * u2 + 2.0 * u3);
  const laplaceResid = signedDiff(laplaceAngle, 180.0);

  const gRad = rad(norm360(331.18 + 50.310482 * dt));
  const hRad = rad(norm360(87.45 + 21.569231 * dt));
  const u12Rad = rad(2.0 * (u1 - u2));
  const u23Rad = rad(2.0 * (u2 - u3));

  const u1Corr = norm360(u1 + 0.473 * Math.sin(u12Rad));
  const u2Corr = norm360(u2 + 1.065 * Math.sin(u23Rad));
  const u3Corr = norm360(u3 + 0.165 * Math.sin(gRad));
  const u4Corr = norm360(u4 + 0.843 * Math.sin(hRad));

  const r1 = 5.9057 - 0.0244 * Math.cos(u12Rad);
  const r2 = 9.3966 - 0.0882 * Math.cos(u23Rad);
  const r3 = 14.9883 - 0.0216 * Math.cos(gRad);
  const r4 = 26.3627 - 0.1939 * Math.cos(hRad);

  const lamDeg = 34.35 + 0.083091 * d + 0.329 * Math.sin(rad(vDeg)) + bDeg;
  const dsDeg = 3.12 * Math.sin(rad(lamDeg + 42.8));
  const deDeg = dsDeg
    - 2.22 * Math.sin(rad(psiDeg)) * Math.cos(rad(lamDeg + 22.0))
    - 1.30 * ((rJup - deltaAu) / deltaAu) * Math.sin(rad(lamDeg - 100.5));
  const sinDe = Math.sin(rad(deDeg));

  const arcsecPerRj = deg(BG_JUPITER_EQ_RADIUS_KM_JS / (deltaAu * BG_AU_KM_JS)) * 3600.0;
  const arcminPerRj = arcsecPerRj / 60.0;

  const rawRows = [
    [MEDICEAN_SATELLITES_JS[0], r1, u1, u1Corr],
    [MEDICEAN_SATELLITES_JS[1], r2, u2, u2Corr],
    [MEDICEAN_SATELLITES_JS[2], r3, u3, u3Corr],
    [MEDICEAN_SATELLITES_JS[3], r4, u4, u4Corr],
  ];

  const moons = rawRows.map(([spec, rI, uMean, uC]) => {
    const uRad = rad(uC);
    const xRj = rI * Math.sin(uRad);
    const zRj = rI * Math.cos(uRad);
    const yRj = -zRj * sinDe;
    const inTransit = Math.abs(xRj) < 1.0 && zRj > 0.0;
    const inOccultation = Math.abs(xRj) < 1.0 && zRj < 0.0;
    const onOblate = (xRj * xRj + Math.pow(yRj / BG_JUPITER_POLAR_RATIO_JS, 2)) < 1.0;
    const visOutside = !inTransit && !inOccultation;
    const side = xRj < 0.0 ? "East" : (xRj > 0.0 ? "West" : "Center");
    const elongArcsec = xRj * arcsecPerRj;
    return {
      name: spec.name, roman_numeral: spec.roman_numeral, sidereal_period_days: spec.sidereal_period_days,
      mean_radius_rj: spec.mean_radius_rj, radius_rj: rI, mean_u_deg: uMean, corrected_u_deg: uC,
      x_rj: xRj, y_rj: yRj, z_rj: zRj, elongation_arcsec: elongArcsec, elongation_arcmin: elongArcsec / 60.0,
      side, in_transit: inTransit, in_occultation: inOccultation, on_oblate_disk: onOblate, visible_outside_disk: visOutside,
    };
  });

  const eastMoons = moons.filter(m => m.visible_outside_disk && m.x_rj < 0.0).sort((a, b) => a.x_rj - b.x_rj);
  const westMoons = moons.filter(m => m.visible_outside_disk && m.x_rj > 0.0).sort((a, b) => a.x_rj - b.x_rj);
  const parts = ["Ori."];
  if (eastMoons.length) parts.push(eastMoons.map(m => `*${m.roman_numeral}`).join(" "));
  parts.push("O");
  if (westMoons.length) parts.push(westMoons.map(m => `*${m.roman_numeral}`).join(" "));
  parts.push("Occ.");

  return {
    jd_ut: jdF, jde, delta_t_seconds: dtSec,
    jupiter_earth_distance_au: deltaAu, jupiter_sun_distance_au: rJup,
    phase_angle_deg: psiDeg, jovicentric_earth_declination_deg: deDeg,
    arcsec_per_rj: arcsecPerRj, arcmin_per_rj: arcminPerRj,
    jupiter_apparent_diameter_arcsec: 2.0 * arcsecPerRj,
    laplace_mean_angle_deg: laplaceAngle, laplace_residual_deg: laplaceResid,
    moons, east_moons: eastMoons.map(m => m.name), west_moons: westMoons.map(m => m.name),
    ascii_diagram: parts.join("  "),
  };
}

/* --- v1.3 GIOVANNI BIANCHINI (1495) LATITUDE-RAY ENGINE (mirrors sidera.bianchini) --- */
const BIANCHINI_OBLIQUITY_ALFONSINE_DEG_JS = 23.0 + 33.0 / 60.0 + 30.0 / 3600.0;
const BIANCHINI_ASPECT_LABELS_JS = {
  0: "conjunction", 30: "semisextile", 45: "semisquare", 60: "sextile",
  90: "square", 120: "trine", 135: "sesquiquadrate", 150: "quincunx", 180: "opposition",
};

function _biaAspectLabelJS(aspDeg) {
  const a = signedDiff(aspDeg, 0.0);
  const mag = Math.round(Math.abs(a));
  const base = Object.prototype.hasOwnProperty.call(BIANCHINI_ASPECT_LABELS_JS, mag)
    ? BIANCHINI_ASPECT_LABELS_JS[mag] : `${Number(Math.abs(a).toPrecision(6))} deg`;
  if (mag === 0 || mag === 180) return base;
  return `${a > 0 ? "sinister" : "dexter"} ${base}`;
}

function _biaEclToEqJS(lonDeg, latDeg, epsDeg) {
  const lam = rad(norm360(lonDeg)), bet = rad(latDeg), eps = rad(epsDeg);
  const sinDec = Math.sin(bet) * Math.cos(eps) + Math.cos(bet) * Math.sin(eps) * Math.sin(lam);
  const dec = deg(Math.asin(Math.max(-1.0, Math.min(1.0, sinDec))));
  const y = Math.sin(lam) * Math.cos(eps) - Math.tan(bet) * Math.sin(eps);
  const x = Math.cos(lam);
  return [norm360(deg(Math.atan2(y, x))), dec];
}

function _biaOaPointJS(lonDeg, latDeg, phiDeg, epsDeg) {
  const [ra, dec] = _biaEclToEqJS(lonDeg, latDeg, epsDeg);
  const x = Math.tan(rad(phiDeg)) * Math.tan(rad(dec));
  if (Math.abs(x) >= 1.0) throw new Error(`Circumpolar point (lon=${lonDeg}, lat=${latDeg}, dec=${dec.toFixed(3)}) at phi=${phiDeg}`);
  return norm360(ra - deg(Math.asin(x)));
}

function bianchiniRayWithLatitudeJS(lonDeg, latDeg, aspectDeg, opts = {}) {
  const lam = norm360(Number(lonDeg));
  const beta = Number(latDeg);
  const asp = Number(aspectDeg);
  const eps = Number(opts.epsDeg ?? opts.eps_deg ?? BIANCHINI_OBLIQUITY_ALFONSINE_DEG_JS);
  const phiOpt = opts.phiDeg !== undefined ? opts.phiDeg : (opts.phi_deg !== undefined ? opts.phi_deg : null);
  if (!Number.isFinite(lam) || !Number.isFinite(beta) || !Number.isFinite(asp) || !Number.isFinite(eps)) {
    throw new Error("lon_deg, lat_deg, aspect_deg, and eps_deg must be finite.");
  }
  if (!(beta > -89.9 && beta < 89.9)) throw new Error(`lat_deg must lie strictly inside (-89.9, 89.9), got ${beta}.`);
  if (!(eps > 0.0 && eps < 45.0)) throw new Error(`eps_deg must lie in (0, 45), got ${eps}.`);
  const rayLon = norm360(lam + asp);
  const betaBianchini = beta * Math.cos(rad(asp));
  const betaGc = deg(Math.atan(Math.tan(rad(beta)) * Math.cos(rad(asp))));
  const diffArcmin = (betaBianchini - betaGc) * 60.0;
  const [rayRa, rayDec] = _biaEclToEqJS(rayLon, betaBianchini, eps);
  const raZero = raOf(rayLon, eps);
  const raShift = signedDiff(rayRa, raZero);
  const eclProj = mcFromRamc(rayRa, eps);
  const eclProjShift = signedDiff(eclProj, rayLon);
  let phiDeg = null, rayOa = null, oaShift = null;
  if (phiOpt !== null && phiOpt !== undefined && phiOpt !== "") {
    phiDeg = Number(phiOpt);
    if (!Number.isFinite(phiDeg) || !(phiDeg > -66.0 && phiDeg < 66.0)) {
      throw new Error(`phi_deg must lie strictly inside (-66, 66), got ${phiOpt}.`);
    }
    rayOa = _biaOaPointJS(rayLon, betaBianchini, phiDeg, eps);
    const oaZero = _biaOaPointJS(rayLon, 0.0, phiDeg, eps);
    oaShift = signedDiff(rayOa, oaZero);
  }
  return {
    planet_lon_deg: lam, planet_lat_deg: beta, aspect_deg: asp, aspect_label: _biaAspectLabelJS(asp),
    eps_deg: eps, ray_lon_deg: rayLon, ray_lon_str: fmtLon(rayLon),
    ray_lat_bianchini_deg: betaBianchini, ray_lat_great_circle_deg: betaGc,
    bianchini_vs_great_circle_lat_arcmin: diffArcmin,
    ray_ra_deg: rayRa, ray_dec_deg: rayDec, ra_shift_deg: raShift,
    ecliptic_projection_lon_deg: eclProj, ecliptic_projection_shift_deg: eclProjShift,
    phi_deg: phiDeg, ray_oa_deg: rayOa, oa_shift_deg: oaShift,
  };
}

function exactSphericalRayEclipticIntersectionJS(lonDeg, latDeg, aspectDeg, epsDeg = BIANCHINI_OBLIQUITY_ALFONSINE_DEG_JS) {
  const lam = norm360(Number(lonDeg)), beta = Number(latDeg), asp = signedDiff(Number(aspectDeg), 0.0), eps = Number(epsDeg);
  const absAsp = Math.abs(asp), sgn = asp >= 0.0 ? 1.0 : -1.0;
  const cosBeta = Math.cos(rad(beta)), cosAsp = Math.cos(rad(absAsp));
  const betaGc = deg(Math.atan(Math.tan(rad(beta)) * Math.cos(rad(asp))));
  const betaBi = beta * Math.cos(rad(asp));
  const rayFlat = norm360(lam + asp);
  const [raGc] = _biaEclToEqJS(rayFlat, betaGc, eps);
  const merLon = mcFromRamc(raGc, eps);
  const merShift = signedDiff(merLon, rayFlat);
  let dlam, hit, dist, feasible;
  if (Math.abs(absAsp - 90.0) < 1e-12) {
    dlam = sgn * 90.0; hit = norm360(lam + dlam); dist = 90.0; feasible = true;
  } else if (Math.abs(cosAsp) <= cosBeta + 1e-15) {
    const ratio = Math.max(-1.0, Math.min(1.0, cosAsp / cosBeta));
    dlam = absAsp < 1e-12 ? 0.0 : sgn * deg(Math.acos(ratio));
    hit = norm360(lam + dlam);
    dist = deg(Math.acos(Math.max(-1.0, Math.min(1.0, Math.cos(rad(dlam)) * cosBeta))));
    feasible = true;
  } else {
    feasible = false;
    dlam = absAsp > 90.0 ? 180.0 : 0.0;
    hit = norm360(lam + dlam);
    dist = absAsp > 90.0 ? (180.0 - Math.abs(beta)) : Math.abs(beta);
  }
  return {
    planet_lon_deg: lam, planet_lat_deg: beta, aspect_deg: asp, aspect_label: _biaAspectLabelJS(asp),
    eps_deg: eps, great_circle_feasible: feasible, ecliptic_delta_lon_deg: dlam,
    ecliptic_hit_lon_deg: hit, longitude_shift_deg: signedDiff(dlam, asp), spherical_distance_deg: dist,
    inclined_gc_ray_lat_deg: betaGc, bianchini_ray_lat_deg: betaBi,
    meridian_ecliptic_lon_deg: merLon, meridian_shift_deg: merShift,
  };
}
