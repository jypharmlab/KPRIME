import { useSyncExternalStore } from "react";
import type { MedLine } from "./scan";

export interface DrsState {
  owner: string;
  text: string;
  lines: MedLine[];
  unknown: string[];
  scanned: boolean;
  egfr: string;
  hypona: "" | "no" | "yes";
}

const EMPTY: DrsState = { owner: "", text: "", lines: [], unknown: [], scanned: false, egfr: "", hypona: "" };
let state: DrsState = EMPTY;
const listeners = new Set<() => void>();

export const drsStore = {
  get: (): DrsState => state,
  set(patch: Partial<DrsState>): void {
    state = { ...state, ...patch };
    listeners.forEach((fn) => fn());
  },
  claim(owner: string): void {
    if (state.owner !== owner) drsStore.set({ ...EMPTY, owner });
  },
  subscribe(fn: () => void): () => void {
    listeners.add(fn);
    return () => listeners.delete(fn);
  },
};

export function useDrsState(): DrsState {
  return useSyncExternalStore(drsStore.subscribe, drsStore.get);
}

export type HarmGroup = "low" | "mid" | "high";

export interface HarmRow {
  name: string;
  score: number;
  note: string;
}

export interface Harm {
  id: string;
  title: string;
  outcome: string;
  kind: "sum" | "age";
  status: "ok" | "no_cutoff" | "reference" | "not_applicable";
  group?: HarmGroup | null;
  group_label?: string;
  model?: string;
  drug_score?: number;
  total?: number;
  value?: number;
  addons?: { label: string; value: number }[];
  drugs?: HarmRow[];
  scale?: { low: number; mid: number; high: number; over: boolean } | null;
  basis?: string;
  notes?: string[];
}

export interface Interaction {
  a: string;
  b: string;
  score: 1 | 2;
  label: string;
  effect: string;
  criteria: string;
}

export interface DrsResult {
  eligible: boolean;
  reason?: string;
  age_band?: string;
  harms?: Harm[];
  ddi?: Interaction[];
  counts?: { ingredients: number; shown: number; high: number };
}
