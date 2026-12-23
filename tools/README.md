## Tools

§2.2.1 기준: 이 디렉터리는 **하네스·스모크**만 둔다. 운영 · 백필 스크립트는 `scripts/ops/`, `scripts/maintenance/` 에, DB 마이그레이션은 `migrations/`(alembic)에 둔다.

### 폴더 구조
- `tools/harness/`: 푸시 · 승격 · CI 확인 등 하네스 도구
- `tools/drawing_ai/`: 도면 마법사 그림 종류 분류기 다시 가르치기(운영 읽기 전용 · 돌릴 때마다 사용자 허락, 사용법 `tools/drawing_ai/README.md`)

### WDCalculator 마이그레이션(별도 DB → 통합 스키마)
- 스크립트: `migrate_wdcalculator_from_separate_db.py` (지웠음, 2026-12-06 — git 기록에 남아 있음)
- 실행 전 필요:
  - source(예전 별도 DB) 접속 문자열: `WD_SRC_DATABASE_URL`
  - dest(현재 통합 DB) 접속 문자열: `DATABASE_URL`

