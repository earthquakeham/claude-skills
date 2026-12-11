# DB 종류별 점검

`tools/pg_inspect.py` 는 Postgres 전용이다. 다른 DB 는 `checklist.md` 의 같은 갈래를 아래 표로 바꿔 직접 묻는다. 모든 질의는 읽기 전용으로만 한다.

여러 종류가 함께 잡히면(예: 서버 Postgres + 앱 안 SQLite) 각자 따로 본다. 기기 안 DB 는 서버 부하와 관계가 적고, 기기 저장 용량·동기화 몰림이 핵심이다.

## mysql

| 갈래 | 보는 법 |
|---|---|
| 연결 | `SHOW STATUS LIKE 'Threads_connected'`, `SHOW VARIABLES LIKE 'max_connections'`, `Max_used_connections` |
| 쿼리 | `performance_schema.events_statements_summary_by_digest` 총 시간 순, 느린 쿼리 로그 |
| 색인 | `sys.schema_unused_indexes`, `sys.schema_redundant_indexes`, `EXPLAIN ANALYZE` |
| 양 | `information_schema.tables` 의 `data_length + index_length` |
| 시간 제한 | `max_execution_time`(SELECT), `wait_timeout`, `innodb_lock_wait_timeout` |
| 정기 작업 | `information_schema.events` (이벤트 스케줄러) |
| 보안 | 사용자별 권한(`SHOW GRANTS`), 원격 루트 접속 |
| 서버리스 | PlanetScale 같은 곳은 연결 대신 HTTP 드라이버를 쓰는지 본다 |

## sqlite

| 갈래 | 보는 법 |
|---|---|
| 동시성 | `PRAGMA journal_mode` 가 `wal` 인가. 쓰기는 한 번에 하나뿐이다 |
| 잠금 | `PRAGMA busy_timeout` 이 0 이면 바로 «database is locked» |
| 양 | 파일 크기, `PRAGMA page_count`·`freelist_count`, 지운 뒤 `VACUUM` 필요 여부 |
| 색인 | `EXPLAIN QUERY PLAN` 에 `SCAN` 이 큰 표에 나오는가 |
| 기기 안 DB | 쌓이는 표의 보관·정리, 서버로 보낼 때 한꺼번에 몰리는가(재접속 순간) |

## mongodb

| 갈래 | 보는 법 |
|---|---|
| 연결 | `db.serverStatus().connections`, 드라이버 `maxPoolSize`. 서버리스는 연결을 함수 밖에서 재사용 |
| 쿼리 | 프로파일러(`db.setProfilingLevel(1, {slowms: 100})`), `explain('executionStats')` 의 `COLLSCAN` |
| 색인 | `$indexStats` 사용 횟수, 복합 색인 순서 |
| 양 | `db.stats()`, 컬렉션별 `storageSize`, TTL 색인으로 보관 기간 |
| 시간 제한 | `maxTimeMS` |
| 보안 | 인증 켜짐, 네트워크 허용 목록, 역할 |

## firestore

| 갈래 | 보는 법 |
|---|---|
| 쓰기 몰림 | 한 문서에 초당 1회 넘게 쓰는가. 순번 문서 ID·시각 순 ID 는 한 곳에 몰린다 |
| 읽기 비용 | 실시간 구독(listener) 개수 × 변경 빈도. 사람 수만큼 곱해진다 |
| 색인 | 복합 색인 정의(`firestore.indexes.json`), 쓰지 않는 색인 |
| 양 | 컬렉션 문서 수, TTL 정책 |
| 보안 | `firestore.rules` 가 `allow read, write: if true` 같은 열린 규칙을 갖는가 |
| 과금 | 읽기·쓰기 횟수가 곧 비용이다. 시나리오의 초당 요청을 비용으로도 계산한다 |

## redis

| 갈래 | 보는 법 |
|---|---|
| 메모리 | `INFO memory` 의 `used_memory`, `maxmemory`, `maxmemory-policy` |
| 연결 | `INFO clients` 의 `connected_clients`, `maxclients` |
| 느린 명령 | `SLOWLOG GET`, 큰 키에 `KEYS *`·`SMEMBERS` 를 쓰는가 |
| 만료 | 캐시 키에 TTL 이 있는가. 없으면 메모리가 계속 찬다 |
| 보안 | 비밀번호·ACL, 외부 노출 |
