import { useCallback, useEffect, useState } from "react";
import { Link, useLocation, useNavigate, useParams } from "react-router-dom";
import { api, errorMessages } from "../../api";
import Flag from "../../Flag";
import { formatDateTime, sexLabel } from "../../format";
import Icon from "../../Icon";
import { PatientEditor } from "../../pages/Patients";
import type { CareRequest } from "../../types";
import { Loading, Notice, PageHead, TextField, useTitle } from "../../ui";

type Mode = "" | "patient" | "complete" | "release";

export default function RequestDetail() {
  const { id } = useParams();
  const navigate = useNavigate();
  const location = useLocation();
  const [item, setItem] = useState<CareRequest | null>(null);
  const [errors, setErrors] = useState<string[]>([]);
  const [done, setDone] = useState<string>((location.state as { flash?: string } | null)?.flash ?? "");
  const [mode, setMode] = useState<Mode>("");
  const [note, setNote] = useState("");
  useTitle("신청");

  const load = useCallback(() => {
    api<CareRequest>(`/api/intake/requests/${id}`)
      .then(setItem)
      .catch((e) => setErrors(errorMessages(e)));
  }, [id]);
  useEffect(load, [load]);

  const act = async (path: string, body: object, after: (result: CareRequest) => void) => {
    setErrors([]);
    try {
      after(await api<CareRequest>(`/api/intake/requests/${id}/${path}`, { method: "POST", body }));
    } catch (e) {
      setErrors(errorMessages(e));
    }
  };

  if (!item) {
    return errors.length > 0 ? (
      <>
        <PageHead title="신청" />
        <Notice messages={errors} />
        <p>
          <Link to="/requests">신청 현황</Link>
        </p>
      </>
    ) : (
      <Loading />
    );
  }

  const assigned = item.mine && item.status === "assigned";
  return (
    <div className="narrow">
      <p className="crumb">
        <Link to={item.mine ? "/requests?tab=mine" : "/requests"}>
          <Icon name="arrowLeft" size={13} weight={2.4} />
          신청 현황
        </Link>
      </p>
      <PageHead title={item.mine ? (item.name ?? "") : `${item.sido_name} ${item.sigungu}`} lead={`${sexLabel(item.sex)} · ${item.age_band}`}>
        <Flag
          kind={item.status === "open" ? "todo" : item.status === "assigned" ? "ready" : item.status === "cancelled" ? "off" : "soon"}
          label={item.status_label}
        />
      </PageHead>

      <Notice kind="done" messages={done ? [done] : []} />
      <Notice messages={errors} />

      <section className="block">
        <h2 className="block__title">신청 내용</h2>
        <dl className="spec">
          {item.mine && (
            <>
              <div>
                <dt>접수번호</dt>
                <dd>{item.receipt}</dd>
              </div>
              <div>
                <dt>연락처</dt>
                <dd>{item.phone}</dd>
              </div>
            </>
          )}
          <div>
            <dt>지역</dt>
            <dd>
              {item.sido_name} {item.sigungu}
            </dd>
          </div>
          <div>
            <dt>신청인</dt>
            <dd>{item.applicant}</dd>
          </div>
          <div>
            <dt>약의 가짓수</dt>
            <dd>{item.med_band}</dd>
          </div>
          <div>
            <dt>신청 사유</dt>
            <dd>{item.reasons.join(", ")}</dd>
          </div>
          {item.mine && item.note && (
            <div>
              <dt>남긴 말</dt>
              <dd>{item.note}</dd>
            </div>
          )}
          <div>
            <dt>접수</dt>
            <dd>{formatDateTime(item.created_at)}</dd>
          </div>
          {item.mine && (
            <div>
              <dt>담당</dt>
              <dd>
                {item.assigned_to} · {formatDateTime(item.assigned_at ?? null)}
              </dd>
            </div>
          )}
          {(item.status === "done" || item.status === "cancelled") && (
            <div>
              <dt>{item.status === "done" ? "완료" : "취소"}</dt>
              <dd>
                {formatDateTime(item.closed_at ?? null)}
                {item.close_note && ` · ${item.close_note}`}
              </dd>
            </div>
          )}
        </dl>
      </section>

      {!item.mine && item.status === "open" && (
        <p className="row">
          <button
            type="button"
            className="btn"
            onClick={() => void act("claim", {}, (r) => (setItem(r), setDone("담당으로 지정되었습니다.")))}
          >
            담당
          </button>
          <span className="muted small">담당 후 이름·연락처 표시</span>
        </p>
      )}

      {item.mine && (
        <section className="block">
          <h2 className="block__title">처리</h2>
          {mode === "" && (
            <p className="row">
              {item.patient_id ? (
                <Link className="btn btn--line" to={`/patients/${item.patient_id}`}>
                  환자 기록
                </Link>
              ) : (
                assigned && (
                  <button type="button" className="btn" onClick={() => setMode("patient")}>
                    환자 등록
                  </button>
                )
              )}
              {assigned && (
                <>
                  <button type="button" className="btn btn--line" onClick={() => setMode("complete")}>
                    완료 처리
                  </button>
                  <button type="button" className="link" onClick={() => setMode("release")}>
                    담당 해제
                  </button>
                </>
              )}
              {!assigned && !item.patient_id && <span className="muted small">{item.status === "cancelled" ? "취소된 신청" : "완료된 신청"}</span>}
            </p>
          )}

          {mode === "patient" && (
            <PatientEditor
              preset={{ code: item.receipt ?? "", sex: item.sex }}
              onCancel={() => setMode("")}
              onSaved={(patient) =>
                void act("link", { patient_id: patient.id }, (r) => {
                  setItem(r);
                  setMode("");
                  setDone("환자로 등록되었습니다.");
                })
              }
            />
          )}

          {(mode === "complete" || mode === "release") && (
            <div className="editor">
              <TextField
                id="request-note"
                label={mode === "complete" ? "처리 내용 (선택)" : "해제 사유 (선택)"}
                value={note}
                onChange={setNote}
                maxLength={mode === "complete" ? 300 : 100}
              />
              <p className="small muted">
                {mode === "complete" ? "완료 후에는 되돌릴 수 없습니다." : "해제하면 대기 목록으로 돌아갑니다."}
              </p>
              <div className="row">
                <button
                  type="button"
                  className="btn"
                  onClick={() =>
                    mode === "complete"
                      ? void act("complete", { note }, (r) => (setItem(r), setMode(""), setDone("완료 처리되었습니다.")))
                      : void act("release", { note }, () => navigate("/requests"))
                  }
                >
                  {mode === "complete" ? "완료 처리" : "담당 해제"}
                </button>
                <button type="button" className="btn btn--line" onClick={() => setMode("")}>
                  취소
                </button>
              </div>
            </div>
          )}
        </section>
      )}
    </div>
  );
}
