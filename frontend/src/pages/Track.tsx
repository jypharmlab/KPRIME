import { useState, type FormEvent } from "react";
import { Link, useLocation } from "react-router-dom";
import { api, errorMessages } from "../api";
import Flag, { type FlagKind } from "../Flag";
import { cls, formatDate } from "../format";
import type { TrackResult } from "../types";
import { Notice, PageHead, TextField, useTitle } from "../ui";

const FLAG: Record<TrackResult["status"], FlagKind> = { open: "todo", assigned: "ready", done: "soon", cancelled: "off" };
const HINT: Partial<Record<TrackResult["status"], string>> = {
  open: "담당 약사 지정 대기 중",
  assigned: "담당 기관에서 연락 예정",
};

export default function Track() {
  const preset = (useLocation().state as { name?: string } | null)?.name ?? "";
  const [name, setName] = useState(preset);
  const [phone, setPhone] = useState("");
  const [results, setResults] = useState<TrackResult[] | null>(null);
  const [errors, setErrors] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [confirming, setConfirming] = useState("");
  useTitle("신청 조회");

  const lookup = async () => {
    setBusy(true);
    setErrors([]);
    try {
      const res = await api<{ requests: TrackResult[] }>("/api/intake/track", { method: "POST", keepSession: true, body: { name, phone } });
      setResults(res.requests);
    } catch (e) {
      setErrors(errorMessages(e));
      setResults(null);
    } finally {
      setBusy(false);
      setConfirming("");
    }
  };

  const cancel = async (receipt: string) => {
    setBusy(true);
    setErrors([]);
    try {
      const changed = await api<TrackResult>("/api/intake/cancel", { method: "POST", keepSession: true, body: { name, phone, receipt } });
      setResults((list) => list?.map((r) => (r.receipt === changed.receipt ? changed : r)) ?? null);
    } catch (e) {
      setErrors(errorMessages(e));
    } finally {
      setBusy(false);
      setConfirming("");
    }
  };

  const submit = (e: FormEvent) => {
    e.preventDefault();
    void lookup();
  };

  return (
    <div className="narrow">
      <PageHead title="신청 조회" />
      <form className="block lookup" onSubmit={submit}>
        <div className="lookup__fields">
          <TextField id="track-name" label="환자 이름" value={name} onChange={setName} maxLength={20} autoComplete="name" />
          <TextField
            id="track-phone"
            label="신청 때 남긴 연락처"
            value={phone}
            onChange={(v) => setPhone(v.replace(/[^\d-]/g, "").slice(0, 13))}
            inputMode="tel"
            autoComplete="tel"
            placeholder="010-0000-0000"
          />
          <button type="submit" className="btn" disabled={busy || name.trim().length < 2 || phone.replace(/\D/g, "").length < 9}>
            조회
          </button>
        </div>
        <Notice messages={errors} />
      </form>

      {results?.map((result) => {
        const cancelled = result.status === "cancelled";
        const steps = [
          { title: "접수", when: result.created_at, done: true, note: "" },
          { title: "약사 지정", when: result.assigned_at, done: Boolean(result.assigned_at), note: result.assigned_org },
          { title: cancelled ? "취소" : "상담 완료", when: result.closed_at, done: Boolean(result.closed_at), note: "" },
        ];
        return (
          <section className="block" key={result.receipt} aria-live="polite">
            <div className="block__head">
              <h2 className="block__title">
                {formatDate(result.created_at)} 신청
                <span>
                  {result.region} · 접수번호 {result.receipt}
                </span>
              </h2>
              <Flag kind={FLAG[result.status]} label={result.status_label} />
            </div>
            <ol className="progress">
              {steps.map((step) => (
                <li key={step.title} className={cls(step.done && "is-done")}>
                  <strong>{step.title}</strong>
                  <span>{step.done ? formatDate(step.when) : "—"}</span>
                  {step.note && <small>{step.note}</small>}
                </li>
              ))}
            </ol>
            <p className="lookup__foot">
              <span className="small muted">{HINT[result.status]}</span>
              {result.can_cancel &&
                (confirming === result.receipt ? (
                  <span className="row">
                    신청을 취소하시겠습니까?
                    <button type="button" className="link link--danger" disabled={busy} onClick={() => void cancel(result.receipt)}>
                      신청 취소
                    </button>
                    <button type="button" className="link" onClick={() => setConfirming("")}>
                      닫기
                    </button>
                  </span>
                ) : (
                  <button type="button" className="link link--danger" onClick={() => setConfirming(result.receipt)}>
                    신청 취소
                  </button>
                ))}
            </p>
          </section>
        );
      })}

      <p className="small muted">
        신청한 적이 없다면 <Link to="/apply">통합약물관리 신청</Link>
      </p>
    </div>
  );
}
