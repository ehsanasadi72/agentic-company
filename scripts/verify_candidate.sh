#!/usr/bin/env bash
# Disposable local acceptance runner. Does not authorize production or release.
set -Eeuo pipefail
cd "$(dirname "$0")/.."

MODE="--unit"
if [[ $# -gt 0 ]]; then MODE="$1"; fi
if [[ "$MODE" != "--unit" && "$MODE" != "--compose" ]]; then
  echo "Usage: bash scripts/verify_candidate.sh [--unit|--compose]" >&2
  exit 2
fi
check() {
  command -v "$1" >/dev/null 2>&1 || {
    echo "Missing prerequisite: $1 (not automatically installed)" >&2
    exit 2
  }
}
check python
check npm
python - <<'PY'
import sys
assert sys.version_info >= (3, 12), "Python 3.12+ is required"
PY

echo "[1/4] Backend contracts"
(cd apps/api && PYTHONPATH=. python -m pytest -q tests)
echo "[2/4] Sandbox contract tests (Docker subprocess is mocked)"
python -m pytest -q scripts/tests
if [[ ! -d apps/web/node_modules ]]; then
  echo "Missing frontend modules: run 'cd apps/web && npm ci' first." >&2
  exit 2
fi
echo "[3/4] Web behavior tests"
(cd apps/web && npm test)
echo "[4/4] TypeScript/Vite build"
(cd apps/web && npm run build)
if [[ "$MODE" == "--unit" ]]; then
  echo "API, script and web test commands plus build completed. Review pytest skip totals; unexecuted checks are not PASS evidence. Docker, model provider and production remain untested."
  exit 0
fi

check docker
docker compose version >/dev/null
check git
mkdir -p artifacts
export COMPOSE_PROJECT_NAME="agentic-company-verify-$$"
TEST_SECRETS="$(mktemp -d -t agentic-company-verify-secrets-XXXXXXXX)"
export AGENTIC_COMPANY_GIT_SECRETS_PATH="$TEST_SECRETS"
# Guarantee no paid-model calls or private Git profiles during verification.
export AGENTIC_COMPANY_PLANNER_API_KEY="" AGENTIC_COMPANY_PLANNER_MODEL=""
export AGENTIC_COMPANY_COLLAB_API_KEY="" AGENTIC_COMPANY_COLLAB_MODEL=""
export AGENTIC_COMPANY_PATCH_API_KEY="" AGENTIC_COMPANY_PATCH_MODEL=""
cleanup() {
  docker compose down --volumes --remove-orphans >/dev/null 2>&1 || true
  rmdir "$TEST_SECRETS" 2>/dev/null || true
}
trap cleanup EXIT
echo "[5/10] Isolated Compose configuration"
docker compose config --quiet
echo "[6/10] Start disposable local services"
docker compose up --build -d
echo "[7/10] Workspace + PostgreSQL API restart"
python scripts/smoke_stack.py create
docker compose restart api
python scripts/smoke_stack.py verify
echo "[8/10] Public Git, patch no-key, independent static QA"
python scripts/smoke_worker_public.py
python scripts/smoke_patch_pipeline.py
python scripts/smoke_qa_static.py
echo "[9/10] LangGraph checkpoint + planner/adviser no-key"
docker compose exec -T api python -m agentic_company.mission_smoke
python scripts/smoke_mission_queue.py
python scripts/smoke_collaboration.py
echo "[10/10] Mission Task DAG coordination"
python scripts/smoke_mission_tasks.py
echo "Disposable local Compose smoke PASS. No real model-key, functional release or public production test was performed."
