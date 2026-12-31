"""アップロードされたプロフィール画像の読み取り。"""

from fastapi import UploadFile

from app.features.users.avatar import MAX_AVATAR_BYTES


def read_avatar_upload(upload: UploadFile | None) -> bytes | None:
    """上限を1バイトだけ超えて読み、超過は検証側で拒否させる（巨大な入力を読み切らない）。"""
    if upload is None or not upload.filename:
        return None
    return upload.file.read(MAX_AVATAR_BYTES + 1)
