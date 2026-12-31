"""結合テストの環境変数。アプリを import する前に読み込むこと。"""

import os
import secrets
from datetime import UTC, datetime

from tests.support.database import test_database_url

ORIGIN = "http://testserver"
NOW = datetime(2026, 6, 1, 3, 0, 0, tzinfo=UTC)
TEST_URL = test_database_url()
os.environ.update(
    {
        "DATABASE_URL": TEST_URL,
        "MIGRATION_DATABASE_URL": "",
        "AUTO_MIGRATE": "false",
        "APP_ENV": "test",
        "VERCEL_ENV": "",
        "VERCEL": "",
        "APP_URL": "http://testserver",
        "SECRET_KEY": secrets.token_urlsafe(48),  # 実行のたびに作る（固定の鍵を置かない）
        "BCRYPT_ROUNDS": "4",
        "FRONTEND_DIST": "",
        "SMTP_HOST": "smtp.test.invalid",
        "MAIL_FROM": "noreply@epimaker.test",
        "CONTACT_TO_EMAIL": "admin-inbox@epimaker.test",
        "ANTHROPIC_API_KEY": "test-anthropic-key",
        "ANTHROPIC_MODEL": "claude-opus-5-6",
        "AI_DAILY_LIMIT": "20",
        "AI_GLOBAL_DAILY_LIMIT": "200",
        "INITIAL_ADMIN_EMAIL": "",
        "GOOGLE_CLIENT_ID": "google-client",
        "GOOGLE_CLIENT_SECRET": "google-secret",
        "LINE_CLIENT_ID": "line-client",
        "LINE_CLIENT_SECRET": "line-secret",
        "X_CLIENT_ID": "x-client",
        "X_CLIENT_SECRET": "x-secret",
    }
)
