"""認証の入力と応答の形。"""

from typing import Annotated

from pydantic import BaseModel, Field

from app.features.users.schemas import AccountOut, Email, EmailField, NameField

PasswordField = Annotated[str, Field(title="パスワード", min_length=8)]


class RegisterInput(BaseModel):
    name: NameField
    email: EmailField
    password: PasswordField
    password_confirmation: Annotated[str, Field(title="パスワード（再入力）")] = ""


class LoginInput(BaseModel):
    email: Annotated[Email, Field(title="メールアドレス", min_length=1)]
    password: Annotated[str, Field(title="パスワード", min_length=1)]
    remember: bool = False


class VerifyEmailInput(BaseModel):
    token: Annotated[str, Field(title="確認用トークン", min_length=1)]


class ForgotPasswordInput(BaseModel):
    email: EmailField


class ResetPasswordInput(BaseModel):
    token: Annotated[str, Field(title="リセット用トークン", min_length=1)]
    email: EmailField
    password: PasswordField
    password_confirmation: Annotated[str, Field(title="パスワード（再入力）")] = ""


class UpdatePasswordInput(BaseModel):
    current_password: Annotated[str, Field(title="現在のパスワード", min_length=1)]
    password: Annotated[str, Field(title="新しいパスワード", min_length=8)]
    password_confirmation: Annotated[str, Field(title="パスワード（再入力）")] = ""


class SessionOut(BaseModel):
    user: AccountOut | None


class RegisterOut(BaseModel):
    user: AccountOut
    mail_sent: bool


class MessageOut(BaseModel):
    message: str


class ResendOut(BaseModel):
    message: str
    # 別のタブなどで確認が済んでいた場合は true（画面はログイン状態を読み直して先へ進む）
    already_verified: bool
