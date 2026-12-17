import { useState, type FormEvent } from "react";
import { api, errorMessages } from "../api";
import { cls, formatDate } from "../format";
import type { Medication } from "../types";
import { Notice, TextField } from "../ui";

const EMPTY = { name: "", dose: "", frequency: "", purpose: "", prescriber: "", note: "" };
type Draft = typeof EMPTY;

function Editor({ patientId, item, onDone, onCancel }: { patientId: string; item?: Medication; onDone: () => void; onCancel: () => void }) {
  const [draft, setDraft] = useState<Draft>(item ? { ...EMPTY, ...item } : EMPTY);
  const [errors, setErrors] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const set = (key: keyof Draft) => (value: string) => setDraft((d) => ({ ...d, [key]: value }));
  const prefix = item ? `med-${item.id}` : "med-new";

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setErrors([]);
    const body = { name: draft.name, dose: draft.dose, frequency: draft.frequency, purpose: draft.purpose, prescriber: draft.prescriber, note: draft.note };
    try {
      if (item) await api(`/api/medications/${item.id}`, { method: "PATCH", body });
      else await api(`/api/patients/${patientId}/medications`, { method: "POST", body });
      onDone();
    } catch (err) {
      setErrors(errorMessages(err));
      setBusy(false);
    }
  };

  return (
    <form className="editor" onSubmit={submit}>
      <div className="editor__fields">
        <TextField id={`${prefix}-name`} label="약 이름" value={draft.name} onChange={set("name")} maxLength={100} autoFocus />
        <TextField id={`${prefix}-dose`} label="1회 용량" value={draft.dose} onChange={set("dose")} maxLength={60} placeholder="5 mg" width="short" />
        <TextField id={`${prefix}-freq`} label="용법" value={draft.frequency} onChange={set("frequency")} maxLength={60} placeholder="1일 2회" width="short" />
        <TextField id={`${prefix}-purpose`} label="복용 이유" value={draft.purpose} onChange={set("purpose")} maxLength={100} />
        <TextField id={`${prefix}-by`} label="처방처" value={draft.prescriber} onChange={set("prescriber")} maxLength={60} placeholder="진료과, 의원" width="short" />
        <TextField id={`${prefix}-note`} label="비고" value={draft.note} onChange={set("note")} maxLength={200} />
      </div>
      <Notice messages={errors} />
      <div className="row">
        <button type="submit" className="btn" disabled={busy || !draft.name.trim()}>
          {item ? "저장" : "추가"}
        </button>
        <button type="button" className="btn btn--line" onClick={onCancel}>
          취소
        </button>
      </div>
    </form>
  );
}

interface Props {
  patientId: string;
  items: Medication[];
  readOnly: boolean;
  onChanged: () => void;
}

export default function Medications({ patientId, items, readOnly, onChanged }: Props) {
  const [mode, setMode] = useState<"" | "new" | string>("");
  const [removing, setRemoving] = useState("");
  const [errors, setErrors] = useState<string[]>([]);
  const active = items.filter((m) => m.is_active).length;

  const act = async (run: () => Promise<unknown>) => {
    setErrors([]);
    try {
      await run();
      setRemoving("");
      onChanged();
    } catch (e) {
      setErrors(errorMessages(e));
    }
  };
  const done = () => {
    setMode("");
    onChanged();
  };

  return (
    <section className="block">
      <div className="block__head">
        <h2 className="block__title">
          복용약 <span>{active}</span>
          {items.length > active && <span>· 중단 {items.length - active}</span>}
        </h2>
        {!readOnly && mode === "" && (
          <button type="button" className="link" onClick={() => setMode("new")}>
            추가
          </button>
        )}
      </div>
      <Notice messages={errors} />
      {mode === "new" && <Editor patientId={patientId} onDone={done} onCancel={() => setMode("")} />}
      {items.length === 0 ? (
        mode === "" && <p className="empty">등록된 약 없음</p>
      ) : (
        <div className="tablewrap">
          <table className="table table--meds">
            <thead>
              <tr>
                <th scope="col">약 이름</th>
                <th scope="col">용량·용법</th>
                <th scope="col">복용 이유</th>
                <th scope="col">처방처</th>
                {!readOnly && (
                  <th scope="col">
                    <span className="hp">처리</span>
                  </th>
                )}
              </tr>
            </thead>
            <tbody>
              {items.map((m) =>
                mode === m.id ? (
                  <tr key={m.id}>
                    <td colSpan={5}>
                      <Editor patientId={patientId} item={m} onDone={done} onCancel={() => setMode("")} />
                    </td>
                  </tr>
                ) : (
                  <tr key={m.id} className={cls(!m.is_active && "is-off")}>
                    <th scope="row">
                      {m.name}
                      {!m.is_active && <small>중단 {formatDate(m.stopped_at)}</small>}
                      {m.note && <small>{m.note}</small>}
                    </th>
                    <td>{[m.dose, m.frequency].filter(Boolean).join(" · ") || "—"}</td>
                    <td>{m.purpose || "—"}</td>
                    <td>{m.prescriber || "—"}</td>
                    {!readOnly && (
                      <td className="table__acts">
                        {removing === m.id ? (
                          <>
                            삭제하시겠습니까?
                            <button type="button" className="link link--danger" onClick={() => void act(() => api(`/api/medications/${m.id}`, { method: "DELETE" }))}>
                              삭제
                            </button>
                            <button type="button" className="link" onClick={() => setRemoving("")}>
                              취소
                            </button>
                          </>
                        ) : (
                          <>
                            <button type="button" className="link" onClick={() => setMode(m.id)}>
                              수정
                            </button>
                            <button
                              type="button"
                              className="link"
                              onClick={() => void act(() => api(`/api/medications/${m.id}`, { method: "PATCH", body: { is_active: !m.is_active } }))}
                            >
                              {m.is_active ? "중단" : "재개"}
                            </button>
                            <button type="button" className="link" onClick={() => setRemoving(m.id)}>
                              삭제
                            </button>
                          </>
                        )}
                      </td>
                    )}
                  </tr>
                ),
              )}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
