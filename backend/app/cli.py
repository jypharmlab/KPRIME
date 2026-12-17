"""운영·개발 명령

python -m app.cli <명령>
  migrate | makemigration "설명" | newkeys | create-admin | seed-demo | reset-example-cases | dev-setup
"""
from __future__ import annotations

import argparse
import random
import secrets
import sys
from datetime import timedelta

from alembic import command
from alembic.config import Config
from cryptography.fernet import Fernet
from sqlalchemy import select

from .config import BACKEND_DIR, DATA_DIR, get_settings
from .db import SessionLocal, get_engine, utcnow
from .demo_cases import DEMO_CASES
from .platform.models import Notice, Organization, Patient, PatientMedication, Record, User
from .security import encrypt, hash_password, lookup_hash, temporary_password
from .services import get_service
from .services.base import ServiceInputError
from .services.cases.service import CaseReport
from .services.intake.models import AGE_BANDS, MED_BANDS, REASONS, CareRequest
from .services.intake.regions import SIDO


def _alembic() -> Config:
    config = Config()
    config.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    return config


def migrate() -> None:
    get_engine()
    command.upgrade(_alembic(), "head")


def makemigration(message: str) -> None:
    get_engine()
    command.revision(_alembic(), message=message, autogenerate=True)


def newkeys() -> None:
    print("아래 두 줄을 서버의 .env 파일에 넣으세요. 다시 만들면 저장된 환자 번호를 읽을 수 없으니 안전한 곳에 따로 보관하세요.")
    print(f"SECRET_KEY={secrets.token_urlsafe(48)}")
    print(f"DATA_KEY={Fernet.generate_key().decode()}")


def _get_or_create_org(db, name: str) -> Organization:
    org = db.scalar(select(Organization).where(Organization.name == name))
    if org is None:
        org = Organization(name=name)
        db.add(org)
        db.flush()
    return org


def _create_user(
    db, org: Organization, username: str, name: str, role: str, *, temporary: bool, password: str | None = None,
    license_no: str = "",
) -> str | None:
    if db.scalar(select(User).where(User.username == username)):
        return None
    password = password or temporary_password()
    db.add(
        User(
            org_id=org.id, username=username, display_name=name, role=role,
            password_hash=hash_password(password), must_change_password=temporary,
            license_enc=encrypt(license_no) if license_no else None,
            license_hash=lookup_hash("license", license_no) if license_no else None,
        )
    )
    db.flush()
    return password


def create_admin(org_name: str, username: str, name: str) -> None:
    migrate()
    with SessionLocal() as db:
        org = _get_or_create_org(db, org_name)
        password = _create_user(db, org, username.strip().lower(), name, "admin", temporary=True)
        if password is None:
            print(f"'{username}' 계정이 이미 있습니다. 바꾼 것이 없습니다.")
            return
        db.commit()
    print(f"플랫폼 관리자 계정을 만들었습니다. 기관: {org_name} / 아이디: {username}")
    print(f"임시 비밀번호: {password}")
    print("이 비밀번호는 다시 볼 수 없습니다. 첫 로그인 때 새 비밀번호로 바꾸게 됩니다.")


_DEMO = (
    ("가상-001", "M", 78, "내과 71병동", [
        (16, dict(hx_aki=True, raasi=True, diuretic_loop=True, ppi=True)),
        (2, dict(hx_aki=True, raasi=True, diuretic_loop=True, ppi=True, nsaid=True, nsaid_long=True,
                 nsaid_type="nonselective", nsaid_high_dose=True, antiplatelet="single",
                 antineoplastic=True, ed_visit_3m=True, antineoplastic_cytotoxic=True,
                 n_cns_drugs=3, n_medications=10)),
    ]),
    ("가상-002", "F", 81, "내과 71병동", [
        (5, dict(uti=True, ppi=True, raasi=True, diuretic_loop=True, nsaid=True, nsaid_long=True,
                 nsaid_type="cox2", oral_anticoagulant=True)),
    ]),
    ("가상-003", "F", 66, "외과 52병동", [(9, dict())]),
    ("가상-004", "M", 72, "종양내과", [
        (1, dict(antineoplastic=True, antineoplastic_initiation=True, lung_cancer=True, n_cns_drugs=1,
                 n_medications=6, opioid_regular=True, laxative=True)),
    ]),
    ("가상-005", "M", 70, "신장내과", [
        (3, dict(dialysis_esrd=True, nsaid=True, nsaid_long=True, nsaid_type="nonselective", bleed_gi=True)),
    ]),
    ("가상-006", "F", 59, "외과 52병동", []),
)


