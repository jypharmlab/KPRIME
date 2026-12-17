# 배포 안내

서버 한 대(AWS Lightsail)에 Docker로 올려 피드백을 받기 위한 절차입니다. 처음부터 끝까지 40분 정도 걸립니다.

컨테이너 세 개가 뜹니다.

| 컨테이너 | 역할 |
|---|---|
| `db` | PostgreSQL. 계정, 환자, 기록, 접속기록이 저장됩니다. 외부에 노출되지 않습니다. |
| `app` | 화면과 API. 외부에 직접 노출되지 않습니다. |
| `caddy` | 앞단 프록시. HTTPS 인증서를 자동으로 발급·갱신합니다. |

> **이 구성에는 가상 환자만 넣습니다.** 실제 환자 정보는 기관의 승인을 받고 운영용 구성으로 옮긴 뒤에 넣습니다.
> 확인할 것은 [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)의 8번과 9번에 있습니다.

## 0. 서버를 만들기 전에

1. **저장소를 비공개로 바꿉니다.** GitHub의 저장소 화면에서 **Settings → General → 맨 아래 Danger Zone → Change repository visibility → Make private** 를 누릅니다. 비공개 저장소는 무료 계정에서도 쓸 수 있습니다.
2. **코드를 GitHub에 올립니다.** 프로젝트 폴더에서 아래를 실행합니다. 처음이면 GitHub 로그인 창이 뜨고, 본인이 직접 로그인합니다.

   ```bash
   git push -u origin main
   ```

3. **자동 검사가 통과하는지 봅니다.** 저장소의 **Actions** 탭에서 5분쯤 뒤 초록색 체크가 뜨면 됩니다. 이 검사는 테스트를 돌리고, 아래와 같은 구성(프록시 + 서버 + PostgreSQL)을 실제로 띄워 공개 화면, 신청, 첫 로그인과 OTP 등록, 환자·기록 저장까지 확인합니다. 빨간색이면 서버를 만들지 말고 실패한 단계의 로그를 먼저 봅니다.
4. **쓸 주소를 정합니다.** 산 도메인을 그대로 쓸 수도 있고(`example.kr`), 그 아래 주소를 쓸 수도 있습니다(`mtm.example.kr`). 도메인을 산 곳의 관리 화면에서 **DNS 레코드를 고칠 수 있는지** 미리 확인해 둡니다. 2단계까지는 도메인 없이 IP 주소로 시험할 수 있습니다.

## 1. 서버 만들기 (AWS Lightsail)

