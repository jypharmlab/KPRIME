import { useEffect, useMemo, useState, type FormEvent, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { api, errorMessages } from "../api";
import type { IntakeOptions } from "../types";
import { Loading, Notice, PageHead, Picks, Seg, TextArea, TextField, useTitle } from "../ui";

function Frame({ title, lead, children }: { title: string; lead?: string; children: ReactNode }) {
  return (
    <div className="narrow">
      <PageHead title={title} lead={lead} />
      {children}
    </div>
  );
}

export default function Apply() {
  const [options, setOptions] = useState<IntakeOptions | null>(null);
  const [errors, setErrors] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [receipt, setReceipt] = useState("");

  const [applicant, setApplicant] = useState("");
  const [name, setName] = useState("");
  const [phone, setPhone] = useState("");
  const [sido, setSido] = useState("");
  const [sigungu, setSigungu] = useState("");
  const [sex, setSex] = useState<"M" | "F" | "">("");
  const [ageBand, setAgeBand] = useState("");
  const [medBand, setMedBand] = useState("");
  const [reasons, setReasons] = useState<string[]>([]);
  const [note, setNote] = useState("");
  const [consent, setConsent] = useState(false);
  const [website, setWebsite] = useState("");
  useTitle("통합약물관리 신청");

  useEffect(() => {
    api<IntakeOptions>("/api/intake/options", { keepSession: true })
      .then(setOptions)
      .catch((e) => setErrors(errorMessages(e)));
  }, []);

  const districts = useMemo(() => options?.regions.find((r) => r.id === sido)?.sigungu ?? [], [options, sido]);

  if (!options) return <Frame title="통합약물관리 신청">{errors.length > 0 ? <Notice messages={errors} /> : <Loading />}</Frame>;
  if (!options.open) {
    return (
      <Frame title="통합약물관리 신청">
        <p className="empty">현재 신청을 받지 않습니다.</p>
      </Frame>
    );
  }
  if (receipt) {
    return (
      <Frame title="신청 접수">
        <div className="receipt">
          접수번호
          <strong>{receipt}</strong>
        </div>
        <p>담당 약사가 정해지면 연락드립니다. 진행 상황은 이름과 연락처로 조회합니다.</p>
        <p className="row">
          <Link className="btn btn--line" to="/track" state={{ name }}>
            신청 조회
          </Link>
          <Link to="/">홈</Link>
        </p>
      </Frame>
    );
  }

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setErrors([]);
    try {
      const res = await api<{ receipt: string }>("/api/intake/apply", {
        method: "POST",
        keepSession: true,
        body: { applicant, name, phone, sido, sigungu, sex, age_band: ageBand, med_band: medBand, reasons, note, consent, website },
      });
      setReceipt(res.receipt);
      window.scrollTo(0, 0);
    } catch (err) {
      setErrors(errorMessages(err));
      setBusy(false);
    }
  };

  const ready = applicant && name && phone && sido && sigungu && sex && ageBand && medBand && reasons.length > 0 && consent;
  return (
    <Frame title="통합약물관리 신청" lead="환자 본인 또는 가족·보호자 신청">
      <form className="applyform" onSubmit={submit}>
        <section className="block">
          <h2 className="block__title">신청인</h2>
          <div className="formgrid">
            <Seg name="ap-who" label="신청하는 분" value={applicant} options={options.applicants} onChange={setApplicant} />
          </div>
        </section>

        <section className="block">
          <h2 className="block__title">환자</h2>
          <div className="formgrid">
            <div className="row">
              <TextField id="ap-name" label="이름" value={name} onChange={setName} maxLength={20} autoComplete="name" width="short" />
              <TextField
                id="ap-phone"
                label="연락처"
                value={phone}
                onChange={(v) => setPhone(v.replace(/[^\d-]/g, "").slice(0, 13))}
                inputMode="tel"
                autoComplete="tel"
                placeholder="010-0000-0000"
                width="short"
              />
            </div>
            <div className="row">
              <div className="field">
                <label htmlFor="ap-sido">사는 곳 (시·도)</label>
                <select
                  id="ap-sido"
                  value={sido}
                  className={sido ? "" : "is-empty"}
                  onChange={(e) => {
                    setSido(e.target.value);
                    setSigungu("");
                  }}
                >
                  <option value="">선택</option>
                  {options.regions.map((r) => (
                    <option key={r.id} value={r.id}>
                      {r.name}
                    </option>
                  ))}
                </select>
              </div>
              <div className="field">
                <label htmlFor="ap-sigungu">시·군·구</label>
                <select id="ap-sigungu" value={sigungu} className={sigungu ? "" : "is-empty"} disabled={!sido} onChange={(e) => setSigungu(e.target.value)}>
                  <option value="">선택</option>
                  {districts.map((d) => (
                    <option key={d} value={d}>
                      {d}
                    </option>
                  ))}
                </select>
              </div>
            </div>
            <div className="row">
              <Seg
                name="ap-sex"
                label="성별"
                value={sex}
                options={[
                  { value: "M", label: "남성" },
                  { value: "F", label: "여성" },
                ]}
                onChange={setSex}
              />
              <Seg name="ap-age" label="연령대" value={ageBand} options={options.age_bands} onChange={setAgeBand} />
            </div>
          </div>
        </section>

        <section className="block">
          <h2 className="block__title">복용 약과 신청 사유</h2>
          <div className="formgrid">
            <Seg name="ap-med" label="매일 먹는 약의 가짓수" value={medBand} options={options.med_bands} onChange={setMedBand} />
            <Picks name="ap-reasons" label="신청 사유 (여러 개 선택 가능)" values={reasons} options={options.reasons} onChange={setReasons} />
            <TextArea id="ap-note" label="남기실 말 (선택)" value={note} onChange={setNote} maxLength={300} rows={3} help="통화하기 좋은 시간 등" />
          </div>
        </section>

        <div className="hp" aria-hidden="true">
          <label>
            홈페이지
            <input type="text" tabIndex={-1} autoComplete="off" value={website} onChange={(e) => setWebsite(e.target.value)} />
          </label>
        </div>

        <section className="block">
          <h2 className="block__title">개인정보 수집·이용</h2>
          <dl className="spec">
            <div>
              <dt>수집 항목</dt>
              <dd>이름, 연락처, 사는 지역, 성별, 연령대, 약의 가짓수, 신청 사유</dd>
            </div>
            <div>
              <dt>이용 목적</dt>
              <dd>담당 약사 지정, 상담 연락, 신청 조회</dd>
            </div>
            <div>
              <dt>열람 범위</dt>
              <dd>이름·연락처·남기신 말은 담당 약사가 정해진 뒤 그 약사의 소속 기관만 열람</dd>
            </div>
            <div>
              <dt>보유 기간</dt>
              <dd>운영 기관의 개인정보 처리방침에 따름</dd>
            </div>
          </dl>
          <label className="toggle applyform__agree">
            <input type="checkbox" checked={consent} onChange={(e) => setConsent(e.target.checked)} />
            개인정보 수집·이용에 동의합니다
          </label>
        </section>

        <Notice messages={errors} />
        <div className="applyform__end">
          <button type="submit" className="btn btn--big" disabled={busy || !ready}>
            신청
          </button>
          <span className="small muted">진행 상황은 이름과 연락처로 조회합니다.</span>
        </div>
      </form>
    </Frame>
  );
}
