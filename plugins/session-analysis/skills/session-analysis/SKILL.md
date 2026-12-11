---
name: session-analysis
description: 옵시디언에 쌓인 세션 노트 전체에서 사용자가 되풀이한 요구·판단 기준·사고 자리·Claude 의 반복 실수를 찾아 «성향 원장»(근거 달린 원칙 목록)으로 쌓고, 그 원장을 근거로 룰·스킬·훅·MCP·CI·서비스(Supabase·Vercel 등) 최적화를 제안하고, 확정할 것을 묻고, 작업 착수 전에 그 원장으로 브리핑한다. "내 작업 성향 분석", "내가 자주 하는 지적", "세션 노트 분석", "성향 원장 갱신", "내 룰·스킬·도구 최적화 제안", "작업 전에 내 기준 알려줘", "/session-analysis" 요청에 쓴다. 세션 하나의 어긋남은 /course-correct, 요청이 반영됐는지는 /pjt-check 가 본다. (모든 프로젝트 공용)
argument-hint: "[brief <작업 설명>]"
allowed-tools: Bash, Read, Write, Edit, Agent, AskUserQuestion
---

> **다른 AI(Codex·Gemini CLI·Cursor·Copilot 등)에서 쓸 때** — 이 스킬은 공용 스킬 표준(SKILL.md)을 따른다. `${CLAUDE_SKILL_DIR}` 는 이 SKILL.md 가 있는 폴더로 읽는다. 객관식 질문 도구(AskUserQuestion)가 없으면 같은 선택지를 번호 목록으로 보이고 답을 받는다. `/스킬 이름` 명령이 없으면 스킬 이름을 말해 부른다. 스크립트는 Python 3·Node.js 로 macOS·Linux·Windows 에서 돈다(한 운영체제 전용이면 본문에 적었다).

> 글에 적힌 `<작업 폴더>` 는 사용자가 프로젝트들을 모아 둔 폴더다(모르면 한 번 묻는다). `<설정 저장소>` 는 사용자가 설정을 백업해 두는 저장소, `<공용 규칙 폴더>`·`<공용 도구 폴더>` 는 여러 스킬이 함께 쓰는 규칙·도구 폴더다(없으면 그 단계를 건너뛰고 알린다).

# /session-analysis — 세션 노트로 만드는 성향 원장

## 의도
같은 지적을 여러 날, 여러 프로젝트에서 되풀이하는 것은 그 기준이 **대화에만 있고 규칙에 없기** 때문이다.
이 스킬은 노트 전체를 읽어 그 기준을 **근거 달린 원칙**으로 꺼내고, 사용자가 확정한 것만 잣대로 쓴다.
> 계기 — 2026-09-13 ExampleApp 실측: 「통일하라」가 노트 201편에서 84회 나왔고, 그 수를 센 뒤에야 디자인 규율이 바뀌었다.

## 인자
| 인자 | 하는 일 |
| :--- | :--- |
| (없음) | **갱신** — 새 노트를 분석해 원장을 고치고, 보고하고, 확정할 것을 묻는다 |
| `brief <작업 설명>` | **착수 전 브리핑** — 그 작업 분야의 확정 원칙과 지난 사고를 5개 안으로 보인다. 묻지 않는다 |

다음 판에 붙인다(원장이 확정된 뒤): `review`(바뀐 코드를 원장으로 채점) · `guard`(검사 없는 확정 원칙에 가드 제안).

## 자리
| 무엇 | 자리 |
| :--- | :--- |
| 입력 | 세션 노트 `3.Development/1.History/*.md`(자리: `python3 ${CLAUDE_SKILL_DIR}/shared/tools/note_index.py where` · 설정 `~/.config/claude-skills/session-notes.json` · 맥 기본은 iCloud 옵시디언) — `/session-note` 산출물. **원문 대화 기록은 읽지 않는다**(2026-11-17 사용자 결정). 노트는 `/session-summary` 가 흡수·개명할 수 있다 — 요청 아이디는 v2 쌍 번호(`<!-- q: … -->`)가 있으면 그것을 쓰고, 흡수 뒤에는 `recount` 가 근거 링크를 지금 노트 이름으로 다시 만든다 |
| 원장 | `3.Development/2.Analysis/PROFILE.yaml` |
| 보고서 | `3.Development/2.Analysis/YYMMDD-성향분석보고서_Kor.md` (같은 날 둘째부터 `_v2`) |
| 캐시·분석 표시 | `3.Development/2.Analysis/_cache/` — 도구가 쓴다. 손대지 않는다 |
| 도구 | `python3 ${CLAUDE_SKILL_DIR}/shared/tools/analysis_note.py` (`--help` · 종료코드 0 통과 · 1 어긋남 · **3 모름**) |