_PHARMACY_DEMO = (
    ("약국-001", "F", 78, "방문 상담", [
        (6, dict(oral_anticoagulant=True, antiplatelet="single", nsaid=True, nsaid_long=True, nsaid_type="nonselective")),
    ]),
    ("약국-002", "M", 71, "약국 상담", [
        (1, dict(raasi=True, diuretic_loop=True, nsaid=True, nsaid_long=True, nsaid_type="cox2", ppi=True)),
    ]),
    ("약국-003", "F", 83, "방문 상담", []),
)

_DEMO_MEDS = {
    "약국-001": (
        ("아픽사반", "5 mg", "1일 2회", "심방세동", "순환기내과"),
        ("아스피린", "100 mg", "1일 1회", "심혈관 질환 예방", "동네 의원"),
        ("나프록센", "500 mg", "1일 2회", "무릎 통증", "정형외과 의원"),
        ("암로디핀", "5 mg", "1일 1회", "고혈압", "순환기내과"),
    ),
    "약국-002": (
        ("발사르탄", "80 mg", "1일 1회", "고혈압", "내과 의원"),
        ("푸로세미드", "20 mg", "1일 1회 아침", "부종", "내과 의원"),
        ("세레콕시브", "200 mg", "1일 1회", "허리 통증", "정형외과 의원"),
        ("에스오메프라졸", "20 mg", "1일 1회 아침 식전", "위염", "내과 의원"),
    ),
    "약국-003": (
        ("졸피뎀", "10 mg", "취침 전", "불면", "신경과 의원"),
        ("트리아졸람", "0.25 mg", "취침 전", "불면", "내과 의원"),
        ("알렌드론산", "70 mg", "주 1회", "골다공증", "내과 의원"),
    ),
    "가상-001": (
        ("아픽사반", "5 mg", "1일 2회", "심방세동", "순환기내과"),
        ("로사르탄", "50 mg", "1일 1회", "고혈압", "순환기내과"),
        ("푸로세미드", "40 mg", "1일 1회 아침", "부종", "신장내과"),
        ("에스오메프라졸", "20 mg", "1일 1회 아침 식전", "위식도 역류", "소화기내과"),
        ("나프록센", "500 mg", "1일 2회", "무릎 통증", "동네 의원"),
        ("아스피린", "100 mg", "1일 1회", "심혈관 질환 예방", "순환기내과"),
    ),
    "가상-002": (
        ("와파린", "3 mg", "1일 1회 저녁", "심방세동", "순환기내과"),
        ("세레콕시브", "200 mg", "1일 1회", "관절염", "정형외과"),
        ("란소프라졸", "15 mg", "1일 1회", "위염", "내과"),
    ),
    "가상-004": (
        ("옥시코돈 서방정", "10 mg", "1일 2회", "암성 통증", "종양내과"),
        ("락툴로오스 시럽", "15 mL", "1일 2회", "변비 예방", "종양내과"),
    ),
}

_DEMO_CONSULTS = {
    "약국-001": (
        (6, dict(mode="pharmacy", problems=["ddi", "unnecessary"], next_days=4,
                 content="조제 대기 중 속쓰림을 호소함. 항응고제, 아스피린, 나프록센을 함께 복용 중이고 세 약의 처방처가 모두 다름. 검은 변은 없다고 함.",
                 plan="정형외과와 순환기내과에 의견서 전달. 복용약 목록을 드리고 다음 조제일에 변경 여부 확인.")),
    ),
    "약국-003": (
        (3, dict(mode="visit", problems=["dup", "pim"], next_days=9,
                 content="집에 있는 약 봉투를 모아 확인함. 서로 다른 의원에서 받은 수면제 두 가지를 매일 밤 함께 복용. 최근 두 달 사이 새벽에 두 번 넘어짐.",
                 plan="두 처방의에게 중복 사실 전달. 보호자와 야간 조명 설치 상의.")),
    ),
    "가상-001": (
        (2, dict(mode="visit", problems=["ddi", "pim"], next_days=12,
                 content="약 봉투를 모아 확인함. 항응고제와 NSAID를 함께 복용 중이며 최근 속쓰림과 검은 변은 없다고 함. 무릎 통증으로 동네 의원에서 받은 나프록센을 두 달째 복용.",
                 plan="처방의에게 진통제 변경 검토 의견서 전달. 2주 뒤 전화로 증상 확인.")),
    ),
    "가상-002": (
        (5, dict(mode="phone", problems=["adherence"], next_days=3,
                 content="저녁 약을 주 2회 정도 빠뜨린다고 함. 복약 달력 사용을 권하고 보호자와 통화함.",
                 plan="복약 달력 전달, 다음 통화에서 남은 약 개수 확인.")),
    ),
}

