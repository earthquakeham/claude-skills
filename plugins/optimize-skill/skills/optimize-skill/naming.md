# 스킬 이름 규칙

직접 만든 스킬(`<설정 저장소>/skills`)에만 적용한다. 외부·플러그인·동기화 스킬의 이름은 원본이 정하므로 바꾸지 않는다.
2026-12-05 직접 만든 스킬 43개를 분석해 세웠다. 이름 대부분이 이미 «앞말로 묶는다»를 따르고 있어 그것을 규칙으로 굳혔다.

## 규칙

1. **소문자 낱말을 `-` 로 잇는다.** 두 낱말을 붙여 쓰지 않는다(`mycompany` → `company-info`).
2. **앞말이 묶음이다.** 자동 완성 목록에서 같은 일을 하는 스킬이 나란히 서게 한다. 앞말은 아래 둘 중 하나다.
   - 행위 묶음: 무엇을 하느냐가 같은 스킬들(`make-`, `optimize-`, `add-`)
   - 대상 묶음: 무엇을 다루느냐가 같은 스킬들(`pjt-`, `session-`, `app-`, `git-`, `security-`, `cap-`)
3. **뒷말은 구체 대상이나 단계다.** `make-doc`, `pjt-start`, `session-note`.
4. **기존 묶음에 들어갈 수 있으면 들어간다.** 새 앞말은 그 묶음에 둘 이상 들어올 때만 만든다.
5. **꼬리말 `-kit` 은 «화면·문서를 만드는 기준 세트 + 기준과 비교 점검»** 스킬에만 쓴다(`login-kit`, `setting-kit`).
6. **한 낱말 이름**은 그 분야에 스킬이 하나뿐이고 낱말이 분야를 바로 가리킬 때만(`design`, `simulation`). 프로젝트 전용 스킬은 프로젝트 이름을 쓴다(`contents`).
7. **줄임말**은 자주 치는 짧은 명령에만(`cap-mob`, `pjt-`). 그 밖에는 풀어 쓴다.
8. **뜻이 겹치는 말을 피한다.** 이미 다른 뜻으로 쓰는 낱말을 이름에 쓰지 않는다(예: «rule» 은 거버넌스 규칙 문서(R_)를 가리키므로 법 항목 스킬에는 «legal»).

## 묶음 사전

| 앞말 | 뜻 | 스킬 |
|---|---|---|
| `make-` | 새 산출물을 만든다 | make-doc · make-video-2d · make-video-3d · make-video-avatar · make-video-edit · make-request · make-tester-guide · make-threads |
| `optimize-` | 이미 있는 것을 점검하고 정리한다 | optimize-db · optimize-mac · optimize-space · optimize-sns · optimize-skill |
| `add-` | 장부·목록·일정에 하나를 더한다 | add-service · add-plan · add-contents |
| `pjt-` | 프로젝트 생애 단계 | pjt-start · pjt-check · pjt-end |
| `session-` | 세션 기록을 다룬다 | session-note · session-end · session-link · session-summary · session-analysis |
| `app-` | 앱 출시·이식 | app-release · app-clone |
| `git-` | git 작업 | git-commit · git-push |
| `security-` | 보안 | security-apply · security-check |
| `cap-` | 기기 화면 캡처 | cap-all · cap-mob · cap-pad |
| `-kit` | 기준 세트로 만들고 비교 | login-kit · setting-kit · legal-kit |

## 이름을 바꿀 때 (따라 움직이는 곳)

아래 1~4는 `python3 tools/rename_skill.py <옛> <새>` 가 미리 보여 주고, `--apply` 로 한 번에 한다. 5는 사람이 확인한다.

단순 문자열 치환을 하지 않는다. 이름이 낱말로 다른 뜻에도 쓰이기 때문이다(예: `gitignore` 는 대부분 `.gitignore` 파일 이름이다). **스킬로 부르는 자리만** 바꾼다.

1. 폴더: `git mv <설정 저장소>/skills/<분류>/<옛> <설정 저장소>/skills/<분류>/<새>` → SKILL.md 의 `name:`·제목 → (설정 저장소 도구가 있으면) `python3 <설정 저장소>/dot.py link && python3 <설정 저장소>/dot.py map`.
2. 부르는 자리 찾기: `/<옛>`, `skills/<분류>/<옛>`, `commands/<옛>.md`, `workflows/<옛>.md`, `` `<옛>` ``, settings.json `skillOverrides` 키. 찾을 곳은 `<설정 저장소>`(훅·도구·규칙·다른 스킬), `<작업 폴더>/docs`, 각 프로젝트의 `CLAUDE.md`·`AGENTS.md`·`docs/`.
3. 찾은 자리를 하나씩 보고 스킬을 가리키는 것만 바꾼다. 세션 노트·커밋 기록 같은 지난 기록은 바꾸지 않는다(당시 사실이다).
4. **옛 이름 안내 30일**: `<설정 저장소>/skills/<분류>/<옛>/command.md` 에 «새 이름은 /<새> — 그것을 실행하라»만 적은 짧은 명령을 두고, `decisions.md` 에 지울 날짜를 적는다. 그날이 지나면 `/optimize-skill` 모드 1이 지울 후보로 올린다.
5. 확인: `grep` 로 옛 이름이 스킬 자리에 남지 않았는가 · `dot.py check` 0(있으면) · `inventory.py` · 프로젝트의 CLAUDE.md 를 연 세션에서 새 이름이 불리는가.
