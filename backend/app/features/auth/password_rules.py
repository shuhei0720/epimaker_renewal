"""新しいパスワードが満たすべき決まり（最小文字数以外：72バイト上限と、確認欄との一致）。"""

from app.lib.errors import field_error
from app.lib.passwords import is_acceptable_length

MISMATCH = "パスワードと確認フィールドが一致していません。"
TOO_LONG = "パスワードは、72バイト以下で指定してください。"


def check_new_password(password: str, confirmation: str) -> None:
    if not is_acceptable_length(password):
        raise field_error("password", TOO_LONG)
    if password != confirmation:
        raise field_error("password", MISMATCH)
