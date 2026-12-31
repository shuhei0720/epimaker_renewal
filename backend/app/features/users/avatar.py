"""プロフィール画像の検証と作り直し。受け取ったバイト列はそのまま保存しない。"""

import io

from PIL import Image, ImageOps, UnidentifiedImageError

MAX_AVATAR_BYTES = 1_048_576
# 小さなファイルでも展開すると巨大になる画像があるので、画素数でも上限を設ける
MAX_PIXELS = 16_000_000
MAX_SIDE = 512
ALLOWED_FORMATS = ("JPEG", "PNG", "GIF", "WEBP")


class InvalidAvatar(Exception):
    """画像として受け付けられない。"""


def normalize_avatar(data: bytes) -> bytes:
    """JPEG・PNG・GIF・WebP の実画像だけを受け付け、最大512pxの WebP に作り直す。

    作り直すことで、画像を装ったスクリプトや付帯情報（位置情報など）を取り除く。
    """
    if not data or len(data) > MAX_AVATAR_BYTES:
        raise InvalidAvatar
    try:
        with Image.open(io.BytesIO(data), formats=ALLOWED_FORMATS) as image:
            width, height = image.size
            if width * height > MAX_PIXELS:
                raise InvalidAvatar
            image.seek(0)
            image.load()
            upright = ImageOps.exif_transpose(image)
            has_alpha = upright.mode in ("RGBA", "LA", "PA") or "transparency" in upright.info
            clean = upright.convert("RGBA" if has_alpha else "RGB")
    except InvalidAvatar:
        raise
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError, EOFError) as error:
        raise InvalidAvatar from error
    except Image.DecompressionBombError as error:
        raise InvalidAvatar from error
    clean.thumbnail((MAX_SIDE, MAX_SIDE))
    output = io.BytesIO()
    clean.save(output, format="WEBP", quality=85)
    return output.getvalue()
