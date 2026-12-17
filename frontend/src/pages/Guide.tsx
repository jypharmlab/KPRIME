import { Link } from "react-router-dom";
import { useAuth } from "../auth";
import { PageHead, useTitle } from "../ui";
import Icon from "../Icon";
import { PREPARE } from "./content";
import { StepRow } from "./Figures";

const FAQ_APPLICANT = [
  {
    q: "신청하면 바로 약사가 정해집니까?",
    a: "지역의 참여 약사가 신청을 담당하면 정해집니다. 진행 상황은 신청 조회에서 확인합니다.",
  },
  {
    q: "이름과 연락처는 누가 봅니까?",
    a: "담당 약사의 소속 기관만 봅니다. 지역 현황에는 건수만 나옵니다.",
  },
  { q: "신청을 취소할 수 있습니까?", a: "상담 완료 전에는 신청 조회에서 취소할 수 있습니다." },
  { q: "가족이 대신 신청해도 됩니까?", a: "가능합니다. 신청서에는 환자의 정보를 적습니다." },
];

const FAQ_PHARMACIST = [
  { q: "참여하려면 어떻게 합니까?", a: "약사 면허번호를 적어 가입 신청을 하고, 관리자 승인을 받아 로그인합니다." },
  {
    q: "다른 기관의 환자 기록을 볼 수 있습니까?",
    a: "볼 수 없습니다. 환자와 기록은 등록한 기관 안에서만 열람됩니다.",
  },
  {
    q: "위해 예측은 로그인 없이 쓸 수 있습니까?",
    a: "계산은 가능합니다. 기록 저장은 로그인 후 환자를 정해야 합니다.",
  },
];

function Faq({ items }: { items: { q: string; a: string }[] }) {
  return (
    <div className="faq">
      {items.map((item) => (
        <details key={item.q}>
          <summary>{item.q}</summary>
          <p>{item.a}</p>
        </details>
      ))}
    </div>
  );
}

export default function Guide() {
  const { me } = useAuth();
  useTitle("이용 안내");
  return (
    <div className="narrow">
      <PageHead title="이용 안내">
        {me?.public_apply && (
          <Link className="btn" to="/apply">
            통합약물관리 신청
          </Link>
        )}
      </PageHead>

      <section className="block">
        <h2 className="block__title">절차</h2>
        <StepRow />
      </section>

      <section className="block">
        <h2 className="block__title">상담 준비물</h2>
        <ul className="prepare">
          {PREPARE.map((item) => (
            <li key={item.title}>
              <i className="pict">
                <Icon name={item.icon} size={22} weight={1.6} />
              </i>
              <strong>{item.title}</strong>
              <span>{item.text}</span>
            </li>
          ))}
        </ul>
      </section>

      <section className="block">
        <h2 className="block__title">
          자주 묻는 질문 <span>신청인</span>
        </h2>
        <Faq items={FAQ_APPLICANT} />
      </section>

      <section className="block">
        <h2 className="block__title">
          자주 묻는 질문 <span>약사</span>
        </h2>
        <Faq items={FAQ_PHARMACIST} />
      </section>

      <section className="block">
        <h2 className="block__title">개인정보</h2>
        <dl className="spec">
          <div>
            <dt>신청 시 수집</dt>
            <dd>이름, 연락처, 사는 지역, 성별, 연령대, 약의 가짓수, 신청 사유</dd>
          </div>
          <div>
            <dt>열람 범위</dt>
            <dd>이름·연락처·남긴 말은 담당 약사의 소속 기관만 열람</dd>
          </div>
          <div>
            <dt>환자 기록</dt>
            <dd>이름과 주민등록번호를 받지 않으며, 등록한 기관 안에서만 열람</dd>
          </div>
          <div>
            <dt>보유 기간</dt>
            <dd>운영 기관의 개인정보 처리방침에 따름</dd>
          </div>
        </dl>
      </section>
    </div>
  );
}
