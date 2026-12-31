from app.features.ai.prompt import SYSTEM_PROMPT, build_prompt
from app.features.ai.schemas import AiEpisodeInput

FULL = {
    "when_text": "去年の夏休みに",
    "where_text": "地元の商店街で",
    "who_text": "同級生の田中くんが",
    "what_text": "巨大なスイカを",
    "do_text": "転がしてしまった",
    "why_text": "袋が破れたから",
    "how_text": "坂道をどこまでも",
}


def test_入力した7項目がすべて指示文に入る() -> None:
    prompt = build_prompt(AiEpisodeInput(**FULL))
    for value in FULL.values():
        assert value in prompt


def test_項目は旧サイトと同じ順番と区切りで並ぶ() -> None:
    prompt = build_prompt(AiEpisodeInput(**FULL))
    expected = (
        "去年の夏休みに地元の商店街で同級生の田中くんが巨大なスイカを転がしてしまった。"
        "袋が破れたから。坂道をどこまでも。"
    )
    assert expected in prompt


def test_空の項目は省かれ余分な句点を残さない() -> None:
    prompt = build_prompt(AiEpisodeInput(when_text="昨日", do_text="転んだ"))
    assert "昨日転んだ。" in prompt
    assert "。。" not in prompt
    assert "None" not in prompt


def test_全項目が空でも指示文が成立する() -> None:
    prompt = build_prompt(AiEpisodeInput())
    assert "None" not in prompt
    assert prompt.strip()


def test_条件として300文字以内と本文のみを指示する() -> None:
    instructions = SYSTEM_PROMPT + build_prompt(AiEpisodeInput(**FULL))
    assert "300文字以内" in instructions
    assert "本文のみ" in instructions
    assert "フリ" in instructions and "オチ" in instructions


def test_面白ポイントは指示文に使わない() -> None:
    assert "point" not in AiEpisodeInput.model_fields
