import { useState, type FormEvent, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { api, ApiError, errorMessages } from "../api";
import { useAuth } from "../auth";
import { cls } from "../format";
import { BrandMark, Strip } from "../layout/Shell";
import type { Me } from "../types";
import { Notice, TextField, useTitle } from "../ui";
import { PasswordForm, TotpEnroll } from "./AccountForms";

export function Gate({ title, lead, wide, children }: { title: string; lead?: string; wide?: boolean; children: ReactNode }) {
  const { me, user, logout } = useAuth();
  return (
    <div className="site site--gate">
      <header className="top">
        <div className="top__inner">
          <Link className="brand" to="/">
            <BrandMark />
            {me?.site_name}
          </Link>
          {user ? (
            <button type="button" className="top__action" onClick={() => void logout()}>
              로그아웃
            </button>
          ) : (
            <Link className="top__action" to="/login">
              로그인
            </Link>
          )}
        </div>
      </header>
      {user && <Strip />}
      <main className={cls("gate", wide && "gate--wide")}>
        <h1>{title}</h1>
        {lead && <p className="gate__lead">{lead}</p>}
        {children}
      </main>
    </div>
  );
}

export function Login() {
  const { me, notice, apply, logout } = useAuth();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [code, setCode] = useState("");
  const [errors, setErrors] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const needsCode = me?.step === "totp";
  useTitle("로그인");

  const send = async (path: string, body: object) => {
    setBusy(true);
    setErrors([]);
    try {
      apply(await api<Partial<Me>>(path, { method: "POST", body, keepSession: true }));
      setPassword("");
      setCode("");
    } catch (err) {
      setErrors(errorMessages(err));
      if (needsCode && err instanceof ApiError && err.messages[0]?.includes("처음부터")) apply({ step: null });
    } finally {
      setBusy(false);
    }
  };

  if (needsCode) {
    const submit = (e: FormEvent) => {
      e.preventDefault();
      void send("/api/auth/totp", { code });
    };
    return (
      <Gate title="2단계 인증">
        <form className="stack" onSubmit={submit}>
          <Notice messages={errors} />
          <TextField
            id="login-code"
            label="인증 앱의 6자리 코드"
            value={code}
            onChange={(v) => setCode(v.replace(/\D/g, "").slice(0, 6))}
            inputMode="numeric"
            autoComplete="one-time-code"
            autoFocus
            width="short"
          />
          <div className="row">
            <button type="submit" className="btn" disabled={busy || code.length !== 6}>
              확인
            </button>
            <button type="button" className="link" onClick={() => void logout()}>
              다른 계정으로 로그인
            </button>
          </div>
        </form>
      </Gate>
    );
  }

  const submit = (e: FormEvent) => {
    e.preventDefault();
    void send("/api/auth/login", { username, password });
  };
  return (
    <Gate title="로그인">
      <form className="stack" onSubmit={submit}>
        <Notice kind="info" messages={notice ? [notice] : []} />
        <Notice messages={errors} />
        <TextField id="login-username" label="아이디" value={username} onChange={setUsername} autoComplete="username" autoFocus />
        <TextField
          id="login-password"
          label="비밀번호"
          type="password"
          value={password}
          onChange={setPassword}
          autoComplete="current-password"
        />
        <button type="submit" className="btn" disabled={busy || !username || !password}>
          로그인
        </button>
      </form>
      <p className="gate__foot">
        {me?.allow_signup && <Link to="/signup">가입 신청</Link>}
        {me?.public_apply && <Link to="/apply">통합약물관리 신청 (환자·보호자)</Link>}
        <span>비밀번호 분실·계정 잠금은 기관 관리자에게 문의</span>
      </p>
    </Gate>
  );
}

export function Setup() {
  const todo = useAuth().me?.todo ?? [];
  useTitle("계정 설정");
  if (todo.includes("change_password")) {
    return (
      <Gate title="비밀번호 변경" lead="임시 비밀번호입니다. 새 비밀번호를 정해 주십시오.">
        <PasswordForm currentLabel="임시 비밀번호" />
      </Gate>
    );
  }
  return (
    <Gate title="2단계 인증 등록" lead="로그인 시 인증 앱의 6자리 코드를 함께 확인합니다.">
      <TotpEnroll />
    </Gate>
  );
}

export function Signup() {
  const { me } = useAuth();
  const [username, setUsername] = useState("");
  const [name, setName] = useState("");
  const [affiliation, setAffiliation] = useState("");
  const [license, setLicense] = useState("");
  const [password, setPassword] = useState("");
  const [again, setAgain] = useState("");
  const [errors, setErrors] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [sent, setSent] = useState(false);
  useTitle("가입 신청");

  if (me && !me.allow_signup) {
    return (
      <Gate title="가입 신청">
        <p className="gate__lead">가입 신청을 받지 않습니다. 기관 관리자에게 계정을 요청하십시오.</p>
      </Gate>
    );
  }
  if (sent) {
    return (
      <Gate title="가입 신청 접수">
        <p className="gate__lead">접수되었습니다. 관리자 승인 후 로그인할 수 있습니다.</p>
        <p className="gate__foot">
          <Link to="/login">로그인 화면</Link>
        </p>
      </Gate>
    );
  }

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (password !== again) {
      setErrors(["비밀번호와 비밀번호 확인이 일치하지 않습니다."]);
      return;
    }
    setBusy(true);
    setErrors([]);
    try {
      await api("/api/auth/signup", {
        method: "POST",
        body: { username, display_name: name, affiliation, license, password },
        keepSession: true,
      });
      setSent(true);
    } catch (err) {
      setErrors(errorMessages(err));
      setBusy(false);
    }
  };

  return (
    <Gate title="약사 가입 신청" lead="관리자가 면허를 확인한 뒤 승인합니다.">
      <form className="stack" onSubmit={submit}>
        <Notice messages={errors} />
        <TextField id="su-username" label="아이디" value={username} onChange={setUsername} maxLength={50} autoComplete="username" help="영문 소문자·숫자 3자 이상" autoFocus />
        <TextField id="su-name" label="이름" value={name} onChange={setName} maxLength={50} autoComplete="name" />
        <TextField id="su-aff" label="소속" value={affiliation} onChange={setAffiliation} maxLength={100} placeholder="약국·병원 이름" />
        <TextField
          id="su-license"
          label="약사 면허번호"
          value={license}
          onChange={(v) => setLicense(v.replace(/\D/g, "").slice(0, 6))}
          inputMode="numeric"
          autoComplete="off"
          help="숫자만 입력"
          width="short"
        />
        <TextField
          id="su-pw"
          label="비밀번호"
          type="password"
          value={password}
          onChange={setPassword}
          autoComplete="new-password"
          help="영문 대·소문자, 숫자, 특수문자 중 2종류 이상 10자 이상"
        />
        <TextField id="su-pw2" label="비밀번호 확인" type="password" value={again} onChange={setAgain} autoComplete="new-password" />
        <button type="submit" className="btn" disabled={busy || !username || !name || !affiliation || !license || !password || !again}>
          신청
        </button>
      </form>
    </Gate>
  );
}
