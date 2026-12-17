import type { Catalog, FieldDef, ModelDef, Result, RiskLevel, Value, Values } from "./types";

export function cls(...names: (string | false | null | undefined)[]): string {
  return names.filter(Boolean).join(" ");
}

export function initialValues(fields: FieldDef[]): Values {
  const values: Values = {};
  for (const f of fields) {
    if (f.type === "enum" && f.options[0]?.value === "none") values[f.id] = "none";
  }
  return values;
}

export function fieldError(field: FieldDef, raw: Value): string | null {
  if (field.type !== "int" && field.type !== "number") return null;
  if (typeof raw !== "string" || raw.trim() === "") return null;
  const n = Number(raw);
  if (!Number.isFinite(n)) return "숫자로 입력하세요.";
  if (field.type === "int" && !Number.isInteger(n)) return "정수로 입력하세요.";
  const tooLow = field.min !== null && n < field.min;
  const tooHigh = field.max !== null && n > field.max;
  if (tooLow || tooHigh) {
    if (field.min !== null && field.max !== null) return `${field.min}–${field.max}${field.unit} 범위로 입력하세요.`;
    return tooLow ? `${field.min}${field.unit} 이상으로 입력하세요.` : `${field.max}${field.unit} 이하로 입력하세요.`;
  }
  return null;
}

export function numberOf(field: FieldDef | undefined, raw: Value): number | null {
  if (!field || typeof raw !== "string" || raw.trim() === "" || fieldError(field, raw)) return null;
  return Number(raw);
}

const inputsOf = (m: ModelDef) => [...m.fields, ...m.requires];

export interface FormState {
  visible: Set<string>;
  impliedBy: Map<string, string[]>;
  active: ModelDef[];
  anyEligible: boolean;
}

export function resolveForm(catalog: Catalog, values: Values, age: number | null): FormState {
  const fieldById = new Map(catalog.fields.map((f) => [f.id, f]));
  const eligible = catalog.models.filter(
    (m) => m.available && (m.min_age === null || age === null || age >= m.min_age),
  );

  const base = new Set<string>();
  for (const f of catalog.fields) if (f.section === "basic") base.add(f.id);
  for (const m of eligible) {
    for (const id of inputsOf(m)) {
      const f = fieldById.get(id);
      if (f && !f.parent) base.add(id);
    }
  }
  const conditions = new Set(eligible.flatMap((m) => m.requires));

  let visible = base;
  let implied = new Map<string, Set<string>>();
  let active: ModelDef[] = [];
  for (let pass = 0; pass < 6; pass++) {
    const shown = visible;
    const sources = new Map<string, Set<string>>();
    const isOn = (id: string) => sources.has(id) || (shown.has(id) && values[id] === true);
    for (let chain = 0; chain < 2; chain++) {
      for (const [src, dst] of catalog.implications) {
        if (!isOn(src)) continue;
        if (!sources.has(dst)) sources.set(dst, new Set());
        sources.get(dst)!.add(src);
      }
    }
    implied = sources;
    active = eligible.filter((m) => m.requires.every(isOn));
    const used = new Set(active.flatMap(inputsOf));
    const next = new Set(base);
    for (const f of catalog.fields) {
      if (f.parent && (used.has(f.id) || (conditions.has(f.id) && isOn(f.parent)))) next.add(f.id);
    }
    const settled = next.size === shown.size && [...next].every((id) => shown.has(id));
    visible = next;
    if (settled) break;
  }

  const impliedBy = new Map(
    [...implied].map(([id, srcs]) => [id, [...srcs].map((src) => fieldById.get(src)?.label ?? src)]),
  );
  return { visible, impliedBy, active, anyEligible: eligible.length > 0 };
}

const LEVEL_ORDER: Record<RiskLevel, number> = { high: 0, intermediate: 1, low: 2 };

export type RowKind = "ok" | "missing" | "idle" | "pending";

export interface SheetRow {
  model: ModelDef;
  kind: RowKind;
  result: Result | null;
}

export interface Sheet {
  computed: boolean;
  ok: SheetRow[];
  missing: SheetRow[];
  idle: SheetRow[];
  pending: SheetRow[];
  high: number;
}

export function buildSheet(models: ModelDef[], results: Result[] | null): Sheet {
  const byId = new Map((results ?? []).map((r) => [r.id, r]));
  const rows: SheetRow[] = models.map((model) => {
    const result = byId.get(model.id) ?? null;
    let kind: RowKind = model.available ? "idle" : "pending";
    if (result?.status === "ok") kind = "ok";
    else if (result?.status === "missing_input") kind = "missing";
    else if (result?.status === "unavailable") kind = "pending";
    return { model, kind, result };
  });
  const rank = (row: SheetRow) => (row.result?.risk_level ? LEVEL_ORDER[row.result.risk_level] : 3);
  const ok = rows
    .map((row, i) => ({ row, i }))
    .filter(({ row }) => row.kind === "ok")
    .sort((a, b) => rank(a.row) - rank(b.row) || a.i - b.i)
    .map(({ row }) => row);
  return {
    computed: results !== null,
    ok,
    missing: rows.filter((row) => row.kind === "missing"),
    idle: rows.filter((row) => row.kind === "idle"),
    pending: rows.filter((row) => row.kind === "pending"),
    high: ok.filter((row) => row.result?.risk_level === "high").length,
  };
}

export function conditionText(model: ModelDef): string {
  const parts: string[] = [];
  if (model.min_age !== null) parts.push(`${model.min_age}세 이상`);
  if (model.requires_text) parts.push(model.requires_text);
  return parts.join(" · ") || "모든 환자";
}

export function bandRange(band: { min: number; max: number | null }, index: number): string {
  if (band.max === null) return `${band.min}점 이상`;
  if (index === 0) return `${band.max}점 이하`;
  return `${band.min}–${band.max}점`;
}

export function formatPercent(p: number): string {
  const pct = p * 100;
  if (pct < 0.1) return pct.toFixed(2);
  return pct < 10 ? pct.toFixed(1) : pct.toFixed(0);
}

export function naturalFrequency(p: number): string {
  if (p >= 0.01) return `100명 중 약 ${Math.round(p * 100)}명`;
  const perThousand = Math.round(p * 1000);
  return perThousand >= 1 ? `1,000명 중 약 ${perThousand}명` : "1,000명 중 1명 미만";
}

export function formatSigned(value: number, digits: number): string {
  const text = Math.abs(value).toFixed(digits);
  return value < 0 ? `−${text}` : `+${text}`;
}
