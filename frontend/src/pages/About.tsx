import { Link, NavLink, Route, Routes } from "react-router-dom";
import { useAuth } from "../auth";
import { cls } from "../format";
import { useCatalog } from "../services/risk/catalog";
import { PageHead, useTitle } from "../ui";
import { CHECKS, COMMITTEE, CONTACT, DOES, FUNDING, GOALS, INTRO, OPERATOR, PURPOSE, WHEN, WHY } from "./content";
import { CascadeFigure, FlowFigure } from "./Figures";

function What() {
  useTitle("통합약물관리 소개");
  return (
    <>
      <section className="block">
        <h2 className="block__title">통합약물관리</h2>
        <div className="prose prose--plain">
          <p>{INTRO.detail}</p>
          {WHY.map((paragraph) => (
            <p key={paragraph}>{paragraph}</p>
          ))}
        </div>
        <CascadeFigure />
      </section>
      <section className="block">
        <h2 className="block__title">진행 흐름</h2>
        <FlowFigure />
      </section>
      <section className="block">
        <h2 className="block__title">약마다 확인하는 네 가지</h2>
        <dl className="flow">
          {CHECKS.map((item) => (
            <div key={item.title}>
              <dt>{item.title}</dt>
              <dd>{item.detail}</dd>
            </div>
          ))}
        </dl>
      </section>
      <section className="block">
        <h2 className="block__title">신청하는 경우</h2>
        <ul className="plain">
          {WHEN.map((line) => (
            <li key={line}>{line}</li>
          ))}
        </ul>
      </section>
      <section className="block">
        <h2 className="block__title">상담에서 하는 일</h2>
        <dl className="flow">
          {DOES.map((item) => (
            <div key={item.title}>
              <dt>{item.title}</dt>
              <dd>{item.text}</dd>
            </div>
          ))}
        </dl>
      </section>
    </>
  );
}

function Goals() {
  useTitle("목표");
  const schools = [...new Set(COMMITTEE.members.map((m) => m.affiliation))];
  return (
    <>
      <section className="purpose">
        <h2>목적</h2>
        <p>{PURPOSE}</p>
      </section>

      <section className="block">
        <h2 className="block__title">목표</h2>
        <ol className="goals">
          {GOALS.map((goal, index) => (
            <li key={goal.title}>
              <b>{index + 1}</b>
              <strong>{goal.title}</strong>
              <span>{goal.text}</span>
            </li>
          ))}
        </ol>
      </section>

      <section className="block">
        <h2 className="block__title">주요 활동</h2>
        <dl className="flow">
          <div>
            <dt>신청·담당</dt>
            <dd>
              환자·보호자의 신청을 지역의 참여 약사와 연결 · <Link to="/requests">지역 현황</Link>
            </dd>
          </div>
          <div>
            <dt>위해 예측</dt>
            <dd>
              발표된 예측모델로 약물 위해 위험 계산 · <Link to="/risk/models">모델 안내</Link>
            </dd>
          </div>
          <div>
            <dt>사례</dt>
            <dd>
              통합약물관리 사례 기록과 공유 · <Link to="/cases">사례</Link>
            </dd>
          </div>
        </dl>
      </section>

      <section className="block">
        <h2 className="block__title">운영</h2>
        <dl className="flow">
          <div>
            <dt>운영</dt>
            <dd>
              {OPERATOR} · <Link to="/about/org">조직도</Link>
            </dd>
          </div>
          <div>
            <dt>참여 기관</dt>
            <dd>{schools.join(", ")}</dd>
          </div>
          {CONTACT && (
            <div>
              <dt>문의</dt>
              <dd>{CONTACT}</dd>
            </div>
          )}
        </dl>
        {FUNDING && <p className="small muted">{FUNDING}</p>}
      </section>
    </>
  );
}

function Org() {
  useTitle("조직도");
  const { name, members, studentLabel } = COMMITTEE;
  return (
    <>
      <section className="block">
        <h2 className="block__title">조직도</h2>
        <div className="orgwrap">
          <div className="org" role="img" aria-label={`${name} 조직도. 참여 연구진 ${members.length}명과 각 연구실의 ${studentLabel}`}>
            <div className="org__node org__node--root">{name}</div>
            <ul className={cls("org__row", members.length === 1 && "org__row--one")}>
              {members.map((m) => (
                <li key={`${m.name}-${m.affiliation}`}>
                  <div className="org__node">
                    <strong>
                      {m.name} {m.title}
                    </strong>
                    <span>{m.affiliation}</span>
                    {m.role && <em>{m.role}</em>}
                  </div>
                  <div className="org__node org__node--sub">
                    <strong>{studentLabel}</strong>
                    {m.students.length > 0 && <span>{m.students.join(", ")}</span>}
                  </div>
                </li>
              ))}
            </ul>
          </div>
        </div>
      </section>

      <section className="block">
        <h2 className="block__title">
          참여 연구진 <span>{members.length}</span>
        </h2>
        <div className="tablewrap">
          <table className="table">
            <thead>
              <tr>
                <th scope="col">이름</th>
                <th scope="col">소속</th>
                <th scope="col">{studentLabel}</th>
              </tr>
            </thead>
            <tbody>
              {members.map((m) => (
                <tr key={`${m.name}-${m.affiliation}`}>
                  <th scope="row">
                    {m.name} {m.title}
                    {m.role && <small>{m.role}</small>}
                  </th>
                  <td>{m.affiliation}</td>
                  <td>{m.students.length > 0 ? m.students.join(", ") : "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {FUNDING && <p className="small muted">{FUNDING}</p>}
      </section>
    </>
  );
}

function References() {
  const { catalog } = useCatalog();
  useTitle("근거 문헌");
  const papers = new Map<string, { citation: string; doi: string; models: string[] }>();
  for (const m of catalog?.models ?? []) {
    const entry = papers.get(m.doi) ?? { citation: m.citation, doi: m.doi, models: [] };
    entry.models.push(m.title);
    papers.set(m.doi, entry);
  }
  return (
    <section className="block">
      <h2 className="block__title">
        근거 문헌 <span>위해 예측 모델</span>
      </h2>
      <ul className="refs">
        {[...papers.values()].map((paper) => (
          <li key={paper.doi}>
            {paper.citation}{" "}
            <a href={`https://doi.org/${paper.doi}`} target="_blank" rel="noreferrer">
              doi:{paper.doi}
            </a>
            <small>{paper.models.join(", ")}</small>
          </li>
        ))}
      </ul>
    </section>
  );
}

export default function About() {
  const { me } = useAuth();
  return (
    <div className="narrow">
      <PageHead title="소개">
        {me?.public_apply && (
          <Link className="btn" to="/apply">
            통합약물관리 신청
          </Link>
        )}
      </PageHead>
      <nav className="tabs" aria-label="소개 메뉴">
        <NavLink to="/about" end>
          통합약물관리
        </NavLink>
        <NavLink to="/about/goals">목표</NavLink>
        <NavLink to="/about/org">조직도</NavLink>
        <NavLink to="/about/refs">근거 문헌</NavLink>
      </nav>
      <Routes>
        <Route index element={<What />} />
        <Route path="goals" element={<Goals />} />
        <Route path="org" element={<Org />} />
        <Route path="refs" element={<References />} />
        <Route path="*" element={<What />} />
      </Routes>
    </div>
  );
}
