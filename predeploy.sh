#!/bin/sh
# Railway preDeployCommand: 새 배포가 라이브되기 전 1회만 실행되는 one-off 컨테이너.
#
# 배포 인프라 tail latency 근본 대응(2026-07-02): start.sh 가 아니라 여기서 스키마를
# 확정해 replica 부팅을 즉시화한다. 이 스크립트가 실패하면(set -e) Railway 가 배포를
# 라이브시키지 않는다(fail-closed).
#
# 사용:
#   sh predeploy.sh                      web — 환경변수 확인 → 마이그레이션 → 보정
#   sh predeploy.sh wait <서비스이름>    worker|sidefx|cron — 환경변수 확인 → 스키마가 head 가 될 때까지 기다림
#                                        (마이그레이션은 하지 않는다 — web 이 소유)
# 서비스 구분은 인자로 한다. 다만 인자 없이 불렸는데 USE_RQ_WORKER=1 이면 worker 가 web 몫(마이그레이션)을
# 잘못 부른 것이다(Railway 대시보드의 사전 배포 명령이 toml 보다 우선할 때) — 크게 실패시킨다.
set -e

if [ "$1" = "wait" ]; then
  service="${2:?service name required (worker|sidefx|cron)}"
  python tools/ops/preflight_env.py "$service"
  echo "[predeploy] $service service — waiting for schema (no migrations)"
  python tools/ops/wait_for_schema.py
  exit 0
fi

if [ "${USE_RQ_WORKER:-}" = "1" ]; then
  echo "[predeploy] 실패: 인자 없이 불렸는데 USE_RQ_WORKER=1 입니다. worker 서비스(서비스 이름: ${RAILWAY_SERVICE_NAME:-알 수 없음})가 web 용 사전 배포 명령으로 마이그레이션을 돌리려 했습니다." >&2
  echo "[predeploy] Railway 대시보드의 사전 배포 명령을 'sh predeploy.sh wait worker' 로 고치세요(toml 과 같아야 합니다)." >&2
  exit 1
fi

python tools/ops/preflight_env.py web

echo "[predeploy] Running DB migrations..."
python tools/ops/run_migrations.py
echo "[predeploy] Migrations complete."

# 짧은 낱말 검색용 칸 나눠 채우기(searchtext_00 — 묶음마다 커밋, 주문 표를 잠그지 않는다). 늘 exit 0 이고
# 2분 넘게 걸리면 멈춘다 — 남은 줄은 밤 cron 이 채우고, 다 채워지기 전엔 앱이 옛 검색 조건으로 찾는다.
python tools/ops/backfill_erp_search_text.py --apply --max-seconds 120 || echo "[predeploy] search text backfill skipped"

# WDPlanner V2 컬럼 보정 (alembic_version 불일치 복구)
python tools/ops/ensure_schema.py
echo "[predeploy] Schema ensure complete."