⚠️ 원장·보고서는 자리가 정해진 산출물이다 — 배치 훅이 막으면 `python3 ${CLAUDE_SKILL_DIR}/shared/hooks/artifact_placement_gate.py --allow <경로>` 로 연다(묻지 않는다).

## 지키는 선
- **숫자는 손으로 적지 않는다.** 횟수·날짜·프로젝트·근거 링크는 `recount` 가 원칙의 `pattern` 으로 다시 센 값이다.
  `verify` 가 적힌 값과 센 값이 다르면 1 을 낸다.
- **근거 없는 원칙은 없다.** `pattern` 이 요청을 하나도 못 잡으면 원칙이 아니다(`verify` 가 막는다).
- **확정은 사용자의 답으로만 한다.** `confirmed`·`guarded`·`rejected`·`retired` 는 `answers` 기록이 있어야 한다(`verify`).
  ★ 이 게이트는 자율 진행 기준으로 건너뛰지 않는다 — 원장이 틀리면 이후 브리핑·검토가 전부 틀린 잣대로 돈다.
- 성향은 **추정**이다. 보고서·브리핑에 원칙을 적을 때는 늘 원문 인용이나 근거 링크를 함께 둔다.
- 노트에 든 다른 사람의 이름·연락처는 원장·보고서에 옮기지 않는다(인용은 그 부분을 지우고 쓴다).

## 원장 형식 (`PROFILE.yaml`)
```yaml
meta: {updated: 2026-11-17, notes_total: 278, requests_total: 5997}   # 뒤 둘은 recount 가 쓴다
principles:
  - id: P-001                      # 한 번 준 번호는 다시 쓰지 않는다(버려도 남긴다)
    text: 화면에 설명 글을 붙이지 않는다
    area: design                   # design·security·db·usability·process·docs·release·claude
    kind: rule                     # rule(사용자 기준) · claude(Claude 의 반복 실수) · incident(사고 자리)
    pattern: '설명.{0,8}(없|빼|줄|필요 없|제거)'   # 요청 원문에 거는 정규식 — 넓으면 오탐, 좁으면 과소. find 로 맞춘다
    project: null                  # 한 프로젝트 전용이면 그 이름(셈도 그 안에서만)
    scope: all                     # all · project · kind-of:<앱|웹|…>
    status: candidate              # candidate → confirmed → guarded / rejected · unsure · retired
    quotes: ["…원문 1~2개…"]
    guard: null                    # guarded 면 무엇이 지키나 〔…〕
    precedence: []                 # 충돌에서 이 원칙이 앞서는 원칙 id
    answers: [{date: 2026-11-17, q: 확정, a: 맞다}]
    # count · notes · projects · first · last · evidence — recount 가 쓴다
```

## 갱신 절차

### 0. 읽을 것 정하기
```bash
python3 ${CLAUDE_SKILL_DIR}/shared/tools/analysis_note.py extract; echo "extract=$?"
python3 ${CLAUDE_SKILL_DIR}/shared/tools/analysis_note.py pending
python3 ${CLAUDE_SKILL_DIR}/shared/tools/analysis_note.py verify; echo "verify=$?"
```
- `extract=3` 이면 형식이 깨진 노트가 있다 — 그 이름을 보고서의 «모름»에 적고 나머지로 진행한다.
- `pending` 이 0 이면 새로 읽을 것이 없다 — 원장 상태만 보고하고 4단계(아직 안 물은 질문)로 간다.
- `verify=1` 이면 먼저 `recount` 를 돌려 숫자를 맞춘다. 그래도 1 이면 그 원칙을 고친다. `verify=3` 은 원장이 아직 없다는 뜻이다(첫 회차).

