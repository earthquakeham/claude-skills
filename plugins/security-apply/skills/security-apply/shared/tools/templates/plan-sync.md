---
description: 실행계획 진척(EXECUTION_PLAN.yaml)을 엑셀 S11.구현현황에 되반영하고 DoD를 검증한다. 게이트·단계 종료 시 의무, 중간 임의 시점은 수동 호출.
allowed-tools: Bash, Read
---

# /plan-sync — 실행계획 → 엑셀 되반영

## 의도
구현 중 `docs/pjt-start/EXECUTION_PLAN.yaml`(진척 원장·SSoT)의 진척(status·evidence)을 엑셀 `S11.구현현황`에 되반영하고, DoD 검증 결과를 보고한다. **게이트·단계 종료 시 의무 실행**(드리프트 규율 — 수기 기입 금지, S11·안내 상태는 이 경로로만 그린다), 중간 시점은 사용자 요청 시 수동. (자동 hook은 읽기 전용 경고만.)

## 안전 원칙 (반영과 검증의 분리 — 필수)
- **되반영(엑셀 쓰기)은 항상 안전** — 상태·증빙만 기록한다.
- **DoD 검증명령 실행은 read-only만 자동** — 변경성(mutating) 명령(예: `supabase db push`·데이터 쓰기)은 **실행하지 않고 목록으로 보고**, 실행은 항목별 사용자 동의 후. 검증명령은 애초에 read-only로 작성하는 것이 원칙(pjt-start 4-1).
- ⚠️ 현행 `exec_plan.py sync`는 되반영+검증 실행이 결합돼 있다 — **실행 전 done+auto 항목의 검증명령에 mutating이 있는지 먼저 확인**하고, 있으면 sync 대신 상태·증빙만 직접 기록(openpyxl)한 뒤 검증은 별도 보고한다(도구 분리 개선은 템플릿 백로그).

## 절차
1. mutating 검증명령 유무 확인 후 실행:
   ```bash
   python3 scripts/exec_plan.py sync docs/pjt-start/MANUAL.xlsx docs/pjt-start/EXECUTION_PLAN.yaml
   ```
   (안내 시트 상태도 함께 갱신: `python3 scripts/gen_analysis_xlsx.py --update-status docs/pjt-start/MANUAL.xlsx <현재단계>` 또는 `build_analysis.py`.)
2. 출력 해석 후 사용자에게 보고한다:
   - **drift 경고** = 엑셀 구조필드를 손댔거나 yaml과 어긋남. 구조 변경은 G0.5 재승인(시트 수정 → `export`) 대상임을 안내.
   - **DoD 검증 경고**(`done인데 검증 실패`) = 완료 표시가 사실과 다름. 해당 status를 `doing`/`blocked`로 되돌릴지 사용자에게 묻는다.
   - 경고가 없으면 진척 요약만 보고.
3. **엑셀이 열려 있어 저장 실패**(PermissionError) 시, 엑셀을 닫고 재실행하도록 안내한다(조용히 넘기지 않는다).

## 주의
- 이 명령은 **yaml → 엑셀** 단방향 되반영이다. 엑셀에서 진척을 직접 고치지 말 것(파생물 — 되반영 시 덮어쓰임).
- 구조필드(업무항목·기술노선·DoD·검증·요구사항ID) 변경은 이 명령이 아니라 `export`(엑셀=주인) 흐름으로 처리한다.
- done의 evidence는 `cmd=<명령> | out=<출력 1줄> | commit=<해시> | ref=<경로>` 표준(≥2요소) — 재현 불가 증빙은 미증빙으로 간주(pjt-start 공통 규율).
