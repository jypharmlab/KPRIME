import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link, NavLink, useLocation, useNavigate, useSearchParams } from "react-router-dom";
import { api, ApiError, errorMessages } from "../../api";
import { useAuth } from "../../auth";
import { cls, formatDate, patientLine } from "../../format";
import Icon from "../../Icon";
import type { PatientDetail, RecordBrief, RecordFull } from "../../types";
import { Loading, Notice, PageHead, useTitle } from "../../ui";
import { drsStore } from "../drs/drs";
import DrsPage, { DrsSummary, medicationText, scanIntoStore } from "../drs/DrugHarm";
import { useCatalog } from "./catalog";
import { buildSheet, fieldError, initialValues, numberOf, resolveForm } from "./logic";
import MedImport from "./MedImport";
import ModelGuide from "./ModelGuide";
import PatientForm from "./PatientForm";
import ResultsPanel from "./ResultsPanel";
import type { Catalog, Result, Value, Values } from "./types";

const NO_FIELDS = new Set<string>();
const LOCKED_FOR_PATIENT = new Set(["sex"]);

function toFormValues(catalog: Catalog, inputs: Record<string, boolean | number | string>): Values {
  const values: Values = {};
  for (const f of catalog.fields) {
    const v = inputs[f.id];
    if (v === undefined || v === null) continue;
    values[f.id] = typeof v === "number" ? String(v) : v;
  }
  return values;
}