### 1. 원칙 후보 찾기 (Claude)
- 읽을 노트가 30편 넘으면 **달별로 나눠 서브에이전트에 맡긴다**(한 번에 10개 안). 각자에게 노트 파일 목록과 아래 출력 형식을 준다.
  30편 이하면 직접 읽는다.
- 노트에서 먼저 보는 것은 **`**질문(요청)**` 칸(사용자 원문)** 이다. `**결론**` 은 Claude 가 쓴 요약이라 해석의 보조로만 쓴다.
- 찾는 것 다섯: ① 같은 지적·교정의 반복(rule) ② 판단이 갈린 자리와 그때 고른 쪽(충돌) ③ 예전 결정을 뒤집은 자리(바뀐 기준)
  ④ 사고(돈·자료 손실·보안·서버 멈춤 — incident) ⑤ Claude 가 같은 방식으로 틀려 지적받은 자리(claude).
- 서브에이전트 출력 형식(JSON 배열) — `{text, area, kind, pattern, quotes[], notes[], note_type: 반복|충돌|바뀐기준|사고}`.
  ★ `pattern` 은 후보를 낸 쪽이 `find` 로 직접 돌려 **잡히는 수와 오탐을 확인한 뒤** 낸다.

### 2. 원장에 반영
1. 후보를 기존 원칙과 맞춘다 — 같은 뜻이면 새로 만들지 않고 `pattern` 을 넓힌다(넓힌 뒤 `find` 로 오탐을 본다).
   디자인 후보의 `pattern` 씨앗 — `sed -n '/^DESIGN_THEMES/,/^}/p' ${CLAUDE_SKILL_DIR}/shared/tools/request_themes.py`
2. 남길 기준 — `count ≥ 3` 이거나 `kind: incident`. 그 밖은 버린다(한 번 나온 말은 성향이 아니다).
3. 이미 CLAUDE.md(전역·프로젝트)에 규칙과 〔감시자〕가 있는 것은 `guarded` 후보다 — `guard` 칸에 그 자리를 적고 질문 ① 로 확인받는다.
4. 반영 뒤:
```bash
python3 ${CLAUDE_SKILL_DIR}/shared/tools/analysis_note.py recount; python3 ${CLAUDE_SKILL_DIR}/shared/tools/analysis_note.py verify; echo "verify=$?"
```
   `verify=0` 이 아니면 3단계로 가지 않는다.

### 3. 보고 (먼저 보고, 질문은 그 뒤)
보고서를 쓰고 채팅에는 요약만 낸다. 보고서 순서:
1. 이번에 읽은 노트 수 · 기간 · 프로젝트 · 모름(못 읽은 노트)
2. **새로 생긴 반복** · **줄어든 반복**(지난 보고서와 같은 원칙의 횟수 비교) · 사고 자리
3. 분야별(디자인·보안·DB·편의성·진행·문서·배포·Claude) 확정 원칙 수와 후보 수
4. **최적화 제안**(아래 3-1) — 원장을 근거로 한 자산·도구·서비스 개선안
5. 물어볼 것 목록(4단계 순서대로) — 질문마다 원칙 한 줄 · 원문 인용 · 근거 링크
보고서는 `R_Writing_Style` 을 따르고 `python3 ${CLAUDE_SKILL_DIR}/shared/tools/check_ai_tells.py <보고서>` 종료코드 0 을 확인한다.
보고를 마치면 「단계별로 질문을 시작할까요?」로 4단계를 연다.

