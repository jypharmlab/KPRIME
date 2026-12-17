export type Route = "oral" | "inj" | "topical";

export interface Ingredient {
  key: string;
  label: string;
  terms: string[];
}

export interface DrsBook {
  ingredients: Ingredient[];
  masks: string[];
  route_words: Record<"inj" | "topical", string[]>;
  min_age: number;
}

export interface MedLine {
  id: number;
  text: string;
  keys: string[];
  labels: string[];
  route: Route;
  daily: string;
}

export interface DrsScan {
  lines: MedLine[];
  unknown: string[];
}

const DATE = /(20\d{2})\s*[-./년]\s*(\d{1,2})\s*[-./월]\s*(\d{1,2})|(20\d{2})(\d{2})(\d{2})/;

function units(text: string): string[] {
  const out: string[] = [];
  for (const raw of text.split(/\r?\n/)) {
    const line = raw.trim();
    if (!line) continue;
    if (line.includes("\t") || DATE.test(line)) out.push(line);
    else for (const piece of line.split(/[,;]/)) if (piece.trim()) out.push(piece.trim());
  }
  return out;
}

const HEADER = /조제일|약품명|성분명|제품명|투약일수|투여횟수|처방일|병원명|약국명/;
const ASCII = /^[\x20-\x7e]+$/;
const LETTER = /[a-z]/;

interface Indexed {
  term: string;
  ascii: boolean;
  items: Ingredient[];
}

const indexes = new WeakMap<DrsBook, Indexed[]>();
function indexOf(book: DrsBook): Indexed[] {
  let index = indexes.get(book);
  if (!index) {
    const byTerm = new Map<string, Ingredient[]>();
    for (const item of book.ingredients) {
      for (const term of item.terms) {
        const list = byTerm.get(term);
        if (list) list.push(item);
        else byTerm.set(term, [item]);
      }
    }
    for (const term of book.masks) if (!byTerm.has(term)) byTerm.set(term, []);
    index = [...byTerm].map(([term, items]) => ({ term, ascii: ASCII.test(term), items }));
    index.sort((a, b) => b.term.length - a.term.length);
    indexes.set(book, index);
  }
  return index;
}

function toNumber(text: string): number {
  return Number(text.replace(",", ""));
}

export function dailyDose(line: string): number | null {
  const lower = line.toLowerCase();
  const strength = lower.match(/(\d+(?:[.,]\d+)?)\s*(mg|밀리그램|mcg|μg|µg|ug|마이크로그램|g|그램)(?![a-z])/);
  if (!strength) return null;
  let mg = toNumber(strength[1]);
  if (/^(mcg|μg|µg|ug|마이크로그램)$/.test(strength[2])) mg /= 1000;
  else if (/^(g|그램)$/.test(strength[2])) mg *= 1000;

  const count = lower.match(/(\d+(?:\.\d+)?)\s*(?:정|캡슐|알|포|t(?:ab)?(?![a-z])|c(?:ap)?(?![a-z]))/);
  const perDose = count ? toNumber(count[1]) : 1;

  let perDay: number | null = null;
  const weekly = lower.match(/주\s*(\d+)\s*회/);
  const daily = lower.match(/(?:1\s*일|하루)\s*(\d+)\s*(?:회|번)/);
  const everyHours = lower.match(/q\s*(\d+)\s*h/);
  if (weekly) perDay = toNumber(weekly[1]) / 7;
  else if (daily) perDay = toNumber(daily[1]);
  else if (/(?<![a-z])qid(?![a-z])/.test(lower)) perDay = 4;
  else if (/(?<![a-z])tid(?![a-z])/.test(lower)) perDay = 3;
  else if (/(?<![a-z])bid(?![a-z])/.test(lower)) perDay = 2;
  else if (/(?<![a-z])(qd|od|hs|qhs|qn)(?![a-z])/.test(lower)) perDay = 1;
  else if (everyHours && toNumber(everyHours[1]) > 0) perDay = 24 / toNumber(everyHours[1]);
  else {
    const times = ["아침", "점심", "저녁", "취침", "자기 전"].filter((word) => lower.includes(word)).length;
    if (times > 0) perDay = times;
  }
  if (perDay === null || !(mg > 0) || !(perDose > 0)) return null;
  return Math.round(mg * perDose * perDay * 1000) / 1000;
}

export function scanMeds(text: string, book: DrsBook): DrsScan {
  const index = indexOf(book);
  const lines: MedLine[] = [];
  const unknown: string[] = [];
  const seenUnknown = new Set<string>();
  let nextId = 1;

  for (const line of units(text)) {
    const lower = line.toLowerCase();
    const taken: [number, number][] = [];
    const found: { at: number; item: Ingredient }[] = [];
    let masked = false;
    for (const { term, ascii, items } of index) {
      let at = lower.indexOf(term);
      while (at !== -1) {
        const end = at + term.length;
        const whole = !ascii || (!LETTER.test(lower[at - 1] ?? "") && !LETTER.test(lower[end] ?? ""));
        if (whole && !taken.some(([s, e]) => at < e && s < end)) {
          taken.push([at, end]);
          if (items.length === 0) masked = true;
          for (const item of items) if (!found.some((f) => f.item === item)) found.push({ at, item });
        }
        at = lower.indexOf(term, end);
      }
    }
    const shown = line.replace(/\s+/g, " ").trim();
    if (found.length === 0) {
      const looksLikeDrug = /[가-힣a-z]{2,}/i.test(shown) && !HEADER.test(shown);
      if ((looksLikeDrug || masked) && !seenUnknown.has(shown)) {
        seenUnknown.add(shown);
        unknown.push(shown);
      }
      continue;
    }
    found.sort((a, b) => a.at - b.at);
    const route: Route = book.route_words.inj.some((w) => lower.includes(w))
      ? "inj"
      : book.route_words.topical.some((w) => lower.includes(w))
        ? "topical"
        : "oral";
    const dose = found.length === 1 ? dailyDose(line) : null;
    lines.push({
      id: nextId++,
      text: shown.length > 60 ? `${shown.slice(0, 60)}…` : shown,
      keys: found.map((f) => f.item.key),
      labels: found.map((f) => f.item.label),
      route,
      daily: dose === null ? "" : String(dose),
    });
  }
  return { lines, unknown };
}

export function toRequest(lines: MedLine[]): { keys: string[]; route: Route; daily_mg?: number; label: string }[] {
  return lines.map((line) => {
    const daily = Number(line.daily);
    return {
      keys: line.keys,
      route: line.route,
      ...(line.keys.length === 1 && line.daily.trim() !== "" && Number.isFinite(daily) && daily > 0 ? { daily_mg: daily } : {}),
      label: line.labels.join(" + "),
    };
  });
}
