# ZOJ Main Backend

`zoj.kr` 홈페이지에 공개하는 서비스 목록과 대회 운영 이력을 제공합니다. 목록의 원본은 [`zoj_main/catalog.json`](zoj_main/catalog.json)입니다. Main은 자체 컨테이너에서 동작하며 서비스 로그인, 제출, 프로젝트 데이터와 별도의 API를 사용합니다.

| 주소 | 응답 |
| --- | --- |
| `/api/main/v1/catalog` | 서비스 이름·공개 주소·준비 상태와 운영 이력 |
| `/api/main/v1/contests` | 진행 중·예정·종료 순서의 공개 대회 최대 4개 |
| `/api/main/v1/health` | Main API 준비 상태 |
| `/healthz` | 정적 웹 게이트웨이 상태 |

## Core VM에서 실행

Docker Engine과 Compose가 설치된 Linux VM에서 두 저장소를 같은 위치에 체크아웃합니다.

```sh
cd /opt/zoj
git clone https://github.com/ZERONE-Online-Judge/main-frontend-v1.git main_frontend_v1
git clone https://github.com/ZERONE-Online-Judge/main-backend-v1.git main_backend_v1
cd main_backend_v1
python3 ../main_frontend_v1/source/render_catalog.py --check
docker compose config --quiet
docker compose up -d --build --wait
```

`127.0.0.1:8080`에 웹을 노출하며 API 컨테이너에는 호스트 포트를 할당하지 않습니다. `zoj.kr` TLS 게이트웨이는 [Nginx 예시](deploy/nginx/apex-server.conf.template)로 Main과 기존 Contest 주소를 연결합니다. `ZOJ_CONTEST_LEGACY_UPSTREAM`은 기존 Contest 내부 게이트웨이 주소로 치환합니다. Core VM과 다른 호스트에서 게이트웨이를 운영한다면 사설망의 전용 중계 또는 내부 TLS로 연결합니다. 포트나 이미지 태그를 지정할 때는 [환경 변수 예시](.env.example)를 사용합니다.

대회 참가 규정·도움말·문의는 [Contest 지원 경로 예시](deploy/nginx/contest-support.conf.template)처럼 Contest 프론트로 전달합니다. Contest 프론트 배포 뒤 `contest.zoj.kr/support/rules`, `/support/help`, `/support/contact`가 같은 호스트에서 열리는지 확인하고 Main을 배포합니다. 이 순서로 전환하면 기존 Main 규정 주소가 Contest로 이동할 때 리디렉션이 반복되지 않습니다.

```sh
curl -fsS http://127.0.0.1:8080/healthz
curl -fsS http://127.0.0.1:8080/api/main/v1/health
curl -fsS http://127.0.0.1:8080/api/main/v1/catalog
```

정적 홈은 API 재기동 중에도 표시됩니다. 상태 페이지에서는 웹과 API 경로를 각각 검사합니다.

대회 미리보기는 `MAIN_CONTEST_API_ORIGIN`의 `/api/public/contests`에서 인증 없이 조회합니다. 제목, 주최, 일정, 공개 상태만 선별하며 기존 순위표와 대회 목록은 Contest에서 제공됩니다. Contest를 조회할 수 없으면 `meta.available: false`로 응답합니다.

## 카탈로그 수정

이 저장소의 목록을 수정한 뒤 Main Frontend에서 `python3 source/render_catalog.py`를 실행하고 `dist/index.html`을 함께 갱신합니다. 같은 변경의 두 릴리스를 배포해야 홈에서 표시하는 정보와 API가 일치합니다.

```sh
python3 -m unittest discover -s tests -v
```
