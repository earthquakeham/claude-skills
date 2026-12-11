# 사전 프로비저닝 & 권한 위임 매트릭스 (G0.7)

> 구현(G1) 착수 전에 외부 서비스 세팅·시크릿·권한 위임을 한 번에 정리한다.
> 실행계획(`execution_plan.yaml`)의 `기술노선`에서 필요한 서비스를 도출해 채운다.
> 이 문서가 채워지고 **연결 스모크가 전부 통과**해야 G1로 진입한다(❰게이트 G0.7❱).

## 3대 경계 (협상 없음)
1. **interactive 로그인은 운영자가 직접** (`supabase login`·`vercel login`·`gh auth login`·`gcloud auth login`). Claude는 대신 못 한다 → 로그인 이후의 **비대화형 명령만** 위임된다.
2. **시크릿은 채팅 입력 금지, 항상 파일(`.env.local` 등)에.** `.env.example` 템플릿은 Claude가 생성, 실제 값은 운영자가 파일에 기입. `frontend/`에 비밀키(service_role 등) 노출 금지.
3. **파괴적 작업은 위임돼도 매번 확인.** 토큰을 받아도 `DROP`·테이블 삭제·prod 배포는 실행 직전 동의를 받는다. 위임 = 자동 실행 허가지 파괴 자동 허가가 아니다.

## 권한 위임 매트릭스
| 서비스 | 용도 | 운영자 수동(불가위임) | Claude 자동 가능(위임) | 시크릿 위치 | 연결 검증 명령 | 상태 |
|---|---|---|---|---|---|---|
| Supabase | DB·Auth·Storage | `supabase login`(1회) · DB 비번 발급 | `db push`·`migration`·함수 배포 | `.env.local`(anon=FE, service_role=BE/Edge만) | `supabase projects list` | ☐ |
| Vercel | 배포 | `vercel login`(1회) · 도메인/DNS | `vercel deploy` | env(토큰) | `vercel whoami` | ☐ |
| GitHub | 저장소·CI | `gh auth login`(1회) | `gh pr/issue`·워크플로 | gh 자체 저장 | `gh auth status` | ☐ |
| Google | OAuth·지도·번역 등 | 콘솔 동의·키 발급·과금(GUI) | 발급된 키로 API 호출 | `.env.local` | (API별 ping) | ☐ |
| 결제 PG | 결제 | 가맹점 가입·키 발급·심사 | 샌드박스 호출·콜백 검증 | env/Edge | (PG별 sandbox) | ☐ |

> 행은 프로젝트의 실제 기술노선에 맞춰 가감한다. 상태 ☐→☑는 연결 검증 통과 시.

## env 파일 정책
- `.env.example` — 키 이름만(값 없음), git 추적. Claude가 생성.
- `.env.local` — 실제 값, **gitignore 필수**. 운영자가 기입.
- service_role·PG 시크릿 키 등은 백엔드/Edge Function에서만 참조. FE 번들에 포함 금지.

## G0.7 게이트 체크리스트
- [ ] 기술노선에서 필요한 외부 서비스 도출 → 위 매트릭스 작성
- [ ] 운영자 interactive 로그인 완료
- [ ] `.env.example` 생성 + `.env.local` 값 기입 + `.gitignore` 반영
- [ ] 위임 기능별 **연결 스모크 전부 통과**
- [ ] 통과 시 G1(기반 구축) 진입
