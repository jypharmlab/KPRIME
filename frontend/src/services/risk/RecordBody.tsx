import { useMemo } from "react";
import type { RecordFull } from "../../types";
import { buildSheet } from "./logic";
import ResultsPanel from "./ResultsPanel";
import type { ModelDef, Result } from "./types";

export default function RiskRecordBody({ record }: { record: RecordFull }) {
  const sheet = useMemo(
    () => buildSheet(record.results.models as ModelDef[], record.results.results as Result[]),
    [record],
  );
  const labels = useMemo(() => new Map(record.display.map((row) => [row.id, row.label])), [record]);

  const sections = useMemo(() => {
    const groups = new Map<string, { label: string; value: string }[]>();
    for (const row of record.display) {
      const list = groups.get(row.section) ?? [];
      list.push({ label: row.parent ? `${row.parent} › ${row.label}` : row.label, value: row.value });
      groups.set(row.section, list);
    }
    return [...groups];
  }, [record]);

  return (
    <div className="layout layout--record">
      <section className="block block--flush">
        <h2 className="block__title">입력</h2>
        {sections.map(([section, rows]) => (
          <div key={section} className="grp">
            <div className="grp__label">{section}</div>
            <ul className="given">
              {rows.map((row) => (
                <li key={row.label}>
                  <span>{row.label}</span>
                  {row.value !== "해당" && <strong>{row.value}</strong>}
                </li>
              ))}
            </ul>
          </div>
        ))}
        <p className="muted small">표시되지 않은 병력·약물은 ‘없음’으로 계산</p>
      </section>
      <ResultsPanel sheet={sheet} fieldLabel={(id) => labels.get(id) ?? id} title="결과" />
    </div>
  );
}
