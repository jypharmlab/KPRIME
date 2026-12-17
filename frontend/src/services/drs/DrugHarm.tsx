import { useEffect, useRef, useState, type ChangeEvent } from "react";
import { Link, useLocation } from "react-router-dom";
import { api, ApiError, errorMessages } from "../../api";
import Flag, { type FlagKind } from "../../Flag";
import { cls } from "../../format";
import Icon from "../../Icon";
import type { Medication } from "../../types";
import { Notice, Seg } from "../../ui";
import { fileToText, UnreadableFile } from "../risk/readFile";
import { drsStore, useDrsState, type DrsResult, type DrsState, type Harm, type Interaction } from "./drs";
import { scanMeds, toRequest, type DrsBook, type MedLine, type Route } from "./scan";

let cachedBook: Promise<DrsBook> | null = null;
function loadBook(): Promise<DrsBook> {
  if (!cachedBook) {
    cachedBook = api<DrsBook>("/api/drs/ingredients", { keepSession: true }).catch((e) => {
      cachedBook = null;
      throw e;
    });
  }
  return cachedBook;
}

export async function scanIntoStore(text: string): Promise<void> {
  const book = await loadBook();
  const { lines, unknown } = scanMeds(text, book);
  drsStore.set({ text, lines, unknown, scanned: true });
}

export function medicationText(medications: Medication[]): string {
  return medications
    .filter((m) => m.is_active)
    .map((m) => [m.name, m.dose, m.frequency].filter(Boolean).join(" "))
    .join("\n");
}

const LEVEL: Record<string, FlagKind> = { low: "low", mid: "intermediate", high: "high" };

interface Scored {
  result: DrsResult | null;
  errors: string[];
  busy: boolean;
}