_DEMO_NOTICES = (
    ("[예시] 통합약물관리 시범 운영 안내", True, True,
     "통합약물관리 플랫폼을 시범 운영합니다.\n\n신청은 '통합약물관리 신청'에서, 진행 상황은 '신청 조회'에서 확인할 수 있습니다.\n시범 운영 기간에는 일부 지역에서 약사 지정이 늦어질 수 있습니다."),
    ("[예시] 참여 약사 가입 신청 방법", True, False,
     "참여를 원하는 약사는 '가입 신청'에서 아이디와 소속을 적어 신청합니다.\n관리자 승인 후 로그인할 수 있으며, 첫 로그인 때 2단계 인증을 등록합니다."),
    ("[예시] 상담 기록 작성 기준", False, False,
     "상담 기록에는 상담일, 방식, 발견한 약물 관련 문제, 계획을 적습니다.\n환자 이름이나 주민등록번호는 적지 않습니다."),
)


def seed_notices(username: str) -> int:
    migrate()
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.username == username))
        if user is None or db.scalar(select(Notice.id).limit(1)):
            return 0
        now = utcnow()
        for index, (title, is_public, pinned, body) in enumerate(_DEMO_NOTICES):
            db.add(Notice(title=title, body=body, is_public=is_public, pinned=pinned, author_id=user.id,
                          created_at=now - timedelta(days=4 * index + 1)))
        db.commit()
    return len(_DEMO_NOTICES)


def seed_demo(org_name: str, username: str, patients: tuple = ()) -> int:
    migrate()
    service = get_service("risk")
    made = 0
    with SessionLocal() as db:
        org = db.scalar(select(Organization).where(Organization.name == org_name))
        user = db.scalar(select(User).where(User.username == username.strip().lower()))
        if org is None or user is None or user.org_id != org.id:
            raise SystemExit("기관 또는 계정을 찾을 수 없습니다 (계정은 그 기관 소속이어야 합니다).")
        now = utcnow()
        for code, sex, age, ward, visits in patients or _DEMO:
            code_hash = lookup_hash(org.id, code)
            if db.scalar(select(Patient).where(Patient.org_id == org.id, Patient.code_hash == code_hash)):
                continue
            patient = Patient(
                org_id=org.id, code_enc=encrypt(code), code_hash=code_hash, sex=sex,
                birth_year=now.year - age, ward=ward, created_by=user.id,
            )
            db.add(patient)
            db.flush()
            for days_ago, extra in visits:
                try:
                    content = service.build_record({"age": age, "sex": sex, **extra})
                except ServiceInputError:
                    break
                when = now - timedelta(days=days_ago, hours=3)
                db.add(
                    Record(
                        org_id=org.id, patient_id=patient.id, service=service.id, inputs=content.inputs,
                        results=content.results, summary=content.summary, display=content.display,
                        engine_version=content.engine_version, created_by=user.id, created_at=when,
                    )
                )
                patient.updated_at = when
            for name, dose, frequency, purpose, prescriber in _DEMO_MEDS.get(code, ()):
                db.add(PatientMedication(org_id=org.id, patient_id=patient.id, name=name, dose=dose, frequency=frequency,
                                         purpose=purpose, prescriber=prescriber, created_by=user.id))
            for days_ago, visit in _DEMO_CONSULTS.get(code, ()):
                when = now - timedelta(days=days_ago, hours=1)
                content = get_service("consult").build_record({
                    "date": when.date().isoformat(), "mode": visit["mode"], "problems": visit["problems"],
                    "content": visit["content"], "plan": visit["plan"],
                    "next_date": (now + timedelta(days=visit["next_days"])).date().isoformat(),
                })
                db.add(Record(org_id=org.id, patient_id=patient.id, service="consult", inputs=content.inputs,
                              results=content.results, summary=content.summary, display=content.display,
                              created_by=user.id, created_at=when))
                patient.updated_at = when
            made += 1
        db.commit()
    return made


