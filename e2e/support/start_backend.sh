#!/usr/bin/env bash
# E2E 用のサーバーを起動する：フロントをビルド → DBを作り直してシード → FastAPI がAPIと画面の両方を配信。
# ポートは e2e/ports.ts で決め、playwright.config.ts が環境変数で渡す（無ければ、ここで止まる）
set -euo pipefail
: "${E2E_PORT:?}" "${MAIL_SINK_SMTP_PORT:?}" "${CLAUDE_STUB_PORT:?}"
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"

export APP_ENV=development
export APP_URL="http://127.0.0.1:${E2E_PORT}"
export DATABASE_URL="${E2E_DATABASE_URL:-postgresql+psycopg://postgres:postgres@127.0.0.1:5432/epimaker_e2e_test}"
export MIGRATION_DATABASE_URL=""
export AUTO_MIGRATE=false
export FRONTEND_DIST="$ROOT/frontend/dist"
# 鍵は指定しない（開発用の鍵が使われる。公開されている鍵を増やさないため）
export SECRET_KEY=""
export BCRYPT_ROUNDS=4
export SMTP_HOST=127.0.0.1
export SMTP_PORT="${MAIL_SINK_SMTP_PORT}"
export SMTP_SECURITY=none
export SMTP_USERNAME=""
export MAIL_FROM=noreply@example.com
export CONTACT_TO_EMAIL=owner@example.com
# 本物のキーではない。ビルド成果物に紛れ込んでいないことをテストで確かめるための目印
export ANTHROPIC_API_KEY=e2e-dummy-claude-key-do-not-ship
export ANTHROPIC_BASE_URL="http://127.0.0.1:${CLAUDE_STUB_PORT}"
export INITIAL_ADMIN_EMAIL=""
# SNSログイン：Google と LINE を設定済み、X を未設定にする（設定済みのSNSだけボタンが出ることを確かめるため）。
# 値は本物ではない。各社へは接続しない（認可画面へ移動するテストは書かない。失敗の経路は未設定の X で確かめる）
export GOOGLE_CLIENT_ID=e2e-google-client
export GOOGLE_CLIENT_SECRET=e2e-google-secret
export LINE_CLIENT_ID=e2e-line-client
export LINE_CLIENT_SECRET=e2e-line-secret
export X_CLIENT_ID=""
export X_CLIENT_SECRET=""

(cd "$ROOT/frontend" && npm run build >/dev/null)
cd "$ROOT/backend"
PYTHONPATH="$ROOT/backend" uv run python "$ROOT/e2e/support/seed.py"
# Claude の SDK は、最初の AI生成のときに読み込まれる。入れた直後（CI など）はバイトコードが無く、
# 読み込みに数秒かかって画面の待ち時間を超えるおそれがあるので、ここで一度読み込んで作っておく
uv run python -c "import anthropic"
exec uv run uvicorn main:app --host 127.0.0.1 --port "${E2E_PORT}" --log-level warning
