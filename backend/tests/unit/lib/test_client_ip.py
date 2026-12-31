from app.lib.client_ip import resolve_client_ip


def test_Vercel上では転送ヘッダーの先頭を使う() -> None:
    ip = resolve_client_ip(on_vercel=True, forwarded_for="203.0.113.9, 10.0.0.1", peer="10.0.0.2")
    assert ip == "203.0.113.9"


def test_Vercel上でもヘッダーが無ければ接続元を使う() -> None:
    assert resolve_client_ip(on_vercel=True, forwarded_for=None, peer="10.0.0.2") == "10.0.0.2"


def test_Vercel以外ではヘッダーを信頼しない() -> None:
    ip = resolve_client_ip(on_vercel=False, forwarded_for="203.0.113.9", peer="198.51.100.7")
    assert ip == "198.51.100.7"


def test_接続元が分からなければ固定値にする() -> None:
    assert resolve_client_ip(on_vercel=False, forwarded_for=None, peer=None) == "unknown"
