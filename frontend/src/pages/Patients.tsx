import { useCallback, useEffect, useMemo, useState, type FormEvent } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { api, errorMessages } from "../api";
import { formatDate, patientLine } from "../format";
import Icon from "../Icon";
import type { PatientRow } from "../types";
import { Loading, Notice, PageHead, Seg, SummaryList, TextField, useTitle } from "../ui";

export function PatientTable({ patients, empty }: { patients: PatientRow[]; empty: string }) {
  if (patients.length === 0) return <p className="empty">{empty}</p>;
  return (
    <div className="tablewrap">
      <table className="table table--patients">
        <thead>
          <tr>
            <th scope="col">환자 번호</th>
            <th scope="col">성별·나이·병동</th>
            <th scope="col">최근 기록</th>
            <th scope="col">최근 위해 평가</th>
          </tr>
        </thead>
        <tbody>
          {patients.map((p) => (
            <tr key={p.id}>
              <th scope="row">
                <Link to={`/patients/${p.id}`}>{p.code}</Link>
              </th>
              <td>{patientLine(p)}</td>
              <td className="table__when">
                {p.latest ? (
                  <>
                    {formatDate(p.latest.created_at)}
                    <small>
                      {p.latest.service_title} · {p.record_count}건
                    </small>
                  </>
                ) : (
                  <span className="muted">없음</span>
                )}
              </td>
              <td>{(p.risk ?? (p.latest?.service === "risk" ? p.latest : null)) && <SummaryList summary={(p.risk ?? p.latest)!.summary} limit={3} />}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

interface FormProps {
  initial?: PatientRow;
  preset?: { code: string; sex: "M" | "F" };
  onSaved: (patient: PatientRow) => void;
  onCancel: () => void;
}

export function PatientEditor({ initial, preset, onSaved, onCancel }: FormProps) {
  const [code, setCode] = useState(initial?.code ?? preset?.code ?? "");
  const [sex, setSex] = useState<"M" | "F" | "">(initial?.sex ?? preset?.sex ?? "");
  const [birthYear, setBirthYear] = useState(initial?.birth_year ? String(initial.birth_year) : "");
  const [ward, setWard] = useState(initial?.ward ?? "");
  const [errors, setErrors] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setErrors([]);
    const body = { code, sex, birth_year: birthYear ? Number(birthYear) : null, ward };
    try {
      const saved = initial
        ? await api<PatientRow>(`/api/patients/${initial.id}`, { method: "PATCH", body })
        : await api<PatientRow>("/api/patients", { method: "POST", body });
      onSaved(saved);
    } catch (err) {
      setErrors(errorMessages(err));
      setBusy(false);
    }
  };

  return (
    <form className="editor" onSubmit={submit}>
      <Notice messages={errors} />
      <div className="editor__fields">
        <TextField
          id="patient-code"
          label="환자 번호"
          value={code}
          onChange={setCode}
          maxLength={40}
          autoFocus={!initial}
          help="기관의 환자 번호 또는 가명 코드 (이름·주민등록번호 입력 금지)"
        />
        <Seg
          name="patient-sex"
          label="성별"
          value={sex}
          options={[
            { value: "M", label: "남성" },
            { value: "F", label: "여성" },
          ]}
          onChange={setSex}
        />
        <TextField
          id="patient-birth"
          label="출생 연도"
          value={birthYear}
          onChange={(v) => setBirthYear(v.replace(/\D/g, "").slice(0, 4))}
          inputMode="numeric"
          placeholder="1950"
          width="short"
        />
        <TextField id="patient-ward" label="병동·진료과" value={ward} onChange={setWard} maxLength={50} />
      </div>
      <div className="row">
        <button type="submit" className="btn" disabled={busy || !code.trim() || !sex}>
          {initial ? "저장" : "등록"}
        </button>
        <button type="button" className="btn btn--line" onClick={onCancel}>
          취소
        </button>
      </div>
    </form>
  );
}

export default function Patients() {
  const navigate = useNavigate();
  const [patients, setPatients] = useState<PatientRow[] | null>(null);
  const [errors, setErrors] = useState<string[]>([]);
  const [archived, setArchived] = useState(false);
  const [query, setQuery] = useState("");
  const [params] = useSearchParams();
  const [adding, setAdding] = useState(params.get("new") === "1");
  useTitle("환자");

  const load = useCallback(() => {
    setPatients(null);
    api<{ patients: PatientRow[] }>(`/api/patients${archived ? "?archived=true" : ""}`)
      .then((r) => setPatients(r.patients))
      .catch((e) => setErrors(errorMessages(e)));
  }, [archived]);
  useEffect(load, [load]);

  const shown = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!patients || !q) return patients ?? [];
    return patients.filter((p) => p.code.toLowerCase().includes(q) || p.ward.toLowerCase().includes(q));
  }, [patients, query]);

  return (
    <>
      <PageHead title="환자">
        {!adding && (
          <button type="button" className="btn" onClick={() => setAdding(true)}>
            환자 등록
          </button>
        )}
      </PageHead>

      {adding && <PatientEditor onSaved={(p) => navigate(`/patients/${p.id}`)} onCancel={() => setAdding(false)} />}

      <div className="toolbar">
        <div className="search">
          <Icon name="search" size={16} />
          <input type="search" value={query} onChange={(e) => setQuery(e.target.value)} placeholder="환자 번호·병동 검색" aria-label="환자 검색" />
        </div>
        <label className="toggle">
          <input type="checkbox" checked={archived} onChange={(e) => setArchived(e.target.checked)} />
          보관 환자
        </label>
        {patients && <span className="toolbar__count">{shown.length}명</span>}
      </div>
      <Notice messages={errors} />
      {patients === null && errors.length === 0 ? (
        <Loading />
      ) : (
        <PatientTable patients={shown} empty={query ? "검색 결과 없음" : archived ? "보관 환자 없음" : "등록된 환자 없음"} />
      )}
    </>
  );
}
