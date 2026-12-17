import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api, errorMessages } from "../api";
import { useAuth } from "../auth";
import { formatDate, sexLabel } from "../format";
import Icon, { type IconName } from "../Icon";
import KoreaMap from "../services/intake/KoreaMap";
import type { PublicHome as HomeData } from "../types";
import { Loading, Notice, useTitle } from "../ui";
import { COMMITTEE, INTRO, OPERATOR } from "./content";
import { FourRow, HeroArt, StepRow } from "./Figures";

const QUICK: { to: string; label: string; icon: IconName; needsApply?: boolean }[] = [
  { to: "/track", label: "신청 조회", icon: "search", needsApply: true },
  { to: "/requests", label: "지역 현황", icon: "pin" },
  { to: "/cases", label: "사례", icon: "book" },
  { to: "/risk", label: "위해 예측", icon: "gauge" },
  { to: "/guide", label: "이용 안내", icon: "help" },
];

export default function PublicHome() {
  const { me } = useAuth();
  const navigate = useNavigate();
  const [data, setData] = useState<HomeData | null>(null);
  const [errors, setErrors] = useState<string[]>([]);
  const [sido, setSido] = useState("");
  useTitle("");

  useEffect(() => {
    let alive = true;
    api<HomeData>("/api/public/home", { keepSession: true })
      .then((d) => {
        if (!alive) return;
        setData(d);
        setSido([...d.regions].sort((a, b) => b.open - a.open)[0]?.id ?? "");
      })
      .catch((e) => alive && setErrors(errorMessages(e)));
    return () => {
      alive = false;
    };
  }, []);

  return (
    <>
      <section className="hero hero--art">
        <div className="hero__main">
          <h1>{INTRO.title}</h1>
          <p>{INTRO.text}</p>
          {me?.public_apply && (
            <div className="row">
              <Link className="btn btn--big" to="/apply">
                통합약물관리 신청
              </Link>
              <Link className="btn btn--line btn--big" to="/track">
                신청 조회
              </Link>
            </div>
          )}
          <small>{INTRO.who}</small>
        </div>
        <HeroArt />
        <aside className="hero__box" aria-label="참여 약사">
          <h2>참여 약사</h2>
          <Link className="btn" to="/login">
            로그인
          </Link>
          {me?.allow_signup && (
            <Link className="btn btn--line" to="/signup">
              가입 신청
            </Link>
          )}
          <ul>
            <li>
              <Link to="/requests">
                지역별 대기 신청
                <Icon name="arrowRight" size={14} />
              </Link>
            </li>
            <li>
              <Link to="/risk">
                위해 예측 계산
                <Icon name="arrowRight" size={14} />
              </Link>
            </li>
          </ul>
        </aside>
      </section>

      <nav className="quick" aria-label="바로가기">
        {QUICK.filter((q) => !q.needsApply || me?.public_apply).map((q) => (
          <Link key={q.to} to={q.to}>
            <Icon name={q.icon} size={22} weight={1.7} />
            {q.label}
            <Icon name="arrowRight" size={15} className="quick__go" />
          </Link>
        ))}
      </nav>

      <div className="brief">
        <section>
          <h2>이용 절차</h2>
          <StepRow />
        </section>
        <section>
          <div className="brief__head">
            <h2>약마다 확인하는 네 가지</h2>
            <Link to="/about">
              통합약물관리 소개
              <Icon name="arrowRight" size={13} />
            </Link>
          </div>
          <FourRow />
        </section>
      </div>

      <Notice messages={errors} />
      {!data && errors.length === 0 && <Loading />}
      {data && (
        <div className="status">
          <section className="panel">
            <div className="panel__head">
              <h2>지역별 대기</h2>
              <Link to={sido ? `/requests?sido=${sido}` : "/requests"}>
                시·군·구별
                <Icon name="arrowRight" size={13} />
              </Link>
            </div>
            <KoreaMap regions={data.regions} selected={sido} onSelect={(id: string) => navigate(`/requests?sido=${id}`)} />
          </section>

          <div className="status__side">
            <dl className="figures">
              <div>
                <dt>대기</dt>
                <dd>{data.stats.open}</dd>
              </div>
              <div>
                <dt>상담 진행</dt>
                <dd>{data.stats.assigned}</dd>
              </div>
              <div>
                <dt>상담 완료</dt>
                <dd>{data.stats.done}</dd>
              </div>
              <div>
                <dt>참여 기관</dt>
                <dd>{data.stats.orgs}</dd>
              </div>
            </dl>

            <section className="panel">
              <div className="panel__head">
                <h2>공지</h2>
                <Link to="/notices">
                  전체
                  <Icon name="arrowRight" size={13} />
                </Link>
              </div>
              {data.notices.length === 0 ? (
                <p className="empty">등록된 공지 없음</p>
              ) : (
                <ul className="nlist">
                  {data.notices.map((n) => (
                    <li key={n.id}>
                      <Link to={`/notices/${n.id}`}>{n.title}</Link>
                      <time>{formatDate(n.created_at)}</time>
                    </li>
                  ))}
                </ul>
              )}
            </section>

            <section className="panel">
              <div className="panel__head">
                <h2>사례</h2>
                <Link to="/cases">
                  전체
                  <Icon name="arrowRight" size={13} />
                </Link>
              </div>
              {data.cases.length === 0 ? (
                <p className="empty">공개된 사례 없음</p>
              ) : (
                <ul className="nlist">
                  {data.cases.map((c) => (
                    <li key={c.id}>
                      <Link to={`/cases/${c.id}`}>{c.title}</Link>
                      <span>
                        {c.age_label} {sexLabel(c.sex)}
                      </span>
                    </li>
                  ))}
                </ul>
              )}
            </section>
          </div>
        </div>
      )}

      {OPERATOR && (
        <p className="partners">
          <strong>운영</strong>
          {OPERATOR}
          <span>{[...new Set(COMMITTEE.members.map((m) => m.affiliation))].join(" · ")}</span>
          <Link to="/about/org">
            조직도
            <Icon name="arrowRight" size={13} />
          </Link>
        </p>
      )}
    </>
  );
}