### 3-1. 최적화 제안 — 원장 × 지금 가진 것 (2026-11-17 사용자 요청)
원칙이 «무엇을 원하는가»라면, 이 절은 «그래서 지금 가진 것 중 무엇을 바꾸나»다. 먼저 가진 것을 센다:
```bash
wc -l ~/.claude/CLAUDE.md; ls <공용 규칙 폴더> 2>/dev/null || echo '공용 룰 폴더 없음'   # 룰(L1·L2) — 있으면
ls <설정 저장소>/skills/*/                                                     # 스킬
python3 -c "import json,os;s=json.load(open(os.path.expanduser('~/.claude/settings.json')));[print(e,h.get('command','')[:80]) for e,a in (s.get('hooks') or {}).items() for x in a for h in x.get('hooks',[])];print('plugins',list((s.get('enabledPlugins') or {})))"   # 훅·플러그인
python3 -c "import json,os;c=json.load(open(os.path.expanduser('~/.claude.json')));print('mcp',list((c.get('mcpServers') or {})));[print(p.split('/')[-1],list(v['mcpServers'])) for p,v in (c.get('projects') or {}).items() if v.get('mcpServers')]"   # MCP(claude.ai 연결 MCP 는 이 세션의 도구 목록에서 본다)
for d in <작업 폴더>/projects/*/; do echo "$(basename $d) ci=$(ls $d/.github/workflows 2>/dev/null|wc -l|tr -d ' ') $(ls $d/.husky 2>/dev/null|grep -v '^_'|tr '\n' ' ')"; done   # CI·훅
python3 ${CLAUDE_SKILL_DIR}/shared/tools/analysis_note.py find 'Supabase|수파베이스' --limit 0   # 서비스 언급(이름을 바꿔 가며)
```
제안은 여섯 갈래로 낸다 — **룰 개선 · 스킬 개선 · 새 스킬 · 훅(가드) · API→MCP 전환 · 서비스 전환·추가**.
- **제안마다 네 칸**: 근거(원칙 id · 노트 링크 · 횟수) · 무엇을 어떻게(대상 파일·서비스) · 얻는 것 · 대가(비용·이전 작업·위험·되돌리기).
- **근거 없는 제안은 내지 않는다** — 일반론은 빼고 원장 원칙이나 사고 자리에서 출발한 것만. 서비스 전환은 실제로 막힌 일(사고·한계·비용)이 노트에 있을 때만 낸다.
- 순서는 4단계와 같다(사고 대가 → 횟수 → 최근). 갈래마다 3개 안, 전체 12개 안.
- 이미 있는 스킬·훅이 하는 일을 새로 만들자고 하지 않는다 — 위 목록에서 먼저 찾고, 있으면 «개선»으로 낸다.
- 외부 서비스의 지금 가격·기능은 짐작하지 않는다 — 전환 제안에 그 사실이 필요하면 웹에서 확인한 날짜를 적거나 「확인 필요」로 둔다.
- 제안은 **적용하지 않는다.** 채택은 질문 ⑧로 묻고, 채택된 것도 실제 변경은 그 대상의 절차(전역 파일 승인·마이그레이션 동의 등)를 따른다.
  채택·보류는 `PROFILE.yaml` 의 `proposals:` 에 남긴다 — `{id: X-001, kind, text, basis: [P-…], status: open|adopted|later|declined, answers}`.

### 4. 묻기 — 질문은 여덟 종류로 고정한다
| # | 종류 | 언제 묻나 | 고르는 답 |
| :--- | :--- | :--- | :--- |
| ① | 원칙 확정 | 후보(3회 이상 또는 사고) | 맞다(확정) / 이 프로젝트에서만 / 아니다(버림) / 모르겠다(후보 유지) |
| ② | 충돌 | 두 원칙이 부딪힌 장면이 있다 | A 가 먼저 / B 가 먼저 / 조건에 따라(조건을 적게 한다) |
| ③ | 바뀐 기준 | 예전 결정과 최근 결정이 반대다 | 지금 것이 맞다(옛것 retired) / 둘 다 상황에 따라 / 예전 것이 맞다 |
| ④ | 가드 | 확정 · 3회 이상인데 지키는 검사가 없다 | 커밋에서 막기 / 브리핑에만 띄우기 / 아직 |
| ⑤ | 전파 | 한 프로젝트에서 확정된 원칙이 다른 프로젝트에서 또 나왔다 | 모든 프로젝트 공용 / 그 종류 프로젝트만 / 그대로 |
| ⑥ | Claude 실수 | `kind: claude` 가 3회 이상 | 훅으로 막기 / 규칙 문장만 / 괜찮다 |
| ⑦ | 모름 | 분야를 못 가른 요청이 자주 나온다 | 분야를 고른다 / 무시 |
| ⑧ | 제안 채택 | 3-1 의 최적화 제안 | 해 보자 / 나중에 / 안 한다 |

