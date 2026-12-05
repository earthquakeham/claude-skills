# 스펙 JSON 형식 — `docs/reference/app-estimate.json`

생성기(`scripts/build_estimate.py`)의 유일한 입력. 예시는 `templates/spec.example.json`(App_Example, lang both · KRW).
문자열 값은 `"text"` 또는 `{"ko": "...", "en": "..."}` 둘 다 된다 — `lang` 이 `both` 면 `EN / KO` 로 합쳐 쓴다.

## meta
| 키 | 뜻 | 기본 |
|---|---|---|
| `lang` | `ko` · `en` · `both` (both 는 라벨이 길어진다 — 내부 검토용. 고객 제출은 ko 또는 en) | ko |
| `currency` | `KRW` · `USD` — 모든 금액·단가의 기준 통화 | KRW |
| `fx_krw_per_usd` | 환율(Cover 에 반대 통화 환산 표기) | 1380 |
| `vendor` · `client` · `project` | 표지 문구(수신·공급자·프로젝트명). 카드 4 에서 확인받는다 | — |
| `vendor_contact` · `client_contact` | 연락처(전화·메일·사이트). 있으면 표지에 「이름 · 연락처」로 붙는다 | — |
| `estimate_date` · `start_date` | `YYYY-MM-DD` | — |
| `valid_days` | 유효기간 | 30 |
| `pricing_model` | `Fixed Price` · `Time & Materials` · `Retainer` | Fixed Price |
| `est_class` | 1~5 (pricing_basis §5) | 3 |
| `client_type` | `overseas` · `domestic` · `public` (기록용 — 단가·세금 기본값 선택 근거) | — |
| `contingency` | 예비비(인건비 대비) | 0.10 |
| `tax` | 세율(국내 0.10, 해외 0) | 0 |
| `maintenance` | 연간 유지보수 % (선택 항목 표시용) | 0.18 |
| `hours_calibration` | 과거 실적÷추정 계수. Reconcile 「실적 보정 참고값」에만 쓴다 — WBS 시간은 그대로 | 1.0 |
| `target_price` | 목표 가격(세전, 없으면 null) | null |
| `present` | 제시가 출처 `B`(산정 금액) · `T`(목표 가격) | B |

## actuals (끝난 뒤)
`null` 또는 `{"hours": 612, "note": "...", "recorded": "YYYY-MM-DD"}` — 다음 견적의 `hours_calibration` 재료.

## phases
`[{"id": "P1", "name": "...", "optional": false}]` — `id` 는 WBS·direct 가 참조한다. `optional: true` 인 단계는 Rollup 에서 제외되고 WBS 에서 「선택」으로 표시된다.

## roles
`[{"code": "MOB", "name": "...", "rate": 39000, "bench_lo": 99000, "bench_hi": 207000, "source": "...", "note": "..."}]` — `rate` 는 기준 통화·시간당. 벤치마크 없으면 null.

## wbs
`[{"phase": "P2", "task": "...", "deliverable": "...", "role": "MOB", "hours": 28, "in_scope": true}]` — `deliverable` 은 **완료 기준**(검수 가능한 문장). `in_scope:false` 면 합계 제외.

## direct
`[{"phase": "B", "item": "...", "qty": 2, "unit": 310000, "in_scope": true, "note": "..."}]` — 사람 시간이 아닌 비용. 원가 그대로.

## payments
`[{"name": "...", "trigger": "...", "pct": 0.30, "week": 0}]` — `pct` 합 1.0. `trigger` 는 날짜가 아니라 **검수 조건**.

## terms
`{"assumptions": [], "exclusions": [], "change": [], "acceptance": [], "warranty": [], "payment": []}` — 각각 문자열 배열. 프로젝트마다 다시 쓴다(예시를 그대로 두지 않는다).
문장은 합니다체("~합니다")나 명사형("~고객 부담")으로 끝낸다. 평서체("~한다", "~했다")는 쓰지 않는다(R_Writing_Style 5절) 〔verify_estimate.py 종료코드 1 — terms_plain_style〕

## 출력
`build_estimate.py <spec> <out_dir> --base <이름>` → `<이름>.xlsx` · `<이름>.html` · `<이름>.computed.json`.
`verify_estimate.py <이름>.xlsx` → 종료코드 0 통과 / 1 실패 / 2 모름(LibreOffice 없음). 통과하면 재계산값이 xlsx 에 써진다.
