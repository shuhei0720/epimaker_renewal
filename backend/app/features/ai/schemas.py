"""AI生成の入力と応答の形。"""

from pydantic import BaseModel

from app.lib.text import optional_text


class AiEpisodeInput(BaseModel):
    """5W1H1D の7項目（面白ポイントは指示に使わない）。"""

    when_text: optional_text("いつ？", max_length=200) = None
    where_text: optional_text("どこで？", max_length=200) = None
    who_text: optional_text("だれが？", max_length=200) = None
    what_text: optional_text("なにを？", max_length=200) = None
    do_text: optional_text("どうした？", max_length=200) = None
    why_text: optional_text("なぜ？", max_length=200) = None
    how_text: optional_text("どのように？", max_length=200) = None


class AiEpisodeOut(BaseModel):
    body: str
