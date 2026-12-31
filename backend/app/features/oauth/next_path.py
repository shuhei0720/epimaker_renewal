"""SNSログイン後の行き先（AUTH-08）。サイト内のパスだけを受け付ける。

SNSから戻ったあとは、ブラウザがこの値のページを直接開く（画面側の検証を通らない）。
外部サイトへ飛ばされないための検証は、ここが最後になる。
判定は画面側の `frontend/src/lib/safeNext.ts` とそろえている。片方を変えたら、もう片方も変えること。
"""

import re

HOME_PATH = "/episode"
# 行き先は署名付きの Cookie に入れて持ち回る。Cookie は 4KB までなので、長さを絞る。
# ASCII 以外の文字は Cookie の中でふくらむ（UTF-8 で2バイトの文字が6バイトになるのが最悪で、3倍）。
# 512バイトなら、最悪でも Cookie 全体で約2.6KB に収まる
MAX_BYTES = 512
# ログイン済みでは開けない画面。行き先にすると、ログインした直後にまた別の画面へ移されてしまう
GUEST_ONLY_PAGES = ("/login", "/register", "/forgot-password", "/reset-password")


def _is_unsafe_character(character: str) -> bool:
    """バックスラッシュと制御文字（改行・タブ・DEL など）。

    DEL は1バイトなのに Cookie の中で6バイトにふくらむので、上の長さの見積もりからも外れる。
    """
    code = ord(character)
    return character == "\\" or code < 0x20 or code == 0x7F


def _is_page_path(path: str) -> bool:
    """画面のパスとして受け付けるか。"""
    # 「%」つきの書き方（%2e・%61 など）は、ブラウザやサーバーが別のパスに読み替えうる。
    # このサイトの画面のパスには使っていないので、まとめて受け付けない（クエリの「%」は構わない）
    if "%" in path:
        return False
    # 「.」「..」の区切りは、ブラウザが取り除いて別のパスにする
    if any(segment in (".", "..") for segment in path.split("/")):
        return False
    # API は画面ではない。行き先にすると、別のSNSの認可を続けて始めさせたり、
    # JSON を見せたりできてしまう
    lowered = path.lower()
    return lowered != "/api" and not lowered.startswith("/api/")


def safe_next_path(value: str | None) -> str:
    if not value or not value.startswith("/") or len(value.encode()) > MAX_BYTES:
        return HOME_PATH
    # 「//host」や「/\\host」は、ブラウザが別サイトとして解釈しうる。制御文字も受け付けない
    if value[1:2] == "/" or any(_is_unsafe_character(character) for character in value):
        return HOME_PATH
    path = re.split(r"[?#]", value, maxsplit=1)[0]
    if not _is_page_path(path):
        return HOME_PATH
    if any(path == page or path.startswith(f"{page}/") for page in GUEST_ONLY_PAGES):
        return HOME_PATH
    return value