function useScore(age: number | null, sex: string, state: DrsState): Scored {
  const [scored, setScored] = useState<Scored>({ result: null, errors: [], busy: false });
  const egfr = state.egfr.trim() === "" ? null : Number(state.egfr);
  const ready = age !== null && (sex === "M" || sex === "F") && state.lines.length > 0 && (egfr === null || Number.isFinite(egfr));
  const body = ready
    ? JSON.stringify({
        age,
        sex,
        egfr,
        hypona_history: state.hypona === "" ? null : state.hypona === "yes",
        meds: toRequest(state.lines),
      })
    : "";

  useEffect(() => {
    if (!body) {
      setScored({ result: null, errors: [], busy: false });
      return;
    }
    const controller = new AbortController();
    setScored((prev) => ({ ...prev, busy: true }));
    const timer = setTimeout(() => {
      api<DrsResult>("/api/drs/score", { method: "POST", body: JSON.parse(body), signal: controller.signal, keepSession: true })
        .then((result) => setScored({ result, errors: [], busy: false }))
        .catch((e: Error) => {
          if (e.name === "AbortError") return;
          setScored({ result: null, errors: e instanceof ApiError ? errorMessages(e) : ["계산 서버에 연결하지 못했습니다."], busy: false });
        });
    }, 200);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [body]);
  return scored;
}

function HarmMeter({ harm }: { harm: Harm }) {
  const scale = harm.scale;
  const value = harm.value ?? 0;
  if (!scale || !harm.group) return null;
  const index = harm.group === "high" ? 2 : harm.group === "mid" ? 1 : 0;
  const [from, to] = [
    [scale.low, scale.mid],
    [scale.mid, scale.high],
    [scale.high, Math.max(value, scale.high * 1.5 + 1)],
  ][index];
  const within = Math.min(0.94, Math.max(0.06, (value - from) / (to - from || 1)));
  const edge = (n: number, first: boolean) => `${n}${scale.over || (first && n === 0) ? " 초과" : "점 이상"}`;
  const legend: [string, string, string][] = [
    ["low", "저위험", edge(scale.low, true)],
    ["intermediate", "중위험", edge(scale.mid, false)],
    ["high", "고위험", edge(scale.high, false)],
  ];
  return (
    <div className="meter" role="img" aria-label={`${value}점, ${harm.group_label}`}>
      <div className="meter__track">
        {legend.map(([level], i) => (
          <span key={level} className={cls("meter__seg", `meter__seg--${level}`, i === index && "is-active")} />
        ))}
        <span className="meter__mark" style={{ left: `${((index + within) / 3) * 100}%` }} />
      </div>
      <div className="meter__legend" aria-hidden="true">
        {legend.map(([level, label, range], i) => (
          <span key={level} className={cls(i === index && "is-active")}>
            <strong>{label}</strong>
            {range}
          </span>
        ))}
      </div>
    </div>
  );
}

function HarmCard({ harm, collapsed, onToggle }: { harm: Harm; collapsed: boolean; onToggle: () => void }) {
  const level = harm.group ? LEVEL[harm.group] : null;
  const bodyId = `drs-${harm.id}`;
  const drugs = harm.drugs ?? [];
  const addons = (harm.addons ?? []).filter((a) => a.value !== 0);
  return (
    <article className={cls("row", "row--ok", level && `row--${level}`, collapsed && "is-collapsed")}>
      <h4 className="row__heading">
        <button type="button" className="row__head" aria-expanded={!collapsed} aria-controls={bodyId} onClick={onToggle}>
          <span className="row__titles">
            <span className="row__title">{harm.title}</span>
            <span className="row__sub">{harm.outcome}</span>
          </span>
          <span className="row__result">
            <span className="row__value">
              {harm.value}
              <small>점</small>
            </span>
            {level ? <Flag kind={level} label={harm.group_label ?? ""} /> : <Flag kind="soon" label="기준 확정 전" />}
          </span>
          <Icon name="chevron" size={18} className="row__chevron" />
        </button>
      </h4>
      {!collapsed && (
        <div className="row__body" id={bodyId}>
          <HarmMeter harm={harm} />
          {harm.basis && <p className="row__text">{harm.basis}</p>}
          <div className="ledger" role="group" aria-label="점수 구성">
            <div className="ledger__cap">
              {harm.kind === "sum" && harm.status === "ok" ? "약물 점수와 가산점" : "약물 점수"}
              {harm.model && <span>{harm.model}</span>}
            </div>
            <ul>
              {drugs.map((row) => (
                <li key={`${row.name}-${row.note}`}>
                  <span className="ledger__label">
                    {row.name}
                    {row.note && <small>{row.note}</small>}
                  </span>
                  <span className="ledger__dots" aria-hidden="true" />
                  <span className="ledger__value">{row.score}</span>
                </li>
              ))}
              {addons.map((row) => (
                <li key={row.label} className="is-addon">
                  <span className="ledger__label">{row.label}</span>
                  <span className="ledger__dots" aria-hidden="true" />
                  <span className="ledger__value">{row.value}</span>
                </li>
              ))}
            </ul>
            <div className="ledger__total">
              <span>{harm.kind === "sum" && harm.status === "ok" ? "총점" : "약물총점"}</span>
              <span>{harm.total}점</span>
            </div>
          </div>
          {(harm.notes ?? []).map((note) => (
            <p key={note} className="row__note">
              <Icon name="info" size={15} />
              <span>{note}</span>
            </p>
          ))}
        </div>
      )}
    </article>
  );
}

function Interactions({ items }: { items: Interaction[] }) {
  return (
    <ul className="ddilist">
      {items.map((item) => (
        <li key={`${item.a}|${item.b}`}>
          <p>
            <strong>
              {item.a} + {item.b}
            </strong>
            <Flag kind={item.score === 2 ? "high" : "intermediate"} label={item.label} />
          </p>
          {item.effect && <span>{item.effect}</span>}
          {item.criteria && <small>{item.criteria}</small>}
        </li>
      ))}
    </ul>
  );
}

const shownHarms = (result: DrsResult | null): Harm[] => (result?.harms ?? []).filter((h) => h.status === "ok" || h.status === "no_cutoff");

export function DrsSummary({ age, sex }: { age: number | null; sex: string }) {
  const state = useDrsState();
  const location = useLocation();
  const { result, errors } = useScore(age, sex, state);
  const to = { pathname: "/risk/drugs", search: location.search };
  const harms = shownHarms(result);
  const ddi = result?.ddi ?? [];
  const banned = ddi.filter((d) => d.score === 2).length;

  return (
    <section className="sheet__group" aria-label="약물 위해 점수">
      <h3>
        약물 위해 점수 {result?.eligible && <span>{harms.length}</span>}
        <Link to={to}>
          {state.lines.length > 0 ? "내역" : "약 목록 입력"}
          <Icon name="arrowRight" size={13} />
        </Link>
      </h3>
      {errors.length > 0 ? (
        <p className="sheet__lead">{errors[0]}</p>
      ) : state.lines.length === 0 ? (
        <p className="sheet__lead">약 목록을 넣으면 계산됩니다.</p>
      ) : age === null || !sex ? (
        <p className="sheet__lead">나이·성별 입력 후 계산됩니다.</p>
      ) : !result ? (
        <p className="sheet__lead">계산 중</p>
      ) : !result.eligible ? (
        <p className="sheet__lead">{result.reason}</p>
      ) : (
        <>
          {harms.length === 0 && ddi.length === 0 && <p className="sheet__lead">표시할 위해 없음</p>}
          <ul className="drslines">
            {harms.map((harm) => (
              <li key={harm.id}>
                <Link to={{ ...to, hash: `#${harm.id}` }}>
                  <span>{harm.title}</span>
                  <b>
                    {harm.value}
                    <small>점</small>
                  </b>
                  {harm.group ? <Flag kind={LEVEL[harm.group]} label={harm.group_label ?? ""} /> : <Flag kind="soon" label="기준 확정 전" />}
                </Link>
              </li>
            ))}
            {ddi.length > 0 && (
              <li>
                <Link to={{ ...to, hash: "#ddi" }}>
                  <span>약물 상호작용</span>
                  <b>
                    {ddi.length}
                    <small>쌍</small>
                  </b>
                  {banned > 0 ? <Flag kind="high" label={`병용 금기 ${banned}`} /> : <Flag kind="intermediate" label="치료 변경 고려" />}
                </Link>
              </li>
            )}
          </ul>
        </>
      )}
    </section>
  );
}

const ROUTES: { value: Route; label: string }[] = [
  { value: "oral", label: "경구" },
  { value: "inj", label: "주사" },
  { value: "topical", label: "외용" },
];
const UNKNOWN_SHOWN = 12;

interface PageProps {
  age: string;
  sex: string;
  onAge: (value: string) => void;
  onSex: (value: "M" | "F") => void;
  sexLocked: boolean;
  medications?: Medication[];
}

export default function DrsPage({ age, sex, onAge, onSex, sexLocked, medications }: PageProps) {
  const state = useDrsState();
  const location = useLocation();
  const [busy, setBusy] = useState(false);
  const [errors, setErrors] = useState<string[]>([]);
  const [collapsed, setCollapsed] = useState<Set<string>>(new Set());
  const fileInput = useRef<HTMLInputElement>(null);
  const ageNumber = /^\d{1,3}$/.test(age.trim()) ? Number(age) : null;
  const { result, errors: scoreErrors, busy: scoring } = useScore(ageNumber, sex, state);
  const active = (medications ?? []).filter((m) => m.is_active);
  const harms = shownHarms(result);
  const ddi = result?.ddi ?? [];

  const target = location.hash.slice(1);
  useEffect(() => {
    if (!target || !result) return;
    document.getElementById(target === "ddi" ? "drs-ddi" : `drs-${target}`)?.scrollIntoView({ behavior: "smooth", block: "center" });
  }, [target, result]);

  const run = async (text: string) => {
    if (!text.trim()) return;
    setBusy(true);
    setErrors([]);
    try {
      await scanIntoStore(text);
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
      await run(content);
    } catch (err) {
      setErrors([err instanceof UnreadableFile ? err.message : "파일을 읽지 못했습니다. 내용을 복사해 붙여넣으십시오."]);
    }
  };

  const edit = (id: number, patch: Partial<MedLine>) =>
    drsStore.set({ lines: state.lines.map((line) => (line.id === id ? { ...line, ...patch } : line)) });
  const toggle = (id: string) =>
    setCollapsed((prev) => {
      const next = new Set(prev);
      if (!next.delete(id)) next.add(id);
      return next;
    });

  return (
    <div className="layout">
      <div className="form drsform">
        <section className="block">
          <h2 className="block__title">환자</h2>
          <div className="drsform__who">
            <div className="field field--short">
              <label htmlFor="drs-age">나이</label>
              <input id="drs-age" type="text" inputMode="numeric" value={age} maxLength={3} onChange={(e) => onAge(e.target.value)} />
            </div>
            {sexLocked ? (
              <div className="field">
                <span className="field__label">성별</span>
                <span className="drsform__fixed">{sex === "M" ? "남성" : "여성"}</span>
              </div>
            ) : (
              <Seg
                name="drs-sex"
                label="성별"
                value={sex === "M" || sex === "F" ? sex : ""}
                options={[
                  { value: "M", label: "남성" },
                  { value: "F", label: "여성" },
                ]}
                onChange={onSex}
              />
            )}
            <div className="field field--short">
              <label htmlFor="drs-egfr">eGFR (선택)</label>
              <input
                id="drs-egfr"
                type="text"
                inputMode="decimal"
                value={state.egfr}
                maxLength={5}
                placeholder="mL/min/1.73㎡"
                onChange={(e) => drsStore.set({ egfr: e.target.value })}
              />
            </div>
            <Seg
              name="drs-hypona"
              label="6개월 내 혈청 Na 130 미만"
              value={state.hypona === "" ? "unknown" : state.hypona}
              options={[
                { value: "unknown", label: "모름" },
                { value: "no", label: "없음" },
                { value: "yes", label: "있음" },
              ]}
              onChange={(v) => drsStore.set({ hypona: v === "unknown" ? "" : v })}
            />
          </div>
        </section>

        <section className="block">
          <h2 className="block__title">
            약 목록 {state.lines.length > 0 && <span>{state.lines.length}</span>}
          </h2>
          <label className="hp" htmlFor="drs-text">
            약 목록
          </label>
          <textarea
            id="drs-text"
            className="drsform__text"
            rows={6}
            value={state.text}
            maxLength={200000}
            spellCheck={false}
            placeholder={"약 이름 붙여넣기\n한 줄에 하나씩: 쿠에티아핀 25 mg 1일 2회"}
            onChange={(e) => drsStore.set({ text: e.target.value })}
          />
          <div className="row">
            <button type="button" className="btn" disabled={busy || !state.text.trim()} onClick={() => void run(state.text)}>
              약 찾기
            </button>
            <button type="button" className="btn btn--line" onClick={() => fileInput.current?.click()}>
              파일 선택
            </button>
            <input ref={fileInput} type="file" accept=".xlsx,.xls,.csv,.txt,.htm,.html" hidden onChange={(e) => void onFile(e)} />
            {active.length > 0 && (
              <button type="button" className="link" onClick={() => void run(medicationText(active))}>
                환자 복용약 불러오기 ({active.length})
              </button>
            )}
          </div>
          <p className="import__note">약 목록의 글은 서버로 전송되지 않음 · 성분명 기준 · 파일 .xlsx .csv .txt</p>
          <Notice messages={errors} />

          {state.scanned && state.lines.length === 0 && <p className="empty">알아본 약 없음</p>}
          {state.lines.length > 0 && (
            <div className="tablewrap">
              <table className="table medlines">
                <thead>
                  <tr>
                    <th scope="col">성분</th>
                    <th scope="col">경로</th>
                    <th scope="col">1일 용량 (mg)</th>
                    <th scope="col">
                      <span className="hp">삭제</span>
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {state.lines.map((line) => (
                    <tr key={line.id}>
                      <th scope="row">
                        {line.labels.join(" + ")}
                        <small>{line.text}</small>
                      </th>
                      <td>
                        <select value={line.route} aria-label={`${line.labels.join(" + ")} 투여경로`} onChange={(e) => edit(line.id, { route: e.target.value as Route })}>
                          {ROUTES.map((r) => (
                            <option key={r.value} value={r.value}>
                              {r.label}
                            </option>
                          ))}
                        </select>
                      </td>
                      <td>
                        {line.keys.length === 1 ? (
                          <input
                            type="text"
                            inputMode="decimal"
                            value={line.daily}
                            maxLength={8}
                            placeholder="1일 mg"
                            aria-label={`${line.labels[0]} 1일 용량 (mg)`}
                            onChange={(e) => edit(line.id, { daily: e.target.value })}
                          />
                        ) : (
                          <span className="muted">복합제</span>
                        )}
                      </td>
                      <td>
                        <button
                          type="button"
                          className="link link--danger"
                          aria-label={`${line.labels.join(" + ")} 삭제`}
                          onClick={() => drsStore.set({ lines: state.lines.filter((l) => l.id !== line.id) })}
                        >
                          삭제
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          {state.lines.length > 0 && <p className="import__note">1일 용량은 섬망 점수에만 쓰임 · 비워 두면 노인 기준 용량으로 가정</p>}
          {state.unknown.length > 0 && (
            <details className="import__aside">
              <summary>
                <strong>알아보지 못한 줄 {state.unknown.length}</strong>
              </summary>
              <ul>
                {state.unknown.slice(0, UNKNOWN_SHOWN).map((line) => (
                  <li key={line}>{line.length > 70 ? `${line.slice(0, 70)}…` : line}</li>
                ))}
                {state.unknown.length > UNKNOWN_SHOWN && <li>외 {state.unknown.length - UNKNOWN_SHOWN}줄</li>}
              </ul>
            </details>
          )}
        </section>
      </div>

      <aside className={cls("sheet", scoring && result && "is-stale")} aria-label="약물 위해 점수 결과" aria-busy={scoring}>
        <header className="sheet__head">
          <h2>결과</h2>
          {result?.eligible && <span className="sheet__tag">{result.age_band}</span>}
        </header>
        <Notice messages={scoreErrors} />
        {state.lines.length === 0 ? (
          <p className="sheet__lead">약 목록을 넣으면 계산됩니다.</p>
        ) : ageNumber === null || !sex ? (
          <p className="sheet__lead">나이·성별 입력 후 계산됩니다.</p>
        ) : !result ? (
          scoreErrors.length === 0 && <p className="sheet__lead">계산 중</p>
        ) : !result.eligible ? (
          <p className="sheet__lead">{result.reason}</p>
        ) : (
          <>
            <dl className="tally" aria-live="polite">
              <div>
                <dt>표시</dt>
                <dd>{harms.length}</dd>
              </div>
              <div className={cls((result.counts?.high ?? 0) > 0 && "is-high")}>
                <dt>고위험</dt>
                <dd>{result.counts?.high ?? 0}</dd>
              </div>
              <div className={cls(ddi.length > 0 && "is-todo")}>
                <dt>상호작용</dt>
                <dd>{ddi.length}</dd>
              </div>
            </dl>
            {harms.length === 0 && <p className="sheet__lead">표시할 위해 없음</p>}
            {harms.length > 0 && (
              <section className="sheet__group" aria-label="위해별 점수">
                <h3>
                  위해별 점수 <span>{harms.length}</span>
                </h3>
                {harms.map((harm) => (
                  <HarmCard key={harm.id} harm={harm} collapsed={collapsed.has(harm.id)} onToggle={() => toggle(harm.id)} />
                ))}
              </section>
            )}
            {ddi.length > 0 && (
              <section className="sheet__group" id="drs-ddi" aria-label="약물 상호작용">
                <h3>
                  약물 상호작용 <span>{ddi.length}</span>
                </h3>
                <Interactions items={ddi} />
              </section>
            )}
            <p className="sheet__note">참조군이거나 적용 대상이 아닌 위해는 표시하지 않음 · 65세 이상 대상 · 연구용</p>
          </>
        )}
      </aside>
    </div>
  );
}
