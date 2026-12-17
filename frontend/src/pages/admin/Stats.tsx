import { useEffect, useState } from "react";
import { api, errorMessages } from "../../api";
import type { Stats as StatsData } from "../../types";
import { Loading, Notice, useTitle } from "../../ui";

const monthLabel = (month: string) => month.replace("-", ".");

export default function Stats() {
  const [data, setData] = useState<StatsData | null>(null);
  const [errors, setErrors] = useState<string[]>([]);
  useTitle("통계");

  useEffect(() => {
    api<StatsData>("/api/admin/stats")
      .then(setData)
      .catch((e) => setErrors(errorMessages(e)));
  }, []);

  if (!data) return errors.length > 0 ? <Notice messages={errors} /> : <Loading />;
  const widest = Math.max(1, ...data.monthly.flatMap((m) => [m.applied, m.done]));
  const total = (key: "applied" | "done") => data.monthly.reduce((n, m) => n + m[key], 0);
  const bar = (value: number, kind: string) => (
    <td className="monthly__bar">
      <span>
        <i className={kind} style={{ display: "block", width: `${(value / widest) * 100}%` }} />
      </span>
      <b>{value}</b>
    </td>
  );

  return (
    <>
      <section className="block">
        <h2 className="block__title">
          월별 신청 <span>전체 기관 · 최근 6개월</span>
        </h2>
        <div className="tablewrap">
        <table className="table monthly">
          <thead>
            <tr>
              <th scope="col">월</th>
              <th scope="col">접수</th>
              <th scope="col">상담 완료</th>
            </tr>
          </thead>
          <tbody>
            {data.monthly.map((m) => (
              <tr key={m.month}>
                <th scope="row" className="table__when">
                  {monthLabel(m.month)}
                </th>
                {bar(m.applied, "is-applied")}
                {bar(m.done, "is-done")}
              </tr>
            ))}
          </tbody>
          <tfoot>
            <tr>
              <th scope="row">합계</th>
              <td>{total("applied")}</td>
              <td>{total("done")}</td>
            </tr>
          </tfoot>
        </table>
        </div>
      </section>

      <section className="block">
        <h2 className="block__title">기관별 현황</h2>
        <div className="tablewrap">
          <table className="table table--num">
            <thead>
              <tr>
                <th scope="col">기관</th>
                <th scope="col">사용자</th>
                <th scope="col">환자</th>
                <th scope="col">기록</th>
                <th scope="col">사례</th>
                <th scope="col">담당 중</th>
                <th scope="col">상담 완료</th>
              </tr>
            </thead>
            <tbody>
              {data.orgs.map((o) => (
                <tr key={o.id}>
                  <th scope="row">{o.name}</th>
                  <td>{o.users}</td>
                  <td>{o.patients}</td>
                  <td>{o.records}</td>
                  <td>{o.cases}</td>
                  <td>{o.assigned}</td>
                  <td>{o.done}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </>
  );
}
