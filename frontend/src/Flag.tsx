import type { RiskLevel } from "./types";

export type FlagKind = RiskLevel | "todo" | "soon" | "ready" | "off";

export default function Flag({ kind, label }: { kind: FlagKind; label: string }) {
  return <span className={`flag flag--${kind}`}>{label}</span>;
}
