#!/bin/sh
# Railway preDeployCommand: 새 배포가 라이브되기 전 1회만 실행되는 one-off 컨테이너.
#
# 배포 인프라 tail latency 근본 대응(2026-07-02): start.sh 가 아니라 여기서 스키마를
# 확정해 replica 부팅을 즉시화한다. 이 스크립트가 실패하면(set -e) Railway 가 배포를
# 라이브시키지 않는다(fail-closed).
#
# 사용:
#   sh predeploy.sh                      web — 환경변수 확인 → 마이그레이션 → 보정
#   sh predeploy.sh wait <서비스이름>    worker|sidefx|cron — 환경변수 확인 → 스키마가 head 가 될 때까지 기다림 → 켜 보기
#                                        (마이그레이션은 하지 않는다 — web 이 소유)
# 서비스 구분은 인자로 한다. 다만 인자 없이 불렸는데 USE_RQ_WORKER=1 이면 worker 가 web 용 설정 파일(railway.toml)을
# 읽은 것이다(대시보드 Config Path 가 비어 있을 때 — 2026-12-21 스테이징 worker 가 실제로 그랬다). 이때 막으면
# worker 가 옛 배포에 묶이므로, 마이그레이션은 하지 않고 worker 처럼 스키마만 기다린다.
set -e

if [ "$1" != "wait" ] && [ "${USE_RQ_WORKER:-}" = "1" ]; then
  echo "[predeploy] 알림: 인자 없이 불렸는데 USE_RQ_WORKER=1 입니다(서비스 이름: ${RAILWAY_SERVICE_NAME:-알 수 없음}). web 용 설정 파일을 읽은 worker 로 보고, 마이그레이션 없이 'wait worker' 로 돕니다." >&2
  set -- wait worker
fi

if [ "$1" = "wait" ]; then
  service="${2:?service name required (worker|sidefx|cron)}"
  python tools/ops/preflight_env.py "$service"
  echo "[predeploy] $service service — waiting for schema (no migrations)"
  python tools/ops/wait_for_schema.py
  # 스키마가 맞아야 앱이 켜지므로 기다린 뒤에 본다. 코드가 끊어졌을 때만 막는다(이전 배포가 그대로 돈다).
  python tools/ops/start_check.py "$service"
  exit 0
fi

python tools/ops/preflight_env.py web

echo "[predeploy] Running DB migrations..."
python tools/ops/run_migrations.py
echo "[predeploy] Migrations complete."

# 짧은 낱말 검색용 칸 나눠 채우기(searchtext_00 — 묶음마다 커밋, 주문 표를 잠그지 않는다). 늘 exit 0 이고
# 2분 넘게 걸리면 멈춘다 — 남은 줄은 밤 cron 이 채우고, 다 채워지기 전엔 앱이 옛 검색 조건으로 찾는다.
python tools/ops/backfill_erp_search_text.py --apply --max-seconds 120 || echo "[predeploy] search text backfill skipped"

# 옛 WDPlanner V2 칸 보정(tools/ops/ensure_schema.py)은 2026-12-22 걷어 냈다 — alembic 밖 ALTER 가
# 배포마다 designer 표 다섯 개에 ACCESS EXCLUSIVE 잠금을 걸었다. 운영 · 스테이징 모두 칸 5개가 있고
# alembic_version 이 머리(menuchoice_01)인 것을 읽기 전용으로 확인했다. 칸은 사슬의 designer_* 마이그레이션이 만든다.
