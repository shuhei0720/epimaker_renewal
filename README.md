# epimaker_renewal

エピソード（体験談）を書いて共有するサイト「EpiMaker」のリニューアル版です。
旧サイト（Laravel）と同じ機能を、React と FastAPI で作り直したものです。

- フロントエンド：React 19 + TypeScript + Vite + Tailwind CSS（`frontend/`）
- バックエンド：FastAPI + SQLAlchemy + PostgreSQL（`backend/`）
- AI生成：Claude API（サーバー側からだけ呼ぶ）
- デプロイ先：Vercel（1つのプロジェクトに、画面とAPIを同じドメインで載せる）

何を作るか（要件）は [docs/requirements/epimaker-renewal.md](docs/requirements/epimaker-renewal.md)、
どう作ったか（設計）は [.claude/plans/epimaker-renewal.md](.claude/plans/epimaker-renewal.md) にあります。
開発の決まりは [AGENTS.md](AGENTS.md) と [docs/rules/](docs/rules/) を見てください。

## ディレクトリ

```
backend/     FastAPI。app/features/ に機能ごと、app/lib/ に共通部品、migrations/ にDBの変更履歴
frontend/    React。src/features/ に機能ごと、src/app/ に画面の枠とルーティング、src/lib/ に共通部品
e2e/         ブラウザを動かして通しで確かめるテスト（Playwright）
docs/        要件（requirements/）と開発の決まり（rules/）
vercel.json  Vercel の設定（画面とAPIの振り分け、セキュリティヘッダー、APIの最大実行時間）
```

## ローカルで動かす

