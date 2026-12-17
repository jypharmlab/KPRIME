import { useState } from "react";
import { useAuth } from "../auth";
import Flag from "../Flag";
import { Notice, PageHead, useTitle } from "../ui";
import { PasswordForm, TotpEnroll } from "./AccountForms";

export default function Account() {
  const { user } = useAuth();
  const [done, setDone] = useState("");
  const [enrolling, setEnrolling] = useState(false);
  useTitle("내 계정");
  if (!user) return null;

  return (
    <div className="narrow">
      <PageHead title="내 계정" />
      <Notice kind="done" messages={done ? [done] : []} />

      <section className="block">
        <h2 className="block__title">계정 정보</h2>
        <dl className="spec">
          <div>
            <dt>이름</dt>
            <dd>{user.display_name}</dd>
          </div>
          <div>
            <dt>아이디</dt>
            <dd>{user.username}</dd>
          </div>
          <div>
            <dt>기관</dt>
            <dd>{user.org.name}</dd>
          </div>
          <div>
            <dt>역할</dt>
            <dd>{user.role_label}</dd>
          </div>
          {user.license && (
            <div>
              <dt>약사 면허번호</dt>
              <dd>{user.license}</dd>
            </div>
          )}
        </dl>
        <p className="muted small">이름·역할 변경은 관리자 문의</p>
      </section>

      <section className="block">
        <h2 className="block__title">비밀번호 변경</h2>
        <PasswordForm onDone={() => setDone("비밀번호가 변경되었습니다.")} />
      </section>

      <section className="block">
        <div className="block__head">
          <h2 className="block__title">2단계 인증 (OTP)</h2>
          {user.totp_enabled ? <Flag kind="ready" label="등록됨" /> : <Flag kind="soon" label="등록 안 됨" />}
        </div>
        {user.totp_enabled ? (
          <p className="muted small">기기 변경·분실 시 관리자에게 초기화 요청</p>
        ) : enrolling ? (
          <TotpEnroll
            onDone={() => {
              setEnrolling(false);
              setDone("OTP가 등록되었습니다.");
            }}
          />
        ) : (
          <>
            <p>
              <button type="button" className="btn btn--line" onClick={() => setEnrolling(true)}>
                OTP 등록
              </button>
            </p>
          </>
        )}
      </section>
    </div>
  );
}
