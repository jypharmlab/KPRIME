import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Link, NavLink, Route, Routes } from "react-router-dom";
import { api, errorMessages } from "../../api";
import { useAuth } from "../../auth";
import Flag from "../../Flag";
import { formatDateTime } from "../../format";
import type { AdminUser, AuditRow, OrgRow, Role, SignupRow } from "../../types";
import { Loading, Notice, PageHead, Seg, TextField, useTitle } from "../../ui";
import NoticeAdmin from "./NoticeAdmin";
import Stats from "./Stats";

function Secret({ user, onClose }: { user: AdminUser; onClose: () => void }) {
  const [copied, setCopied] = useState(false);
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(user.temporary_password ?? "");
      setCopied(true);
    } catch {
      setCopied(false);
    }
  };
  return (
    <div className="secret" role="status">
      <p>
        <strong>{user.display_name}</strong>({user.username}) 임시 비밀번호 · 이 화면에서만 표시
      </p>
      <code>{user.temporary_password}</code>
      <span className="row">
        <button type="button" className="btn btn--line" onClick={() => void copy()}>
          {copied ? "복사됨" : "복사"}
        </button>
        <button type="button" className="link" onClick={onClose}>
          닫기
        </button>
      </span>
    </div>
  );
}

function Users() {
  const { user: me } = useAuth();
  const isAdmin = me?.role === "admin";
  const [users, setUsers] = useState<AdminUser[] | null>(null);
  const [roles, setRoles] = useState<{ value: Role; label: string }[]>([]);
  const [orgs, setOrgs] = useState<OrgRow[]>([]);
  const [errors, setErrors] = useState<string[]>([]);
  const [secret, setSecret] = useState<AdminUser | null>(null);
  const [adding, setAdding] = useState(false);
  const [username, setUsername] = useState("");
  const [name, setName] = useState("");
  const [role, setRole] = useState<Role>("member");
  const [orgId, setOrgId] = useState("");
  useTitle("계정 관리");

  const load = useCallback(() => {
    api<{ users: AdminUser[]; roles: { value: Role; label: string }[] }>("/api/admin/users")
      .then((r) => {
        setUsers(r.users);
        setRoles(r.roles);
      })
      .catch((e) => setErrors(errorMessages(e)));
    api<{ orgs: OrgRow[] }>("/api/admin/orgs")
      .then((r) => setOrgs(r.orgs.filter((o) => o.is_active)))
      .catch(() => setOrgs([]));
  }, []);
  useEffect(load, [load]);

  const run = async (action: () => Promise<AdminUser>, reveal = false) => {
    setErrors([]);
    try {
      const result = await action();
      if (reveal) setSecret(result);
      load();
    } catch (e) {
      setErrors(errorMessages(e));
    }
  };

  const create = (e: FormEvent) => {
    e.preventDefault();
    void run(async () => {
      const made = await api<AdminUser>("/api/admin/users", {
        method: "POST",
        body: { username, display_name: name, role: isAdmin ? role : "member", org_id: isAdmin ? orgId : undefined },
      });
      setAdding(false);
      setUsername("");
      setName("");
      return made;
    }, true);
  };

  const patch = (u: AdminUser, body: object) =>
    run(() => api<AdminUser>(`/api/admin/users/${u.id}`, { method: "PATCH", body }));
  const resetPassword = (u: AdminUser) => {
    if (!window.confirm(`${u.display_name}의 비밀번호를 초기화하시겠습니까? 로그인 중이면 즉시 로그아웃됩니다.`)) return;
    void run(() => api<AdminUser>(`/api/admin/users/${u.id}/reset-password`, { method: "POST" }), true);
  };
  const resetTotp = (u: AdminUser) => {
    if (!window.confirm(`${u.display_name}의 OTP 등록을 초기화하시겠습니까?`)) return;
    void run(() => api<AdminUser>(`/api/admin/users/${u.id}/reset-totp`, { method: "POST" }));
  };

  return (
    <section className="block">
      <div className="block__head">
        <h2 className="block__title">
          계정 <span>{users?.length ?? ""}</span>
        </h2>
        {!adding && (
          <button type="button" className="btn" onClick={() => setAdding(true)}>
            계정 등록
          </button>
        )}
      </div>
      <Notice messages={errors} />
      {secret && <Secret user={secret} onClose={() => setSecret(null)} />}

      {adding && (
        <form className="editor" onSubmit={create}>
          <div className="editor__fields">
            <TextField id="new-username" label="아이디" value={username} onChange={setUsername} maxLength={50} autoFocus help="영문 소문자·숫자 3자 이상" />
            <TextField id="new-name" label="이름" value={name} onChange={setName} maxLength={50} />
            {isAdmin && (
              <>
                <div className="field">
                  <label htmlFor="new-org">기관</label>
                  <select id="new-org" value={orgId} onChange={(e) => setOrgId(e.target.value)} className={orgId ? "" : "is-empty"}>
                    <option value="">선택</option>
                    {orgs.map((o) => (
                      <option key={o.id} value={o.id}>
                        {o.name}
                      </option>
                    ))}
                  </select>
                </div>
                <Seg name="new-role" label="역할" value={role} options={roles} onChange={setRole} />
              </>
            )}
          </div>
          <p className="muted small">임시 비밀번호 발급 · 첫 로그인 시 변경</p>
          <div className="row">
            <button type="submit" className="btn" disabled={!username || !name || (isAdmin && !orgId)}>
              등록
            </button>
            <button type="button" className="btn btn--line" onClick={() => setAdding(false)}>
              취소
            </button>
          </div>
        </form>
      )}

      {users === null ? (
        <Loading />
      ) : (
        <div className="tablewrap">
          <table className="table">
            <thead>
              <tr>
                <th scope="col">이름 (아이디)</th>
                {isAdmin && <th scope="col">기관</th>}
                <th scope="col">역할</th>
                <th scope="col">상태</th>
                <th scope="col">최근 로그인</th>
                <th scope="col">관리</th>
              </tr>
            </thead>
            <tbody>
              {users.map((u) => {
                const self = u.id === me?.id;
                const manageable = !self && (isAdmin || u.role === "member");
                return (
                  <tr key={u.id} className={u.is_active ? "" : "is-off"}>
                    <th scope="row">
                      {u.display_name}
                      <small>
                        {u.username}
                        {u.license && ` · 면허 ${u.license}`}
                      </small>
                    </th>
                    {isAdmin && <td>{u.org.name}</td>}
                    <td>
                      {isAdmin && !self ? (
                        <select
                          className="select--small"
                          value={u.role}
                          aria-label={`${u.display_name}의 역할`}
                          onChange={(e) => void patch(u, { role: e.target.value })}
                        >
                          {roles.map((r) => (
                            <option key={r.value} value={r.value}>
                              {r.label}
                            </option>
                          ))}
                        </select>
                      ) : (
                        u.role_label
                      )}
                    </td>
                    <td>
                      <span className="flags">
                        {!u.is_active && <Flag kind="off" label="사용 중지" />}
                        {u.locked && <Flag kind="todo" label="잠김" />}
                        {u.must_change_password && <Flag kind="soon" label="임시 비밀번호" />}
                        {u.totp_enabled ? <Flag kind="ready" label="OTP" /> : <Flag kind="soon" label="OTP 없음" />}
                      </span>
                    </td>
                    <td>{formatDateTime(u.last_login_at)}</td>
                    <td>
                      {manageable ? (
                        <span className="actions">
                          <button type="button" className="link" onClick={() => resetPassword(u)}>
                            비밀번호 초기화
                          </button>
                          {u.totp_enabled && (
                            <button type="button" className="link" onClick={() => resetTotp(u)}>
                              OTP 초기화
                            </button>
                          )}
                          <button type="button" className="link" onClick={() => void patch(u, { is_active: !u.is_active })}>
                            {u.is_active ? "사용 중지" : "다시 사용"}
                          </button>
                        </span>
                      ) : (
                        <span className="muted">{self ? "본인" : "—"}</span>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

function Orgs() {
  const { user: me } = useAuth();
  const [orgs, setOrgs] = useState<OrgRow[] | null>(null);
  const [errors, setErrors] = useState<string[]>([]);
  const [name, setName] = useState("");
  useTitle("기관 관리");

  const load = useCallback(() => {
    api<{ orgs: OrgRow[] }>("/api/admin/orgs")
      .then((r) => setOrgs(r.orgs))
      .catch((e) => setErrors(errorMessages(e)));
  }, []);
  useEffect(load, [load]);

  const run = async (action: () => Promise<unknown>) => {
    setErrors([]);
    try {
      await action();
      load();
    } catch (e) {
      setErrors(errorMessages(e));
    }
  };
  const create = (e: FormEvent) => {
    e.preventDefault();
    void run(async () => {
      await api("/api/admin/orgs", { method: "POST", body: { name } });
      setName("");
    });
  };

  return (
    <section className="block">
      <h2 className="block__title">
        기관 <span>{orgs?.length ?? ""}</span>
      </h2>
      <p className="muted small">환자 정보는 기관 단위로 분리</p>
      <Notice messages={errors} />
      <form className="inline" onSubmit={create}>
        <TextField id="org-name" label="새 기관 이름" value={name} onChange={setName} maxLength={100} />
        <button type="submit" className="btn" disabled={name.trim().length < 2}>
          기관 등록
        </button>
      </form>
      {orgs === null ? (
        <Loading />
      ) : (
        <div className="tablewrap">
          <table className="table">
            <thead>
              <tr>
                <th scope="col">기관</th>
                <th scope="col">계정 수</th>
                <th scope="col">상태</th>
                <th scope="col">등록일</th>
                <th scope="col">관리</th>
              </tr>
            </thead>
            <tbody>
              {orgs.map((o) => (
                <tr key={o.id} className={o.is_active ? "" : "is-off"}>
                  <th scope="row">{o.name}</th>
                  <td>{o.users}</td>
                  <td>{o.is_active ? <Flag kind="ready" label="사용 중" /> : <Flag kind="off" label="사용 중지" />}</td>
                  <td>{formatDateTime(o.created_at)}</td>
                  <td>
                    {o.id === me?.org.id ? (
                      <span className="muted">내 기관</span>
                    ) : (
                      <button
                        type="button"
                        className="link"
                        onClick={() => {
                          const ask = o.is_active
                            ? `${o.name} 사용을 중지하시겠습니까? 소속 계정 전체가 로그인할 수 없게 됩니다.`
                            : `${o.name} 사용을 재개하시겠습니까?`;
                          if (window.confirm(ask)) void run(() => api(`/api/admin/orgs/${o.id}`, { method: "PATCH", body: { is_active: !o.is_active } }));
                        }}
                      >
                        {o.is_active ? "사용 중지" : "다시 사용"}
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

function Signups() {
  const [rows, setRows] = useState<SignupRow[] | null>(null);
  const [orgs, setOrgs] = useState<OrgRow[]>([]);
  const [errors, setErrors] = useState<string[]>([]);
  const [open, setOpen] = useState<SignupRow | null>(null);
  const [orgId, setOrgId] = useState("__new__");
  const [role, setRole] = useState<Role>("member");
  useTitle("가입 신청");

  const load = useCallback(() => {
    api<{ signups: SignupRow[] }>("/api/admin/signups")
      .then((r) => setRows(r.signups))
      .catch((e) => setErrors(errorMessages(e)));
    api<{ orgs: OrgRow[] }>("/api/admin/orgs")
      .then((r) => setOrgs(r.orgs.filter((o) => o.is_active)))
      .catch(() => setOrgs([]));
  }, []);
  useEffect(load, [load]);

  const decide = async (item: SignupRow, action: "approve" | "reject") => {
    setErrors([]);
    try {
      const body = action === "approve" ? (orgId === "__new__" ? { new_org_name: item.affiliation, role } : { org_id: orgId, role }) : {};
      await api(`/api/admin/signups/${item.id}/${action}`, { method: "POST", body });
      setOpen(null);
      load();
    } catch (e) {
      setErrors(errorMessages(e));
    }
  };

  return (
    <section className="block">
      <h2 className="block__title">
        가입 신청 <span>{rows?.length ?? ""}</span>
      </h2>
      <Notice messages={errors} />
      {open && (
        <div className="editor">
          <p>
            <strong>{open.display_name}</strong>({open.username}) · {open.affiliation} · 면허 {open.license || "미기재"}
          </p>
          {open.license_duplicate && <Notice messages={["같은 면허번호의 계정 또는 다른 신청이 있습니다."]} />}
          <div className="editor__fields">
            <div className="field">
              <label htmlFor="signup-org">소속 기관</label>
              <select id="signup-org" value={orgId} onChange={(e) => setOrgId(e.target.value)}>
                <option value="__new__">새 기관으로 등록: {open.affiliation}</option>
                {orgs.map((o) => (
                  <option key={o.id} value={o.id}>
                    {o.name}
                  </option>
                ))}
              </select>
            </div>
            <Seg
              name="signup-role"
              label="역할"
              value={role}
              options={[
                { value: "member", label: "사용자" },
                { value: "manager", label: "기관 관리자" },
              ]}
              onChange={setRole}
            />
          </div>
          <div className="row">
            <button type="button" className="btn" onClick={() => void decide(open, "approve")}>
              승인
            </button>
            <button type="button" className="btn btn--line" onClick={() => setOpen(null)}>
              취소
            </button>
          </div>
        </div>
      )}
      {rows === null ? (
        <Loading />
      ) : rows.length === 0 ? (
        <p className="empty">대기 중인 가입 신청 없음</p>
      ) : (
        <div className="tablewrap">
          <table className="table">
            <thead>
              <tr>
                <th scope="col">이름 (아이디)</th>
                <th scope="col">소속</th>
                <th scope="col">약사 면허번호</th>
                <th scope="col">신청일</th>
                <th scope="col">처리</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((item) => (
                <tr key={item.id}>
                  <th scope="row">
                    {item.display_name}
                    <small>{item.username}</small>
                  </th>
                  <td>{item.affiliation}</td>
                  <td className="table__when">
                    {item.license || "—"}
                    {item.license_duplicate && <small>중복</small>}
                  </td>
                  <td className="table__when">{formatDateTime(item.created_at)}</td>
                  <td>
                    <span className="actions">
                      <button type="button" className="link" onClick={() => (setOpen(item), setOrgId("__new__"), setRole("member"))}>
                        승인
                      </button>
                      <button
                        type="button"
                        className="link link--danger"
                        onClick={() => window.confirm(`${item.display_name}의 가입 신청을 반려하시겠습니까?`) && void decide(item, "reject")}
                      >
                        반려
                      </button>
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

const ACTION_GROUPS = [
  { value: "", label: "전체" },
  { value: "login", label: "로그인" },
  { value: "patient", label: "환자" },
  { value: "record", label: "기록" },
  { value: "request", label: "신청" },
  { value: "case", label: "사례" },
  { value: "user", label: "계정" },
  { value: "signup", label: "가입" },
];

function detailText(row: AuditRow): string {
  return Object.entries(row.detail)
    .map(([key, value]) => `${key}: ${typeof value === "object" ? JSON.stringify(value) : String(value)}`)
    .join(" · ");
}

function Audit() {
  const { user: me } = useAuth();
  const [rows, setRows] = useState<AuditRow[] | null>(null);
  const [next, setNext] = useState<number | null>(null);
  const [errors, setErrors] = useState<string[]>([]);
  const [group, setGroup] = useState("");
  const [username, setUsername] = useState("");
  const [applied, setApplied] = useState("");
  useTitle("접속기록");

  const fetchPage = useCallback(
    (before: number | null) => {
      const query = new URLSearchParams({ limit: "100" });
      if (before) query.set("before", String(before));
      if (group) query.set("action", group);
      if (applied) query.set("username", applied);
      api<{ logs: AuditRow[]; next_before: number | null }>(`/api/admin/audit?${query}`)
        .then((r) => {
          setRows((prev) => (before && prev ? [...prev, ...r.logs] : r.logs));
          setNext(r.next_before);
        })
        .catch((e) => setErrors(errorMessages(e)));
    },
    [group, applied],
  );
  useEffect(() => {
    setRows(null);
    fetchPage(null);
  }, [fetchPage]);

  const target = (row: AuditRow) => {
    const short = row.target_id.slice(0, 8);
    if (row.target_type === "patient") return <Link to={`/patients/${row.target_id}`}>환자 {short}</Link>;
    if (row.target_type === "record") return <Link to={`/records/${row.target_id}`}>기록 {short}</Link>;
    if (row.target_type === "user") return `계정 ${short}`;
    if (row.target_type === "org") return `기관 ${short}`;
    return "";
  };

  return (
    <section className="block">
      <h2 className="block__title">접속기록</h2>
      <p className="muted small">
        환자 정보의 내용은 기록되지 않음 · 수정·삭제 불가{me?.role === "manager" && " · 우리 기관의 기록만 표시"}
      </p>
      <Notice messages={errors} />
      <form
        className="toolbar"
        onSubmit={(e) => {
          e.preventDefault();
          setApplied(username.trim());
        }}
      >
        <div className="field field--inline">
          <label htmlFor="audit-group">종류</label>
          <select id="audit-group" value={group} onChange={(e) => setGroup(e.target.value)}>
            {ACTION_GROUPS.map((g) => (
              <option key={g.value} value={g.value}>
                {g.label}
              </option>
            ))}
          </select>
        </div>
        <div className="field field--inline">
          <label htmlFor="audit-user">아이디</label>
          <input id="audit-user" type="text" value={username} onChange={(e) => setUsername(e.target.value)} />
        </div>
        <button type="submit" className="btn btn--line">
          찾기
        </button>
      </form>
      {rows === null ? (
        <Loading />
      ) : rows.length === 0 ? (
        <p className="empty">기록 없음</p>
      ) : (
        <div className="tablewrap">
          <table className="table table--dense">
            <thead>
              <tr>
                <th scope="col">일시</th>
                <th scope="col">아이디</th>
                {me?.role === "admin" && <th scope="col">기관</th>}
                <th scope="col">작업</th>
                <th scope="col">대상</th>
                <th scope="col">세부</th>
                <th scope="col">접속 주소</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => (
                <tr key={row.id}>
                  <td className="nowrap">{formatDateTime(row.at)}</td>
                  <td>{row.username || "—"}</td>
                  {me?.role === "admin" && <td>{row.org}</td>}
                  <td className="nowrap">{row.action_label}</td>
                  <td className="nowrap">{target(row)}</td>
                  <td className="muted">{detailText(row)}</td>
                  <td>{row.ip}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {next && (
        <p>
          <button type="button" className="btn btn--line" onClick={() => fetchPage(next)}>
            이전 기록
          </button>
        </p>
      )}
    </section>
  );
}

export default function Admin() {
  const { user } = useAuth();
  if (!user || user.role === "member") {
    return (
      <>
        <PageHead title="관리" />
        <Notice messages={["권한이 없습니다."]} />
      </>
    );
  }
  return (
    <>
      <PageHead title="관리" />
      <nav className="tabs" aria-label="관리 메뉴">
        <NavLink to="/admin" end>
          계정
        </NavLink>
        {user.role === "admin" && <NavLink to="/admin/signups">가입 신청</NavLink>}
        {user.role === "admin" && <NavLink to="/admin/orgs">기관</NavLink>}
        {user.role === "admin" && <NavLink to="/admin/notices">공지</NavLink>}
        <NavLink to="/admin/stats">통계</NavLink>
        <NavLink to="/admin/audit">접속기록</NavLink>
      </nav>
      <Routes>
        <Route index element={<Users />} />
        {user.role === "admin" && <Route path="signups" element={<Signups />} />}
        {user.role === "admin" && <Route path="orgs" element={<Orgs />} />}
        {user.role === "admin" && <Route path="notices" element={<NoticeAdmin />} />}
        <Route path="stats" element={<Stats />} />
        <Route path="audit" element={<Audit />} />
        <Route path="*" element={<Notice messages={["없는 화면입니다."]} />} />
      </Routes>
    </>
  );
}
