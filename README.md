# 통합약물관리 플랫폼 (초안)

로그인한 사용자가 기관의 환자를 등록하고, 세부 서비스로 평가한 결과를 환자 기록으로 남기는 웹 플랫폼입니다.
세부 서비스는 세 가지입니다: **신청 현황**(지역별 통합약물관리 신청과 담당 지정), **위해 예측**(병력·약물로 예측모델 계산, 약 목록만으로 위해별 약물 위해 점수 계산), **사례**(사례 등록과 공유).

화면별 사용법은 [docs/GUIDE.md](docs/GUIDE.md), 구조와 설계 이유는 [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), 서버에 올리는 방법은 [DEPLOY.md](DEPLOY.md)에 있습니다.

## 내 PC에서 실행

처음 한 번만 설치하고, 시험용 계정과 가상 환자를 만듭니다.

```powershell
python -m venv backend\.venv
backend\.venv\Scripts\python.exe -m pip install -r backend\requirements-dev.txt
npm --prefix frontend install
npm --prefix frontend run build
cd backend; .venv\Scripts\python.exe -m app.cli dev-setup; cd ..
```

서버를 띄우고 <http://localhost:8000> 을 엽니다.

```powershell
backend\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --port 8000
```

- 시험용 계정의 아이디와 비밀번호는 `backend\data\dev-accounts.txt` 에 있습니다. 기관 두 곳(연구실, 가나병원)에 역할별 계정이 있어, 기관끼리 환자가 보이지 않는 것을 확인할 수 있습니다.
- 내 PC의 자료는 `backend\data\` 폴더에만 있고 저장소에 올라가지 않습니다. 폴더를 지우고 `dev-setup` 을 다시 실행하면 처음 상태로 돌아갑니다.
- 내 PC에서는 OTP 등록이 선택입니다. 서버(운영 환경)에서는 모든 계정에 요구합니다.

화면을 수정하는 동안에는 위 서버를 켜 둔 채로 `npm --prefix frontend run dev` 를 실행하고 <http://localhost:5173> 을 엽니다. 수정이 끝나면 `npm --prefix frontend run build` 로 다시 빌드합니다. `backend` 를 고친 뒤에는 서버를 껐다 켭니다.

테스트는 `backend` 폴더에서 `.venv\Scripts\python.exe -m pytest` 로, 화면 쪽의 약 목록 대조 로직은 `npm --prefix frontend test` 로 실행합니다.

## 계수와 점수표

예측모델의 계수·위험군 기준과 약물 위해 점수표는 저장소에 들어 있지 않습니다. 코드에는 항목 이름만 있고, 값은 `private/parameters.json` 한 파일에서 읽습니다.

- 이 파일이 없으면 예측모델은 '준비 중'으로 표시되고 약물 위해 점수는 계산되지 않습니다. 나머지 기능은 그대로 동작합니다.
- 파일의 위치는 환경변수 `PARAMS_FILE` 로 바꿀 수 있습니다.
- 파일의 모양은 `backend/tests/fake_parameters.json` 과 같습니다 (테스트용 가짜 값).
- 실제 값으로 돌리는 테스트는 `private/tests` 에 두고 `backend` 폴더에서 `.venv\Scripts\python.exe -m pytest ..\private\tests` 로 실행합니다.

## 구조

| 위치 | 내용 |
|---|---|
| `backend/app/platform/` | 모든 서비스가 함께 쓰는 부분: 로그인, 기관, 계정, 환자, 복용약, 기록, 공지, 통계, 접속기록 |
| `backend/app/services/` | 세부 서비스. `base.py` 가 규격, `intake/` 신청·담당·조회, `risk/` 위해 예측, `drs/` 약물 위해 점수, `cases/` 사례, `consult/` 상담 기록 |
| `backend/app/services/risk/fields.py`, `models/` | 위해 예측의 입력 항목과 모델(점수표·계수·출처) |
| `backend/app/config.py`, `db.py`, `security.py` | 환경 설정, DB 연결, 비밀번호·암호화·OTP |
| `backend/app/cli.py` | 운영 명령 (`python -m app.cli` 로 목록을 볼 수 있습니다) |
| `backend/migrations/` | 테이블 구조의 변경 이력 |
| `backend/tests/` | 플랫폼(`test_platform.py`), 신청·사례·가입(`test_services.py`), 공개 화면·조회·복용약·상담(`test_public.py`), 모델 계산(`test_risk_models.py`) 검증 |
| `frontend/src/pages/`, `layout/` | 플랫폼 화면: 공개 홈, 이용 안내, 신청, 신청 조회, 공지, 로그인, 업무 홈, 환자, 기록, 관리, 내 계정 |
| `frontend/src/services/` | 서비스별 화면 (`intake/` 지도 포함, `risk/`, `cases/`, `consult/`) |
| `tools/make_korea_map.py` | 지역 현황의 대한민국 지도를 만드는 스크립트 |
| `frontend/src/styles.css` | 화면 모양 전체. 색과 치수, 디자인 기준이 파일 맨 위에 있습니다. |
| `Dockerfile`, `docker-compose.yml`, `deploy/` | 배포용 구성 |
| `사전문헌/` | 모델의 근거 논문 PDF. 저작권 때문에 저장소에는 올리지 않습니다. |

## 자주 하는 작업

**위해 예측에 모델 추가**

1. 필요한 입력 항목이 `services/risk/fields.py` 에 없으면 `FIELD_LIST` 에 추가합니다. `group` 을 주면 같은 이름끼리 묶여 표시됩니다. 특정 질병·약물을 선택했을 때에만 묻는 세부 질문은 `parent` 에 그 항목을 적으면 바로 아래에 펼쳐집니다.
2. `services/risk/models/` 에 `RiskModel` 을 상속한 클래스를 만들고 `compute()` 에 계산식을 씁니다. 특정 질병·약물이 있는 환자에게만 적용되는 모델이면 `requires` 와 `requires_text` 를 적습니다. 점수 모델은 `bands` 와 `score_range` 를 적으면 눈금 막대가 그려집니다.
3. `services/risk/models/__init__.py` 의 `MODELS` 에 등록하고, 논문의 예시 값으로 테스트를 추가합니다.

화면 코드는 고칠 필요가 없습니다. 이미 저장된 기록은 저장 당시의 결과를 그대로 보여줍니다.

**새 세부 서비스 추가**: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)의 7번을 따릅니다.

**테이블 구조 변경**: `platform/models.py` 를 고친 뒤 `backend` 폴더에서 `python -m app.cli makemigration "설명"` 을 실행합니다. 테스트가 정의와 변경 이력이 일치하는지 확인합니다.

## 환자 정보 처리

- 이름과 주민등록번호는 받지 않습니다. 환자 번호(기관에서 쓰는 번호나 가명 코드)는 암호화해 저장합니다.
- 환자와 기록은 기관 단위로 나뉘며, 조회·등록·수정·삭제는 모두 접속기록에 남습니다.
- 실제 환자 정보를 넣기 전에 확인할 것은 [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)의 9번에 있습니다.
