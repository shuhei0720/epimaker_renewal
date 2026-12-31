"""SNSログイン後の行き先（AUTH-08）。サイト内のパスだけを受け付ける。

SNSから戻ったあとは、ブラウザがこの値のページを直接開く（画面側の検証を通らない）。
外部サイトへ飛ばされないための検証は、ここが最後になる。
判定は画面側の `frontend/src/lib/safeNext.ts` とそろえている。片方を変えたら、もう片方も変えること。
"""

import re

HOME_PATH = "/episode"
# 行き先は署名付きの Cookie に入れて持ち回る。Cookie は 4KB までなので、長さを絞る
# （日本語などは Cookie の中で1文字が最大6バイトにふくらむ。512バイトなら最悪でも収まる）
MAX_BYTES = 512
# ログイン済みでは開けない画面。行き先にすると、ログインした直後にまた別の画面へ移されてしまう
GUEST_ONLY_PAGES = ("/login", "/register", "/forgot-password", "/reset-password")


def _is_unsafe_character(character: str) -> bool:
    """バックスラッシュと制御文字（改行・タブなど）。"""
    return character == "\\" or ord(character) < 0x20


def safe_next_path(value: str | None) -> str:
    if not value or not value.startswith("/") or len(value.encode()) > MAX_BYTES:
        return HOME_PATH
    # 「//host」や「/\\host」は、ブラウザが別サイトとして解釈しうる。制御文字も受け付けない
    if value[1:2] == "/" or any(_is_unsafe_character(character) for character in value):
        return HOME_PATH
    path = re.split(r"[?#]", value, maxsplit=1)[0]
    if any(path == page or path.startswith(f"{page}/") for page in GUEST_ONLY_PAGES):
        return HOME_PATH
    return value
