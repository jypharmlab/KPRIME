import { useEffect, useState, type FormEvent } from "react";
import { Link, useLocation, useNavigate, useParams } from "react-router-dom";
import { api, errorMessages } from "../../api";
import { useAuth } from "../../auth";
import Flag from "../../Flag";
import { cls, formatDate, sexLabel } from "../../format";
import Icon from "../../Icon";
import type { CaseBrief, CaseEvent, CaseFull, CaseLab, CaseMed, Choice, MedChange } from "../../types";
import { Loading, Notice, PageHead, Picks, Seg, TextArea, useTitle } from "../../ui";

interface Options {
  settings: Choice[];
  age_bands: Choice[];
  problems: Choice[];
  changes: Choice[];
}

function useOptions(): Options | null {
  const [options, setOptions] = useState<Options | null>(null);
  useEffect(() => {
    api<Options>("/api/cases/options")
      .then(setOptions)
      .catch(() => setOptions({ settings: [], age_bands: [], problems: [], changes: [] }));
  }, []);
  return options;
}

function Meta({ item, patient = true }: { item: CaseBrief; patient?: boolean }) {
  const signedIn = Boolean(useAuth().user);
  return (
    <p className="caselist__meta">
      {patient && (
        <span>
          {item.age_label} {sexLabel(item.sex)} · {item.setting_label}
        </span>
      )}
      {patient && item.med_before !== null && (
        <span>
          약 {item.med_before}종 → {item.med_after}종
        </span>
      )}
      <span>
        {item.org} {item.author}
      </span>
      <span>{formatDate(item.created_at)}</span>
      {signedIn && item.scope === "org" && <Flag kind="soon" label="기관 내" />}
      {signedIn && item.scope === "public" && <Flag kind="ready" label="공개" />}
    </p>
  );
}

