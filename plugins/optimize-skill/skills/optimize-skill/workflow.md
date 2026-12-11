---
description: "보유 스킬 정리·외부 스킬 판단 — 시작할 때 세 모드 중 할 것을 여럿 고르고 문제 개선 → 외부 검토 → 전체 분석 순서로 이어서 한다: (1) 드러난 문제 개선 (2) 전체 분석: 중복·설명 품질·호출 충돌·이름 규칙·자동 실행 → 통합·삭제·이름 변경 제안 (3) 외부 스킬을 분석해 이식·설치·쓰지 않음 판단. 옛 /skill-audit 을 흡수."
---

# Optimize Skill Workflow (`/optimize-skill`)

---
## [Context & Connectivity]
- **Applies to**: Antigravity (메타)
- **Parent Rule**: [R_Workflow_Header.md](shared/governance/R_Workflow_Header.md)
- **Workflow**: `/optimize-skill`
- **Status**: v1.0 (2026-12-05) — /skill-audit v2.0 을 흡수. Claude Code 판 본문은 `${CLAUDE_SKILL_DIR}/SKILL.md`
---

## 0. 작업 시작 전 (MUST DO)
1. **FIRST READ**: 위 `Parent Rule` 과 같은 폴더의 `naming.md`(이름 규칙)·`decisions.md`(판단 장부)를 읽는다.
2. **ASK ONCE**: 모드를 한 번 묻고 여러 개를 고르게 한다 — 문제 개선 / 외부 스킬 검토 / 전체 분석. 고른 것은 이 순서로 이어서 하고, 모드 사이에서 다시 묻지 않는다.
3. **THEN START**.
---

## 1. 대상 위치 (Antigravity)

| 위치 | 성격 |
| :--- | :--- |
| `~/.gemini/antigravity/skills/` | 사용자 영역 — 고칠 수 있다 |
| `~/.gemini/config/skills/` | 시스템 매니페스트 봉인 — 읽기만 |
| `~/.gemini/config/plugins/*/skills/` | 플러그인 번들 — 읽기만 |
| `<Antigravity 절차 폴더>/` | 공용 절차(정본은 `<설정 저장소>/skills/<분류>/<이름>/workflow.md`) |

## 2. 모드별 할 일
- **문제 개선**: 같은 이름이 둘 이상 켜짐, 매니페스트 등록 vs 실제 폴더 어긋남(`~/.gemini/config/skills/.datacloud_skills_manifest`), 설명 없음 → 고칠 목록을 한 번에 승인받아 적용.
- **전체 분석**: 다섯 렌즈 — 중복 · 호출 충돌 · 쓰이지 않음 · 이름(`naming.md`) · 자동 실행(설명이 «언제 쓰는지»를 말하는가). 제안표(합치기/지우기/이름 바꾸기/설명 고치기/둔다)를 승인받아 적용. 이름을 바꾸면 `naming.md` 의 «따라 움직이는 곳» 절차를 따른다.
- **외부 스킬 검토**: 받아서 전부 읽고 → 기능 항목마다 기존 스킬과 맞대 보고 → 빈자리는 설치, 좁은 장점은 이식, 겹치는 것을 바꾸려면 블라인드 비교 → `decisions.md` 에 기록.

## 3. 공통
- 지우기·이름 변경·설치는 승인 후. 같은 작업 2회 연속 실패 시 멈추고 보고.
- 플러그인 번들·봉인 영역은 고치지 않는다 — 끄기는 플러그인 단위로만.
- 결정은 `decisions.md` 에 한 줄씩 남긴다.
