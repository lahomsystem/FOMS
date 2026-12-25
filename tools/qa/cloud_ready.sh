#!/usr/bin/env bash
# 클라우드 세션(리눅스 · root)에서 시험과 견주기를 돌릴 수 있게 한 번에 준비한다. GitHub 의 검사용 컴퓨터는 remote_run/setup.sh 를 쓴다.
#
#     bash tools/qa/cloud_ready.sh     2분쯤 걸린다. 다시 돌려도 된다. 컴퓨터가 새로 바뀌었으면 다시 돌린다
#     . /tmp/foms-env.sh               그다음부터 명령마다 앞에 붙인다. 셸에 정한 값은 다음 명령으로 넘어가지 않는다
#
# 준비하는 것: 파이썬 3.12 와 꾸러미 · 화면 빌드 · 이미 깔린 크롬을 쓰는 Playwright · 시험용 PostgreSQL · 바깥 글꼴 · 부트스트랩 파일
set -euo pipefail
cd "$(dirname "$0")/../.."
VENV=/tmp/foms-venv
PG_DATA=/tmp/foms-pg
PG_PORT=5439

UV_PROJECT_ENVIRONMENT=$VENV uv sync -q --locked --inexact --compile-bytecode
npm ci --no-audit --no-fund > /tmp/foms-npm.log 2>&1
npm run build > /tmp/foms-build.log 2>&1 || { tail -30 /tmp/foms-build.log; exit 1; }
# 새 컴퓨터에는 꾸러미 목록이 비어 있어 목록부터 받는다. 막힌 저장소가 섞여 있어도 나머지로 깔리면 된다.
{ fc-list | grep -qi nanum || { apt-get update -q || true; apt-get install -y -q fonts-nanum; }; } > /tmp/foms-fonts.log 2>&1 || echo "나눔 글꼴을 깔지 못했다. 옛 화면과 새 화면을 같은 글꼴로 그리니 견주는 데는 괜찮다"

# Playwright 가 받아 오는 크롬은 막힌 주소에 있다. 찾는 자리에 이미 깔린 크롬을 이어 준다.
"$VENV/bin/python" - "${CHROME_PATH:-/usr/bin/google-chrome}" <<'PY'
import re
import sys
from pathlib import Path

from playwright.sync_api import Error, sync_playwright

with sync_playwright() as pw:
    try:
        pw.chromium.launch().close()
    except Error as err:
        missing = re.search(r"Executable doesn't exist at (\S+)", str(err))
        if missing is None:
            raise
        place = Path(missing[1])
        place.parent.mkdir(parents=True, exist_ok=True)
        place.symlink_to(sys.argv[1])
        pw.chromium.launch().close()
PY

PG_BIN=$(ls -d /usr/lib/postgresql/*/bin | sort -V | tail -1)
if ! runuser -u postgres -- "$PG_BIN/pg_ctl" -D "$PG_DATA" status > /dev/null 2>&1; then
  if [ ! -f "$PG_DATA/PG_VERSION" ]; then
    install -d -o postgres "$PG_DATA"
    runuser -u postgres -- "$PG_BIN/initdb" -D "$PG_DATA" -U postgres --auth=trust --encoding=UTF8 --locale=C --no-sync > /tmp/foms-pg-init.log 2>&1
  fi
  runuser -u postgres -- "$PG_BIN/pg_ctl" -D "$PG_DATA" -w -l "$PG_DATA/server.log" \
    -o "-p $PG_PORT -c listen_addresses=127.0.0.1 -c unix_socket_directories= -c fsync=off" start > /dev/null
fi

# DATABASE_URL 이 없으면 앱이 5432 의 PostgreSQL 을 찾다가 켜지지 않는다. GitHub 검사와 같은 값을 준다.
cat > /tmp/foms-env.sh <<ENV
export PATH=$VENV/bin:\$PATH PYTHONUTF8=1
export DATABASE_URL=sqlite:///:memory:
export FOMS_TEST_DATABASE_URL=postgresql://postgres@127.0.0.1:$PG_PORT/postgres
export FOMS_CDN_SHELF=/tmp/foms-cdn
ENV
. /tmp/foms-env.sh
python -c "import app; print('APP_OK')" 2>&1 | tail -1
echo "준비 끝. 명령마다 앞에 '. /tmp/foms-env.sh;' 를 붙인다"

# CDN 이 막혀 있어 글꼴 · 부트스트랩을 npm 에서 받아 둔다. 견주기 도구가 여기서 내준다(다 채워 두었으면 건너뛴다).
# 맨 끝에 둔다. 여기서 실패해도 시험 준비는 끝나 있고, 꾸밈 없이 견주고 '같음'이라 하지 않게 실패로 끝낸다.
python tools/qa/cdn_shelf.py fill /tmp/foms-cdn
