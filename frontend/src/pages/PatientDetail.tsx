import { useCallback, useEffect, useState } from "react";
import { Link, useLocation, useParams } from "react-router-dom";
import { api, errorMessages } from "../api";
import { formatDateTime, patientLine } from "../format";
import Icon from "../Icon";
import type { PatientDetail as Patient } from "../types";
import { Loading, Notice, PageHead, SummaryList, useTitle } from "../ui";
import { ConsultForm, ConsultSummary } from "../services/consult/Consult";
import Medications from "./Medications";
import { PatientEditor } from "./Patients";

export default function PatientDetail() {
  const { id } = useParams();
  const location = useLocation();
  const [patient, setPatient] = useState<Patient | null>(null);
  const [errors, setErrors] = useState<string[]>([]);
  const [editing, setEditing] = useState(false);
  const [consulting, setConsulting] = useState(false);
  const [done, setDone] = useState<string>((location.state as { flash?: string } | null)?.flash ?? "");
  useTitle(patient ? `환자 ${patient.code}` : "환자");

  const load = useCallback(() => {
    api<Patient>(`/api/patients/${id}`)
      .then(setPatient)
      .catch((e) => setErrors(errorMessages(e)));
  }, [id]);
  useEffect(load, [load]);

  const setArchived = async (value: boolean) => {
    try {
      await api(`/api/patients/${id}`, { method: "PATCH", body: { is_archived: value } });
      setDone(value ? "보관되었습니다." : "보관 해제되었습니다.");
      load();
    } catch (e) {
      setErrors(errorMessages(e));
    }
  };

  if (!patient) {
    return errors.length > 0 ? (
      <>
        <PageHead title="환자" />
        <Notice messages={errors} />
        <p>
          <Link to="/patients">환자 목록</Link>
        </p>
      </>
    ) : (
      <Loading />
    );
  }

  return (
    <>
      <p className="crumb">
        <Link to="/patients">
          <Icon name="arrowLeft" size={13} weight={2.4} />
          환자 목록
        </Link>
      </p>
      <PageHead
        title={patient.code}
        lead={
          <>
            {patientLine(patient)}
            {patient.birth_year && ` (${patient.birth_year}년생)`}
            {patient.is_archived && " · 보관됨"}
          </>
        }
      >
        {!patient.is_archived && (
          <>
            <button type="button" className="btn btn--line" onClick={() => setConsulting(true)}>
              상담 기록
            </button>
            <Link className="btn" to={`/risk?patient=${patient.id}`}>
              위해 평가
            </Link>
          </>
        )}
      </PageHead>

      <Notice kind="done" messages={done ? [done] : []} />
      <Notice messages={errors} />

      <section className="block">
        <div className="block__head">
          <h2 className="block__title">환자 정보</h2>
          {!editing && (
            <span className="row">
              <button type="button" className="link" onClick={() => setEditing(true)}>
                수정
              </button>
              <button type="button" className="link" onClick={() => void setArchived(!patient.is_archived)}>
                {patient.is_archived ? "보관 해제" : "보관"}
              </button>
            </span>
          )}
        </div>
        {editing ? (
          <PatientEditor
            initial={patient}
            onCancel={() => setEditing(false)}
            onSaved={() => {
              setEditing(false);
              setDone("수정되었습니다.");
              load();
            }}
          />
        ) : (
          <dl className="spec">
            <div>
              <dt>환자 번호</dt>
              <dd>{patient.code}</dd>
            </div>
            <div>
              <dt>성별·나이</dt>
              <dd>
                {patientLine({ sex: patient.sex, age: patient.age })}
                {patient.age !== null && <small className="muted"> (출생 연도 기준)</small>}
              </dd>
            </div>
            <div>
              <dt>병동·진료과</dt>
              <dd>{patient.ward || "—"}</dd>
            </div>
            <div>
              <dt>등록일</dt>
              <dd>{formatDateTime(patient.created_at)}</dd>
            </div>
          </dl>
        )}
      </section>

      <Medications patientId={patient.id} items={patient.medications} readOnly={patient.is_archived} onChanged={load} />

      {consulting && (
        <section className="block">
          <h2 className="block__title">상담 기록 작성</h2>
          <ConsultForm
            patientId={patient.id}
            onCancel={() => setConsulting(false)}
            onSaved={() => {
              setConsulting(false);
              setDone("저장되었습니다.");
              load();
            }}
          />
        </section>
      )}

      <section className="block">
        <div className="block__head">
          <h2 className="block__title">
            기록 <span>{patient.records.length}</span>
          </h2>
        </div>
        {patient.records.length === 0 ? (
          <p className="empty">기록 없음</p>
        ) : (
          <div className="tablewrap">
            <table className="table table--records">
              <thead>
                <tr>
                  <th scope="col">일시</th>
                  <th scope="col">종류</th>
                  <th scope="col">내용</th>
                  <th scope="col">작성자</th>
                </tr>
              </thead>
              <tbody>
                {patient.records.map((r) => (
                  <tr key={r.id}>
                    <th scope="row" className="table__when">
                      <Link to={`/records/${r.id}`}>{formatDateTime(r.created_at)}</Link>
                      {r.note && <small>{r.note}</small>}
                    </th>
                    <td>{r.service_title}</td>
                    <td>{r.service === "consult" ? <ConsultSummary summary={r.summary} /> : <SummaryList summary={r.summary} />}</td>
                    <td>{r.created_by}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </>
  );
}
