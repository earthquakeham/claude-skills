"""월간 갱신 날짜 계산 자체 검사: python3 test_monthly.py (조용하면 통과)."""
import datetime as dt
import importlib.util
import pathlib

spec = importlib.util.spec_from_file_location("c", pathlib.Path(__file__).with_name("check_insta.py"))
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
D = dt.date
assert m.next_first(D(2026, 11, 12)) == D(2026, 12, 1)
assert m.next_first(D(2026, 12, 1)) == D(2027, 1, 1)
assert m.research_due({"next_research": "2026-12-01"}, D(2026, 11, 30)) == ""
assert m.research_due({"next_research": "2026-12-01"}, D(2026, 12, 1))
assert m.research_due({}, D(2026, 11, 30))  # 기록 없음도 모름
items = [{"id": "a", "verified": "2026-12-01"}, {"id": "b", "verified": "2026-11-01"}, {"id": "c", "verified": "2026-12-02", "where": "app"}]
assert [i["id"] for i in m.changed_since(items, "2026-11-08")] == ["a"]
