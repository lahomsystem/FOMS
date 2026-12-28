# Railway Railpack 우회: "Error creating build plan with Railpack" 발생 시 Dockerfile 빌드 사용
# Python 3.12 + uv.lock + start.sh (Railway 서비스 설정과 동일)

# 화면 코드(frontend/)를 먼저 빌드한다. 여기서 실패하면 이미지가 만들어지지 않아 옛 서버가 계속 일한다.
FROM node:24-slim AS web
WORKDIR /web
COPY package.json package-lock.json .npmrc ./
RUN npm ci
COPY tsconfig.json vite.config.mjs ./
COPY frontend ./frontend
RUN npm run build

FROM python:3.12-slim

WORKDIR /app

# 시스템 의존성 (PostgreSQL 클라이언트, gevent 등)
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 \
    && rm -rf /var/lib/apt/lists/*

# 패키지는 uv.lock 에 적힌 판 그대로 깐다. 가상환경을 따로 만들지 않고 이미지의 파이썬에 깔아,
# `railway ssh -- python …` 도 서버와 같은 파이썬을 쓴다.
COPY --from=ghcr.io/astral-sh/uv:0.11.29 /uv /usr/local/bin/uv
ENV UV_PROJECT_ENVIRONMENT=/usr/local \
    UV_PYTHON_DOWNLOADS=never \
    UV_COMPILE_BYTECODE=1 \
    UV_NO_CACHE=1 \
    UV_HTTP_TIMEOUT=120 \
    UV_HTTP_RETRIES=10
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --inexact

# CUTOVER-MODE-01: in-image compatibility 정본을 explicit COPY (docs/ excluded 파일에
# 의존하지 않도록 tracked foms/build_compatibility.json 을 명시적으로 이미지에 넣는다).
# 아래 COPY . . 도 포함하지만, .dockerignore 회귀에도 이 파일은 항상 존재하게 보장한다.
COPY foms/build_compatibility.json /app/foms/build_compatibility.json

# WRITE-GUARD-01/AUTH-01/CUTOVER/OPS-APPROVAL: 런타임 로드 매니페스트 4종 explicit COPY.
# .dockerignore 의 docs/ 제외에 negation 예외가 있어 컨텍스트에 포함되며, 이 COPY 는
# 파일 누락 시 빌드를 실패시키는 존재 assert 역할을 겸한다(부팅 후 FileNotFoundError 방지).
COPY docs/harness/foms_write_guard_manifest.json /app/docs/harness/foms_write_guard_manifest.json
COPY docs/harness/foms_order_mutation_policy_manifest.json /app/docs/harness/foms_order_mutation_policy_manifest.json
COPY docs/harness/foms_feature_cutover_modes.json /app/docs/harness/foms_feature_cutover_modes.json
COPY docs/harness/foms_ops_approval_operations.json /app/docs/harness/foms_ops_approval_operations.json

# 앱 코드 복사
COPY . .
COPY --from=web /web/static/dist ./static/dist

# start.sh 실행 (Railway 서비스 설정 startCommand와 동일)
# USE_RQ_WORKER=1 → rq worker, 아니면 gunicorn
CMD ["sh", "start.sh"]
