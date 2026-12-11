# 보안 강제 가드 (security_guard) — 벤더링 템플릿
> `/security-apply`가 프로젝트에 복사·적응. **build/CI·pre-commit에 물려 위반 시 차단**. 연결 안 된 스캔은 가드 아님.

## 1. 의존성 취약점(SCA) — 알려진 CVE 차단
```jsonc
// package.json scripts (Node) / 또는 pip-audit (Python)
"scan:sca": "npm audit --audit-level=high",      // 고위험+ 발견 시 exit≠0
// py: "pip-audit --strict"
```

## 2. 시크릿 스캔 — 커밋 전 유출 차단 (예방=gitignore, 탐지=여기)
```bash
# gitleaks (pre-commit + CI). 키·토큰·PG 비밀 패턴 검출 시 실패.
gitleaks protect --staged --redact      # pre-commit
gitleaks detect --redact                # CI(전체 이력)
```

## 3. 정적 분석(SAST, 선택) — 위험 패턴
```bash
semgrep --config p/owasp-top-ten --error    # 주입·인증·암호 오용 등
```

## 4. 연결 (핵심)
```jsonc
"build": "npm run scan:sca && <기존 build>",
"ci": "npm run scan:sca && gitleaks detect && semgrep --config p/owasp-top-ten --error"
```
- pre-commit 훅에 `gitleaks protect` 필수. CI에 SCA+시크릿+SAST.
- `design_report`에 준해 `security_report`(또는 rigor 메타)에 **연결 지점** 기록.

## 5. 작동 검증 (설치 후 1회 — 미작동이면 '미설치')
```bash
echo 'const k="AKIA1234567890ABCD";' > src/__sec_probe.ts   # 더미 AWS 키
npm run ci && echo "❌ 가드 미작동" || echo "✅ 가드 작동(차단)"; rm -f src/__sec_probe.ts
```
