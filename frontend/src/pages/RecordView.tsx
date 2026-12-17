import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api, errorMessages } from "../api";
import { formatDateTime, patientLine } from "../format";
import Icon from "../Icon";
import { ConsultRecordBody } from "../services/consult/Consult";
import RiskRecordBody from "../services/risk/RecordBody";
import type { RecordFull } from "../types";
import { Loading, Notice, PageHead, useTitle } from "../ui";

export default function RecordView() {
  const { id } = useParams();
  const navigate = useNavigate();
  const [record, setRecord] = useState<RecordFull | null>(null);
  const [errors, setErrors] = useState<string[]>([]);
  const [confirming, setConfirming] = useState(false);
  useTitle("기록");

  useEffect(() => {
    let alive = true;
    setRecord(null);
    api<RecordFull>(`/api/records/${id}`)
      .then((r) => alive && setRecord(r))
      .catch((e) => alive && setErrors(errorMessages(e)));
    return () => {
      alive = false;
    };
  }, [id]);

  if (!record) {
    return errors.length > 0 ? (
      <>
        <PageHead title="기록" />
        <Notice messages={errors} />
        <p>
          <Link to="/patients">환자 목록</Link>
        </p>
      </>
    ) : (
      <Loading />
    );
  }

  const remove = async () => {
    try {
      await api(`/api/records/${record.id}`, { method: "DELETE" });
      navigate(`/patients/${record.patient_id}`, { state: { flash: "삭제되었습니다." } });
    } catch (e) {
      setErrors(errorMessages(e));
      setConfirming(false);
    }
  };

  const patient = record.patient;
  return (
    <>
      <p className="crumb">
        <Link to={`/patients/${record.patient_id}`}>
          <Icon name="arrowLeft" size={13} weight={2.4} />
          {patient ? `환자 ${patient.code}` : "환자"}
        </Link>
      </p>
      <PageHead
        title={record.service === "consult" ? record.service_title : `${record.service_title} 기록`}
        lead={
          <>
            {formatDateTime(record.created_at)} · {record.created_by}
            {patient && ` · 환자 ${patient.code} (${patientLine({ sex: patient.sex, age: null })})`}
          </>
        }
      >
        {record.service === "risk" && !patient?.is_archived && (
          <Link className="btn btn--line" to={`/risk?patient=${record.patient_id}`}>
            재평가
          </Link>
        )}
      </PageHead>

      <Notice messages={errors} />
      {record.note && (
        <p className="memo">
          <strong>메모</strong>
          {record.note}
        </p>
      )}

      {record.service === "risk" ? (
        <RiskRecordBody record={record} />
      ) : record.service === "consult" ? (
        <ConsultRecordBody record={record} />
      ) : (
        <p className="empty">이 기록을 표시할 수 있는 화면이 없습니다.</p>
      )}

      <p className="recordfoot">
        <span>
          저장된 기록은 수정할 수 없습니다.{record.engine_version && ` 계산 규칙 ${record.engine_version}`}
        </span>
        {record.can_delete &&
          (confirming ? (
            <span className="row">
              삭제하시겠습니까?
              <button type="button" className="link link--danger" onClick={() => void remove()}>
                삭제
              </button>
              <button type="button" className="link" onClick={() => setConfirming(false)}>
                취소
              </button>
            </span>
          ) : (
            <button type="button" className="link link--danger" onClick={() => setConfirming(true)}>
              삭제
            </button>
          ))}
      </p>
    </>
  );
}