export default function RiskPage() {
  const { catalog, error: loadError, retry: reload } = useCatalog();
  const location = useLocation();
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const signedIn = Boolean(useAuth().user);
  const patientId = signedIn ? params.get("patient") : null;
  const path = location.pathname.replace(/\/$/, "");
  const showGuide = path.endsWith("/models");
  const showDrugs = path.endsWith("/drugs");
  useTitle(showGuide ? "모델 안내" : showDrugs ? "약물 위해 점수" : "위해 예측");

  const [values, setValues] = useState<Values>({});
  const [base, setBase] = useState<Values>({});
  const [patient, setPatient] = useState<PatientDetail | null>(null);
  const [carried, setCarried] = useState<RecordBrief | null>(null);
  const [patientErrors, setPatientErrors] = useState<string[]>([]);
  const [prepared, setPrepared] = useState(false);

  const [results, setResults] = useState<Result[] | null>(null);
  const [serverErrors, setServerErrors] = useState<string[]>([]);
  const [stale, setStale] = useState(false);
  const [failed, setFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const [shownProblems, setShownProblems] = useState<string[]>([]);
  const [flash, setFlash] = useState<string | null>(null);
  const [undo, setUndo] = useState<Values | null>(null);
  const [resultsInView, setResultsInView] = useState(true);
  const [note, setNote] = useState("");
  const [saving, setSaving] = useState(false);
  const [saveErrors, setSaveErrors] = useState<string[]>([]);
  const railRef = useRef<HTMLElement>(null);
  const calcScroll = useRef(0);

  useEffect(() => {
    if (!catalog) return;
    let alive = true;
    const empty = initialValues(catalog.fields);
    setPrepared(false);
    setPatientErrors([]);
    setCarried(null);
    setResults(null);
    drsStore.claim(patientId ?? "");
    if (!patientId) {
      setPatient(null);
      setBase(empty);
      setValues(empty);
      setPrepared(true);
      return;
    }
    (async () => {
      const found = await api<PatientDetail>(`/api/patients/${patientId}`);
      const who: Values = { sex: found.sex, ...(found.age !== null ? { age: String(found.age) } : {}) };
      const basics: Values = { ...empty, ...who };
      let start = basics;
      const last = found.records.find((r) => r.service === "risk");
      if (last) {
        const record = await api<RecordFull>(`/api/records/${last.id}`);
        start = { ...empty, ...toFormValues(catalog, record.inputs as Record<string, boolean | number | string>), ...who };
      }
      if (!alive) return;
      const listed = medicationText(found.medications ?? []);
      if (listed && !drsStore.get().scanned) void scanIntoStore(listed).catch(() => undefined);
      setPatient(found);
      setCarried(last ?? null);
      setBase(basics);
      setValues(start);
      setPrepared(true);
    })().catch((e) => alive && setPatientErrors(errorMessages(e)));
    return () => {
      alive = false;
    };
  }, [catalog, patientId]);

  useEffect(() => {
    if (!showGuide) window.scrollTo(0, calcScroll.current);
  }, [showGuide]);

  const fieldById = useMemo(() => new Map((catalog?.fields ?? []).map((f) => [f.id, f])), [catalog]);
  const age = numberOf(fieldById.get("age"), values.age);

  const form = useMemo(() => (catalog ? resolveForm(catalog, values, age) : null), [catalog, values, age]);
  const visible = form?.visible ?? NO_FIELDS;

  const required = useMemo(() => {
    const ids = new Set(["age", "sex"]);
    const excluded = new Set((results ?? []).filter((r) => r.status === "not_applicable").map((r) => r.id));
    for (const m of form?.active ?? []) if (!excluded.has(m.id)) for (const id of m.required) ids.add(id);
    return ids;
  }, [form, results]);

  const usedBy = useMemo(() => {
    const map = new Map<string, string>();
    const models = (catalog?.models ?? []).filter((m) => m.available);
    for (const f of catalog?.fields ?? []) {
      const titles = models.filter((m) => m.fields.includes(f.id) || m.requires.includes(f.id)).map((m) => m.title);
      if (titles.length > 0) map.set(f.id, `사용하는 모델: ${titles.join(", ")}`);
    }
    return map;
  }, [catalog]);

  const errors = useMemo(() => {
    const map = new Map<string, string>();
    for (const f of catalog?.fields ?? []) {
      const message = visible.has(f.id) ? fieldError(f, values[f.id]) : null;
      if (message) map.set(f.id, message);
    }
    return map;
  }, [catalog, values, visible]);

  const inputs = useMemo(() => {
    const out: Record<string, boolean | number | string> = {};
    for (const f of catalog?.fields ?? []) {
      const v = values[f.id];
      if (!visible.has(f.id) || v === undefined || v === "" || v === false) continue;
      if (f.type === "int" || f.type === "number") {
        const n = numberOf(f, v);
        if (n !== null) out[f.id] = n;
      } else {
        out[f.id] = v;
      }
    }
    return out;
  }, [catalog, values, visible]);

  const ready = prepared && inputs.age !== undefined && inputs.sex !== undefined;
  const inputsKey = JSON.stringify(inputs);

  useEffect(() => {
    if (!ready) {
      setStale(true);
      const timer = setTimeout(() => {
        setResults(null);
        setServerErrors([]);
        setStale(false);
        setFailed(false);
      }, 600);
      return () => clearTimeout(timer);
    }
    const controller = new AbortController();
    const slow = setTimeout(() => setStale(true), 250);
    const timer = setTimeout(() => {
      api<{ results: Result[] }>("/api/risk/predict", {
        method: "POST",
        body: { patient: JSON.parse(inputsKey) },
        signal: controller.signal,
      })
        .then((r) => {
          setResults(r.results);
          setServerErrors([]);
          setStale(false);
          setFailed(false);
        })
        .catch((e: Error) => {
          if (e.name === "AbortError") return;
          const inputProblem = e instanceof ApiError && e.status === 422;
          setServerErrors(errorMessages(e));
          setStale(true);
          setFailed(!inputProblem);
        })
        .finally(() => clearTimeout(slow));
    }, 150);
    return () => {
      clearTimeout(timer);
      clearTimeout(slow);
      controller.abort();
    };
  }, [inputsKey, ready, attempt]);

  const retry = useCallback(() => setAttempt((n) => n + 1), []);
  useEffect(() => {
    if (!failed) return;
    window.addEventListener("online", retry);
    const timer = setInterval(retry, 5000);
    return () => {
      window.removeEventListener("online", retry);
      clearInterval(timer);
    };
  }, [failed, retry]);

  const problemsKey = JSON.stringify([
    ...[...errors].map(([id, message]) => `${fieldById.get(id)?.label ?? id}: ${message}`),
    ...serverErrors,
  ]);
  useEffect(() => {
    const list: string[] = JSON.parse(problemsKey);
    if (list.length === 0) {
      setShownProblems([]);
      return;
    }
    const timer = setTimeout(() => setShownProblems(list), 700);
    return () => clearTimeout(timer);
  }, [problemsKey]);

  useEffect(() => {
    if (!undo) return;
    const timer = setTimeout(() => setUndo(null), 7000);
    return () => clearTimeout(timer);
  }, [undo]);

  useEffect(() => {
    const rail = railRef.current;
    if (!prepared || !rail) return;
    const observer = new IntersectionObserver(([entry]) => setResultsInView(entry.isIntersecting), {
      rootMargin: "0px 0px -96px 0px",
    });
    observer.observe(rail);
    return () => observer.disconnect();
  }, [prepared]);

  const change = useCallback((id: string, value: Value) => {
    setValues((prev) => ({ ...prev, [id]: value }));
    setUndo(null);
    setSaveErrors([]);
  }, []);

  const jumpTo = useCallback((id: string) => {
    const el = document.getElementById(`field-${id}`);
    if (!el) return;
    el.scrollIntoView({ behavior: "smooth", block: "center" });
    el.querySelector<HTMLElement>("input, select")?.focus({ preventScroll: true });
    setFlash(id);
    setTimeout(() => setFlash((current) => (current === id ? null : current)), 1800);
  }, []);

  const sheet = useMemo(() => {
    if (!catalog) return null;
    const known = new Set(catalog.models.map((m) => m.id));
    return buildSheet(catalog.models, results && results.filter((r) => known.has(r.id)));
  }, [results, catalog]);

  if (loadError) {
    return (
      <div className="fatal" role="alert">
        <p>{loadError}</p>
        <button type="button" className="btn" onClick={reload}>
          다시 시도
        </button>
      </div>
    );
  }
  if (patientErrors.length > 0) {
    return (
      <>
        <PageHead title="위해 예측" />
        <Notice messages={patientErrors} />
        <p>
          <Link to="/patients">환자 목록</Link>
        </p>
      </>
    );
  }
  if (!catalog || !form || !sheet || !prepared) return <Loading />;

  const fieldLabel = (id: string) => fieldById.get(id)?.label ?? id;
  const availableCount = catalog.models.filter((m) => m.available).length;
  const dirty = Object.keys({ ...values, ...base }).some((id) => {
    const v = values[id];
    return (v === false || v === "" ? undefined : v) !== base[id];
  });
  const dockShown = !showGuide && !showDrugs && sheet.computed && !resultsInView;
  const canSave = Boolean(patient) && sheet.ok.length > 0 && !stale && !failed && errors.size === 0 && !saving;

  const reset = () => {
    setUndo(values);
    setValues(base);
    setResults(null);
    setCarried(null);
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  const save = async () => {
    if (!patient) return;
    setSaving(true);
    setSaveErrors([]);
    try {
      await api(`/api/patients/${patient.id}/records`, { method: "POST", body: { service: "risk", inputs, note } });
      navigate(`/patients/${patient.id}`, { state: { flash: "저장되었습니다." } });
    } catch (e) {
      setSaveErrors(errorMessages(e));
      setSaving(false);
    }
  };

  const openGuide = () => {
    calcScroll.current = window.scrollY;
  };

  return (
    <>
      {showGuide && (
        <>
          <p className="crumb">
            <Link to={{ pathname: "/risk", search: location.search }}>
              <Icon name="arrowLeft" size={13} weight={2.4} />
              위해 예측
            </Link>
          </p>
          <ModelGuide catalog={catalog} focus={location.hash.slice(1)} />
        </>
      )}

      <div hidden={showGuide}>
        <PageHead title="위해 예측">
          {!showDrugs && (
            <>
              <Link to={{ pathname: "/risk/models", search: location.search }} onClick={openGuide}>
                모델 안내 ({availableCount}/{catalog.models.length} 사용 가능)
                <Icon name="arrowRight" size={13} weight={2.4} />
              </Link>
              <button type="button" className="btn btn--line" onClick={reset} disabled={!dirty}>
                <Icon name="reset" size={15} />
                입력 초기화
              </button>
            </>
          )}
        </PageHead>
        <nav className="tabs" aria-label="위해 예측 메뉴">
          <NavLink to={{ pathname: "/risk", search: location.search }} end>
            예측모델
          </NavLink>
          <NavLink to={{ pathname: "/risk/drugs", search: location.search }}>약물 위해 점수</NavLink>
        </nav>

        {patient ? (
          <div className="pband">
            <div className="pband__who">
              <span className="pband__label">환자</span>
              <strong>{patient.code}</strong>
              <span>{patientLine(patient)}</span>
            </div>
            <Link to={`/patients/${patient.id}`}>환자 기록</Link>
            {carried && (
              <p className="pband__note">
                <span>이전 기록({formatDate(carried.created_at)})의 입력값 적용됨</span>
                <button type="button" className="link" onClick={reset}>
                  입력 초기화
                </button>
              </p>
            )}
          </div>
        ) : (
          <div className="pband pband--none">
            <div className="pband__who">
              <span>환자 미지정 · 계산 결과는 저장되지 않습니다.</span>
            </div>
            {signedIn ? <Link to="/patients">환자 선택</Link> : <Link to="/login">로그인 후 기록 저장</Link>}
          </div>
        )}

        {showDrugs && (
          <DrsPage
            age={typeof values.age === "string" ? values.age : ""}
            sex={typeof values.sex === "string" ? values.sex : ""}
            onAge={(value) => change("age", value)}
            onSex={(value) => change("sex", value)}
            sexLocked={Boolean(patient)}
            medications={patient?.medications}
          />
        )}

        <div hidden={showDrugs}>
        <MedImport
          catalog={catalog}
          values={values}
          medications={patient?.medications}
          onApply={(changes) => changes.forEach(([id, value]) => change(id, value))}
          onText={(text) => void scanIntoStore(text).catch(() => undefined)}
        />

        <div className="layout">
          <PatientForm
            catalog={catalog}
            values={values}
            visible={visible}
            impliedBy={form.impliedBy}
            required={required}
            errors={errors}
            usedBy={usedBy}
            flash={flash}
            anyEligible={form.anyEligible}
            locked={patient ? LOCKED_FOR_PATIENT : NO_FIELDS}
            onChange={change}
          />
          <ResultsPanel
            sheet={sheet}
            stale={stale}
            failed={failed}
            onRetry={retry}
            problems={shownProblems}
            fieldLabel={fieldLabel}
            onJump={jumpTo}
            panelRef={railRef}
            extra={<DrsSummary age={age} sex={typeof values.sex === "string" ? values.sex : ""} />}
            action={
              patient && (
                <div className="savebox">
                  <label htmlFor="record-note">메모</label>
                  <input
                    id="record-note"
                    type="text"
                    value={note}
                    maxLength={500}
                    placeholder="입원 시 평가 등"
                    onChange={(e) => setNote(e.target.value)}
                  />
                  <button type="button" className="btn" onClick={save} disabled={!canSave}>
                    {saving ? "저장 중" : "기록 저장"}
                  </button>
                  {sheet.ok.length === 0 && <small>계산된 모델 없음</small>}
                  <Notice messages={saveErrors} />
                </div>
              )
            }
          />
        </div>
        </div>
      </div>

      <div className={cls("dock", dockShown && "is-shown")} inert={!dockShown}>
        {failed || stale ? (
          <div className="dock__summary" role="status">
            <span>{failed ? "연결 오류 · 결과가 최신이 아닙니다" : "계산 중"}</span>
          </div>
        ) : (
          <div className="dock__summary">
            <span>
              계산 <strong>{sheet.ok.length}</strong>
            </span>
            {sheet.high > 0 && (
              <span className="dock__high">
                <Icon name="alert" size={14} weight={2.4} />
                고위험 <strong>{sheet.high}</strong>
              </span>
            )}
            {sheet.missing.length > 0 && (
              <span>
                입력 필요 <strong>{sheet.missing.length}</strong>
              </span>
            )}
          </div>
        )}
        <button type="button" onClick={() => railRef.current?.scrollIntoView({ behavior: "smooth", block: "start" })}>
          {patient ? "결과·저장" : "결과 보기"}
          <Icon name="arrowDown" size={14} weight={2.4} />
        </button>
      </div>

      {undo && (
        <div className="toast" role="status">
          초기화되었습니다.
          <button
            type="button"
            onClick={() => {
              setValues(undo);
              setUndo(null);
            }}
          >
            되돌리기
          </button>
        </div>
      )}
    </>
  );
}
