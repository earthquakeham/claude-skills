#!/usr/bin/env python3
"""제출된 1단계 요구사항정의서 파서 — 게이트1 점검기.

사용자가 채워 제출한 엑셀을 읽어:
  · 항목별 답변·현황 추출
  · 누락(필수인데 미해결)·검토중·'답변했으나 현황 미선택' 항목 식별
  · 게이트1 통과 여부 판정(모든 필수 항목이 확정/2차보류/해당없음)
을 JSON으로 출력한다. '반영 내역'(스펙 변환)은 에이전트가 답변을 읽고 작성한다.

현황 규칙:
  확정/2차보류/해당없음 = 해결(done) · 검토중 = 추가논의 · 선택하세요/미착수/빈칸 = 미해결
  답변이 있는데 현황이 미선택이면 needs_status로 보고(에이전트가 검토중으로 자동 승격 제안).

사용법: python3 parse_analysis_xlsx.py <제출xlsx>
"""
import sys, json
import openpyxl

SRC = sys.argv[1] if len(sys.argv) > 1 else "MANUAL.xlsx"
DONE = {"확정", "2차보류", "해당없음"}
UNSET = {"선택하세요", "미착수", ""}

wb = openpyxl.load_workbook(SRC, data_only=True)
ws = wb["S1.요구사항"]   # 시트 번호 규약(S1)

items, missing, review, needs_status = [], [], [], []
status_count = {}

for r in list(ws.iter_rows(min_row=2, values_only=True)):
    if r[1] is None:                       # No 열 비면 스킵
        continue
    name = str(r[2] or "")
    optional = "(선택)" in name
    item = name.replace(" (선택)", "").strip()
    answer = (str(r[6]).strip() if r[6] is not None else "")
    status = (str(r[8]).strip() if r[8] is not None else "")
    status_count[status or "(빈칸)"] = status_count.get(status or "(빈칸)", 0) + 1
    rec = {"no": r[1], "group": r[0], "item": item,
           "optional": optional, "answer": answer, "status": status}
    items.append(rec)

    if answer and status in UNSET:
        needs_status.append(rec)           # 답변O·현황 미선택 → 검토중 자동 승격 후보
    if status == "검토중":
        review.append(rec)
    # 게이트 차단: 필수인데 미해결(검토중·미선택 포함)
    if not optional and status not in DONE:
        missing.append(rec)

gate_pass = len(missing) == 0
out = {
    "source": SRC,
    "total": len(items),
    "status_count": status_count,
    "gate1_pass": gate_pass,
    "blocking_count": len(missing),
    "missing_required": [{"no": b["no"], "group": b["group"], "item": b["item"], "status": b["status"]} for b in missing],
    "needs_status": [{"no": x["no"], "item": x["item"]} for x in needs_status],
    "review": [{"no": x["no"], "item": x["item"]} for x in review],
    "answered_count": sum(1 for it in items if it["answer"]),
}
print(json.dumps(out, ensure_ascii=False, indent=1))
