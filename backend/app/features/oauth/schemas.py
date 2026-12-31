"""SNSログインの API が返す形。"""

from pydantic import BaseModel


class ProvidersOut(BaseModel):
    providers: list[str]
