#!/usr/bin/env python3
"""optimize-sns 공용 검사 — 인스타 검사(instagram/tools/check_insta.py)를 SNS 폴더만 바꿔 다시 쓴다.

  check_sns.py <sns> catalog          그 SNS 점검표 형식·확인 날짜·삭제 기록
  check_sns.py <sns> bio "소개 글"     소개 글 길이(SNS 마다 한도가 다르다)
  check_sns.py <sns> init <계정> --brand <브랜드> [--design-from <인스타 계정>]  진행표 만들기(브랜드 필수: 현황표 줄)
  check_sns.py <sns> done <계정>      완료 판정
  check_sns.py <sns> researched       월간 조사 끝냄(다음 조사 날 = 다음 달 1일)
  check_sns.py <sns> stamp <계정>     이 계정을 지금 점검표로 다시 점검함
<sns>: tiktok · threads · youtube (instagram 은 check_insta.py 를 그대로 쓴다)
종료코드: 0 통과 · 1 위반 · 3 확인 못 한 것 또는 남은 일 있음
"""
import importlib.util
import os
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
BIO_MAX = {"tiktok": 80, "threads": 150, "youtube": 1000}  # 각 SNS 편집 화면의 글자 수 한도(2026-11-12 화면·공식 도움말). shortcut: 유튜브 1000 은 외부 자료 값, 첫 채널 화면에서 확인
AUTOMATION = {  # Metricool 을 쓰는 계정만 본다(metricool/flow.md 7절의 SNS 공통 부분)
    "metricool_link": "Metricool 쪽 연결", "connected_app": "SNS 쪽 연결된 앱에 Metricool 활성",
    "two_factor": "2단계 인증", "account_status": "계정 상태 이상 없음",
}


def main() -> int:
    if len(sys.argv) < 3 or sys.argv[1] not in BIO_MAX:
        print(__doc__)
        return 1
    sns = sys.argv[1]
    spec = importlib.util.spec_from_file_location("check_insta", ROOT / "instagram" / "tools" / "check_insta.py")
    ci = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ci)
    here = ROOT / sns
    ci.SKILL, ci.CATALOG, ci.LEDGER = here, here / "catalog.json", here / "catalog_ledger.txt"
    ci.STATE = pathlib.Path(os.environ.get("OPTIMIZE_SNS_STATE") or here / "state")
    ci.BIO_MAX, ci.AUTOMATION = BIO_MAX[sns], AUTOMATION
    ci.APP_AUTOMATION = {"two_factor", "account_status", "connected_app"} if sns == "tiktok" else set()  # 틱톡 웹에는 이 화면이 없다(tiktok/flow.md 8단계) — 앱 확인으로 세고 통과를 막지 않는다(2026-11-18 사용자)
    if sns == "youtube":
        ci.ACCOUNT_RE = r"[A-Za-z0-9._-]{3,30}"  # 유튜브 핸들 규칙: 문자·숫자·밑줄·하이픈·마침표
    sys.argv = [sys.argv[0]] + sys.argv[2:]
    return ci.main()


if __name__ == "__main__":
    sys.exit(main())
