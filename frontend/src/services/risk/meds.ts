export interface DrugEntry {
  name: string;
  terms: string[];
  sets: [string, boolean | string][];
  counts: string[];
  systemic: boolean;
}

export interface CountRule {
  kind: "enum" | "number" | "flag";
  values?: string[];
  field?: string;
  at_least?: number;
}

export interface DrugBook {
  drugs: DrugEntry[];
  masks: string[];
  local_routes: string[];
  count_rules: Record<string, CountRule>;
}

export interface Hit {
  drug: DrugEntry;
  line: string;
  date: string | null;
  old: boolean;
}

export interface Scan {
  hits: Hit[];
  skipped: { name: string; line: string }[];
  unknown: string[];
}

export interface Proposal {
  field: string;
  value: boolean | string;
  drugs: string[];
  extras: [string, boolean | string][];
  old: boolean;
}

export interface FieldInfo {
  id: string;
  parent: string;
}

const DATE = /(20\d{2})\s*[-./년]\s*(\d{1,2})\s*[-./월]\s*(\d{1,2})|(20\d{2})(\d{2})(\d{2})/g;
const HEADER = /조제일|약품명|성분명|제품명|투약일수|투여횟수|처방일|병원명|약국명/;

function pad(n: number): string {
  return String(n).padStart(2, "0");
}

function dayOf(date: Date): string {
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
}

function latestDate(line: string, today: string): string | null {
  let best: string | null = null;
  for (const m of line.matchAll(DATE)) {
    const y = Number(m[1] ?? m[4]);
    const mo = Number(m[2] ?? m[5]);
    const d = Number(m[3] ?? m[6]);
    if (mo < 1 || mo > 12 || d < 1 || d > 31) continue;
    const day = `${y}-${pad(mo)}-${pad(d)}`;
    if (day <= today && (best === null || day > best)) best = day;
  }
  return best;
}

function units(text: string): string[] {
  const out: string[] = [];
  for (const raw of text.split(/\r?\n/)) {
    const line = raw.trim();
    if (!line) continue;
    DATE.lastIndex = 0;
    const isRow = line.includes("\t") || DATE.test(line);
    DATE.lastIndex = 0;
    if (isRow) out.push(line);
    else for (const piece of line.split(/[,;]/)) if (piece.trim()) out.push(piece.trim());
  }
  return out;
}

export function scan(text: string, book: DrugBook, now: Date = new Date(), recentDays = 90): Scan {
  const index: { term: string; drugs: DrugEntry[] }[] = [];
  const byTerm = new Map<string, DrugEntry[]>();
  for (const drug of book.drugs) {
    for (const term of drug.terms) {
      const list = byTerm.get(term);
      if (list) list.push(drug);
      else byTerm.set(term, [drug]);
    }
  }
  for (const [term, drugs] of byTerm) index.push({ term, drugs });
  for (const term of book.masks) index.push({ term, drugs: [] });
  index.sort((a, b) => b.term.length - a.term.length);

  const today = dayOf(now);
  const cutoff = dayOf(new Date(now.getFullYear(), now.getMonth(), now.getDate() - recentDays));
  const result: Scan = { hits: [], skipped: [], unknown: [] };
  const seenUnknown = new Set<string>();

  for (const line of units(text)) {
    const lower = line.toLowerCase();
    const taken: [number, number][] = [];
    const found: DrugEntry[] = [];
    let masked = false;
    for (const { term, drugs } of index) {
      let at = lower.indexOf(term);
      while (at !== -1) {
        const end = at + term.length;
        if (!taken.some(([s, e]) => at < e && s < end)) {
          taken.push([at, end]);
          if (drugs.length === 0) masked = true;
          for (const drug of drugs) if (!found.includes(drug)) found.push(drug);
        }
        at = lower.indexOf(term, end);
      }
    }

    if (found.length === 0) {
      const shown = line.replace(/\s+/g, " ");
      const looksLikeDrug = /[가-힣a-z]{2,}/i.test(shown) && !HEADER.test(shown);
      if ((looksLikeDrug || masked) && !seenUnknown.has(shown)) {
        seenUnknown.add(shown);
        result.unknown.push(shown);
      }
      continue;
    }
    const local = book.local_routes.some((word) => lower.includes(word));
    const date = latestDate(line, today);
    for (const drug of found) {
      if (drug.systemic && local) result.skipped.push({ name: drug.name, line });
      else result.hits.push({ drug, line, date, old: date !== null && date < cutoff });
    }
  }
  return result;
}

function build(drugs: DrugEntry[], book: DrugBook, fields: Map<string, FieldInfo>, old: boolean): Proposal[] {
  const direct = new Map<string, { values: Set<boolean | string>; drugs: string[] }>();
  for (const drug of drugs) {
    for (const [field, value] of drug.sets) {
      const slot = direct.get(field) ?? { values: new Set(), drugs: [] };
      slot.values.add(value);
      slot.drugs.push(drug.name);
      direct.set(field, slot);
    }
  }
  for (const [key, rule] of Object.entries(book.count_rules)) {
    const names = drugs.filter((d) => d.counts.includes(key)).map((d) => d.name);
    if (names.length === 0) continue;
    if (rule.kind === "enum" && rule.values) {
      direct.set(key, { values: new Set([rule.values[Math.min(names.length, rule.values.length) - 1]]), drugs: names });
    } else if (rule.kind === "number") {
      direct.set(key, { values: new Set([String(names.length)]), drugs: names });
    } else if (rule.kind === "flag" && rule.field && names.length >= (rule.at_least ?? 1)) {
      direct.set(rule.field, { values: new Set([true]), drugs: names });
    }
  }

  const proposals = new Map<string, Proposal>();
  for (const [field, slot] of direct) {
    const parent = fields.get(field)?.parent ?? "";
    if (parent && direct.has(parent)) continue;
    if (slot.values.size !== 1) continue;
    proposals.set(field, { field, value: [...slot.values][0], drugs: slot.drugs, extras: [], old });
  }
  for (const [field, slot] of direct) {
    const parent = fields.get(field)?.parent ?? "";
    const owner = parent ? proposals.get(parent) : undefined;
    if (owner && slot.values.size === 1) owner.extras.push([field, [...slot.values][0]]);
  }
  return [...proposals.values()];
}

export function propose(
  result: Scan,
  book: DrugBook,
  fields: Map<string, FieldInfo>,
  isOn: (field: string) => boolean,
): Proposal[] {
  const recent = new Map<string, DrugEntry>();
  const stale = new Map<string, DrugEntry>();
  for (const hit of result.hits) if (!hit.old) recent.set(hit.drug.name, hit.drug);
  for (const hit of result.hits) if (hit.old && !recent.has(hit.drug.name)) stale.set(hit.drug.name, hit.drug);

  const fresh = build([...recent.values()], book, fields, false);
  const taken = new Set(fresh.map((p) => p.field));
  const older = build([...stale.values()], book, fields, true).filter((p) => !taken.has(p.field));
  const all = [...fresh, ...older];
  const proposed = new Set(all.map((p) => p.field));
  return all.filter((p) => {
    const parent = fields.get(p.field)?.parent ?? "";
    return !parent || proposed.has(parent) || isOn(parent);
  });
}

export function lastDates(result: Scan): Map<string, string> {
  const map = new Map<string, string>();
  for (const hit of result.hits) {
    if (hit.date && (map.get(hit.drug.name) ?? "") < hit.date) map.set(hit.drug.name, hit.date);
  }
  return map;
}
