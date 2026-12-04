#!/usr/bin/env bash
# scripts/clean-checkout.sh: do what a grader does, on a fresh clone of one commit.
# From the repository root: scripts/clean-checkout.sh
# Ports taken? BACKEND_PORT=18000 FRONTEND_PORT=18080 scripts/clean-checkout.sh
# To clone GitHub instead of this folder: CLONE_FROM=origin scripts/clean-checkout.sh
set -euo pipefail

if [ -n "$(git status --porcelain)" ]; then
  echo "FAIL: uncommitted changes. The grader cannot see them; commit first."
  git status --short
  exit 1
fi
sha="$(git rev-parse HEAD)"
echo "Testing commit $sha"
if [ "$sha" != "$(git rev-parse '@{u}' 2>/dev/null || true)" ]; then
  echo "WARNING: HEAD is not on GitHub yet (unpushed, or no upstream). Push it."
fi

source="$(git rev-parse --show-toplevel)"
if [ "${CLONE_FROM:-}" = "origin" ]; then
  source="$(git remote get-url origin)" # what the grader clones
fi
work="$(mktemp -d)"
project="clean-checkout-$$" # its own project name: own containers, own volume
export BACKEND_PORT="${BACKEND_PORT:-8000}" FRONTEND_PORT="${FRONTEND_PORT:-8080}"

trap 'rm -rf "$work"' EXIT

git clone --quiet "$source" "$work" # committed files only: no .env, no .venv
cd "$work"
git checkout --quiet --detach "$sha" || {
  echo "FAIL: $sha is not in $source. Push it first."
  exit 1
}
if [ -e .env ]; then
  echo "FAIL: .env is committed. Rotate every key in it, then remove it."
  exit 1
fi
cp .env.example .env # the settings a grader starts from: no keys, the fake model

cleanup() {
  status=$? # the script's exit status, saved before anything else runs
  if [ "$status" -ne 0 ]; then
    echo "FAILED (exit $status). Last log lines from each service:"
    docker compose -p "$project" --project-directory "$work" logs --tail 80 || true
  fi
  docker compose -p "$project" --project-directory "$work" down -v --rmi local
  rm -rf "$work"
}
trap cleanup EXIT # from here on, also remove the containers, volume and images

docker compose -p "$project" up --build --wait --wait-timeout 180
check() { curl --fail --silent --show-error --output /dev/null "$@"; }
check "http://localhost:$BACKEND_PORT/health"
check "http://localhost:$FRONTEND_PORT/health"
# Ask AI through nginx needs an account: sign one up, keep its cookie, then ask.
check --cookie-jar "$work/cookies.txt" \
  --json '{"username": "grader", "password": "grader-password"}' \
  "http://localhost:$FRONTEND_PORT/api/auth/register"
check --cookie "$work/cookies.txt" \
  --json '{"description": "rainy night, a bit sad"}' \
  "http://localhost:$FRONTEND_PORT/api/presets/suggest"
if curl --silent --output /dev/null http://localhost:8001/health; then
  echo "FAIL: something answers on localhost:8001; the AI service must not be published."
  exit 1
fi

# The whole flow in a real browser, through nginx, the backend and the AI service.
(cd frontend && uv sync --locked --quiet && uv run playwright install chromium &&
  uv run pytest e2e --base-url "http://localhost:$FRONTEND_PORT")

# Stop the stack before the test suites, so they have the computer to themselves.
docker compose -p "$project" down -v --rmi local

for service in backend ai-service; do
  (cd "$service" && uv sync --locked --quiet && uv run pytest)
done
(cd frontend && npm ci --silent && npm run --silent lint && npm run --silent build &&
  uv run pytest)
echo "Clean checkout OK: $sha"
