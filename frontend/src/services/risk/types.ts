export type FieldType = "bool" | "int" | "number" | "enum";

export interface FieldDef {
  id: string;
  label: string;
  section: string;
  type: FieldType;
  help: string;
  options: { value: string; label: string }[];
  min: number | null;
  max: number | null;
  unit: string;
  group: string;
  parent: string;
}

export interface SectionDef {
  id: string;
  title: string;
  help: string;
}

export interface Band {
  level: RiskLevel;
  label: string;
  min: number;
  max: number | null;
  detail: string;
}

export type { RiskLevel } from "../../types";
import type { RiskLevel } from "../../types";

export interface ModelDef {
  id: string;
  title: string;
  outcome: string;
  horizon: string;
  population: string;
  method: string;
  performance: string;
  citation: string;
  doi: string;
  output: "score" | "probability";
  requires: string[];
  requires_text: string;
  min_age: number | null;
  fields: string[];
  required: string[];
  bands: Band[];
  score_min: number | null;
  score_max: number | null;
  caveats: string[];
  available: boolean;
  unavailable_reason: string;
}

export interface Catalog {
  sections: SectionDef[];
  fields: FieldDef[];
  implications: [string, string][];
  models: ModelDef[];
  engine_version: string;
}

export interface Factor {
  label: string;
  value: number;
}

export interface Result {
  id: string;
  status: "ok" | "not_applicable" | "missing_input" | "unavailable";
  reasons: string[];
  unmet: string[];
  missing: string[];
  score: number | null;
  probability: number | null;
  risk_level: RiskLevel | null;
  risk_label: string | null;
  risk_detail: string | null;
  factors: Factor[];
  notes: string[];
}

export type Values = Record<string, boolean | string | undefined>;
export type Value = Values[string];
