# EpiMaker

AIと一緒にエピソードトークを作り、投稿・共有するWebサービス。本ファイルはAIコーディングエージェント向けの地図である。
人間向けの入口は `README.md`。本番の運用は `docs/operations.md`、新しい環境への公開手順は `docs/deployment.md` にある。

## 技術スタック

- バックエンド: Python 3.13 + FastAPI、データベースは PostgreSQL（SQLAlchemy 2 + Alembic）
- フロントエンド: React + TypeScript + Vite + Tailwind CSS
- AI: Claude API（Anthropic 公式SDK。呼び出しはサーバー側のみ）
- テスト: pytest（単体・結合）、Vitest（フロント単体）、Playwright（E2E）
- デプロイ: Vercel（`vercel.json` の `services` で frontend と backend を1プロジェクトに載せる）

## ディレクトリ構成

- `backend/app/features/` — 機能ごとのAPIコード（auth: 認証、oauth: SNSログイン、users: ユーザーと管理、episodes: エピソードといいね、comments: コメント、contact: お問い合わせ、ai: AI生成、sitemap、health: 稼働確認）
- `backend/app/lib/` — 機能横断の共通処理（設定・DB接続・ログ・メール送信など）
- `backend/migrations/` — Alembic マイグレーション
- `backend/tests/` — 単体テスト（unit/）と結合テスト（integration/）
- `frontend/src/app/` — ルーティングと画面の枠（レイアウト・入場制限・エラー画面）
- `frontend/src/features/` — 機能ごとの画面コード
- `frontend/src/lib/` — 画面横断の共通処理・共通UI部品
- `frontend/tests/unit/` — フロントの単体テスト（`src/` と同じ構成で置く）
- `e2e/` — Playwright のE2Eテストとシードデータ
- `docs/operations.md`・`docs/deployment.md` — 本番の運用手順と公開手順。環境変数・ログの名前・デプロイの動きを変えたら、ここも直す
- `docs/requirements/` — 要件定義（何を作るかの出典）
- `docs/rules/` — 開発ルール。作業前に下表の該当ファイルを読むこと
- `.claude/plans/` — プランドキュメント（どう作るかの出典）

## 主要コマンド

- `docker compose up -d` — 開発用の PostgreSQL とメール受信箱（Mailpit）を起動
- `cd backend && uv run pytest` — バックエンドの単体・結合テスト（`TEST_DATABASE_URL` が必要）
- `cd backend && uv run ruff check . && uv run ruff format --check .` — バックエンドのリント
- `cd backend && uv run alembic upgrade head` — マイグレーション適用
- `cd frontend && npm run test` — フロントの単体テスト
- `cd frontend && npm run lint && npm run build` — フロントのリントとビルド
- `cd e2e && npm test` — E2Eテスト（シード投入とアプリ起動を含む）

## 開発の進め方

1. 機能の追加・変更は、先に `.claude/plans/` へプランを書く（概要・背景・詳細設計・テスト影響範囲・新規テストケース・実装順・コミット前テスト実行・スコープ外の8項目）
2. 実装の前にテストを書き、失敗を確認してから実装する（手順は `.claude/skills/tdd/SKILL.md`）
3. 全テスト通過後、実装の経緯を知らない別セッションのAIで観点別レビューを行う（`docs/rules/review.md`）

## 開発ルールの適用

ファイルを読む・変更する・レビューするときは、対象パスに一致するルールを先に読む。
複数一致した場合はすべて適用する。

| 対象 | 必ず読むルール |
| --- | --- |
| `backend/app/**`、`frontend/src/**` | `docs/rules/architecture.md` |
| `backend/app/**`（ログ出力・外部IO）、`frontend/src/**`（`console.log` を残さない） | `docs/rules/logging.md` |
| `backend/migrations/**`、`backend/app/features/**/models.py`、`backend/app/features/**/repository.py` | `docs/rules/database.md` |
| `backend/tests/**`、`frontend/tests/**`、`e2e/**`、テストの追加・変更 | `docs/rules/testing.md` |
| プルリクエスト前・レビュー実行時 | `docs/rules/review.md` |

- ルールと要件定義・プランが矛盾した場合は、推測で進めず作業を止めて矛盾を報告する
- 秘密値（APIキー・DB接続文字列・OAuthのシークレット）はリポジトリに置かない。必要な環境変数の一覧は `.env.example` を唯一の出典とする