def seed_requests(assignees: tuple[str, ...] = ()) -> int:
    migrate()
    rng = random.Random(20261211)
    weights = {"seoul": 9, "gyeonggi": 11, "busan": 4, "incheon": 4, "gyeongnam": 4, "gyeongbuk": 3, "daegu": 3,
               "jeonnam-gwangju": 4, "chungnam": 3, "jeonbuk": 2, "chungbuk": 2, "gangwon": 2, "daejeon": 2,
               "ulsan": 1, "sejong": 1, "jeju": 1}
    with SessionLocal() as db:
        if db.scalar(select(CareRequest.id).limit(1)):
            return 0
        users = [u for u in (db.scalar(select(User).where(User.username == name)) for name in assignees) if u]
        now = utcnow()
        total = 0
        for sido in SIDO:
            for _ in range(weights.get(sido.id, 1) + rng.randint(0, 2)):
                total += 1
                phone = f"0100000{total:04d}"
                roll = rng.random()
                item = CareRequest(
                    receipt=f"DEMO{total:04d}", sido=sido.id, sigungu=rng.choice(sido.sigungu),
                    name_enc=encrypt(f"가상 신청자 {total:02d}"), phone_enc=encrypt(phone),
                    phone_hash=lookup_hash("care-request", phone),
                    applicant=rng.choice(["self", "self", "family"]), sex=rng.choice("MF"),
                    age_band=rng.choices([v for v, _ in AGE_BANDS], weights=[1, 3, 5, 4])[0],
                    med_band=rng.choices([v for v, _ in MED_BANDS], weights=[1, 4, 5, 1])[0],
                    reasons=sorted(rng.sample([v for v, _ in REASONS[:5]], rng.randint(1, 2))),
                    created_at=now - timedelta(days=rng.randint(0, 28), hours=rng.randint(0, 20)),
                )
                if users and roll > 0.78:
                    user = rng.choice(users)
                    item.status = "done" if roll > 0.92 else "assigned"
                    item.assigned_to, item.assigned_org = user.id, user.org_id
                    item.assigned_at = item.created_at + timedelta(days=1)
                    if item.status == "done":
                        item.closed_at, item.close_note = item.assigned_at + timedelta(days=6), "방문 상담 2회, 처방 조정 의뢰"
                db.add(item)
        db.commit()
    return total


def claim_demo_requests(username: str, count: int = 2) -> int:
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.username == username))
        if user is None or db.scalar(select(CareRequest.id).where(CareRequest.assigned_to == user.id).limit(1)):
            return 0
        rows = list(db.scalars(
            select(CareRequest).where(CareRequest.status == "open", CareRequest.receipt.like("DEMO%"), CareRequest.sido == "seoul")
            .order_by(CareRequest.created_at).limit(count)
        ))
        for item in rows:
            item.status, item.assigned_to, item.assigned_org = "assigned", user.id, user.org_id
            item.assigned_at = utcnow() - timedelta(hours=20)
        db.commit()
        return len(rows)


def seed_cases(usernames: tuple[str, ...], replace: bool = False, community: str = "") -> int:
    migrate()
    with SessionLocal() as db:
        users = [u for u in (db.scalar(select(User).where(User.username == name)) for name in usernames) if u is not None]
        local = db.scalar(select(User).where(User.username == community)) if community else None
        if not users:
            return 0
        if replace:
            for old in db.scalars(select(CaseReport).where(CaseReport.title.like("[예시]%"))):
                db.delete(old)
            db.flush()
        elif db.scalar(select(CaseReport.id).limit(1)):
            return 0
        now = utcnow()
        for index, case in enumerate(DEMO_CASES):
            user = local if local is not None and case["setting"] in ("pharmacy", "home") else users[index % len(users)]
            db.add(CaseReport(org_id=user.org_id, author_id=user.id, created_at=now - timedelta(days=3 * index + 1), **case))
        db.commit()
    return len(DEMO_CASES)


