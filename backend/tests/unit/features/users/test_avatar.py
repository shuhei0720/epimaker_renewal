import io

import pytest
from PIL import Image

from app.features.users.avatar import MAX_AVATAR_BYTES, InvalidAvatar, normalize_avatar


def image_bytes(fmt: str, size: tuple[int, int] = (64, 48), **save_options: object) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", size, (200, 30, 30)).save(buffer, format=fmt, **save_options)
    return buffer.getvalue()


def opened(data: bytes) -> Image.Image:
    return Image.open(io.BytesIO(data))


@pytest.mark.parametrize("fmt", ["JPEG", "PNG", "GIF", "WEBP"])
def test_4種類の画像を受け付けてWebPで返す(fmt: str) -> None:
    result = normalize_avatar(image_bytes(fmt))
    assert opened(result).format == "WEBP"


def test_長辺512pxはそのままの大きさ() -> None:
    assert opened(normalize_avatar(image_bytes("PNG", (512, 300)))).size == (512, 300)


def test_長辺513pxは512px以内に縮小する() -> None:
    assert max(opened(normalize_avatar(image_bytes("PNG", (513, 300)))).size) == 512


def test_上限ちょうどのサイズは受け付ける() -> None:
    data = image_bytes("PNG")
    padded = data + b"\0" * (MAX_AVATAR_BYTES - len(data))
    assert len(padded) == MAX_AVATAR_BYTES == 1_048_576
    assert opened(normalize_avatar(padded)).format == "WEBP"


def test_上限を1バイト超えると拒否する() -> None:
    data = image_bytes("PNG")
    with pytest.raises(InvalidAvatar):
        normalize_avatar(data + b"\0" * (MAX_AVATAR_BYTES - len(data) + 1))


@pytest.mark.parametrize(
    "data",
    [
        b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>',
        b"just some text",
        b"",
        b"GIF89a<html><script>alert(1)</script></html>",
        image_bytes("PNG")[:40],
    ],
    ids=["svg", "text", "empty", "html-disguised-as-gif", "truncated"],
)
def test_画像でないものや壊れた画像は拒否する(data: bytes) -> None:
    with pytest.raises(InvalidAvatar):
        normalize_avatar(data)


def test_BMPは受け付けない() -> None:
    with pytest.raises(InvalidAvatar):
        normalize_avatar(image_bytes("BMP"))


def test_1600万画素ちょうどの画像は受け付ける() -> None:
    buffer = io.BytesIO()
    Image.new("1", (4000, 4000)).save(buffer, format="PNG")
    assert opened(normalize_avatar(buffer.getvalue())).size == (512, 512)


def test_1600万画素を超える画像は拒否する() -> None:
    """小さなファイルでも、展開すると大量のメモリを使う画像がある。"""
    buffer = io.BytesIO()
    Image.new("1", (4000, 4001)).save(buffer, format="PNG")
    assert len(buffer.getvalue()) <= MAX_AVATAR_BYTES
    with pytest.raises(InvalidAvatar):
        normalize_avatar(buffer.getvalue())


def test_位置情報などの付帯情報は出力に残らない() -> None:
    exif = Image.Exif()
    exif[0x010E] = "secret-location-note"
    result = normalize_avatar(image_bytes("JPEG", exif=exif.tobytes()))
    assert b"secret-location-note" not in result
    assert not opened(result).getexif()


def test_アニメーションGIFは先頭の1枚になる() -> None:
    frames = [Image.new("RGB", (32, 32), color) for color in ((255, 0, 0), (0, 255, 0))]
    buffer = io.BytesIO()
    frames[0].save(buffer, format="GIF", save_all=True, append_images=frames[1:], duration=100)
    result = opened(normalize_avatar(buffer.getvalue()))
    assert getattr(result, "n_frames", 1) == 1
    red, green, _ = result.convert("RGB").getpixel((5, 5))
    assert red > 200 and green < 60
