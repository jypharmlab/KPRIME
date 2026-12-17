import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, errorMessages } from "../api";
import { useAuth } from "../auth";
import { cls, formatDate } from "../format";
import Icon, { type IconName } from "../Icon";
import { dayLabel } from "../services/consult/Consult";
import type { Dashboard, IntakeOverview, NoticeBrief } from "../types";
import { Loading, Notice, useTitle } from "../ui";
import { PatientTable } from "./Patients";

const QUICK: { to: string; label: string; icon: IconName }[] = [
  { to: "/requests", label: "신청 현황", icon: "pin" },
  { to: "/patients", label: "환자", icon: "user" },
  { to: "/risk", label: "위해 예측", icon: "gauge" },
  { to: "/cases", label: "사례", icon: "book" },
  { to: "/notices", label: "공지", icon: "info" },
];

export default function Home() {
  const { user } = useAuth();
  const [data, setData] = useState<Dashboard | null>(null);
  const [intake, setIntake] = useState<IntakeOverview | null>(null);
  const [notices, setNotices] = useState<NoticeBrief[]>([]);
  const [errors, setErrors] = useState<string[]>([]);
  useTitle("");

  useEffect(() => {
    let alive = true;
    api<Dashboard>("/api/dashboard")
      .then((d) => alive && setData(d))
      .catch((e) => alive && setErrors(errorMessages(e)));
    api<IntakeOverview>("/api/intake/overview")
      .then((o) => alive && setIntake(o))
      .catch(() => undefined);
    api<{ notices: NoticeBrief[] }>("/api/notices")
      .then((r) => alive && setNotices(r.notices.slice(0, 5)))
      .catch(() => undefined);
    return () => {
      alive = false;
    };
  }, []);

  const open = intake?.totals.open ?? 0;
  const high = data?.stats.high_patients ?? 0;
  return (
    <>
      <section className="hero hero--work">
        <div className="hero__main">
          <h1>{user?.org.name}</h1>
          <p>
            {user?.display_name} · {user?.role_label}
          </p>
          <dl className="figures">
            <div className={cls(open > 0 && "is-todo")}>
              <dt>
                <Link to="/requests">대기 중인 신청</Link>
              </dt>
              <dd>{intake ? open : "–"}</dd>
            </div>
            <div>
              <dt>
                <Link to="/requests?tab=mine">우리 기관 담당 중</Link>
              </dt>
              <dd>{intake?.mine ?? "–"}</dd>
            </div>
            <div>
              <dt>
                <Link to="/patients">등록 환자</Link>
              </dt>
              <dd>{data?.stats.patients ?? "–"}</dd>
            </div>
            <div className={cls(high > 0 && "is-high")}>
              <dt>최근 평가 고위험</dt>
              <dd>{data ? high : "–"}</dd>
            </div>
          </dl>
        </div>
        <aside className="hero__box" aria-label="바로 하기">
          <h2>바로 하기</h2>
          <Link className="btn" to="/requests">
            신청 담당
          </Link>
          <Link className="btn btn--line" to="/patients?new=1">
            환자 등록
          </Link>
          <ul>
            <li>
              <Link to="/risk">
                위해 예측 계산
                <Icon name="arrowRight" size={14} />
              </Link>
            </li>
            <li>
              <Link to="/cases/new">
                사례 등록
                <Icon name="arrowRight" size={14} />
              </Link>
            </li>
          </ul>
        </aside>
      </section>

      <nav className="quick" aria-label="바로가기">
        {QUICK.map((q) => (
          <Link key={q.to} to={q.to}>
            <Icon name={q.icon} size={22} weight={1.7} />
            {q.label}
            <Icon name="arrowRight" size={15} className="quick__go" />
          </Link>
        ))}
      </nav>

      <Notice messages={errors} />
      {!data && errors.length === 0 && <Loading />}
      {data && (
        <div className="status status--work">
          <section className="panel">
            <div className="panel__head">
              <h2>
                최근 환자 <span>최근 7일 기록 {data.stats.records_7d}건</span>
              </h2>
              <Link to="/patients">
                전체
                <Icon name="arrowRight" size={13} />
              </Link>
            </div>
            <PatientTable patients={data.recent} empty="등록된 환자 없음" />
          </section>

          <div className="status__side">
            <section className="panel">
              <div className="panel__head">
                <h2>
                  상담 일정 <span>{data.upcoming.length}</span>
                </h2>
              </div>
              {data.upcoming.length === 0 ? (
                <p className="empty">예정된 상담 없음</p>
              ) : (
                <ul className="nlist">
                  {data.upcoming.map((u) => (
                    <li key={u.record_id}>
                      <Link to={`/patients/${u.patient_id}`}>{u.code}</Link>
                      <time>{dayLabel(u.date)}</time>
                    </li>
                  ))}
                </ul>
              )}
            </section>

            <section className="panel">
              <div className="panel__head">
                <h2>공지</h2>
                <Link to="/notices">
                  전체
                  <Icon name="arrowRight" size={13} />
                </Link>
              </div>
              {notices.length === 0 ? (
                <p className="empty">등록된 공지 없음</p>
              ) : (
                <ul className="nlist">
                  {notices.map((n) => (
                    <li key={n.id}>
                      <Link to={`/notices/${n.id}`}>{n.title}</Link>
                      <time>{formatDate(n.created_at)}</time>
                    </li>
                  ))}
                </ul>
              )}
            </section>
          </div>
        </div>
      )}
    </>
  );
}
