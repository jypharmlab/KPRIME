import { useEffect, useState, type FormEvent } from "react";
import { api, errorMessages } from "../../api";
import type { Choice, RecordFull } from "../../types";
import { Notice, Picks, Seg, TextArea } from "../../ui";

const MODES = [
  { value: "visit", label: "방문" },
  { value: "pharmacy", label: "약국 내 상담" },
  { value: "phone", label: "전화" },
  { value: "video", label: "화상" },
];

function today(): string {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

export function dayLabel(day: string | undefined): string {
  return day ? day.replaceAll("-", ".") : "—";
}

export function ConsultForm({ patientId, onSaved, onCancel }: { patientId: string; onSaved: () => void; onCancel: () => void }) {
  const [problemOptions, setProblemOptions] = useState<Choice[]>([]);
  const [date, setDate] = useState(today());
  const [mode, setMode] = useState("");
  const [problems, setProblems] = useState<string[]>([]);
  const [content, setContent] = useState("");
  const [plan, setPlan] = useState("");
  const [nextDate, setNextDate] = useState("");
  const [errors, setErrors] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api<{ problems: Choice[] }>("/api/cases/options")
      .then((o) => setProblemOptions(o.problems))
      .catch(() => undefined);
  }, []);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setErrors([]);
    try {
      await api(`/api/patients/${patientId}/records`, {
        method: "POST",
        body: { service: "consult", inputs: { date, mode, problems, content, plan, next_date: nextDate } },
      });
      onSaved();
    } catch (err) {
      setErrors(errorMessages(err));
      setBusy(false);
    }
  };

  return (
    <form className="editor" onSubmit={submit}>
      <div className="row">
        <div className="field field--short">
          <label htmlFor="consult-date">상담일</label>
          <input id="consult-date" type="date" value={date} max={today()} onChange={(e) => setDate(e.target.value)} />
        </div>
        <Seg name="consult-mode" label="방식" value={mode} options={MODES} onChange={setMode} />
      </div>
      {problemOptions.length > 0 && (
        <Picks name="consult-problems" label="발견한 약물 관련 문제" values={problems} options={problemOptions} onChange={setProblems} />
      )}
      <TextArea id="consult-content" label="상담 내용" value={content} onChange={setContent} maxLength={3000} rows={5} help="환자 이름·주민등록번호는 적지 않습니다" />
      <TextArea id="consult-plan" label="계획 (선택)" value={plan} onChange={setPlan} maxLength={1000} rows={3} />
      <div className="field field--short">
        <label htmlFor="consult-next">다음 상담일 (선택)</label>
        <input id="consult-next" type="date" value={nextDate} min={date} onChange={(e) => setNextDate(e.target.value)} />
      </div>
      <Notice messages={errors} />
      <div className="row">
        <button type="submit" className="btn" disabled={busy || !date || !mode || content.trim().length < 5}>
          기록 저장
        </button>
        <button type="button" className="btn btn--line" onClick={onCancel}>
          취소
        </button>
        <span className="small muted">저장 후에는 수정할 수 없습니다.</span>
      </div>
    </form>
  );
}

export function ConsultRecordBody({ record }: { record: RecordFull }) {
  const inputs = record.inputs;
  const text = (key: string) => (typeof inputs[key] === "string" ? (inputs[key] as string) : "");
  const problems = record.results.problem_labels ?? [];
  return (
    <div className="narrow">
      <dl className="spec">
        <div>
          <dt>상담일</dt>
          <dd>{dayLabel(text("date"))}</dd>
        </div>
        <div>
          <dt>방식</dt>
          <dd>{record.results.mode_label ?? "—"}</dd>
        </div>
        <div>
          <dt>약물 관련 문제</dt>
          <dd>
            {problems.length === 0 ? (
              "—"
            ) : (
              <ul className="chips">
                {problems.map((p) => (
                  <li key={p}>{p}</li>
                ))}
              </ul>
            )}
          </dd>
        </div>
        <div>
          <dt>다음 상담일</dt>
          <dd>{dayLabel(text("next_date"))}</dd>
        </div>
      </dl>
      <div className="prose">
        <h2>상담 내용</h2>
        <p>{text("content")}</p>
        {text("plan") && (
          <>
            <h2>계획</h2>
            <p>{text("plan")}</p>
          </>
        )}
      </div>
    </div>
  );
}

export function ConsultSummary({ summary }: { summary: { text?: string; problems?: string[]; next_date?: string } }) {
  return (
    <div className="consult-sum">
      <span>{summary.text}</span>
      {(summary.problems?.length ?? 0) > 0 && (
        <ul className="chips">
          {summary.problems?.map((p) => (
            <li key={p}>{p}</li>
          ))}
        </ul>
      )}
      {summary.next_date && <small>다음 상담 {dayLabel(summary.next_date)}</small>}
    </div>
  );
}
