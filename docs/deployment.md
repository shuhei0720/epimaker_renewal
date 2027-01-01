# 新しい環境に公開する

本番と同じ構成を、別の Vercel プロジェクトに一から作る手順。
すでに動いている本番の更新や復旧は [operations.md](operations.md) にある。

## 1. データベースを用意する

PostgreSQL を1つ作る（例：[Neon](https://neon.com/)）。接続文字列を2種類控える。

- プーラー経由（pooled）のURL → `DATABASE_URL`
- 直接接続（direct）のURL → `MIGRATION_DATABASE_URL`（テーブルの作成・変更に使う）

## 2. Vercel にプロジェクトを作る

Vercel でこのリポジトリをインポートする。`vercel.json` の `services` が、`frontend/` を画面として、`backend/` をAPIとして配置する。

- Root Directory：リポジトリのルートのまま
- Framework Preset：「Services」
- Settings → Functions の Function Region：データベースと同じ地域（離れていると、APIの応答がその往復の分だけ遅くなる。Neon には東京が無いので、本番はどちらもシンガポール）

Node.js の版は `frontend/package.json` の `engines`、Python の版は `backend/.python-version` で決まる。

## 3. 環境変数を登録する

Vercel の Settings → Environment Variables に、**Production だけ**を対象にして登録する。
全一覧と説明は [.env.example](../.env.example) にある。

| 変数 | 必要な場面 | 内容 |
| --- | --- | --- |
| `APP_URL` | 必須 | 公開URL（例 `https://example.com`。https、末尾のスラッシュなし） |
| `SECRET_KEY` | 必須 | 32文字以上の乱数（`python -c "import secrets; print(secrets.token_urlsafe(48))"`） |
| `DATABASE_URL` | 必須 | プーラー経由の接続文字列 |
| `MIGRATION_DATABASE_URL` | 推奨 | 直接接続の接続文字列 |
| `SMTP_HOST` `SMTP_PORT` `SMTP_USERNAME` `SMTP_PASSWORD` `SMTP_SECURITY` `MAIL_FROM` | メール | 確認メール・パスワード再設定・お問い合わせの送信 |
| `CONTACT_TO_EMAIL` | お問い合わせ | 届け先のアドレス |
| `ANTHROPIC_API_KEY` | AI生成 | Claude API のキー |
| `GOOGLE_CLIENT_ID` `GOOGLE_CLIENT_SECRET` `LINE_CLIENT_ID` `LINE_CLIENT_SECRET` | SNSログイン | 使うサービスの分だけ（X は `X_CLIENT_ID` `X_CLIENT_SECRET`） |
| `INITIAL_ADMIN_EMAIL` | 最初の管理者 | そのアドレスで登録してメール確認を済ませると、管理者になる（管理者がまだ1人もいないときだけ） |

- 必須の3つが欠けている・安全でない場合、APIは 503 を返して動かない（不備に気づけるようにするため）。
- `APP_ENV` は登録しない。未設定なら本番として扱う。
- **プレビュー環境（Preview）に、本番の `DATABASE_URL` を登録しない。** プレビューから本番のデータを書き換えてしまう。
  何も登録しなければ、プレビューの画面は開くが、APIは 503 になる。
- `MAIL_FROM` のアドレスは、メールサービス側で送信元として使えるようにしておく。独自ドメインなら、サービスの案内に従ってドメインの認証（SPF・DKIM）を済ませる。していないと、届かないか迷惑メールになる。

### プレビューでもAPIを動かす場合

1. プレビュー専用のデータベースを作る
2. **Preview だけ**を対象に、`DATABASE_URL`・`SECRET_KEY`（本番と別の乱数）・`APP_URL` を登録する。プレビューも本番と同じ基準で検査されるので、3つとも要る。
   `APP_URL` は実際に開くURLと同じにする（違うと、ログインなどの更新の操作が 403 になる）。デプロイごとに変わるURLではなく、ブランチごとの固定のURLを使う
3. テーブルを作る。プレビューでは自動で作られない。**2つの変数を両方とも、プレビュー用の直接接続のURLにして**実行する（片方だけだと、手元の `.env` にある別のデータベースに適用されることがある）

   ```bash
   cd backend && DATABASE_URL="プレビュー用のURL" MIGRATION_DATABASE_URL="プレビュー用のURL" uv run alembic upgrade head
   ```

## 4. SNSログインの戻り先を登録する

使うサービスの管理画面に、次のURLを「リダイレクトURI（コールバックURL）」として登録する。

- Google：`{APP_URL}/api/auth/google/callback`
- LINE：`{APP_URL}/api/auth/line/callback`
- X：`{APP_URL}/api/auth/x/callback`

ログイン画面と登録画面には、IDとシークレットの両方を登録したサービスのボタンだけが出る。

## 5. 公開先のURLに合わせる

`frontend/public/robots.txt` の `Sitemap:` の行を、新しい環境のURLに書き換える。

## 6. デプロイして確かめる

1. `{APP_URL}/api/health` が `{"ok":true,"database":true}` を返す
2. `/login` など、トップ以外のURLを直接開いて画面が出る
3. 会員登録 → 確認メールのリンク → エピソードの作成 → 「AIで生成」まで通す
4. 使うSNSのボタンでログインできる

## Vercel の services が使えなくなった場合

`services` は Vercel のベータ機能で、本番もこの構成で動いている。仕様が変わって動かなくなったときは、
FastAPI がビルド済みの画面も配信する構成に切り替えられる（環境変数 `FRONTEND_DIST`。E2E はこの構成で動いている）。
詳しくは [設計書](../.claude/plans/epimaker-renewal.md) の 3.1。