- **질문마다** 원칙 한 줄 + 원문 인용 1~2개 + 근거 링크를 붙인다. 근거 없이는 묻지 않는다.
- **순서** — ⑴ 사고 대가(돈·자료 손실·보안) ⑵ 횟수 ⑶ 최근성. 위험한 것부터.
- **분량** — AskUserQuestion 한 번에 4개, 한 회차에 3묶음(12개)까지. 나머지는 다음 회차로 넘기고 보고서에 «남은 질문 N»으로 적는다.
- **묻지 않는 것** — 이미 답한 것(`answers` 가 있다). 단 둘은 다시 묻는다:
  「모르겠다」 답 뒤로 근거가 2건 넘게 늘었을 때 · `rejected` 뒤로 같은 지적이 3회 더 나왔을 때(«버렸는데 또 나온다»로 한 번만).
- 「모르겠다」는 정상 답이다 — `unsure` 로 두고 잣대로는 쓰지 않는다.

### 5. 답 반영 · 마무리
| 답 | 반영 |
| :--- | :--- |
| ① 확정·버림·모름 | `status` 와 `answers` |
| ② ③ | `precedence` · 옛 원칙 `retired`(지우지 않는다 — 「폐기됨 + 이유」를 `answers` 에) |
| ④ 커밋에서 막기 | 프로젝트 CLAUDE.md 에 규칙 + 〔감시자〕 — **파일을 고치기 전에 그 문장을 보이고 한 번 더 승인** |
| ⑤ 공용 · ⑥ 훅 | 전역 `~/.claude/CLAUDE.md` · `~/.claude/hooks` 후보 — 전역 파일이라 **별도 승인** 뒤에만 고친다 |
```bash
python3 ${CLAUDE_SKILL_DIR}/shared/tools/analysis_note.py recount; python3 ${CLAUDE_SKILL_DIR}/shared/tools/analysis_note.py verify; echo "verify=$?"
python3 ${CLAUDE_SKILL_DIR}/shared/tools/analysis_note.py mark      # verify=0 일 때만 — 분석한 노트를 표시한다
[ -f <설정 저장소>/dot.py ] && { python3 <설정 저장소>/dot.py sync; echo "sync=$?"; }     # 스킬·도구를 고쳤을 때만 · 도구가 있으면
```

## brief 모드 — 착수 전 브리핑
1. 작업 설명에서 분야를 고른다(여럿 가능) — 화면·버튼·색 → design · 로그인·권한·키·RLS → security ·
   마이그레이션·조회·인덱스·부하 → db · 흐름·단계·누르는 수 → usability · 배포·출시 → release · 문서 → docs.
2. 원장에서 꺼낸다:
```bash
python3 ${CLAUDE_SKILL_DIR}/shared/tools/analysis_note.py show --area <분야…> --status confirmed guarded
```
3. **5개 안으로** 보인다 — 사고(incident) 먼저, 그다음 횟수 순. 줄마다 원칙 · 횟수 · 마지막 날 · 근거 링크 하나.
   `guarded` 는 「검사가 지킨다」고 짧게 적는다.
4. 확정 원칙이 그 분야에 하나도 없으면 「이 분야는 원장이 비어 있다(모름)」고 말하고 갱신을 권한다. **후보(candidate)를 잣대처럼 말하지 않는다.**
5. 브리핑은 묻지 않고 끝난다 — 바로 작업으로 넘어간다.

## 하지 않는 것
- 원문 대화 기록(`~/.claude/projects`)을 읽지 않는다.
- 세션 하나의 원인 분석 — `/course-correct`. 요청이 반영됐는지 대조 — `/pjt-check`(`request_scan`).
- 확정되지 않은 원칙으로 코드를 고치거나 규칙 파일을 쓰지 않는다.
- 디자인 주제를 한 프로젝트 안에서만 세는 일은 `request_themes.py`(`/design apply`)의 몫이다 — 그 정규식(`DESIGN_THEMES`)은 design 원칙의 `pattern` 씨앗으로 가져다 쓴다.
