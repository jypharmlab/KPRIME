import QRCode from "qrcode";
import { useEffect, useMemo, useState, type FormEvent } from "react";
import { api, errorMessages } from "../api";
import { useAuth } from "../auth";
import type { Me } from "../types";
import { Loading, Notice, TextField } from "../ui";

export function PasswordForm({ currentLabel = "현재 비밀번호", onDone }: { currentLabel?: string; onDone?: () => void }) {
  const { apply } = useAuth();
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [again, setAgain] = useState("");
  const [errors, setErrors] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (next !== again) {
      setErrors(["새 비밀번호와 확인이 일치하지 않습니다."]);
      return;
    }
    setBusy(true);
    setErrors([]);
    try {
      const me = await api<Partial<Me>>("/api/auth/password", {
        method: "POST",
        body: { current_password: current, new_password: next },
        keepSession: true,
      });
      setCurrent("");
      setNext("");
      setAgain("");
      apply(me);
      onDone?.();
    } catch (err) {
      setErrors(errorMessages(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <form className="stack" onSubmit={submit}>
      <Notice messages={errors} />
      <TextField id="pw-current" label={currentLabel} type="password" value={current} onChange={setCurrent} autoComplete="current-password" />
      <TextField
        id="pw-new"
        label="새 비밀번호"
        type="password"
        value={next}
        onChange={setNext}
        autoComplete="new-password"
        help="영문 대·소문자, 숫자, 특수문자 중 2종류 이상 10자 이상"
      />
      <TextField id="pw-again" label="새 비밀번호 확인" type="password" value={again} onChange={setAgain} autoComplete="new-password" />
      <div>
        <button type="submit" className="btn" disabled={busy || !current || !next || !again}>
          변경
        </button>
      </div>
    </form>
  );
}

function Qr({ text }: { text: string }) {
  const { size, path } = useMemo(() => {
    const qr = QRCode.create(text, { errorCorrectionLevel: "M" });
    const n = qr.modules.size;
    let d = "";
    for (let row = 0; row < n; row++) {
      for (let col = 0; col < n; col++) {
        if (qr.modules.data[row * n + col]) d += `M${col} ${row}h1v1h-1z`;
      }
    }
    return { size: n, path: d };
  }, [text]);
  return (
    <svg className="qr" viewBox={`-3 -3 ${size + 6} ${size + 6}`} role="img" aria-label="OTP 등록용 QR 코드" shapeRendering="crispEdges">
      <rect x={-3} y={-3} width={size + 6} height={size + 6} fill="#fff" />
      <path d={path} fill="#000" />
    </svg>
  );
}

export function TotpEnroll({ onDone }: { onDone?: () => void }) {
  const { apply } = useAuth();
  const [setup, setSetup] = useState<{ secret: string; uri: string } | null>(null);
  const [code, setCode] = useState("");
  const [errors, setErrors] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let alive = true;
    api<{ secret: string; uri: string }>("/api/auth/totp/setup", { method: "POST" })
      .then((s) => alive && setSetup(s))
      .catch((e) => alive && setErrors(errorMessages(e)));
    return () => {
      alive = false;
    };
  }, []);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setErrors([]);
    try {
      apply(await api<Partial<Me>>("/api/auth/totp/enable", { method: "POST", body: { code } }));
      onDone?.();
    } catch (err) {
      setErrors(errorMessages(err));
      setBusy(false);
    }
  };

  if (!setup) return errors.length > 0 ? <Notice messages={errors} /> : <Loading />;
  return (
    <form className="stack" onSubmit={submit}>
      <ol className="steps">
        <li>휴대전화에 인증 앱 설치 (Google Authenticator, Microsoft Authenticator 등)</li>
        <li>
          앱에서 QR 코드 촬영
          <div className="qrbox">
            <Qr text={setup.uri} />
            <p>
              촬영이 안 되면 직접 입력
              <code>{setup.secret}</code>
            </p>
          </div>
        </li>
        <li>앱에 표시된 6자리 코드 입력</li>
      </ol>
      <Notice messages={errors} />
      <TextField
        id="totp-code"
        label="인증 앱의 6자리 코드"
        value={code}
        onChange={(v) => setCode(v.replace(/\D/g, "").slice(0, 6))}
        inputMode="numeric"
        autoComplete="one-time-code"
        width="short"
      />
      <div>
        <button type="submit" className="btn" disabled={busy || code.length !== 6}>
          등록
        </button>
      </div>
    </form>
  );
}
