import type { IconName } from "../Icon";

export const INTRO = {
  title: "복용 중인 약 전체를\n약사가 점검합니다",
  text: "처방약, 일반약, 건강기능식품을 한자리에서 확인하고 상담합니다.",
  who: "환자 본인 또는 가족·보호자 신청",
  detail:
    "통합약물관리는 환자가 복용하는 모든 약을 약사가 한자리에서 검토하는 서비스입니다. " +
    "처방약, 약국에서 산 약, 건강기능식품을 함께 놓고 약마다 필요한지, 효과가 있는지, 안전한지, 제대로 복용할 수 있는지를 확인합니다.",
};

export const WHY = [
  "여러 병·의원에서 약을 받으면 서로의 처방을 알기 어렵습니다. 같은 효능의 약이 겹치거나, 함께 쓰면 안 되는 약이 섞이거나, 약의 부작용을 다른 병으로 여겨 약이 하나 더 늘기도 합니다.",
  "약의 가짓수가 많을수록 이런 일이 잦아지고 어지럼, 낙상, 입원으로 이어질 수 있습니다.",
];

export const CHECKS: { title: string; icon: IconName; text: string; detail: string }[] = [
  { title: "필요", icon: "pill", text: "꼭 필요한 약인지", detail: "지금 상태에 필요한 약인지, 치료가 필요한데 빠진 약은 없는지" },
  { title: "효과", icon: "trend", text: "용량과 복용법이 맞는지", detail: "용량과 복용법이 맞아 기대한 효과를 내고 있는지" },
  { title: "안전", icon: "shield", text: "부작용·중복·상호작용", detail: "부작용, 중복, 약물 상호작용이 없는지, 신장·간 기능에 맞는 용량인지" },
  { title: "복용", icon: "clock", text: "처방대로 복용하는지", detail: "처방대로 복용하고 있는지, 복용법이 지나치게 복잡하지 않은지" },
];

export const WHEN = [
  "매일 먹는 약이 많아 정리가 필요할 때",
  "여러 병·의원에서 받은 약이 겹치는지 알고 싶을 때",
  "약을 먹고 어지럼, 졸림, 속쓰림 같은 증상이 생겼을 때",
  "입원이나 퇴원 뒤 약이 바뀌어 헷갈릴 때",
  "약을 자주 빠뜨리거나 먹는 방법이 헷갈릴 때",
];

export const DOES = [
  { title: "목록 정리", text: "처방약, 일반약, 건강기능식품을 한 장의 목록으로 정리" },
  { title: "문제 확인", text: "중복, 상호작용, 용량, 부작용을 약마다 확인" },
  { title: "처방 조정", text: "조정이 필요하면 처방한 의사에게 의견 전달 (약사가 처방을 임의로 바꾸지 않음)" },
  { title: "복용 안내", text: "복용법 안내, 다음 상담에서 변화 확인" },
];

export const STEPS: { title: string; icon: IconName; text: string }[] = [
  { title: "신청", icon: "form", text: "신청서 작성, 접수번호 발급" },
  { title: "약사 지정", icon: "userCheck", text: "지역의 참여 약사가 담당 후 연락" },
  { title: "상담", icon: "talk", text: "복용 중인 약 전체 점검" },
];

export const PREPARE: { icon: IconName; title: string; text: string }[] = [
  { icon: "pill", title: "처방약", text: "복용 중인 약 전부" },
  { icon: "bottle", title: "일반약·건강기능식품", text: "약국에서 산 약, 영양제" },
  { icon: "form", title: "서류", text: "약 봉투나 처방전, 최근 검사 결과지" },
];

export const SOURCES = ["내과", "정형외과", "신경과", "약국 일반약", "건강기능식품"];
export const CASCADE = [
  { label: "약", text: "혈압약 증량" },
  { label: "부작용", text: "발목 부종" },
  { label: "약 추가", text: "이뇨제 처방" },
  { label: "새 부작용", text: "야간뇨, 다리 경련" },
];

export interface Member {
  name: string;
  title: string;
  affiliation: string;
  role?: string;
  students: string[];
}

export const OPERATOR = "통합약물관리 위원회";

export const COMMITTEE: { name: string; studentLabel: string; members: Member[] } = {
  name: OPERATOR,
  studentLabel: "대학원 연구진",
  members: [
    { name: "이주연", title: "교수", affiliation: "서울대학교 약학대학", students: [] },
    { name: "아영미", title: "교수", affiliation: "영남대학교 약학대학", students: [] },
    { name: "유윤미", title: "교수", affiliation: "연세대학교 약학대학", students: [] },
  ],
};

export const PURPOSE = "여러 약을 복용하는 환자가 안전하고 효과적으로 약을 쓰도록, 통합약물관리를 연구하고 현장에 보급합니다.";

export const GOALS = [
  { title: "환자와 약사 연결", text: "통합약물관리가 필요한 환자를 지역의 참여 약사와 연결합니다." },
  { title: "근거에 기반한 도구", text: "논문으로 발표된 약물 위해 예측모델을 현장에서 쓸 수 있는 도구로 제공합니다." },
  { title: "사례 축적과 공유", text: "통합약물관리 사례를 모으고 나누어 실무의 기준을 만들어 갑니다." },
  { title: "연구와 교육", text: "통합약물관리의 방법과 효과를 연구하고 약사 교육에 활용합니다." },
];

export const FUNDING = "";
export const CONTACT = "";
