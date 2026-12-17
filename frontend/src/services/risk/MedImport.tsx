import { useMemo, useRef, useState, type ChangeEvent } from "react";
import { api, errorMessages } from "../../api";
import { cls } from "../../format";
import type { Medication } from "../../types";
import { Notice } from "../../ui";
import { lastDates, propose, scan, type DrugBook, type Proposal, type Scan } from "./meds";
import { fileToText, UnreadableFile } from "./readFile";
import type { Catalog, FieldDef, Value, Values } from "./types";

let cachedBook: Promise<DrugBook> | null = null;
function loadBook(): Promise<DrugBook> {
  if (!cachedBook) {
    cachedBook = api<DrugBook>("/api/risk/drugs", { keepSession: true }).catch((e) => {
      cachedBook = null;
      throw e;
    });
  }
  return cachedBook;
}

interface Props {
  catalog: Catalog;
  values: Values;
  medications?: Medication[];
  onApply: (changes: [string, Value][]) => void;
  onText?: (text: string) => void;
}

const UNKNOWN_SHOWN = 12;

export default function MedImport({ catalog, values, medications, onApply, onText }: Props) {
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [errors, setErrors] = useState<string[]>([]);
  const [found, setFound] = useState<{ scan: Scan; proposals: Proposal[] } | null>(null);
  const [picked, setPicked] = useState<Set<string>>(new Set());
  const [applied, setApplied] = useState(0);
  const fileInput = useRef<HTMLInputElement>(null);

  const fields = useMemo(() => new Map<string, FieldDef>(catalog.fields.map((f) => [f.id, f])), [catalog]);
  const active = (medications ?? []).filter((m) => m.is_active);

  const run = async (source: string) => {
    if (!source.trim()) return;
    setBusy(true);
    setErrors([]);
    setApplied(0);
    onText?.(source);
    try {
      const book = await loadBook();
      const result = scan(source, book);
      const proposals = propose(result, book, fields, (id) => values[id] === true);
      setFound({ scan: result, proposals });
      setPicked(new Set(proposals.filter((p) => !p.old).map((p) => p.field)));
    } catch (e) {
      setErrors(errorMessages(e));
    } finally {
      setBusy(false);
    }
  };

  const onFile = async (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    setErrors([]);
    try {
      const content = await fileToText(file);
      setText(content);
      await run(content);
    } catch (err) {
      setFound(null);
      setErrors([err instanceof UnreadableFile ? err.message : "파일을 읽지 못했습니다. 내용을 복사해 붙여넣으십시오."]);
    }
  };

  const fromPatient = () => {
    const list = active.map((m) => [m.name, m.dose, m.frequency].filter(Boolean).join(" ")).join("\n");
    setText(list);
    void run(list);
  };

  const valueText = (id: string, value: boolean | string): string => {
    const f = fields.get(id);
    if (!f || value === true) return "";
    if (f.type === "enum") return f.options.find((o) => o.value === value)?.label ?? String(value);
    return `${value}${f.unit}`;
  };

  const apply = () => {
    if (!found) return;
    const changes: [string, Value][] = [];
    for (const p of found.proposals) {
      if (!picked.has(p.field)) continue;
      changes.push([p.field, p.value], ...p.extras);
    }
    onApply(changes);
    setApplied(found.proposals.filter((p) => picked.has(p.field)).length);
  };

  const dates = found ? lastDates(found.scan) : new Map<string, string>();
  const toggle = (field: string) =>
    setPicked((prev) => {
      const next = new Set(prev);
      if (next.has(field)) next.delete(field);
      else next.add(field);
      return next;
    });

  return (
    <details className="import">
      <summary>
        약 목록으로 입력<span>붙여넣기 · 파일</span>
      </summary>
      <div className="import__body">
        <label className="hp" htmlFor="med-paste">
          약 목록
        </label>
        <textarea
          id="med-paste"
          rows={5}
          value={text}
          maxLength={200000}
          spellCheck={false}
          placeholder={"약 이름 붙여넣기\n한 줄에 하나씩, 또는 조제 내역 표 그대로"}
          onChange={(e) => setText(e.target.value)}
        />
        <div className="row">
          <button type="button" className="btn" disabled={busy || !text.trim()} onClick={() => void run(text)}>
            약 찾기
          </button>
          <button type="button" className="btn btn--line" onClick={() => fileInput.current?.click()}>
            파일 선택
          </button>
          <input ref={fileInput} type="file" accept=".xlsx,.xls,.csv,.txt,.htm,.html" hidden onChange={(e) => void onFile(e)} />
          {active.length > 0 && (
            <button type="button" className="link" onClick={fromPatient}>
              환자 복용약 불러오기 ({active.length})
            </button>
          )}
        </div>
        <p className="import__note">
          서버로 전송되지 않음 · 파일 .xlsx .csv .txt
        </p>
        <Notice messages={errors} />

        {found && (
          <div className="import__result" aria-live="polite">
            {found.proposals.length === 0 ? (
              <p className="empty">해당하는 약 없음</p>
            ) : (
              <>
                <h3>
                  찾은 항목 <span>{found.proposals.length}</span>
                </h3>
                <ul className="import__list">
                  {found.proposals.map((p) => {
                    const f = fields.get(p.field);
                    const extra = p.extras
                      .map(([id, value]) => [fields.get(id)?.label, valueText(id, value)].filter(Boolean).join(" "))
                      .join(", ");
                    return (
                      <li key={p.field} className={cls(p.old && "is-old")}>
                        <label>
                          <input type="checkbox" checked={picked.has(p.field)} onChange={() => toggle(p.field)} />
                          <strong>{f?.label ?? p.field}</strong>
                          {valueText(p.field, p.value) && <em>{valueText(p.field, p.value)}</em>}
                        </label>
                        <span>
                          {[...new Set(p.drugs)].map((name) => (dates.has(name) ? `${name} (${dates.get(name)?.replaceAll("-", ".")})` : name)).join(", ")}
                          {extra && <small>함께 반영: {extra}</small>}
                          {p.old && <small>90일보다 오래된 조제</small>}
                        </span>
                      </li>
                    );
                  })}
                </ul>
              </>
            )}

            {found.scan.skipped.length > 0 && (
              <p className="import__aside">
                <strong>제외 {found.scan.skipped.length}</strong>
                외용·점안·흡입제: {[...new Set(found.scan.skipped.map((s) => s.line.replace(/\s+/g, " ").slice(0, 40)))].join(" / ")}
              </p>
            )}
            {found.scan.unknown.length > 0 && (
              <details className="import__aside">
                <summary>
                  <strong>인식하지 못한 줄 {found.scan.unknown.length}</strong>
                </summary>
                <ul>
                  {found.scan.unknown.slice(0, UNKNOWN_SHOWN).map((line) => (
                    <li key={line}>{line.length > 70 ? `${line.slice(0, 70)}…` : line}</li>
                  ))}
                  {found.scan.unknown.length > UNKNOWN_SHOWN && <li>외 {found.scan.unknown.length - UNKNOWN_SHOWN}줄</li>}
                </ul>
              </details>
            )}

            {found.proposals.length > 0 && (
              <div className="row">
                <button type="button" className="btn" disabled={picked.size === 0} onClick={apply}>
                  입력에 반영
                </button>
                <span className="small muted">최근 1개월 이내 사용 약만 선택</span>
              </div>
            )}
            <Notice kind="done" messages={applied > 0 ? [`${applied}개 항목 반영됨`] : []} />
          </div>
        )}
      </div>
    </details>
  );
}
