import { useEffect, useRef, type ReactNode } from "react";
import { Link, NavLink, useLocation } from "react-router-dom";
import { useAuth } from "../auth";
import Icon from "../Icon";
import { OPERATOR } from "../pages/content";

export function BrandMark() {
  return (
    <svg className="brand__mark" width="20" height="20" viewBox="0 0 22 22" aria-hidden="true">
      <rect x="1" y="13" width="5" height="8" />
      <rect x="8.5" y="7" width="5" height="14" />
      <rect x="16" y="1" width="5" height="20" />
    </svg>
  );
}

export function Strip() {
  const notice = useAuth().me?.site_notice;
  if (!notice) return null;
  return (
    <div className="strip">
      <div className="strip__inner">
        <strong>시범 운영</strong>
        {notice}
      </div>
    </div>
  );
}

export default function Shell({ children }: { children: ReactNode }) {
  const { user, me, notice, logout } = useAuth();
  const location = useLocation();
  const menu = useRef<HTMLDetailsElement>(null);

  const lastPath = useRef(location.pathname);
  useEffect(() => {
    if (menu.current) menu.current.open = false;
    const from = lastPath.current;
    lastPath.current = location.pathname;
    const withinRisk = from.startsWith("/risk") && location.pathname.startsWith("/risk");
    if (from !== location.pathname && !withinRisk && !location.hash) window.scrollTo(0, 0);
  }, [location]);
  useEffect(() => {
    const close = (e: MouseEvent) => {
      if (menu.current?.open && !menu.current.contains(e.target as Node)) menu.current.open = false;
    };
    document.addEventListener("click", close);
    return () => document.removeEventListener("click", close);
  }, []);

  const siteName = me?.site_name ?? "";
  const showStrip = Boolean(user) || /^\/(apply|risk)(\/|$)/.test(location.pathname);

  return (
    <div className="site">
      <header className="top">
        <div className="top__inner">
          <Link className="brand" to="/">
            <BrandMark />
            {siteName}
            {me?.site_notice && <span className="brand__tag">시범 운영</span>}
          </Link>
          <nav className="nav" aria-label="주 메뉴">
            {user ? (
              <>
                <NavLink to="/" end>
                  홈
                </NavLink>
                <NavLink to="/requests">신청 현황</NavLink>
                <NavLink to="/patients">환자</NavLink>
                <NavLink to="/risk">위해 예측</NavLink>
                <NavLink to="/cases">사례</NavLink>
                <NavLink to="/notices">공지</NavLink>
                {user.role !== "member" && <NavLink to="/admin">관리</NavLink>}
              </>
            ) : (
              <>
                <NavLink to="/about">소개</NavLink>
                <NavLink to="/guide">이용 안내</NavLink>
                <NavLink to="/requests">지역 현황</NavLink>
                <NavLink to="/cases">사례</NavLink>
                <NavLink to="/risk">위해 예측</NavLink>
                <NavLink to="/notices">공지</NavLink>
              </>
            )}
          </nav>
          {user ? (
            <details className="menu" ref={menu}>
              <summary aria-label={`계정: ${user.display_name}`}>
                <span className="menu__name">{user.display_name}</span>
                <Icon name="chevron" size={14} />
              </summary>
              <div className="menu__panel">
                <p className="menu__who">
                  <strong>{user.display_name}</strong>
                  <span>
                    {user.org.name} · {user.role_label}
                  </span>
                </p>
                <Link to="/account">내 계정</Link>
                <button type="button" onClick={() => void logout()}>
                  로그아웃
                </button>
              </div>
            </details>
          ) : (
            <div className="top__side">
              {me?.public_apply && <Link to="/track">신청 조회</Link>}
              <Link className="btn btn--line" to="/login">
                로그인
              </Link>
            </div>
          )}
        </div>
      </header>

      {showStrip && <Strip />}
      {!user && notice && (
        <div className="strip" role="status">
          <div className="strip__inner">{notice}</div>
        </div>
      )}

      <main className="main">{children}</main>

      <footer className="foot">
        <div className="foot__inner">
          <div className="foot__id">
            <strong>{siteName}</strong>
            {OPERATOR && <span>운영 {OPERATOR}</span>}
          </div>
          <nav aria-label="바닥 메뉴">
            <Link to="/about">소개</Link>
            <Link to="/guide">이용 안내</Link>
            <Link to="/notices">공지</Link>
            {me?.public_apply && <Link to="/apply">통합약물관리 신청</Link>}
            {me?.public_apply && <Link to="/track">신청 조회</Link>}
          </nav>
          <p>위해 예측 결과는 참고용이며 임상 판단을 대체하지 않습니다.</p>
        </div>
      </footer>
    </div>
  );
}