1. [Lightsail 콘솔](https://lightsail.aws.amazon.com/)에서 **인스턴스 생성**을 누릅니다.
2. 리전은 **서울(ap-northeast-2)**, 플랫폼은 **Linux/Unix**, 블루프린트는 **OS 전용 → Ubuntu 24.04 LTS**를 고릅니다.
3. 플랜은 **메모리 2GB 이상**을 고릅니다 (화면 빌드와 데이터베이스가 함께 돌아갑니다). 가격과 크레딧 적용 여부는 콘솔에 표시된 내용을 확인하세요.
4. 인스턴스가 만들어지면 **네트워킹** 탭에서 두 가지를 합니다.
   - **고정 IP 생성** 후 인스턴스에 연결합니다.
   - **IPv4 방화벽**에 **HTTPS (443)** 규칙을 추가합니다. SSH(22)와 HTTP(80)는 기본으로 열려 있습니다.

> Lightsail 대신 EC2(Ubuntu 24.04, 메모리 2GB 이상, 80·443 포트 개방)를 써도 2단계부터는 똑같습니다.

## 2. 서버에서 실행

인스턴스 화면의 **SSH를 사용하여 연결**을 눌러 터미널을 열고 아래를 차례로 실행합니다.

```bash
# Docker 설치
curl -fsSL https://get.docker.com | sudo sh
```

저장소가 비공개이므로, 이 서버가 코드를 읽을 수 있게 열쇠를 하나 만들어 GitHub에 등록합니다.

```bash
ssh-keygen -t ed25519 -N "" -f ~/.ssh/id_ed25519 -C "kprime-server"
cat ~/.ssh/id_ed25519.pub
```

화면에 나온 `ssh-ed25519 ...` 한 줄을 복사해 GitHub 저장소의 **Settings → Deploy keys → Add deploy key** 에 붙여넣습니다. **Allow write access 는 체크하지 않습니다** (서버는 읽기만 합니다). 그다음 코드를 받습니다. 처음 연결할 때 묻는 말에는 `yes` 를 입력합니다.

```bash
git clone git@github.com:jypharmlab/KPRIME.git
cd KPRIME
```

설정 파일을 만듭니다. 비밀번호와 키는 이 명령이 서버 안에서 무작위로 만듭니다.

```bash
cat > .env <<EOF
SITE_ADDRESS=:80
POSTGRES_PASSWORD=$(openssl rand -hex 16)
SECRET_KEY=$(openssl rand -hex 32)
DATA_KEY=$(openssl rand -base64 32 | tr '+/' '-_')
COOKIE_SECURE=0
REQUIRE_2FA=1
PUBLIC_APPLY=1
ALLOW_SIGNUP=1
EOF
chmod 600 .env
```

`PUBLIC_APPLY` 와 `ALLOW_SIGNUP` 은 로그인 없이 통합약물관리 신청과 약사 가입 신청을 받는 설정입니다. 받지 않으려면 `0` 으로 적습니다.

`.env` 의 `DATA_KEY` 는 환자 번호를 암호화하는 키입니다. 잃어버리면 저장된 환자 번호를 읽을 수 없으니, 내용을 서버 밖의 안전한 곳(비밀번호 관리 프로그램 등)에 따로 적어 둡니다.

예측모델 계수와 약물 위해 점수표는 저장소에 없으므로 따로 올립니다. 내 PC의 `private/parameters.json` 을 서버의 `KPRIME/private/` 폴더에 복사합니다. 내 PC의 PowerShell에서 실행하며, 키 파일은 Lightsail 콘솔의 **계정 → SSH 키**에서 받습니다.

```powershell
ssh -i <키 파일> ubuntu@<고정 IP> "mkdir -p KPRIME/private"
scp -i <키 파일> private\parameters.json ubuntu@<고정 IP>:KPRIME/private/
```

이 파일을 올리지 않아도 실행은 됩니다. 그 경우 예측모델은 '준비 중'으로 나오고 약물 위해 점수는 계산되지 않습니다. 나중에 올린 뒤에는 `sudo docker compose restart app` 을 실행합니다.

빌드하고 실행합니다. 처음에는 몇 분 걸립니다.

```bash
sudo docker compose up -d --build
curl http://localhost/api/health
```

`{"status":"ok","services":5}` 처럼 `"status":"ok"` 가 나오면 정상입니다.

첫 관리자 계정을 만듭니다. 임시 비밀번호가 화면에 한 번만 나옵니다.

```bash
sudo docker compose exec app python -m app.cli create-admin --org "기관 이름" --username admin
```

피드백용 가상 환자를 넣으려면 아래를 실행합니다.

```bash
sudo docker compose exec app python -m app.cli seed-demo --org "기관 이름" --username admin
```

브라우저에서 `http://<고정 IP>` 로 접속해 로그인합니다. 첫 로그인 때 비밀번호를 바꾸고 OTP를 등록하게 됩니다. 이 단계는 암호화되지 않은 접속이므로 잠깐 확인하는 용도로만 쓰고, 바로 3단계로 넘어갑니다.

## 3. 도메인 연결

1. 도메인을 산 곳(가비아, 후이즈, Cloudflare 등)의 DNS 관리 화면에서 레코드를 추가합니다.

   | 쓰려는 주소 | 유형 | 이름(호스트) | 값 |
   |---|---|---|---|
   | `example.kr` (도메인 그대로) | `A` | `@` | Lightsail 고정 IP |
   | `www.example.kr` 도 함께 | `A` | `www` | 같은 IP |
   | `mtm.example.kr` (하위 주소) | `A` | `mtm` | 같은 IP |

   - 그 도메인으로 이미 다른 홈페이지나 메일을 쓰고 있다면 `@` 레코드를 바꾸지 말고 하위 주소를 씁니다.
   - Cloudflare를 쓴다면 **프록시 상태는 “DNS 전용”(회색 구름)** 으로 둡니다. 인증서를 서버가 직접 발급받기 위해서입니다.
   - 반영까지 몇 분에서 길게는 몇 시간이 걸립니다. 내 PC에서 `nslookup 주소` 를 실행해 고정 IP가 나오면 된 것입니다.
2. 서버에서 `.env` 의 두 줄을 고칩니다.

   ```bash
   nano .env        # SITE_ADDRESS=example.kr , COOKIE_SECURE=1 로 고친 뒤 저장
   sudo docker compose up -d
   ```

   `www` 주소도 함께 쓰려면 `SITE_ADDRESS=example.kr, www.example.kr` 처럼 쉼표로 나열합니다.

3. 1분쯤 뒤 `https://도메인` 으로 접속합니다. 인증서는 자동으로 발급되고 갱신됩니다.

인증서가 발급되지 않으면 `sudo docker compose logs caddy` 로 원인을 볼 수 있습니다. 대부분 DNS가 아직 퍼지지 않았거나 443 포트를 열지 않은 경우입니다.

## 4. 새 버전 올리기

```bash
cd KPRIME
git pull
sudo docker compose up -d --build
```

서버가 시작할 때 테이블 구조를 새 버전에 맞게 자동으로 고칩니다. 저장된 자료는 그대로 남습니다.

## 5. 백업

데이터베이스 전체를 파일 하나로 내려받습니다. 이 파일에는 저장된 모든 정보가 들어 있으므로 서버 밖의 안전한 곳으로 옮겨 보관합니다.

```bash
sudo docker compose exec -T db pg_dump -U platform platform | gzip > backup-$(date +%F).sql.gz
```

Lightsail 콘솔의 **스냅샷**으로 서버 전체를 통째로 떠 둘 수도 있습니다. 실제 환자 정보를 넣는 운영 환경에서는 자동 백업이 되는 관리형 데이터베이스(RDS)를 씁니다.

## 문제가 생겼을 때

| 증상 | 확인할 것 |
|---|---|
| 빌드 중 `Killed` 로 끝남 | 메모리 부족입니다. 아래 명령으로 스왑을 2GB 만든 뒤 다시 빌드합니다. |
| 화면이 안 뜸 | `sudo docker compose ps` 로 세 컨테이너가 떠 있는지, `sudo docker compose logs app` 에 오류가 없는지 봅니다. |
| `app` 이 계속 다시 시작됨 | `.env` 에 `SECRET_KEY`, `DATA_KEY`, `POSTGRES_PASSWORD` 가 모두 있는지 봅니다. 로그에 빠진 값의 이름이 나옵니다. |
| 로그인해도 다시 로그인 화면이 나옴 | 도메인 없이 `http://IP` 로 접속하면서 `COOKIE_SECURE=1` 인 경우입니다. 3단계를 마치거나 `COOKIE_SECURE=0` 으로 둡니다. |
| 관리자 비밀번호·OTP를 잃어버림 | 다른 관리자가 관리 화면에서 초기화합니다. 관리자가 한 명뿐이면 `create-admin` 으로 다른 아이디의 관리자를 새로 만듭니다. |
| 예전 화면이 보임 | 새로고침하면 됩니다. `index.html` 은 매번 새 버전을 확인하도록 되어 있습니다. |

```bash
sudo fallocate -l 2G /swapfile && sudo chmod 600 /swapfile && sudo mkswap /swapfile && sudo swapon /swapfile
```

## 알아둘 점

- **첫 화면은 로그인 없이 열립니다.** 홈, 지역별 건수, 공지, 공개 사례, 위해 계산이 주소를 아는 누구에게나 보입니다. 환자, 기록, 신청 목록, 관리 기능은 로그인한 사람만 쓸 수 있고, 환자 정보는 기관 단위로 나뉩니다.
- **전부 로그인 뒤에만 열리게 하려면** `.env` 에 `PUBLIC_SITE=0` 을 적고 `docker compose up -d` 를 다시 실행합니다. 접속할 수 있는 주소 자체를 제한하려면 Lightsail 방화벽에서 443 포트의 허용 주소를 기관의 IP로 좁힙니다.
- **신청서와 가입 신청은 위의 설정 파일에서 켜 두었습니다.** 신청서는 이름과 연락처를 받습니다. 이 구성에서는 가상 정보로만 시험하고, 끄려면 `.env` 의 `PUBLIC_APPLY`, `ALLOW_SIGNUP` 을 `0` 으로 바꾼 뒤 `sudo docker compose up -d` 를 실행합니다. 가입 신청은 관리자가 승인해야 계정이 됩니다.
- **검색 엔진에는 노출되지 않게 해 두었습니다** (`frontend/index.html` 의 `noindex`).
- **서버 로그에는 접속 주소와 요청 경로만 남습니다.** 환자 정보는 데이터베이스에만 저장됩니다. 누가 무엇을 조회했는지는 관리 화면의 접속기록에서 봅니다.
- **AWS 계정 보안:** 루트 계정에는 MFA를 켜고, 평소 작업은 IAM 사용자로 하는 것을 권합니다.
