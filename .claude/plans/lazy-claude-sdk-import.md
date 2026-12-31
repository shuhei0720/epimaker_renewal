# プラン: Claude の SDK を、使うときまで読み込まない（休止からの起動を短くする）

状態: 実施済み | 元資料: docs/requirements/epimaker-renewal.md（NFR：無料枠での運用）、.claude/plans/epimaker-renewal.md

## 1. 概要

サーバーの起動時に Claude の SDK（`anthropic`）を読み込むのをやめ、AI生成を実際に使うときに読み込む。
AI生成の動き（送る内容・応答・エラーの扱い・ログ）は変えない。

## 2. 背景

- 本番（Vercel の無料枠）では、しばらくアクセスが無いとサーバーが休止し、次の最初のアクセスで起動し直す
- 本番で計測すると、25分あけたあとの最初の表示に約8秒かかった（画面の枠は0.8秒で届き、残りは API の起動待ち）
- 手元で起動時の読み込み時間を測ると（`python -X importtime -c "import main"`）、全体の約2.0秒のうち約1.15秒が `anthropic` の読み込みだった
- `anthropic` を使うのは AI生成（`POST /api/ai/episode`）だけ。ほかのすべてのアクセスが、使わない読み込みを待っている

## 3. 詳細設計

- `backend/app/features/ai/claude_client.py`
  - ファイルの先頭の `import anthropic` をやめ、`ClaudeEpisodeGenerator.__init__` の中で読み込む
  - `generate` が捕まえる例外の型（`anthropic.AnthropicError`）は、`__init__` で読み込んだものを持っておいて使う
  - `GenerationFailed`・`EpisodeGenerator`・定数は、SDK なしで import できるままにする（router・service・テストが使う）
- `ClaudeEpisodeGenerator` を作るのは `ai/dependencies.py` の `get_episode_generator`（APIキーがあるときだけ、AI生成のリクエストごと）。読み込みは、起動後の最初の AI生成で1回だけ起きる（2回目からは読み込み済み）
- 起動後の最初の AI生成が、読み込みの分だけ遅くなる（手元で約1秒。バイトコードが無い環境では2〜3秒）。AI生成はもともと数秒〜数十秒かかる操作なので、許容する
  - この約1秒は、認証で使ったDB接続を持ったまま過ぎる（読み込みは依存の解決中に起きる）。サーバーの起動ごとに1回だけなので、許容する
- SDK を読み込めない場合（配備物に入っていないなど）の出方が変わる。これまでは起動に失敗して全 API が止まった。今後は起動し、AI生成だけが 500 になる（回数は消費しない）

## 4. テスト影響範囲

- E2E：`e2e/support/start_backend.sh` で、サーバーを起動する前に SDK を一度読み込んでおく（バイトコードを作る）。CI は入れた直後でバイトコードが無く、最初の AI生成が画面の待ち時間（7秒）を超えるおそれがあるため。アプリが SDK を読み込む時機（最初の AI生成）は、E2E でも変わらない
- 既存のテストは変えない。`tests/integration/test_ai.py` は本物の `ClaudeEpisodeGenerator` を偽のサーバーに向けており、送る内容とエラーの扱いが変わらないことを確かめている

## 5. 新規テストケース

単体（pytest）`backend/tests/unit/features/ai/test_claude_client.py`（別のプロセスで確かめる。同じプロセスでは、ほかのテストが先に SDK を読み込んでいると確かめられないため。実行する人の環境変数や `.env` に左右されないよう、空のディレクトリで、必要な環境変数だけを渡して動かす）
- アプリ（`main`）を読み込んだだけでは、Claude の SDK を読み込まない
- 生成器（`ClaudeEpisodeGenerator`）を作ると、Claude の SDK を読み込む（上のテストが、名前の間違いなどで空振りしていないことの確認を兼ねる）

## 6. 実装順

1. テストを書き、1件目が落ちることを確かめる（Red）
2. `claude_client.py` を直す（Green）
3. 手元で起動時の読み込み時間を測り直す（結果：全体が約2.0秒 → 約0.8秒。`anthropic` の読み込みは起動時には起きなくなった）

4. 本番で、しばらくアクセスが無い状態からの最初の応答時間を測る（結果：約26分あけたあとの `GET /api/auth/providers` が約2.8秒。変更前は、25分あけたあとの同じ API が約6.3秒だった。どちらも1回ずつの計測で、変更前はブラウザ、変更後は curl で測っている）

## 7. コミット前テスト実行

- `cd backend && uv run ruff check . && uv run ruff format --check . && uv run pytest`
- `cd e2e && npm test`（AI生成の画面の流れを含む）

## 8. スコープ外

- ほかのライブラリの読み込み（SQLAlchemy など）：どのアクセスでも使う
- サーバーを休止させない仕組み（定期的なアクセスなど）：無料枠の使い方と運用に関わるため、別の判断にする
- データベース（Neon）の休止からの復帰時間
