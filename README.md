# EpiMaker

[![CI](https://github.com/shuhei0720/epimaker_renewal/actions/workflows/ci.yml/badge.svg)](https://github.com/shuhei0720/epimaker_renewal/actions/workflows/ci.yml)

AIと一緒にエピソードトークを作り、投稿・共有するWebサービスです。

**本番：https://epimaker-renewal.vercel.app**

## できること

- **エピソードを作る**：「いつ・どこで・誰が…」を埋めると、AIが話の形にまとめる。自分で書くこともできる
- **共有する**：公開・非公開を選んで投稿し、いいね・コメント・ランキングで楽しむ
- **続ける**：書いた量でレベルが上がり、バッジが変わる
- **ログイン**：メールアドレスとパスワード、Google、LINE
- **管理する**：管理者は、会員の一覧・編集・削除と役割の付け外しができる

## 構成

| 場所 | 使っているもの |
| --- | --- |
| 画面（`frontend/`） | React 19、TypeScript、Vite、Tailwind CSS |
| API（`backend/`） | Python 3.13、FastAPI、SQLAlchemy、Alembic |
| データベース | PostgreSQL 16（本番は Neon） |
| AI生成 | Claude API（サーバーからだけ呼ぶ） |
| 公開先 | Vercel（画面とAPIを、1つのプロジェクト・同じドメインで配信） |
| テスト | pytest、Vitest、Playwright（`e2e/`） |

## 文書

| 知りたいこと | 文書 |
| --- | --- |
| 本番の運用（更新、障害の調べ方、元に戻す、バックアップ、費用） | [docs/operations.md](docs/operations.md) |
| 新しい環境に公開する手順 | [docs/deployment.md](docs/deployment.md) |
| 何を作っているか（要件） | [docs/requirements/epimaker-renewal.md](docs/requirements/epimaker-renewal.md) |
| どう作っているか（設計） | [.claude/plans/epimaker-renewal.md](.claude/plans/epimaker-renewal.md) |
| 開発の決まり | [AGENTS.md](AGENTS.md)、[docs/rules/](docs/rules/) |
| 環境変数の一覧 | [.env.example](.env.example) |

## 手元で動かす

必要なもの：[uv](https://docs.astral.sh/uv/)（Python 3.13 は uv が用意します）、Node.js 26、Docker。

1. 設定ファイルを作る（最初の1回だけ）

   ```bash
   cp -n .env.example .env
   ```

2. データベースとメール受信箱を起動する

   ```bash
   docker compose up -d
   ```

3. APIを起動する（テーブルは、最初にデータベースを使うときに自動で作られます）

   ```bash
   cd backend && uv sync && uv run uvicorn main:app --reload --port 8000
   ```

4. 別のターミナルで画面を起動する

   ```bash
   cd frontend && npm ci && npm run dev
   ```

5. http://localhost:5173 を開く

- 送ったメール（登録時の確認メールなど）は http://localhost:8125 で読めます。外には送られません。
- AI生成を試すときは、`.env` の `ANTHROPIC_API_KEY` に Claude API のキーを入れます（使った分だけ課金されます）。
- 管理者になるには、`.env` の `INITIAL_ADMIN_EMAIL` に自分のアドレスを書いてから、そのアドレスで登録し、メール確認を済ませます。

## テスト

バックエンドと E2E は、テスト専用のデータベースを環境変数で指定します。`docker compose` のデータベースを使う場合：

```bash
export TEST_DATABASE_URL=postgresql+psycopg://postgres:postgres@127.0.0.1:5432/epimaker_test
export E2E_DATABASE_URL=postgresql+psycopg://postgres:postgres@127.0.0.1:5432/epimaker_e2e_test
```

```bash
cd backend && uv run ruff check . && uv run ruff format --check . && uv run pytest
```

```bash
cd frontend && npm run lint && npm run test && npm run build
```

```bash
cd e2e && npm ci && npx playwright install chromium && npm test
```

- どちらも**データベースの中身を消して作り直します。** 事故を防ぐため、名前が `_test` で終わるデータベース以外では動きません。
- メール・Claude API・SNSログインの相手は偽物に差し替わるので、本物への送信や課金は起きません。
- E2E が使うポート（8010・8025・8026・8027）がふさがっているときの変え方は、[e2e/ports.ts](e2e/ports.ts) にあります。
- `main` へのプッシュとプルリクエストのたびに、同じ内容を GitHub Actions が実行します。