export function CasesPage() {
  const signedIn = Boolean(useAuth().user);
  const options = useOptions();
  const location = useLocation();
  const [cases, setCases] = useState<CaseBrief[] | null>(null);
  const [errors, setErrors] = useState<string[]>([]);
  const [q, setQ] = useState("");
  const [problem, setProblem] = useState("");
  const [setting, setSetting] = useState("");
  const [mine, setMine] = useState(false);
  const flash = (location.state as { flash?: string } | null)?.flash ?? "";
  useTitle("사례");

  useEffect(() => {
    let alive = true;
    const query = new URLSearchParams();
    if (q.trim()) query.set("q", q.trim());
    if (problem) query.set("problem", problem);
    if (setting) query.set("setting", setting);
    if (mine) query.set("mine", "true");
    const timer = setTimeout(() => {
      api<{ cases: CaseBrief[] }>(`/api/cases?${query}`)
        .then((r) => alive && setCases(r.cases))
        .catch((e) => alive && setErrors(errorMessages(e)));
    }, 200);
    return () => {
      alive = false;
      clearTimeout(timer);
    };
  }, [q, problem, setting, mine]);

  return (
    <>
      <PageHead title="사례">
        {signedIn && (
          <Link className="btn" to="/cases/new">
            사례 등록
          </Link>
        )}
      </PageHead>
      <Notice kind="done" messages={flash ? [flash] : []} />
      <Notice messages={errors} />
      <div className="toolbar">
        <div className="search">
          <Icon name="search" size={16} />
          <input type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="제목·내용·약 이름 검색" aria-label="사례 검색" />
        </div>
        <select className="select--small" value={problem} onChange={(e) => setProblem(e.target.value)} aria-label="문제 유형">
          <option value="">문제 유형 전체</option>
          {options?.problems.map((o) => (
            <option key={o.value} value={o.value}>
              {o.label}
            </option>
          ))}
        </select>
        <select className="select--small" value={setting} onChange={(e) => setSetting(e.target.value)} aria-label="장소">
          <option value="">장소 전체</option>
          {options?.settings.map((o) => (
            <option key={o.value} value={o.value}>
              {o.label}
            </option>
          ))}
        </select>
        {signedIn && (
          <label className="toggle">
            <input type="checkbox" checked={mine} onChange={(e) => setMine(e.target.checked)} />내 사례
          </label>
        )}
        {cases && <span className="toolbar__count">{cases.length}건</span>}
      </div>

      {cases === null ? (
        <Loading />
      ) : cases.length === 0 ? (
        <p className="empty">등록된 사례 없음</p>
      ) : (
        <ul className="caselist block">
          {cases.map((item) => (
            <li key={item.id}>
              <Link to={`/cases/${item.id}`}>
                <h3>{item.title}</h3>
                <div className="caselist__row">
                  <ul className="chips">
                    {item.problem_labels.map((label) => (
                      <li key={label}>{label}</li>
                    ))}
                  </ul>
                  <Meta item={item} />
                </div>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </>
  );
}

const TALLY: [MedChange, string][] = [
  ["stop", "중단"],
  ["reduce", "감량"],
  ["increase", "증량"],
  ["switch", "변경"],
  ["method", "용법 조정"],
  ["add", "추가"],
];

function MedChanges({ meds }: { meds: CaseMed[] }) {
  const before = meds.filter((m) => m.change !== "add").length;
  const after = meds.filter((m) => m.change !== "stop").length;
  const tally = TALLY.map(([change, label]) => [label, meds.filter((m) => m.change === change).length] as const).filter(([, n]) => n > 0);
  return (
    <>
      <div className="medstrip" role="img" aria-label={`복용 약 중재 전 ${before}종, 중재 후 ${after}종`}>
        <div>
          <span>중재 전</span>
          <p>
            {meds.map((m, i) => (
              <i key={i} className={cls(m.change === "add" && "is-none")} />
            ))}
          </p>
          <strong>{before}종</strong>
        </div>
        <div>
          <span>중재 후</span>
          <p>
            {meds.map((m, i) => (
              <i key={i} className={cls(m.change === "stop" ? "is-none" : m.change !== "keep" && "is-changed")} />
            ))}
          </p>
          <strong>{after}종</strong>
        </div>
        <small aria-hidden="true">
          <em>
            <i />
            유지
          </em>
          <em>
            <i className="is-changed" />
            조정·추가
          </em>
          <em>
            <i className="is-none" />
            없음
          </em>
          {tally.length > 0 && <b>{tally.map(([label, n]) => `${label} ${n}`).join(" · ")}</b>}
        </small>
      </div>
      <div className="tablewrap">
        <table className="table medchange">
          <thead>
            <tr>
              <th scope="col">약물</th>
              <th scope="col">중재 전</th>
              <th scope="col">중재 후</th>
              <th scope="col">구분</th>
            </tr>
          </thead>
          <tbody>
            {meds.map((m, i) => (
              <tr key={i} className={`is-${m.change}`}>
                <th scope="row">{m.name}</th>
                <td data-label="중재 전">{m.before || "—"}</td>
                <td data-label="중재 후">{m.after || "—"}</td>
                <td>
                  <span className={`chg chg--${m.change}`}>{m.change_label}</span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}

function LabChanges({ labs }: { labs: CaseLab[] }) {
  return (
    <ul className="labchange">
      {labs.map((lab, i) => (
        <li key={i}>
          <span>{lab.name}</span>
          <span>{lab.before || "—"}</span>
          {lab.after && (
            <>
              <Icon name="arrowRight" size={14} />
              <strong>{lab.after}</strong>
            </>
          )}
        </li>
      ))}
    </ul>
  );
}

function Course({ events }: { events: CaseEvent[] }) {
  return (
    <ol className="timeline">
      {events.map((event, i) => (
        <li key={i}>
          <b>{event.when}</b>
          <span>{event.text}</span>
        </li>
      ))}
    </ol>
  );
}

export function CaseView() {
  const { id } = useParams();
  const navigate = useNavigate();
  const [item, setItem] = useState<CaseFull | null>(null);
  const [errors, setErrors] = useState<string[]>([]);
  const [confirming, setConfirming] = useState(false);
  useTitle(item?.title ?? "사례");

  useEffect(() => {
    api<CaseFull>(`/api/cases/${id}`)
      .then(setItem)
      .catch((e) => setErrors(errorMessages(e)));
  }, [id]);

  if (!item) return errors.length > 0 ? <Notice messages={errors} /> : <Loading />;

  const remove = async () => {
    try {
      await api(`/api/cases/${item.id}`, { method: "DELETE" });
      navigate("/cases", { state: { flash: "삭제되었습니다." } });
    } catch (e) {
      setErrors(errorMessages(e));
      setConfirming(false);
    }
  };

  const text = (heading: string, body: string) =>
    body && (
      <section>
        <h2>{heading}</h2>
        <p>{body}</p>
      </section>
    );

  return (
    <div className="narrow">
      <p className="crumb">
        <Link to="/cases">
          <Icon name="arrowLeft" size={13} weight={2.4} />
          사례
        </Link>
      </p>
      <PageHead title={item.title} />
      <Notice messages={errors} />
      <ul className="chips">
        {item.problem_labels.map((label) => (
          <li key={label}>{label}</li>
        ))}
      </ul>
      <Meta item={item} patient={false} />

      <dl className="casefacts">
        <div>
          <dt>환자</dt>
          <dd>
            {item.age_label} {sexLabel(item.sex)}
          </dd>
        </div>
        <div>
          <dt>장소</dt>
          <dd>{item.setting_label}</dd>
        </div>
        {item.med_before !== null && (
          <div>
            <dt>복용 약</dt>
            <dd>
              {item.med_before}종 → {item.med_after}종
            </dd>
          </div>
        )}
        {item.conditions.length > 0 && (
          <div className="casefacts__wide">
            <dt>진단·병력</dt>
            <dd>{item.conditions.join(" · ")}</dd>
          </div>
        )}
      </dl>

      <div className="prose">
        {text("상황", item.situation)}
        {text("평가", item.assessment)}
        {text("중재", item.intervention)}
        {item.meds.length > 0 && (
          <section>
            <h2>약물 변화</h2>
            <MedChanges meds={item.meds} />
          </section>
        )}
        {item.labs.length > 0 && (
          <section>
            <h2>검사·지표</h2>
            <LabChanges labs={item.labs} />
          </section>
        )}
        {item.course.length > 0 && (
          <section>
            <h2>경과</h2>
            <Course events={item.course} />
          </section>
        )}
        {text("결과", item.outcome)}
        {item.lesson && (
          <section className="caselesson">
            <h2>배운 점</h2>
            <p>{item.lesson}</p>
          </section>
        )}
      </div>
      {item.can_edit && (
        <p className="recordfoot">
          <span>{item.updated_at !== item.created_at && `수정 ${formatDate(item.updated_at)}`}</span>
          {confirming ? (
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
            <span className="row">
              <Link to={`/cases/${item.id}/edit`}>수정</Link>
              <button type="button" className="link link--danger" onClick={() => setConfirming(true)}>
                삭제
              </button>
            </span>
          )}
        </p>
      )}
    </div>
  );
}

interface Column<T> {
  key: keyof T & string;
  label: string;
  maxLength?: number;
  placeholder?: string;
  options?: Choice[];
}

interface RowsProps<T> {
  name: string;
  label: string;
  columns: Column<T>[];
  rows: T[];
  blank: T;
  limit: number;
  onChange: (rows: T[]) => void;
}

function Rows<T extends object>({ name, label, columns, rows, blank, limit, onChange }: RowsProps<T>) {
  const set = (index: number, key: keyof T & string, value: string) =>
    onChange(rows.map((row, i) => (i === index ? { ...row, [key]: value } : row)));
  return (
    <div className={`field field--full rows rows--${name}`} role="group" aria-label={label}>
      <span className="field__label">{label} (선택)</span>
      {rows.length > 0 && (
        <div className="rows__head" aria-hidden="true">
          {columns.map((c) => (
            <span key={c.key}>{c.label}</span>
          ))}
        </div>
      )}
      {rows.map((row, index) => (
        <div className="rows__row" key={index}>
          {columns.map((c) => {
            const value = String(row[c.key] ?? "");
            const aria = `${label} ${index + 1}번째 줄 ${c.label}`;
            return c.options ? (
              <select key={c.key} value={value} aria-label={aria} onChange={(e) => set(index, c.key, e.target.value)}>
                {c.options.map((o) => (
                  <option key={o.value} value={o.value}>
                    {o.label}
                  </option>
                ))}
              </select>
            ) : (
              <input
                key={c.key}
                type="text"
                value={value}
                maxLength={c.maxLength}
                placeholder={c.placeholder ?? c.label}
                aria-label={aria}
                onChange={(e) => set(index, c.key, e.target.value)}
              />
            );
          })}
          <button type="button" className="link link--danger" aria-label={`${label} ${index + 1}번째 줄 삭제`} onClick={() => onChange(rows.filter((_, i) => i !== index))}>
            삭제
          </button>
        </div>
      ))}
      {rows.length < limit && (
        <button type="button" className="btn btn--line rows__add" onClick={() => onChange([...rows, { ...blank }])}>
          <Icon name="plus" size={14} />줄 추가
        </button>
      )}
    </div>
  );
}

export function CaseEditor() {
  const { id } = useParams();
  const navigate = useNavigate();
  const options = useOptions();
  const [loaded, setLoaded] = useState(!id);
  const [errors, setErrors] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [title, setTitle] = useState("");
  const [setting, setSetting] = useState("");
  const [ageBand, setAgeBand] = useState("");
  const [sex, setSex] = useState<"M" | "F" | "">("");
  const [problems, setProblems] = useState<string[]>([]);
  const [conditions, setConditions] = useState("");
  const [situation, setSituation] = useState("");
  const [assessment, setAssessment] = useState("");
  const [intervention, setIntervention] = useState("");
  const [meds, setMeds] = useState<CaseMed[]>([]);
  const [labs, setLabs] = useState<CaseLab[]>([]);
  const [course, setCourse] = useState<CaseEvent[]>([]);
  const [outcome, setOutcome] = useState("");
  const [lesson, setLesson] = useState("");
  const [scope, setScope] = useState<CaseBrief["scope"]>("members");
  const [checked, setChecked] = useState(false);
  useTitle(id ? "사례 수정" : "사례 등록");

  useEffect(() => {
    if (!id) return;
    api<CaseFull>(`/api/cases/${id}`)
      .then((c) => {
        setTitle(c.title);
        setSetting(c.setting);
        setAgeBand(c.age_band);
        setSex(c.sex);
        setProblems(c.problems);
        setConditions(c.conditions.join(", "));
        setSituation(c.situation);
        setAssessment(c.assessment);
        setIntervention(c.intervention);
        setMeds(c.meds.map(({ name, before, after, change }) => ({ name, before, after, change })));
        setLabs(c.labs);
        setCourse(c.course);
        setOutcome(c.outcome);
        setLesson(c.lesson);
        setScope(c.scope);
        setLoaded(true);
      })
      .catch((e) => setErrors(errorMessages(e)));
  }, [id]);

  if (!options || !loaded) return errors.length > 0 ? <Notice messages={errors} /> : <Loading />;

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setErrors([]);
    const body = {
      title, setting, age_band: ageBand, sex, problems, situation, assessment, intervention, outcome, lesson,
      conditions: conditions.split(/[,\n]/).map((c) => c.trim()).filter(Boolean),
      meds, labs, course, scope, deidentified: checked,
    };
    try {
      const saved = id
        ? await api<CaseBrief>(`/api/cases/${id}`, { method: "PATCH", body })
        : await api<CaseBrief>("/api/cases", { method: "POST", body });
      navigate(`/cases/${saved.id}`);
    } catch (err) {
      setErrors(errorMessages(err));
      setBusy(false);
      window.scrollTo(0, 0);
    }
  };

  return (
    <div className="narrow">
      <p className="crumb">
        <Link to={id ? `/cases/${id}` : "/cases"}>
          <Icon name="arrowLeft" size={13} weight={2.4} />
          사례
        </Link>
      </p>
      <PageHead title={id ? "사례 수정" : "사례 등록"} />
      <form className="stack" onSubmit={submit}>
        <Notice messages={errors} />
        <div className="field field--full">
          <label htmlFor="case-title">제목</label>
          <input id="case-title" type="text" value={title} maxLength={120} onChange={(e) => setTitle(e.target.value)} />
        </div>
        <Seg name="case-setting" label="장소" value={setting} options={options.settings} onChange={setSetting} />
        <div className="row">
          <div className="field">
            <label htmlFor="case-age">연령대</label>
            <select id="case-age" value={ageBand} className={ageBand ? "" : "is-empty"} onChange={(e) => setAgeBand(e.target.value)}>
              <option value="">선택</option>
              {options.age_bands.map((o) => (
                <option key={o.value} value={o.value}>
                  {o.label}
                </option>
              ))}
            </select>
          </div>
          <Seg
            name="case-sex"
            label="성별"
            value={sex}
            options={[
              { value: "M", label: "남성" },
              { value: "F", label: "여성" },
            ]}
            onChange={setSex}
          />
        </div>
        <div className="field field--full">
          <label htmlFor="case-conditions">진단·병력 (선택)</label>
          <input id="case-conditions" type="text" value={conditions} maxLength={500} placeholder="심방세동, 고혈압" onChange={(e) => setConditions(e.target.value)} />
          <small>쉼표로 구분</small>
        </div>
        <Picks name="case-problems" label="약물 관련 문제 유형" values={problems} options={options.problems} onChange={setProblems} />
        <TextArea id="case-situation" label="상황" value={situation} onChange={setSituation} maxLength={2000} rows={5} help="환자의 상태와 발견한 문제" />
        <TextArea id="case-assessment" label="평가 (선택)" value={assessment} onChange={setAssessment} maxLength={2000} rows={4} help="문제로 본 근거" />
        <TextArea id="case-intervention" label="중재" value={intervention} onChange={setIntervention} maxLength={2000} rows={5} help="약사가 한 일" />
        <Rows
          name="meds"
          label="약물 변화"
          rows={meds}
          limit={30}
          blank={{ name: "", before: "", after: "", change: "keep" }}
          onChange={setMeds}
          columns={[
            { key: "name", label: "약물", maxLength: 60 },
            { key: "before", label: "중재 전", maxLength: 60, placeholder: "중재 전 용량·용법" },
            { key: "after", label: "중재 후", maxLength: 60, placeholder: "중재 후 용량·용법" },
            { key: "change", label: "구분", options: options.changes },
          ]}
        />
        <Rows
          name="labs"
          label="검사·지표"
          rows={labs}
          limit={10}
          blank={{ name: "", before: "", after: "" }}
          onChange={setLabs}
          columns={[
            { key: "name", label: "항목", maxLength: 40 },
            { key: "before", label: "중재 전", maxLength: 40 },
            { key: "after", label: "중재 후", maxLength: 40 },
          ]}
        />
        <Rows
          name="course"
          label="경과"
          rows={course}
          limit={12}
          blank={{ when: "", text: "" }}
          onChange={setCourse}
          columns={[
            { key: "when", label: "시점", maxLength: 20, placeholder: "시점 (2주 뒤)" },
            { key: "text", label: "있었던 일", maxLength: 300 },
          ]}
        />
        <TextArea id="case-outcome" label="결과 (선택)" value={outcome} onChange={setOutcome} maxLength={2000} rows={3} />
        <TextArea id="case-lesson" label="배운 점 (선택)" value={lesson} onChange={setLesson} maxLength={1000} rows={3} />
        <Seg
          name="case-shared"
          label="공개 범위"
          value={scope}
          options={[
            { value: "public", label: "누구나 (로그인 없이)" },
            { value: "members", label: "회원" },
            { value: "org", label: "기관 내" },
          ]}
          onChange={setScope}
        />
        <label className="toggle">
          <input type="checkbox" checked={checked} onChange={(e) => setChecked(e.target.checked)} />
          이름, 등록번호, 정확한 날짜, 기관명 등 환자를 알아볼 수 있는 정보가 없음을 확인함
        </label>
        <div className="row">
          <button type="submit" className="btn" disabled={busy || !checked}>
            {id ? "저장" : "등록"}
          </button>
          <Link className="btn btn--line" to={id ? `/cases/${id}` : "/cases"}>
            취소
          </Link>
        </div>
      </form>
    </div>
  );
}
