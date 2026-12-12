# 이음 · 공동 연구소

[공개 베타 열기](https://ieum-knowledge-commons.onrender.com/) · 무료 서버가 쉬고 있으면 첫 연결에 약 1분이 걸릴 수 있다.

비회원은 열람과 개인 연구가 가능하다. 공동 기여·신고는 로그인 후 가능하다. 공유한 내용은 누구나 볼 수 있으므로 개인 정보와 민감 자료는 입력하지 않는다. 아래의 로컬 실행 및 MCP 설정은 직접 설치하는 경우에 사용한다.

[AGPL-3.0-only](LICENSE) · [공식 저장소](https://github.com/IMJINBAEK/knowledge-commons)

변경은 PR로 제출한다. 관리자가 main에 병합하면 GitHub Actions에서 PostgreSQL 테스트와 Docker 빌드를 진행한다. 두 검사를 모두 통과한 최신 커밋만 별도 작업에서 Render에 배포 요청한다. 실제 배포 결과는 Render의 Deploys에서 확인한다. 배포 주소는 저장소의 Actions 시크릿 `RENDER_DEPLOY_HOOK_URL`에만 보관한다. PR 검사에는 이 값을 제공하지 않는다. 중복 배포를 방지하기 위해 Render 자체 자동 배포는 끈다.

무료 배포는 결제수단이 없는 Render Hobby의 Free 서비스와 Neon Free 프로젝트를 전제로 한다. 기존 PC의 데이터와 키는 배포하지 않는다.

사용자가 연구할 자료와 질문을 고르면 서버가 PostgreSQL에서 관련 기록을 추려 프롬프트를 만든다. 사용자는 평소 쓰는 AI에 붙여넣거나 직접 기록을 작성한다. 검토하고 동의한 내용만 이 로컬 서비스의 공동 지식에 들어간다.

[통합 개발 계획](DEVELOPMENT_MASTERPLAN_v2.2.md) · [구현 결정과 검증 결과](STATUS.md)

## 공개 기여와 검토

- 모든 버전은 미검토 상태로 시작한다. 공동 지식에서 자료를 열고 **다른 기록과 연결**을 눌러 대상과 관계, 이유를 입력한다. 같은 내용이 의심돼도 두 원문은 유지한다.
- 기본 연구에는 직접 고른 자료와 검토자가 승인한 최신 연결만 전달한다. 양 끝의 자료와 연결 자체가 모두 승인되어야 한다. 미검토 연결을 조사할 때는 별도로 선택한다. 검토 승인은 사실 확정과 구분한다.
- 회원은 기록별로 신고할 수 있다. 검토자는 자료 상세의 검토 관리에서 사유와 함께 승인·철회·숨김을 처리한다. 내 계정에서 신고와 숨김 기록을 확인하고 미검토로 복구할 수 있다. 자기 기여는 승인할 수 없다.
- 검토자는 DB 소유자가 지정한다. 본인이 확인한 계정의 **내 계정 → 계정 ID**를 사용한다. Neon SQL Editor에서 아래 두 자리표시자를 실제 값으로 바꾸고 반환된 계정을 확인한다. 회수할 때는 false를 쓴다. 첫 가입자에게 자동 권한을 부여하지 않는다.

```sql
UPDATE members SET moderator=true
WHERE id='member:계정ID' AND username='확인한아이디' RETURNING id,username;
```

저장 요청은 한국 시간 오전 9시 기준 계정당 120회·1.5MB, IP당 300회·3MB, 서버 전체 2,500회·16MB 중 먼저 도달한 한도에서 제한한다. 요청 본문 기준이며 DB 실제 사용량과 다르다. 별도로 분당 요청 수와 IP별 일일 가입 수를 제한한다. 관리자 조치는 저장 한도와 별개다.

## 이 PC에서 시작하기

[연구소 열기](http://127.0.0.1:8765/) · [API 명세](http://127.0.0.1:8765/openapi.json) · [결과 JSON 규격](http://127.0.0.1:8765/api/result-schema)

이미 실행 중이면 브라우저로 접속한다. 재부팅한 경우 프로젝트의 `start.cmd`를 실행한 뒤 같은 주소를 연다. 이 스크립트로 실행한 웹서버는 해당 터미널에서 Ctrl+C로 종료한다. DB는 웹서버를 종료해도 유지된다. 필요할 때 프로젝트 폴더에서 `.\.venv\Scripts\python.exe local_db.py stop`으로 해당 클러스터만 중지한다.

1. **새 연구**에서 질문이나 SNS 글을 붙여넣고 연구 방식을 고른다. 개인 정보는 미리 지운다. URL만 입력해도 서버가 원문을 자동 수집하지 않는다.
2. **프롬프트 만들기**를 누른 뒤 포함된 자료와 생략 표시를 확인한다. 이용 중인 AI에 복사한다. 독립 연구는 중립적인 질문과 새 대화를 사용한다.
3. **연구 결과 가져오기**에 JSON을 붙여넣거나 직접 작성한다. 추가 자료 요청이 나오면 확인하고 같은 대화에 후속 프롬프트를 보낸다.
4. 형식 검사와 미리보기를 거친다. 원자료에 실제로 해당 내용이 있는지 직접 확인한다. 필요 없는 항목을 제외하면 참조도 정리한 뒤 다시 검사한다.
5. 공유에 동의한 결과는 **공동 지식**에서 검색할 수 있다. 항목을 선택해 추가 조사, 반박, 검증, 정리를 시작한다. 같은 자료를 기준으로 여러 모드에서 기여하면 자료 상세 하단에서 본인의 연구들을 비교할 수 있다.

### 현재 공개 범위

비회원 초안은 브라우저 쿠키에 연결된다. 가입 또는 로그인할 때 선택하면 해당 비회원 기록과 기존 작성 권한을 계정으로 옮긴다. 계정 세션은 14일 동안 유효하며 비밀번호는 복구할 수 없다. 비공개 원문과 민감 자료를 넣지 않는다. `.local`에는 DB와 비밀번호가 있으므로 공유하거나 커밋하지 않는다.

## 새 Windows 환경 설정

Python 3.14, Node.js 24, Windows x64를 기준으로 작성했다. 프로젝트 폴더에서 실행한다.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.lock
npm.cmd ci --ignore-scripts
npm.cmd run build
.\start.cmd
```

`local_db.py`는 [PostgreSQL 공식 Windows 배포 안내](https://www.postgresql.org/download/windows/)의 [EDB 바이너리](https://www.enterprisedb.com/download-postgresql-binaries)를 사용한다. 로컬 설치가 없으면 18.7 ZIP을 받아 [SHA-256](https://get.enterprisedb.com/postgresql/postgresql-18.7-4-windows-x64-binaries.zip.sha256)을 검사한다. 127.0.0.1의 55438 포트에서 프로젝트 전용 클러스터를 실행한다. 관리자와 앱 역할을 분리하고 SCRAM 인증을 쓴다. 다른 PostgreSQL을 사용하려면 전용 DB의 접속 문자열을 `COMMONS_DATABASE_URL`로 지정한다. 해당 DB에 pg_trgm 확장을 미리 설치하거나 앱의 마이그레이션 역할로 설치 가능해야 한다. SQLite 경로는 없다.

웹서버 시작 시 `migrations`의 새 SQL 파일을 순서대로 적용한다. 적용한 파일을 덮어쓰면 체크섬 검사가 중지시킨다. 프런트 수정 후에는 `npm.cmd run build`를 다시 실행하고 새로고침한다.

## 선택 사항인 로컬 MCP 연결

stdio MCP 서버를 직접 등록할 수 있는 클라이언트용이다. 웹 화면의 **AI 연결**에서 키를 발급한 다음 해당 클라이언트의 비밀 환경 변수에만 저장한다. AI 채팅 본문이나 저장소에는 키를 붙여넣지 않는다.

| 설정 | 값 |
|---|---|
| 실행 파일 | 프로젝트 폴더 안의 `.venv\Scripts\python.exe` 절대 경로 |
| 인수 | 같은 폴더의 `mcp_bridge.py` 절대 경로 |
| 환경 변수 | `COMMONS_MCP_KEY` |
| 도구 | `search_knowledge`, `get_context_bundle`, `submit_research_draft` |

웹서버가 먼저 실행되어야 한다. MCP 클라이언트는 HTTP로 같은 로컬 서비스에 접근한다. 작성한 초안은 동일한 브라우저의 **내 연구 기록**에서 확인하고 기여한다. 키 재발급 또는 연결 해제로 기존 키를 폐기할 수 있다. 원격 전용 클라이언트용 호스팅과 제공자별 로그인 연결은 구성하지 않았다.
