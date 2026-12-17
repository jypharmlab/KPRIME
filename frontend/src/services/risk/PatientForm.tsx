import { CheckItem, Control } from "./FieldInput";
import type { Catalog, FieldDef, Value, Values } from "./types";

interface Props {
  catalog: Catalog;
  values: Values;
  visible: Set<string>;
  impliedBy: Map<string, string[]>;
  required: Set<string>;
  errors: Map<string, string>;
  usedBy: Map<string, string>;
  flash: string | null;
  anyEligible: boolean;
  locked: Set<string>;
  onChange: (id: string, value: Value) => void;
}

interface Run {
  label: string;
  fields: FieldDef[];
}

function groupRuns(fields: FieldDef[]): Run[] {
  const runs = new Map<string, FieldDef[]>();
  for (const f of fields) {
    const list = runs.get(f.group);
    if (list) list.push(f);
    else runs.set(f.group, [f]);
  }
  return [...runs].map(([label, list]) => ({ label, fields: list }));
}

function chunks(fields: FieldDef[]): { checks: boolean; fields: FieldDef[] }[] {
  const out: { checks: boolean; fields: FieldDef[] }[] = [];
  for (const f of fields) {
    const checks = f.type === "bool";
    const last = out[out.length - 1];
    if (last && last.checks === checks) last.fields.push(f);
    else out.push({ checks, fields: [f] });
  }
  return out;
}

export default function PatientForm(props: Props) {
  const { catalog, values, visible, impliedBy, required, errors, usedBy, flash, anyEligible, locked, onChange } = props;

  const isOn = (f: FieldDef) => f.type === "bool" && (values[f.id] === true || impliedBy.has(f.id));
  const isSelected = (f: FieldDef) =>
    isOn(f) || (f.type === "enum" && values[f.id] !== undefined && values[f.id] !== "none");
  const followUps = (parent: FieldDef) => catalog.fields.filter((f) => f.parent === parent.id && visible.has(f.id));

  const check = (f: FieldDef) => (
    <CheckItem
      key={f.id}
      field={f}
      value={values[f.id]}
      flash={flash === f.id}
      usedBy={usedBy.get(f.id)}
      lockedBy={impliedBy.get(f.id)}
      reveals={isOn(f) && followUps(f).length > 0 ? `follow-${f.id}` : undefined}
      onChange={(v) => onChange(f.id, v)}
    />
  );
  const control = (f: FieldDef, layout: "row" | "stack") => (
    <Control
      key={f.id}
      field={f}
      value={values[f.id]}
      flash={flash === f.id}
      usedBy={usedBy.get(f.id)}
      required={required.has(f.id)}
      error={errors.get(f.id)}
      layout={layout}
      disabled={locked.has(f.id)}
      onChange={(v) => onChange(f.id, v)}
    />
  );

  const basic = catalog.fields.filter((f) => f.section === "basic");
  const sections = catalog.sections.filter((s) => s.id !== "basic");

  return (
    <form className="form" onSubmit={(e) => e.preventDefault()} noValidate>
      <section className="sec" aria-labelledby="sec-basic">
        <header className="sec__head">
          <h2 id="sec-basic">{catalog.sections.find((s) => s.id === "basic")?.title ?? "기본 정보"}</h2>
        </header>
        <div className="basic">{basic.map((f) => control(f, "stack"))}</div>
      </section>

      {anyEligible ? (
        sections.map((section) => {
          const top = catalog.fields.filter((f) => f.section === section.id && visible.has(f.id) && !f.parent);
          if (top.length === 0) return null;
          const selected = top.filter(isSelected).length;
          return (
            <section key={section.id} className="sec" aria-labelledby={`sec-${section.id}`}>
              <header className="sec__head">
                <h2 id={`sec-${section.id}`}>{section.title}</h2>
                {section.help && <p className="sec__help">{section.help}</p>}
                {selected > 0 && <span className="sec__count">{selected}개 선택</span>}
              </header>

              {groupRuns(top).map((run) => (
                <div key={run.label} className="grp" role="group" aria-label={run.label || section.title}>
                  <div className="grp__label">{run.label}</div>
                  <div className="grp__main">
                    {chunks(run.fields).map((chunk) =>
                      chunk.checks ? (
                        <div key={chunk.fields[0].id} className="items">
                          {chunk.fields.map(check)}
                        </div>
                      ) : (
                        chunk.fields.map((f) => control(f, "row"))
                      ),
                    )}

                    {run.fields.filter(isOn).map((parent) => {
                      const kids = followUps(parent);
                      if (kids.length === 0) return null;
                      return (
                        <div
                          key={parent.id}
                          id={`follow-${parent.id}`}
                          className="follow"
                          role="group"
                          aria-label={`${parent.label} 세부 항목`}
                        >
                          <p className="follow__title">
                            {parent.label} 세부 항목
                          </p>
                          {groupRuns(kids).map((sub) => (
                            <div key={sub.label} className="follow__run">
                              {sub.label && <div className="follow__label">{sub.label}</div>}
                              {chunks(sub.fields).map((chunk) =>
                                chunk.checks ? (
                                  <div key={chunk.fields[0].id} className="items">
                                    {chunk.fields.map(check)}
                                  </div>
                                ) : (
                                  <div key={chunk.fields[0].id} className="fields">
                                    {chunk.fields.map((f) => control(f, "stack"))}
                                  </div>
                                ),
                              )}
                            </div>
                          ))}
                        </div>
                      );
                    })}
                  </div>
                </div>
              ))}
            </section>
          );
        })
      ) : (
        <p className="notice">
          입력한 나이에 적용되는 모델이 없습니다.
        </p>
      )}
    </form>
  );
}
