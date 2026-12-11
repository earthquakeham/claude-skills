# 데이터(DB) 강제 가드 (db_guard) — 벤더링 템플릿
> ERD·스키마의 무결성을 build/CI에서 강제. 멀티테넌시·마이그레이션·PII 보호 중심.

## 1. 마이그레이션 규율
- **up/down 쌍 필수** — 롤백 불가 마이그레이션 금지.
- **파괴적(DROP/TRUNCATE/컬럼삭제)은 리뷰 태그 필수** — `-- @destructive approved-by:<...>` 없으면 CI 실패.
```bash
# 예: 마이그레이션 디렉터리 검사 스크립트 (CI)
node scripts/check_migrations.js   # up/down 짝·파괴적 태그 검증 → 위반 시 exit≠0
```

## 2. 멀티테넌시 격리 (해당 시)
- 테넌트 테이블 최상단에 **`tenant_id`(NOT NULL) + 인덱스**. 누락 시 실패.
```sql
-- 격리 검증 쿼리(CI/테스트): 테넌트 컬럼 없는 멀티테넌트 테이블 검출
SELECT table_name FROM information_schema.tables t
 WHERE <멀티테넌트 대상> AND NOT EXISTS (
   SELECT 1 FROM information_schema.columns c
    WHERE c.table_name=t.table_name AND c.column_name='tenant_id');
-- 결과가 1건이라도 있으면 빌드 실패.
```

## 3. PII·보존 정책
- PII 컬럼은 **암호화/마스킹 표식**(예: 컬럼 주석 `@pii`)을 달고, 보존·폐기 규칙을 ERD 메타에 기록.

## 4. 연결 + 검증
```jsonc
"build": "node scripts/check_migrations.js && npm run test:isolation && <build>"
```
검증: `tenant_id` 없는 멀티테넌트 테이블/롤백 없는 마이그레이션을 심어 빌드가 실패하는지 1회 확인.
