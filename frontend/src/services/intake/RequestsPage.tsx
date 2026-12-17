import { useCallback, useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { api, errorMessages } from "../../api";
import { useAuth } from "../../auth";
import Flag, { type FlagKind } from "../../Flag";
import { cls, formatDate, sexLabel } from "../../format";
import type { CareRequest, IntakeOverview, RegionCount } from "../../types";
import { Loading, Notice, PageHead, useTitle } from "../../ui";
import KoreaMap, { RegionList } from "./KoreaMap";

const STATUS_FLAG: Record<CareRequest["status"], FlagKind> = { open: "todo", assigned: "todo", done: "soon", cancelled: "off" };

function Mine({ onCount }: { onCount: () => void }) {
  const [rows, setRows] = useState<CareRequest[] | null>(null);
  const [errors, setErrors] = useState<string[]>([]);
  const [only, setOnly] = useState<"" | CareRequest["status"]>("");
  useEffect(() => {
    api<{ requests: CareRequest[] }>("/api/intake/mine")
      .then((r) => setRows(r.requests))
      .catch((e) => setErrors(errorMessages(e)));
    onCount();
  }, [onCount]);
  if (errors.length > 0) return <Notice messages={errors} />;
  if (!rows) return <Loading />;
  if (rows.length === 0) return <p className="empty">담당 중인 신청 없음</p>;
  const count = (status: CareRequest["status"]) => rows.filter((r) => r.status === status).length;
  const shown = only ? rows.filter((r) => r.status === only) : rows;
  return (
    <>
      <div className="toolbar">
        <select className="select--small" value={only} onChange={(e) => setOnly(e.target.value as typeof only)} aria-label="상태">
          <option value="">전체 {rows.length}</option>
          <option value="assigned">담당 중 {count("assigned")}</option>
          <option value="done">완료 {count("done")}</option>
          <option value="cancelled">취소 {count("cancelled")}</option>
        </select>
      </div>
      <div className="tablewrap">
        <table className="table">
          <thead>
            <tr>
              <th scope="col">환자</th>
              <th scope="col">연락처</th>
              <th scope="col">지역</th>
              <th scope="col">상태</th>
              <th scope="col">담당자</th>
              <th scope="col">담당일</th>
            </tr>
          </thead>
          <tbody>
            {shown.map((r) => (
              <tr key={r.id}>
                <th scope="row">
                  <Link to={`/requests/${r.id}`}>{r.name}</Link>
                  <small>
                    {sexLabel(r.sex)} · {r.age_band}
                  </small>
                </th>
                <td className="table__when">{r.phone}</td>
                <td>
                  {r.sido_name} {r.sigungu}
                </td>
                <td>
                  <Flag kind={STATUS_FLAG[r.status]} label={r.status_label} />
                </td>
                <td>{r.assigned_to}</td>
                <td className="table__when">{formatDate(r.assigned_at ?? null)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}

export default function RequestsPage() {
  const { user, me } = useAuth();
  const navigate = useNavigate();
  const [params, setParams] = useSearchParams();
  const tab = user && params.get("tab") === "mine" ? "mine" : "region";
  const [overview, setOverview] = useState<IntakeOverview | null>(null);
  const [errors, setErrors] = useState<string[]>([]);
  const [sido, setSido] = useState(params.get("sido") ?? "");
  const [sigungu, setSigungu] = useState("");
  const [waiting, setWaiting] = useState<CareRequest[] | null>(null);
  const [picked, setPicked] = useState<CareRequest | null>(null);
  const [busy, setBusy] = useState(false);
  const signedIn = Boolean(user);
  useTitle(signedIn ? "신청 현황" : "지역 현황");

  const loadOverview = useCallback(() => {
    const request = signedIn
      ? api<IntakeOverview>("/api/intake/overview")
      : api<{ regions: RegionCount[] }>("/api/intake/regions", { keepSession: true }).then(({ regions }) => {
          const sum = (key: "open" | "assigned" | "done") => regions.reduce((n, r) => n + r[key], 0);
          return { regions, mine: 0, totals: { open: sum("open"), assigned: sum("assigned"), done: sum("done") } };
        });
    request
      .then((o) => {
        setOverview(o);
        setSido((current) => (o.regions.some((r) => r.id === current) ? current : [...o.regions].sort((a, b) => b.open - a.open)[0]?.id || ""));
      })
      .catch((e) => setErrors(errorMessages(e)));
  }, [signedIn]);
  useEffect(loadOverview, [loadOverview]);

  useEffect(() => {
    if (!signedIn || !sido || tab !== "region") return;
    let alive = true;
    setWaiting(null);
    setPicked(null);
    const query = new URLSearchParams({ sido, ...(sigungu ? { sigungu } : {}) });
    api<{ requests: CareRequest[] }>(`/api/intake/requests?${query}`)
      .then((r) => alive && setWaiting(r.requests))
      .catch((e) => alive && setErrors(errorMessages(e)));
    return () => {
      alive = false;
    };
  }, [signedIn, sido, sigungu, tab]);

  const region = useMemo(() => overview?.regions.find((r) => r.id === sido) ?? null, [overview, sido]);
  const widest = Math.max(1, ...(region?.sigungu.map((s) => s.open) ?? []));
  const choose = (id: string) => {
    setSido(id);
    setSigungu("");
  };

  const claim = async () => {
    if (!picked) return;
    setBusy(true);
    setErrors([]);
    try {
      await api(`/api/intake/requests/${picked.id}/claim`, { method: "POST" });
      navigate(`/requests/${picked.id}`, { state: { flash: "담당으로 지정되었습니다." } });
    } catch (e) {
      setErrors(errorMessages(e));
      setPicked(null);
      setBusy(false);
      loadOverview();
      setWaiting((rows) => rows?.filter((r) => r.id !== picked.id) ?? null);
    }
  };

  if (!overview) return errors.length > 0 ? <Notice messages={errors} /> : <Loading />;
  return (
    <>
      <PageHead title={signedIn ? "신청 현황" : "지역 현황"}>
        {!signedIn && me?.public_apply && (
          <Link className="btn" to="/apply">
            통합약물관리 신청
          </Link>
        )}
      </PageHead>
      <dl className={cls("tally tally--wide", signedIn && "tally--four")}>
        <div className={cls(signedIn && overview.totals.open > 0 && "is-todo")}>
          <dt>대기</dt>
          <dd>{overview.totals.open}</dd>
        </div>
        <div>
          <dt>담당 중</dt>
          <dd>{overview.totals.assigned}</dd>
        </div>
        <div>
          <dt>완료</dt>
          <dd>{overview.totals.done}</dd>
        </div>
        {signedIn && (
          <div>
            <dt>우리 기관 담당 중</dt>
            <dd>{overview.mine}</dd>
          </div>
        )}
      </dl>

      {signedIn && (
        <div className="tabs" role="group" aria-label="보기">
          <button type="button" aria-pressed={tab === "region"} onClick={() => setParams({})}>
            지역별 대기
          </button>
          <button type="button" aria-pressed={tab === "mine"} onClick={() => setParams({ tab: "mine" })}>
            우리 기관 담당<span>{overview.mine}</span>
          </button>
        </div>
      )}

      <Notice messages={errors} />

      {tab === "mine" ? (
        <Mine onCount={loadOverview} />
      ) : (
        <div className="region">
          <div className="panel">
            <KoreaMap regions={overview.regions} selected={sido} onSelect={choose} />
            <RegionList regions={overview.regions} selected={sido} onSelect={choose} />
          </div>
          {region && (
            <section className="panel">
              <div className="block__head">
                <h2 className="block__title">
                  {region.name}
                  <span>
                    대기 {region.open} · 담당 중 {region.assigned} · 완료 {region.done}
                  </span>
                </h2>
              </div>
              {region.sigungu.length === 0 ? (
                <p className="empty">대기 중인 신청 없음</p>
              ) : (
                <div className="bars" role="group" aria-label="시·군·구별 대기">
                  {signedIn && (
                    <button type="button" aria-pressed={sigungu === ""} onClick={() => setSigungu("")}>
                      전체
                      <span />
                      <b>{region.open}</b>
                    </button>
                  )}
                  {region.sigungu.map((s) =>
                    signedIn ? (
                      <button key={s.name} type="button" aria-pressed={sigungu === s.name} onClick={() => setSigungu(s.name)}>
                        {s.name}
                        <span>
                          <i style={{ display: "block", width: `${(s.open / widest) * 100}%` }} />
                        </span>
                        <b>{s.open}</b>
                      </button>
                    ) : (
                      <div key={s.name}>
                        {s.name}
                        <span>
                          <i style={{ display: "block", width: `${(s.open / widest) * 100}%` }} />
                        </span>
                        <b>{s.open}</b>
                      </div>
                    ),
                  )}
                </div>
              )}

              {!signedIn && (
                <p className="doorway">
                  대기 목록·담당 지정은 참여 약사 전용
                  <span className="row">
                    <Link className="btn btn--line" to="/login">
                      로그인
                    </Link>
                    {me?.allow_signup && <Link to="/signup">가입 신청</Link>}
                  </span>
                </p>
              )}

              {signedIn && picked && (
                <div className="confirm" role="alertdialog" aria-label="담당 확인">
                  <span>
                    {picked.sigungu} · {sexLabel(picked.sex)} {picked.age_band} 신청을 담당하시겠습니까?
                  </span>
                  <span className="row">
                    <button type="button" className="btn" disabled={busy} onClick={() => void claim()}>
                      담당
                    </button>
                    <button type="button" className="btn btn--line" onClick={() => setPicked(null)}>
                      취소
                    </button>
                  </span>
                </div>
              )}

              {signedIn &&
                region.sigungu.length > 0 &&
                (waiting === null ? (
                  <Loading />
                ) : waiting.length === 0 ? (
                  <p className="empty">대기 중인 신청 없음</p>
                ) : (
                  <div className="tablewrap">
                    <table className="table">
                      <thead>
                        <tr>
                          <th scope="col">접수일</th>
                          <th scope="col">시·군·구</th>
                          <th scope="col">환자</th>
                          <th scope="col">약</th>
                          <th scope="col">신청 사유</th>
                          <th scope="col">
                            <span className="hp">담당</span>
                          </th>
                        </tr>
                      </thead>
                      <tbody>
                        {waiting.map((r) => (
                          <tr key={r.id}>
                            <td className="table__when">{formatDate(r.created_at)}</td>
                            <td>{r.sigungu}</td>
                            <td>
                              {sexLabel(r.sex)} · {r.age_band}
                              <small>{r.applicant} 신청</small>
                            </td>
                            <td className="nowrap">{r.med_band}</td>
                            <td>
                              <ul className="chips">
                                {r.reasons.map((reason) => (
                                  <li key={reason}>{reason}</li>
                                ))}
                              </ul>
                            </td>
                            <td>
                              <button type="button" className="btn btn--line" onClick={() => setPicked(r)}>
                                담당
                              </button>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                ))}
            </section>
          )}
        </div>
      )}
    </>
  );
}