必要なもの：Python 3.13 と [uv](https://docs.astral.sh/uv/)、Node.js 22、Docker。

1. 設定ファイルを作る

   ```bash
   cp .env.example .env
   ```

2. データベースとメール確認用の画面を起動する

   ```bash
   docker compose up -d
   ```

3. バックエンドを起動する（初回のDB利用時にテーブルが自動で作られます）

   ```bash
   cd backend && uv sync && uv run uvicorn main:app --reload --port 8000
   ```

4. 別のターミナルでフロントエンドを起動する

   ```bash
   cd frontend && npm install && npm run dev
   ```

5. ブラウザで http://localhost:5173 を開く

送ったメール（登録時の確認メールなど）は http://localhost:8125 で読めます。
AI生成を試すときは `.env` の `ANTHROPIC_API_KEY` に Claude API のキーを入れます。
SNSログインは、各サービスのクライアントIDとシークレットを入れたものだけ動きます。

### 最初の管理者

`.env`（本番では Vercel の環境変数）の `INITIAL_ADMIN_EMAIL` に自分のメールアドレスを書いてから、
そのアドレスで会員登録してメール確認を済ませると、管理者になります（管理者がまだ1人もいないときだけ）。
2人目以降は、管理者がメニューの「ユーザー一覧」から役割を付けます。

## テスト

```bash
cd backend && uv run ruff check . && uv run ruff format --check . && uv run pytest
```

```bash
cd frontend && npm run lint && npm run test && npm run build
```

```bash
cd e2e && npm install && npm test
```

- バックエンドのテストは環境変数 `TEST_DATABASE_URL`、E2E は `E2E_DATABASE_URL` のデータベースを使います。
  `docker compose` のデータベースを使う場合の値：
  - `TEST_DATABASE_URL=postgresql+psycopg://postgres:postgres@127.0.0.1:5432/epimaker_test`
  - `E2E_DATABASE_URL=postgresql+psycopg://postgres:postgres@127.0.0.1:5432/epimaker_e2e_test`
- E2E は、**名前が `_test` で終わるデータベースにしか実行しません**（中身を作り直すため）。バックエンドのテストにも、テスト専用のデータベースを指定してください。
- E2E はメールと Claude API を偽物（`e2e/support/`）に差し替えて動かします。本物への送信や課金は起きません。
- 初めて E2E を動かすときは、ブラウザを入れます：`cd e2e && npx playwright install chromium`
- E2E が使うポート（8010・8025・8026・8027）がふさがっているときは、環境変数 `E2E_PORT`・`MAIL_SINK_SMTP_PORT`・`MAIL_SINK_HTTP_PORT`・`CLAUDE_STUB_PORT` で変えられます（既定値は `e2e/ports.ts`）。
- `main` へのプッシュとプルリクエストで、同じ内容を GitHub Actions（`.github/workflows/ci.yml`）が実行します。

## Vercel にデプロイする

### 現在の本番環境

| 項目 | 内容 |
| --- | --- |
| URL | https://epimaker-renewal.vercel.app |
| Vercel | プロジェクト `epimaker-renewal`（Hobby）。`main` へのプッシュで自動的にデプロイされる |
| 関数のリージョン | `sin1`（シンガポール。データベースと同じ地域） |
| データベース | Neon（PostgreSQL 16、シンガポール） |
| SNSログイン | Google と LINE を使う。X は使わない（X の API が前払いの有料制のため、登録しない。登録していないSNSのボタンは出ない） |

同じ構成をもう一度作るときの手順は、次のとおりです。

### 1. データベースを用意する

無料枠のある PostgreSQL を1つ作ります（例：[Neon](https://neon.com/)）。接続文字列を2種類控えます。

- プーラー経由（pooled）のURL → `DATABASE_URL`
- 直接接続（direct）のURL → `MIGRATION_DATABASE_URL`（テーブルの作成・変更に使う）

### 2. Vercel にプロジェクトを作る

Vercel でこのリポジトリをインポートします。Root Directory はリポジトリのルートのままにします。
`vercel.json` の `services` が、`frontend/` を画面として、`backend/` を API（Python の関数）として配置します。

- Framework Preset は「Services」にします。
- Settings → Functions の Function Region は、データベースと同じ地域にします。離れていると、API の応答がその往復の分だけ遅くなります（Neon には東京が無いので、どちらもシンガポールにしています）。

### 3. 環境変数を登録する

Vercel の Project Settings → Environment Variables に登録します。変数の全一覧と説明は [.env.example](.env.example) にあります。

| 変数 | 必須 | 内容 |
| --- | --- | --- |
| `APP_URL` | 必須 | 公開URL（例 `https://example.com`。末尾のスラッシュなし、https） |
| `SECRET_KEY` | 必須 | 32文字以上の乱数（`python -c "import secrets; print(secrets.token_urlsafe(48))"`） |
| `DATABASE_URL` | 必須 | プーラー経由の接続文字列 |
| `MIGRATION_DATABASE_URL` | 推奨 | 直接接続の接続文字列 |
| `SMTP_HOST` `SMTP_PORT` `SMTP_USERNAME` `SMTP_PASSWORD` `SMTP_SECURITY` `MAIL_FROM` | メールに必要 | 確認メール・パスワード再設定・お問い合わせの送信 |
| `CONTACT_TO_EMAIL` | お問い合わせに必要 | お問い合わせの届け先 |
| `ANTHROPIC_API_KEY` | AI生成に必要 | Claude API のキー |
| `ANTHROPIC_MODEL` `AI_EFFORT` `AI_DAILY_LIMIT` `AI_GLOBAL_DAILY_LIMIT` | 任意 | 使うモデルと回数の上限（下の「費用」を参照） |
| `GOOGLE_CLIENT_ID` など | SNSログインに必要 | 使うサービスの分だけ |
| `INITIAL_ADMIN_EMAIL` | 初回だけ | 最初の管理者にするメールアドレス |

`APP_URL`・`SECRET_KEY`・`DATABASE_URL` が欠けている・安全でない場合、API は 503 を返して動きません（設定の不備に気づけるようにするため）。

`APP_ENV` は Vercel には登録しません。未設定なら本番として扱い、`.env.example` に書かれた開発用の `SECRET_KEY` は受け付けません。`APP_ENV=development` を書くのは手元の `.env` だけです。

**プレビュー環境（Preview）には、本番の `DATABASE_URL` を登録しないでください。**
プレビューから本番のデータを書き換えてしまいます。プレビューでも動かしたい場合は、別のデータベースを作って Preview だけに登録します。
なお、プレビュー環境ではテーブルの自動作成・変更は行いません。

### 4. SNSログインの戻り先を登録する

使うサービスの管理画面に、次のURLを「リダイレクトURI（コールバックURL）」として登録します。

- Google：`{APP_URL}/api/auth/google/callback`
- LINE：`{APP_URL}/api/auth/line/callback`
- X：`{APP_URL}/api/auth/x/callback`（現在の本番では使っていない。使う場合だけ登録する）

ログイン画面と登録画面には、ID とシークレットの両方を登録したサービスのボタンだけが出ます。登録していないサービスのボタンは出ません。

### 5. デプロイして確かめる

1. デプロイ後、`{APP_URL}/api/health` を開いて `{"ok": true, "database": true}` が返ることを確かめる
2. 会員登録 → 確認メールのリンク → エピソードの作成 → 「AIで生成」まで通す
3. `/login` など、トップ以外のURLを直接開いて画面が出ることを確かめる

自動操作のブラウザ（Playwright など）で本番を続けて開くと、Vercel の自動防御（Security Checkpoint）に止められ、
「ブラウザの確認に失敗しました」と出て画面が開かないことがあります。アプリの不具合ではありません（Vercel 側の確認で、通常のブラウザは自動で通過する仕組みです）。

> `vercel.json` の `services` は Vercel のベータ機能です（現在の本番は、この構成で動いています）。
> 仕様の変更などで画面が出ない・API に届かなくなった場合は、[設計書](.claude/plans/epimaker-renewal.md) の 3.1 にある代わりの構成
> （FastAPI がビルド済みの画面も配信する。環境変数 `FRONTEND_DIST` を使う）に切り替えられます。

### 旧サイトからの切り替え

- 旧サイトのデータ（会員・エピソード）は引き継ぎません。会員は登録し直しになります。
- URL は旧サイトと同じです（`/episode`、`/episode/show/{id}`、`/user/{id}` など）。ただしデータを引き継がないため、番号は振り直されます。
- 独自ドメインを付け替えるときは、先に新しいサイトを Vercel のURLで確かめ、`APP_URL` と SNS ログインの戻り先を独自ドメインに直してから DNS を切り替えます。

## 費用

- **Vercel**：無料の Hobby プランは、個人の非商用利用が対象です。広告や販売などの商用利用をする場合は有料プランが必要です。
- **データベース**：無料枠の範囲で使えます（容量と稼働時間に上限があります）。
- **Claude API**：無料枠はなく、使った分だけ課金されます。既定のモデルは `claude-opus-5-6` です。
  費用を抑えたいときは、環境変数 `ANTHROPIC_MODEL` を `claude-sonnet-5-6` や `claude-haiku-5-5` に変えてください。
  使われすぎを防ぐため、会員1人あたり1日 `AI_DAILY_LIMIT` 回（既定20）、サイト全体で1日 `AI_GLOBAL_DAILY_LIMIT` 回（既定200）で止まります。
  あわせて、Claude の管理画面で月の利用上限を設定しておくことを勧めます。
- **メール**：SMTP で送れるサービスなら何でも使えます。無料枠のあるサービスを選べば費用はかかりません。

## バックアップ

自動のバックアップは組み込んでいません。次のどちらかで取ってください。

- データベースのサービスが持つ復元機能を使う（無料枠では、戻せる期間が短いことがあります）
- 手元に書き出す：`pg_dump "直接接続のURL" > backup.sql`（戻すときは `psql "直接接続のURL" < backup.sql`）

プロフィール画像もデータベースに入っているので、上の方法で一緒に保存されます。
