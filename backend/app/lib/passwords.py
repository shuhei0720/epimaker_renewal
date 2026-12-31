"""パスワードのハッシュ化と照合（bcrypt。旧サイトの $2y$ 形式も照合できる）。"""

import bcrypt

MAX_PASSWORD_BYTES = 72


def is_acceptable_length(password: str) -> bool:
    return len(password.encode("utf-8")) <= MAX_PASSWORD_BYTES


def hash_password(password: str, *, rounds: int) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds)).decode("ascii")


def verify_password(password: str, password_hash: str | None) -> bool:
    if password_hash is None or not is_acceptable_length(password):
        return False
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("ascii"))
    except ValueError:
        return False
