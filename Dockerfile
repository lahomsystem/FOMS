# Railway Railpack 우회: "Error creating build plan with Railpack" 발생 시 Dockerfile 빌드 사용
# Python 3.12 + requirements.txt + start.sh (railway.toml과 동일)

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

ENV PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_DEFAULT_TIMEOUT=120 \
    PIP_RETRIES=10 \
    PIP_NO_CACHE_DIR=1

# 시스템 의존성 (PostgreSQL 클라이언트, gevent 등)
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 \
    && rm -rf /var/lib/apt/lists/*

# 의존성 설치 — base image pip(25.x) 유지, 별도 pip self-upgrade 생략(Railway BrokenPipe 회피)
COPY requirements.txt .
RUN set -eux; \
    for attempt in 1 2 3 4 5; do \
      python -m pip install --timeout 120 --retries 10 setuptools wheel && \
      python -m pip install --timeout 120 --retries 10 -r requirements.txt && \
      exit 0; \
      echo "pip install attempt ${attempt} failed, retrying..."; \
      sleep $((attempt * 5)); \
    done; \
    exit 1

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

# start.sh 실행 (railway.toml startCommand와 동일)
# USE_RQ_WORKER=1 → rq worker, 아니면 gunicorn
CMD ["sh", "start.sh"]
