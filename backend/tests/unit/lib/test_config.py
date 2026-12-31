from app.lib.config import (
    DEVELOPMENT_SECRET_KEY,
    EXAMPLE_SECRET_KEY,
    Settings,
    config_problems,
)

GOOD = {
    "vercel_env": "production",
    "database_url": "postgresql://u@h/db",
    "secret_key": "k" * 32,
    "app_url": "https://epimaker.example",
}


def make(**overrides: object) -> Settings:
    return Settings(_env_file=None, **{**GOOD, **overrides})


def test_本番で必須の設定がそろっていれば不備なし() -> None:
    assert config_problems(make()) == []


def test_本番でSECRET_KEYが未設定なら不備に挙がる() -> None:
    assert config_problems(make(secret_key="")) == ["SECRET_KEY"]


def test_本番でSECRET_KEYが31文字なら不備に挙がる() -> None:
    assert config_problems(make(secret_key="k" * 31)) == ["SECRET_KEY"]


def test_本番でSECRET_KEYが例示値のままなら不備に挙がる() -> None:
    assert config_problems(make(secret_key=EXAMPLE_SECRET_KEY)) == ["SECRET_KEY"]


def test_本番でAPP_URLがhttpなら不備に挙がる() -> None:
    assert config_problems(make(app_url="http://epimaker.example")) == ["APP_URL"]


def test_本番でAPP_URLがパスつきなら不備に挙がる() -> None:
    assert config_problems(make(app_url="https://epimaker.example/app")) == ["APP_URL"]


def test_本番でAPP_URLが未設定なら不備に挙がる() -> None:
    assert config_problems(make(app_url="")) == ["APP_URL"]


def test_本番でDATABASE_URLが未設定なら不備に挙がる() -> None:
    assert config_problems(make(database_url="")) == ["DATABASE_URL"]


def test_プレビュー環境も本番として検証する() -> None:
    assert config_problems(make(vercel_env="preview", secret_key="")) == ["SECRET_KEY"]


def test_APP_ENVがproductionなら本番として検証する() -> None:
    assert config_problems(make(vercel_env="", app_env="production", secret_key="")) == [
        "SECRET_KEY"
    ]


def test_本番でSECRET_KEYが開発用の鍵なら不備に挙がる() -> None:
    assert config_problems(make(secret_key=DEVELOPMENT_SECRET_KEY)) == ["SECRET_KEY"]


def test_開発環境では不備にしない() -> None:
    settings = make(
        vercel_env="", app_env="development", secret_key="", app_url="http://localhost:5173"
    )
    assert config_problems(settings) == []


def test_環境を指定しなければ本番として扱う() -> None:
    """APP_ENV の付け忘れで、開発用の鍵のまま公開されないようにする。"""
    assert Settings.model_fields["app_env"].default == "production"
    assert make(vercel_env="", app_env="").is_production is True
    assert make(vercel_env="", app_env="staging").is_production is True


def test_開発とテストを明示したときだけ本番扱いにしない() -> None:
    assert make(vercel_env="", app_env="development").is_production is False
    assert make(vercel_env="", app_env="test").is_production is False
    assert make(vercel_env="production", app_env="development").is_production is True


def test_開発用の鍵は本番では使われない() -> None:
    assert make(vercel_env="", app_env="development", secret_key="").signing_key == (
        DEVELOPMENT_SECRET_KEY
    )
    assert make(vercel_env="", app_env="", secret_key="").signing_key == ""


def test_APP_URLの末尾のスラッシュは取り除かれる() -> None:
    assert make(app_url="https://epimaker.example/").app_origin == "https://epimaker.example"


def test_本番かどうかでCookieのSecureが決まる() -> None:
    assert make().is_production is True
    assert make(vercel_env="", app_env="development").is_production is False
