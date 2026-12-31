# 데이터 JSON 형식

언어마다 파일 한 벌이다. 빈 값은 키를 빼도 된다. 값이 하나도 없는 선택 칸과 빈 시트는 자동으로 빠진다.

```json
{
  "lang": "Kor",
  "as_of": "2026-11-07",
  "title": "(선택) 첫 화면 제목",
  "home_notes": ["(선택) 첫 화면 맨 아래 메모"],
  "roles": {"owner": "(선택) 담당자 대신 쓸 이름", "requester": "(선택) 요청자 대신 쓸 이름"},
  "requests": [],
  "applied": [],
  "releases": [],
  "rounds": [],
  "method": [["항목", "어떻게 쟀나"]],
  "scope": [["자료", "읽은 범위"]],
  "differences": [["항목", "자료 A", "자료 B"]]
}
```

`lang`: `Kor` `Jpn` `Eng` `Chn` 중 하나. 파일 이름 끝(`_Kor.xlsx`)과 같아야 extract 가 읽는다.
날짜는 모두 `YYYY-MM-DD` 또는 `YYYY-MM-DD HH:MM`.

`roles` 를 주면 모든 시트의 「담당자」·「요청자」 낱말이 그 이름으로 바뀐다(예: 개발자 · EE 담당자). 다시 읽을 때는 첫 시트의 차례 머리글에서 되읽으므로 한 번 넣으면 유지된다. 데이터 글(`done` 등) 안의 낱말은 바꾸지 않는다 — 직접 고친다.

## requests — 요청 한 건이 한 줄

| 키 | 필수 | 뜻 |
|---|---|---|
| `id` | 필수 | `REQ-001` 형식. 요청 일시 순으로 매긴다. 같은 메시지 안에서는 나온 순서다 |
| `when` | 필수 | 요청 일시. 원문 시각을 쓴다 |
| `content` | 필수 | 실제 기능 단위로 한 줄 |
| `status` | 필수 | 아래 상태 코드 |
| `turn` | 필수 | `owner` 담당자 · `requester` 요청자 · `both` 양쪽(연락해야 넘어감) · `none` 없음 |
| `now` | 필수 | 현재 현황을 짧은 구로. 첫 시트에 항목마다 나간다 |
| `basis` | | 일시의 근거. 원문 시각이 아니면 반드시 적는다. 칸이 좁으니 한글 15자 안팎으로 쓴다 |
| `who` `route` | | 요청자 · 경로(메신저, 메일, 회의) |
| `quote` | | 원문 짧은 발췌 |
| `done` `next` | | 지금까지 한 것 · 다음 행동 |
| `orig` `type` `area` | | 자료의 원래 번호 · 유형 · 분류 |
| `targets` `decision` `schema` `ids` | | 적용 대상 · 결정 번호 · 구조 변경 · 관리 번호 |
| `source` | | 근거 자료 위치 |

**상태 코드**

| 코드 | 뜻 | 단계 |
|---|---|---|
| `live` | 현장 사용자에게 닿았다 | 완료 |
| `ops` | 운영에 나갔다(웹, 서버, 데이터) | 완료 |
| `trial` | 시험판에만 있다 | 진행 중 |
| `data` | 구현은 끝났고 입력값을 기다린다 | 진행 중 |
| `answer` | 요청자 답을 기다린다 | 진행 중 |
| `build` | 만들어야 한다 | 진행 중 |
| `check` | 사실을 아직 확인하지 못했다 | 진행 중 |
| `todo` | 시작하지 않았다 | 시작 전 |
| `no` | 하지 않기로 했다 | 안 함 |

단계에서 묶음이 정해진다. 진행 중 + `both` 는 연락, `trial` 은 정식 반영, `owner` 는 만들 것, `requester` + `data` 는 값, 그 외 `requester` 는 답. 완료인데 차례가 `owner`·`both` 면 「끝났지만 안 알림」. 진행 중에 `none` 은 데이터 오류다.

## applied — 요청을 처리한 변경 한 건이 한 줄

`req`(요청 번호, 필수) · `when`(필수) · `kind`(필수: `feature` `fix` `dataop` `doc` `release` `account`) · `summary` · `areas` · `ref`(커밋 번호 등. 없으면 빈 값 = 직접 작업) · `url` · `version`(처음 들어간 버전. `releases.label` 과 같은 글자) · `official`(그 버전이 정식판이면 true).

## releases — 버전이 없으면 비운다

아는 키만 적으면 된다. `applied.version` 을 쓰면 같은 글자의 `label` 이 여기 있어야 연결된다.

`version` · `code` · `label`(예 `1.14(29)`) · `ref` · `url` · `when` · `tag` · `channels`(`{"Android": "내부 테스트"}`처럼 칸 이름이 곧 열 이름) · `note` · `current`(현재 정식판이면 true, 줄에 색이 든다).

## rounds — 질문을 주고받은 기록. 없으면 비운다

`round` · `sent` · `dir` · `route` · `body` · `n`(질문 수) · `reply` · `answer` · `state` · `source` · `alert`(보낼 것이 남았으면 true).
