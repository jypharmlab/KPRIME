import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api, errorMessages } from "../api";
import { useAuth } from "../auth";
import Flag from "../Flag";
import { formatDate } from "../format";
import Icon from "../Icon";
import type { NoticeBrief, NoticeFull } from "../types";
import { Loading, Notice, PageHead, useTitle } from "../ui";

export function NoticeList() {
  const { user } = useAuth();
  const [rows, setRows] = useState<NoticeBrief[] | null>(null);
  const [errors, setErrors] = useState<string[]>([]);
  useTitle("공지");

  useEffect(() => {
    api<{ notices: NoticeBrief[] }>("/api/notices", { keepSession: true })
      .then((r) => setRows(r.notices))
      .catch((e) => setErrors(errorMessages(e)));
  }, []);

  return (
    <div className="narrow">
      <PageHead title="공지">
        {user?.role === "admin" && (
          <Link className="btn btn--line" to="/admin/notices">
            공지 관리
          </Link>
        )}
      </PageHead>
      <Notice messages={errors} />
      {!rows && errors.length === 0 && <Loading />}
      {rows && rows.length === 0 && <p className="empty">등록된 공지 없음</p>}
      {rows && rows.length > 0 && (
        <ul className="nlist nlist--page">
          {rows.map((n) => (
            <li key={n.id}>
              <Link to={`/notices/${n.id}`}>{n.title}</Link>
              {n.pinned && <Flag kind="ready" label="고정" />}
              {!n.is_public && <Flag kind="soon" label="회원" />}
              <time>{formatDate(n.created_at)}</time>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

export function NoticeView() {
  const { id } = useParams();
  const [item, setItem] = useState<NoticeFull | null>(null);
  const [errors, setErrors] = useState<string[]>([]);
  useTitle(item?.title ?? "공지");

  useEffect(() => {
    let alive = true;
    setItem(null);
    api<NoticeFull>(`/api/notices/${id}`, { keepSession: true })
      .then((n) => alive && setItem(n))
      .catch((e) => alive && setErrors(errorMessages(e)));
    return () => {
      alive = false;
    };
  }, [id]);

  return (
    <div className="narrow">
      <p className="crumb">
        <Link to="/notices">
          <Icon name="arrowLeft" size={13} weight={2.4} />
          공지
        </Link>
      </p>
      {!item ? (
        errors.length > 0 ? (
          <>
            <PageHead title="공지" />
            <Notice messages={errors} />
          </>
        ) : (
          <Loading />
        )
      ) : (
        <>
          <PageHead title={item.title} lead={formatDate(item.created_at)} />
          <div className="prose">
            <p>{item.body}</p>
          </div>
        </>
      )}
    </div>
  );
}
