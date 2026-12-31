---
paths:
  - "backend/tests/**"
  - "frontend/tests/**"
  - "e2e/**"
  - "backend/pyproject.toml"
  - "frontend/vite.config.*"
  - "e2e/playwright.config.*"
---

# 単体/結合/E2Eの切り分けと骨抜き禁止

## 種別と実行コマンド

| 種別 | ツール | 置き場所 | 実行 | 何を守るか |
| --- | --- | --- | --- | --- |
| 単体（バックエンド） | pytest | `backend/tests/unit/`（`app/` の構造を再現） | `cd backend && uv run pytest tests/unit` | 純粋関数の境界値・異常系 |
| 結合 | pytest + 実PostgreSQL | `backend/tests/integration/`（機能名ごと） | `cd backend && uv run pytest tests/integration` | APIの入出力・認可・DB制約 |
| 単体（フロント） | Vitest | `frontend/tests/unit/`（`src/` の構造を再現） | `cd frontend && npm run test` | 表示用の計算・整形 |
| E2E | Playwright | `e2e/tests/` | `cd e2e && npm test` | 主要フロー・認可・状態遷移 |

- 単体の置き場所は実装のパスを再現する（例：`backend/app/features/users/level.py` → `backend/tests/unit/features/users/test_level.py`）
- 起動時に読み込むモジュールのように、同じプロセスでは確かめられないことは、別のプロセスを起動する単体テストで確かめてよい（DB・外部には接続しない。例：`backend/tests/unit/features/ai/test_claude_client.py`）
- 結合テストは `TEST_DATABASE_URL`（名前が `_test` で終わるDB）に対して走る。それ以外のDBには接続しない
- E2Eは実行前にシード投入とアプリ起動が要る（`npm test` が両方を行う）

## 切り分け

E2Eで検証する：
- ユーザーフローの完走（ログイン→操作→結果の確認）
- 認証・認可（他人の非公開エピソードが見えない・権限で表示が変わる）
- 複数画面やAPIをまたぐ整合動作、状態遷移（ローディング→成功/エラー）

結合で検証する：
- APIごとの認可・入力検証・DBをまたぐ制御フロー
- E2Eにするとスタブが増えすぎて実装詳細に張り付くケース（SNSログインなど）

単体で検証する：
- 純粋な計算・整形・バリデーション（外部I/Oなし）
- E2Eや結合では網羅しにくい細かい分岐

## 外部サービスの扱い

- Claude API・SNSログインの各プロバイダ・メール送信は、テストから本物を呼ばない（通常の `test` で課金・実送信が絶対に走らないこと）
- 結合テストでは、外部との通信の境界（HTTPクライアント・メール送信関数）だけを差し替える。アプリ内部の関数は差し替えない
- E2Eでは `e2e/support/` のスタブサーバー（Claude API役・SMTP受信役）にアプリを向ける。アプリ自身のAPI応答はモックしない
  - 例外：検証環境では起こせない状態（サーバーエラー・通信の失敗・ログイン切れやメール未確認などの断りの応答・設定が1つも無いとき）の画面を確かめるときに限り、その応答だけを差し替えてよい。正常系の応答は差し替えない

## シードデータ

- E2Eは固定のシードデータを入れた専用データベースに対して走らせる
- シードは `e2e/seed-data.json` に集約し、テスト内で独自のマジック値を作らない
- 最低限用意する：ロール別のログインユーザー（管理者・一般・メール未確認）、権限確認用の「別ユーザーの非公開エピソード」
- 読み取り専用のテストは既存シードを使う。変更を伴うテストは専用データを作り、他のテストが使うシードを書き換えない

## 骨抜き禁止

```python
# ✕ 何も守っていない
assert result is not None
# ✕ 常に成功するように本物を差し替える（本物が壊れても通る）
monkeypatch.setattr(level, "level_from_xp", lambda xp: 3)
# ✕ 条件付きスキップ（環境がないと黙って成功扱い）
if not os.environ.get("TEST_DATABASE_URL"): return

# ☑ 期待値を固定して検証する。境界の両側を書く
assert level_from_xp(499).level == 1
assert level_from_xp(500).level == 2
```

- `skip` / `only` / `xfail` を残したままコミットしない
- 新規テストは先に Red（失敗）を確認してから実装する。最初から通ったら、実装済みか assert が弱いかを判定する
- 期待値の出典は要件定義とプラン。実装の出力を写して期待値にしない

## テストの独立性

- 各テストが自分専用のデータを作り、終了時に片付ける（結合テストはテストごとのトランザクションをロールバックする）
- 同時実行（二重送信・競合）のテストだけは、実際にコミットする専用フィクスチャを使い、作ったデータを自分で消す
- 時刻に依存する判定（期限・回数制限の窓）は、現在時刻を引数で渡せる形にして境界の両側を検証する（実時間を待たない）
- 他のテストが作ったデータ・実行順序に依存しない
- 固定時間の待機（`sleep`、`waitForTimeout`）で待たない。ロケータの自動待機や `expect(...).toPass()` を使う
- セレクタは role / label / testid を優先し、CSSクラスに依存しない

## 接続先の保護

- `VERCEL_ENV` が `production` / `preview` のとき、テストは起動時に例外で止まる（デプロイ環境のDBを壊さないため）