DEV_MASTER = ("snu", "pharm")
DEV_PHARMACIST = ("test_id", "test_pw")
_PHARMACY = "새봄약국 (시험용)"


def dev_setup() -> None:
    if get_settings().is_prod:
        raise SystemExit("dev-setup 은 운영 환경에서 쓸 수 없습니다. create-admin 을 쓰세요.")
    migrate()
    accounts = (
        ("연구실 (시험용)", DEV_MASTER[0], "관리자", "admin"),
        ("연구실 (시험용)", "lab-user", "연구실 사용자", "member"),
        ("가나병원 (시험용)", "hosp-manager", "가나병원 관리자", "manager"),
        ("가나병원 (시험용)", "hosp-user", "가나병원 약사", "member"),
        (_PHARMACY, DEV_PHARMACIST[0], "시험 약사", "member"),
    )
    fixed = dict((DEV_MASTER, DEV_PHARMACIST))
    lines: list[str] = []
    with SessionLocal() as db:
        for org_name, username, name, role in accounts:
            org = _get_or_create_org(db, org_name)
            password = _create_user(db, org, username, name, role, temporary=False, password=fixed.get(username),
                                    license_no="10001" if username == DEV_PHARMACIST[0] else "")
            if password is not None:
                lines.append(f"{username}\t{password}\t{name} / {org_name}")
        db.commit()
    made = (seed_demo("연구실 (시험용)", DEV_MASTER[0]) + seed_demo("가나병원 (시험용)", "hosp-user")
            + seed_demo(_PHARMACY, DEV_PHARMACIST[0], _PHARMACY_DEMO))
    asked = seed_requests(("hosp-user", "lab-user"))
    claim_demo_requests(DEV_PHARMACIST[0])
    cases = seed_cases(("hosp-user", "lab-user"), community=DEV_PHARMACIST[0])
    seed_notices(DEV_MASTER[0])
    path = DATA_DIR / "dev-accounts.txt"
    if lines:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        header = "내 PC 시험용 계정 (아이디, 비밀번호, 설명). 이 파일은 저장소에 올라가지 않습니다.\n"
        existing = path.read_text(encoding="utf-8") if path.exists() else header
        path.write_text(existing + "\n".join(lines) + "\n", encoding="utf-8")
    print(f"시험 계정 {len(lines)}개, 가상 환자 {made}명, 가상 신청 {asked}건, 예시 사례 {cases}건을 만들었습니다.")
    print(f"계정 정보: {path}")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m app.cli", description="통합약물관리 플랫폼 운영 명령")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("migrate")
    sub.add_parser("makemigration").add_argument("message")
    sub.add_parser("newkeys")
    admin = sub.add_parser("create-admin")
    admin.add_argument("--org", required=True, help="기관 이름")
    admin.add_argument("--username", required=True, help="로그인 아이디")
    admin.add_argument("--name", default="관리자", help="표시할 이름")
    demo = sub.add_parser("seed-demo")
    demo.add_argument("--org", required=True)
    demo.add_argument("--username", required=True, help="기록의 작성자로 남길 계정")
    again = sub.add_parser("reset-example-cases")
    again.add_argument("--username", required=True, action="append", help="작성자로 남길 계정 (여러 번 줄 수 있다)")
    again.add_argument("--community", default="", help="지역 약국·방문 사례의 작성자로 남길 계정")
    sub.add_parser("dev-setup")
    args = parser.parse_args(argv)

    if args.command == "migrate":
        migrate()
        print("테이블 구조가 최신입니다.")
    elif args.command == "makemigration":
        makemigration(args.message)
    elif args.command == "newkeys":
        newkeys()
    elif args.command == "create-admin":
        create_admin(args.org, args.username, args.name)
    elif args.command == "seed-demo":
        patients = seed_demo(args.org, args.username)
        seed_notices(args.username)
        print(f"가상 환자 {patients}명, 가상 신청 {seed_requests((args.username,))}건, 예시 사례 {seed_cases((args.username,))}건을 넣었습니다.")
    elif args.command == "reset-example-cases":
        print(f"예시 사례 {seed_cases(tuple(args.username), replace=True, community=args.community)}건을 다시 넣었습니다.")
    elif args.command == "dev-setup":
        dev_setup()


if __name__ == "__main__":
    main(sys.argv[1:])
