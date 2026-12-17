import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { api, errorMessages } from "../../api";
import Flag from "../../Flag";
import { formatDate } from "../../format";
import type { NoticeBrief, NoticeFull } from "../../types";
import { Loading, Notice, TextArea, TextField, useTitle } from "../../ui";

function Editor({ item, onDone, onCancel }: { item?: NoticeFull; onDone: (message: string) => void; onCancel: () => void }) {
  const [title, setTitle] = useState(item?.title ?? "");
  const [body, setBody] = useState(item?.body ?? "");
  const [isPublic, setIsPublic] = useState(item?.is_public ?? true);
  const [pinned, setPinned] = useState(item?.pinned ?? false);
  const [errors, setErrors] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setErrors([]);
    const payload = { title, body, is_public: isPublic, pinned };
    try {
      if (item) await api(`/api/notices/${item.id}`, { method: "PATCH", body: payload });
      else await api("/api/notices", { method: "POST", body: payload });
      onDone(item ? "수정되었습니다." : "등록되었습니다.");
    } catch (err) {
      setErrors(errorMessages(err));
      setBusy(false);
    }
  };

  return (
    <form className="editor" onSubmit={submit}>
      <TextField id="notice-title" label="제목" value={title} onChange={setTitle} maxLength={120} autoFocus />
      <TextArea id="notice-body" label="내용" value={body} onChange={setBody} maxLength={5000} rows={8} />
      <label className="toggle">
        <input type="checkbox" checked={isPublic} onChange={(e) => setIsPublic(e.target.checked)} />
        로그인하지 않은 방문자에게도 공개
      </label>
      <label className="toggle">
        <input type="checkbox" checked={pinned} onChange={(e) => setPinned(e.target.checked)} />
        목록 맨 위에 고정
      </label>
      <Notice messages={errors} />
      <div className="row">
        <button type="submit" className="btn" disabled={busy || title.trim().length < 2 || body.trim().length < 2}>
          {item ? "저장" : "등록"}
        </button>
        <button type="button" className="btn btn--line" onClick={onCancel}>
          취소
        </button>
      </div>
    </form>
  );
}

export default function NoticeAdmin() {
  const [rows, setRows] = useState<NoticeBrief[] | null>(null);
  const [errors, setErrors] = useState<string[]>([]);
  const [done, setDone] = useState("");
  const [editing, setEditing] = useState<NoticeFull | "new" | null>(null);
  const [removing, setRemoving] = useState("");
  useTitle("공지 관리");

  const load = useCallback(() => {
    api<{ notices: NoticeBrief[] }>("/api/notices")
      .then((r) => setRows(r.notices))
      .catch((e) => setErrors(errorMessages(e)));
  }, []);
  useEffect(load, [load]);

  const edit = async (id: string) => {
    setErrors([]);
    try {
      setEditing(await api<NoticeFull>(`/api/notices/${id}`));
    } catch (e) {
      setErrors(errorMessages(e));
    }
  };
  const remove = async (id: string) => {
    try {
      await api(`/api/notices/${id}`, { method: "DELETE" });
      setRemoving("");
      setDone("삭제되었습니다.");
      load();
    } catch (e) {
      setErrors(errorMessages(e));
    }
  };

  if (!rows) return errors.length > 0 ? <Notice messages={errors} /> : <Loading />;
  return (
    <>
      <Notice kind="done" messages={done ? [done] : []} />
      <Notice messages={errors} />
      {editing ? (
        <Editor
          key={editing === "new" ? "new" : editing.id}
          item={editing === "new" ? undefined : editing}
          onCancel={() => setEditing(null)}
          onDone={(message) => {
            setEditing(null);
            setDone(message);
            load();
          }}
        />
      ) : (
        <p>
          <button type="button" className="btn" onClick={() => (setDone(""), setEditing("new"))}>
            공지 등록
          </button>
        </p>
      )}

      {rows.length === 0 ? (
        <p className="empty">등록된 공지 없음</p>
      ) : (
        <div className="tablewrap">
          <table className="table">
            <thead>
              <tr>
                <th scope="col">제목</th>
                <th scope="col">공개</th>
                <th scope="col">등록일</th>
                <th scope="col">
                  <span className="hp">처리</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {rows.map((n) => (
                <tr key={n.id}>
                  <th scope="row">
                    <Link to={`/notices/${n.id}`}>{n.title}</Link>
                    {n.pinned && <small>고정</small>}
                  </th>
                  <td>
                    <Flag kind={n.is_public ? "ready" : "soon"} label={n.is_public ? "누구나" : "회원"} />
                  </td>
                  <td className="table__when">{formatDate(n.created_at)}</td>
                  <td className="table__acts">
                    {removing === n.id ? (
                      <>
                        삭제하시겠습니까?
                        <button type="button" className="link link--danger" onClick={() => void remove(n.id)}>
                          삭제
                        </button>
                        <button type="button" className="link" onClick={() => setRemoving("")}>
                          취소
                        </button>
                      </>
                    ) : (
                      <>
                        <button type="button" className="link" onClick={() => void edit(n.id)}>
                          수정
                        </button>
                        <button type="button" className="link" onClick={() => setRemoving(n.id)}>
                          삭제
                        </button>
                      </>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}
