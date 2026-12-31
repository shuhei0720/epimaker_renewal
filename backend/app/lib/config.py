"""環境変数から読む設定の唯一の定義場所。変数の一覧と説明は .env.example を参照。"""

from functools import lru_cache
from urllib.parse import urlsplit

from pydantic_settings import BaseSettings, SettingsConfigDict

# どちらも本物の鍵ではない（リポジトリで公開されている）。本番でこの値なら検査で止める
EXAMPLE_SECRET_KEY = "change-me-to-a-random-string-of-32-chars-or-more"  # noqa: S105
DEVELOPMENT_SECRET_KEY = "development-only-secret-key-do-not-use-in-production"  # noqa: S105
PUBLIC_SECRET_KEYS = (EXAMPLE_SECRET_KEY, DEVELOPMENT_SECRET_KEY)
# 本番扱いにしない環境。ここに無い値（未設定・書き間違いを含む）は、すべて本番として扱う
NON_PRODUCTION_ENVIRONMENTS = ("development", "test")
LOCAL_HOSTS = ("localhost", "127.0.0.1", "::1")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(".env", "../.env"), extra="ignore")

    # 付け忘れても安全側に倒れるよう、既定は本番。ローカルでは .env で development にする
    app_env: str = "production"
    vercel_env: str = ""
    vercel: str = ""
    app_name: str = "EpiMaker"
    app_url: str = "http://localhost:5173"
    secret_key: str = ""
    bcrypt_rounds: int = 12

    database_url: str = ""
    migration_database_url: str = ""
    auto_migrate: bool = True
    frontend_dist: str = ""

    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_security: str = "starttls"
    mail_from: str = ""
    contact_to_email: str = ""

    anthropic_api_key: str = ""
    anthropic_model: str = "claude-opus-5-6"
    ai_effort: str = "low"
    ai_daily_limit: int = 20
    ai_global_daily_limit: int = 200

    google_client_id: str = ""
    google_client_secret: str = ""
    line_client_id: str = ""
    line_client_secret: str = ""
    x_client_id: str = ""
    x_client_secret: str = ""
    x_scopes: str = "tweet.read users.read"

    initial_admin_email: str = ""

    @property
    def is_production(self) -> bool:
        if self.vercel_env in ("production", "preview"):
            return True
        return self.app_env not in NON_PRODUCTION_ENVIRONMENTS

    @property
    def on_vercel(self) -> bool:
        return bool(self.vercel)

    @property
    def app_origin(self) -> str:
        return self.app_url.rstrip("/")

    @property
    def signing_key(self) -> str:
        if self.secret_key or self.is_production:
            return self.secret_key
        return DEVELOPMENT_SECRET_KEY

    @property
    def mail_configured(self) -> bool:
        return bool(self.smtp_host and self.mail_from)


def config_problems(settings: Settings) -> list[str]:
    """本番で動かしてはいけない設定の不備を、変数名だけで返す（値は返さない）。"""
    if not settings.is_production:
        # 開発用の設定のまま、APP_URL だけを公開用のURLに変えて置かれた場合。誰でも知っている鍵で
        # 署名すると、任意の会員になりすませてしまう（APP_URL も手元のままなら、ここでは止まらない。
        # その場合は Origin の検査で利用者のログインが通らないので、公開前に気づける）
        if not _is_local_url(settings.app_url) and _is_weak_key(settings.signing_key):
            return ["SECRET_KEY"]
        return []
    problems: list[str] = []
    if not settings.database_url:
        problems.append("DATABASE_URL")
    if _is_weak_key(settings.secret_key):
        problems.append("SECRET_KEY")
    if not _is_safe_app_url(settings.app_url):
        problems.append("APP_URL")
    return problems


def config_warnings(settings: Settings) -> list[str]:
    """欠けていると一部の機能だけが止まる設定を、変数名だけで返す。"""
    warnings: list[str] = []
    if not settings.smtp_host:
        warnings.append("SMTP_HOST")
    if not settings.mail_from:
        warnings.append("MAIL_FROM")
    if not settings.contact_to_email:
        warnings.append("CONTACT_TO_EMAIL")
    if not settings.anthropic_api_key:
        warnings.append("ANTHROPIC_API_KEY")
    return warnings


def _is_weak_key(key: str) -> bool:
    return len(key) < 32 or key in PUBLIC_SECRET_KEYS


def _is_local_url(app_url: str) -> bool:
    """自分のPCの中だけで使うURLかどうか（ホスト名の完全一致で判定する）。"""
    return urlsplit(app_url).hostname in LOCAL_HOSTS


def _is_safe_app_url(app_url: str) -> bool:
    parts = urlsplit(app_url)
    return (
        parts.scheme == "https"
        and bool(parts.netloc)
        and parts.path in ("", "/")
        and not parts.query
        and not parts.fragment
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
