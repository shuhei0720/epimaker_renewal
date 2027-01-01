# 本番の運用

動いている本番（https://epimaker-renewal.vercel.app）を更新・点検・復旧するときの手順。
新しい環境に一から公開する手順は [deployment.md](deployment.md) にある。

## 本番の構成

| 項目 | 内容 |
| --- | --- |
| 公開先 | Vercel のプロジェクト `epimaker-renewal`（Hobby プラン）。APIの地域は `sin1`（シンガポール） |
| データベース | Neon（PostgreSQL 16、無料枠、シンガポール）。Neon に東京が無いため、APIも同じ地域にそろえている |
| メール | SMTP（送信元は環境変数 `SMTP_*`・`MAIL_FROM` で指定） |
| SNSログイン | Google と LINE。X は使わない（X の API が有料のため）。設定していないSNSのボタンは出ない |
| AI | Claude API、モデルは `claude-opus-5-6` |
| 秘密値 | Vercel の Environment Variables（Production）だけに置く。リポジトリには置かない |

## 更新する

`main` にプッシュすると、Vercel が自動で本番に反映する（1〜2分）。
**自動テスト（GitHub Actions）の結果は待たずに反映される。** 動きを変える変更は、プルリクエストを作って
テストの成功を確かめてから `main` に入れる。

反映されたら、次を確かめる。

1. https://epimaker-renewal.vercel.app/api/health が `{"ok":true,"database":true}` を返す
2. `/login` を直接開いて、画面とSNSのボタンが出る
3. 変えた機能を、実際に1回動かす

データベースの変更（`backend/migrations/`）は、反映後の最初のアクセスで自動で適用される。

環境変数は、Vercel の画面で変えただけでは動いている本番に効かない。変えたあとに Redeploy する。

## 調子が悪いとき

まず https://epimaker-renewal.vercel.app/api/health を開く。

| 見えるもの | 意味と、次にすること |
| --- | --- |
| `{"ok":true,"database":true}` | サーバーとデータベースは動いている。下の「ログを見る」へ |
| 503 で `misconfigured` | 必須の環境変数（`APP_URL`・`SECRET_KEY`・`DATABASE_URL`）が欠けているか、安全でない。ログの `config.invalid` に変数名が出る（起動したときに1回だけ出るので、見つからなければ Redeploy して出し直す） |
| 503 で `not_ready` | データベースにつながらないか、データベースの変更の適用に失敗した（15秒おきに自動でやり直す）。直前の反映に `backend/migrations/` の変更が入っていたら「前の版に戻す」へ（失敗した変更は取り消されていて、データベースは元のまま）。入っていなければ、`DATABASE_URL` と `MIGRATION_DATABASE_URL` の値と、Neon の状態を見る |
| 500 で `internal_error` | ログの `request.unhandled` の `err` を見る。`OperationalError` ならデータベースの不調なので、**前の版に戻さず** Neon の状態を見る。それ以外で、直前に反映したものがあれば「前の版に戻す」へ |
| 何も返らない・Vercel のエラー画面 | 直前に反映したものがあれば「前の版に戻す」へ。なければ Vercel の障害情報を見る |

次の2つは故障ではない。

- **しばらく使われていないと、最初の表示に数秒かかる**：無料枠では、サーバーとデータベースが休止するため。2回目からは速い。
- **自動操作のブラウザで続けて開くと「ブラウザの確認に失敗しました」と出る**：Vercel の自動防御（Security Checkpoint）。通常のブラウザは自動で通過する仕組み。

### ログを見る

Vercel のプロジェクトの Logs に、1行1件の JSON で出る。**Hobby プランでは1時間で消える**ので、早めに見る。

利用者の画面に「お問い合わせ番号」が出ていたら、その番号で検索すると、そのときの記録だけが見つかる（記録の `requestId` と同じ値）。

| 記録の名前（`name`） | 意味 |
| --- | --- |
| `request.unhandled` | 想定外のエラー。`trace` に場所が出る |
| `config.invalid` / `config.incomplete` | 環境変数の不備。前者は全体が止まり、後者はその機能だけが止まる |
| `migrate.failed` | データベースにつながらないか、変更の適用に失敗 |
| `migrate.database_is_newer` | データベースのほうがプログラムより新しい。前の版に戻したあとに出るのは正常 |
| `request.bad_origin` | `APP_URL` と違うURLから操作された。多く出るときは `APP_URL` を確かめる |
| `mail.send_failed` / `mail.not_configured` | メールを送れない。`SMTP_*` と、メールサービス側のパスワードを確かめる |
| `ai.request_failed` / `ai.unusable_response` | AI生成の失敗。キー・残高・利用上限を Claude の管理画面で確かめる |
| `oauth.failed` | SNSログインが完了しなかった。`reason` が `denied`（本人がやめた）や `state_missing`（10分の時間切れなど）なら故障ではない |
| `oauth.request_rejected` / `oauth.request_failed` / `oauth.unexpected_response` / `oauth.unexpected_failure` | SNS側とのやりとりの失敗。クライアントIDとシークレット、戻り先URL、SNS側の障害情報を確かめる |
| `sitemap.truncated` | 公開エピソードが5000件を超えた。サイトマップの分割を検討する |

### 前の版に戻す

先に、戻してよいかを確かめる。

- **環境変数も、1つ前の版を作ったときの値に戻る。** 次のどちらかの直後なら、戻さずに、直した版を反映する。
  - キーやURLを替えた直後：無効にした古い値で動こうとして止まる。漏れた `SECRET_KEY` なら、漏れたほうが再び有効になる
  - データベースを復元した直後：古い接続先と古い `SECRET_KEY` に戻り、別の会員としてログインできてしまう（下の「バックアップと復元」）
- **Redeploy した直後は、1つ前の版も同じプログラム。** 戻しても直らない。

戻してよければ、次の順に進める。

1. Vercel のプロジェクトの画面で、本番のデプロイの **Instant Rollback** を選ぶ（Hobby プランで戻せるのは、1つ前の版だけ）
2. 原因を直して `main` にプッシュする
3. 直した版のデプロイを **Promote** で本番にする。**戻したあとは自動反映が止まっていて、これをするまで `main` にプッシュしても本番は変わらない**

**データベースは戻らない。** いつでも1つ前の版に戻せるように、データベースの変更は2回の反映に分ける。

- 列や表を消す・名前を変える：プログラムが使わなくなった反映の、次の反映で行う
- 必須の列を足す：まず空を許すか既定値を付けて足し、必須にするのは次の反映で行う

## バックアップと復元

毎日 4:17（日本時間）ごろに、非公開リポジトリ [epimaker_backup](https://github.com/shuhei0720/epimaker_backup) の GitHub Actions が、
データベースを書き出して90日間保存する。保存の前に、空のデータベースへ戻せることまで確かめている。
プロフィール画像もデータベースに入っているので、これですべて保存される。

- **取り出す**：`epimaker_backup` の Actions → 日付を選ぶ → Artifacts からダウンロードする（ZIP の中の `epimaker-backup.sql.gz`）
- **今すぐ取る**：同じ画面の Run workflow（データベースの変更を反映する前など）
- **失敗したとき**：GitHub からメールが届く。Actions の画面に理由が出る

会員のメールアドレスとパスワードのハッシュを含む。**公開リポジトリ（このリポジトリ）には置かず、`epimaker_backup` は公開に変えない。**

### 書き出したものから戻す

書き出したあとの登録・投稿は失われる。

1. Neon で、空のデータベースを新しく作る（動いているデータベースには上書きしない）
2. 読み込む（`psql` は、データベースと同じ PostgreSQL 16 のものを使う）。途中で失敗したときは、何も入らずに止まる

   ```bash
   gunzip -c epimaker-backup.sql.gz | psql -v ON_ERROR_STOP=1 --single-transaction "新しいデータベースの直接接続のURL"
   ```

3. Vercel の環境変数を3つとも替える：`DATABASE_URL`（プーラー経由）、`MIGRATION_DATABASE_URL`（直接接続）、`SECRET_KEY`（新しい乱数）
4. Redeploy し、`/api/health` と、ログイン・投稿の表示を確かめる
5. `epimaker_backup` のシークレット `BACKUP_DATABASE_URL` を、新しいデータベースのURLに替える（替えないと、古いほうのバックアップを取り続ける）

### 数時間以内の状態に戻す

誤操作の直後なら、Neon の画面の Restore で、その直前の時刻に戻すほうが早い（無料枠で戻せるのは直近6時間まで）。**その時刻よりあとの登録・投稿は、すべて失われる。**
戻したら、すぐに `SECRET_KEY` を新しい乱数に替えて Redeploy する。

### 戻したあとに `SECRET_KEY` を必ず替える理由

会員の番号も戻した時点に巻き戻り、そのあとの新しい会員に、消えた会員と同じ番号が付く。
替えないと、消えた会員のブラウザに残ったログイン情報（最長30日）で、**別の会員としてログインできてしまう。**
替えると、全員がログインし直しになる。

## キーを取り替える

漏れた疑いがあるときは、発行元で新しいものを作り、Vercel の環境変数を差し替えて Redeploy し、動作を確かめてから古いものを無効にする。
取り替えたあと、次の反映が1回入るまでは、Instant Rollback を使わない（上の「前の版に戻す」）。

| 変数 | 取り替えると起きること |
| --- | --- |
| `SECRET_KEY` | 全員がログアウトになり、送信済みの確認メールのリンクが無効になる（会員は再送できる） |
| `DATABASE_URL` と `MIGRATION_DATABASE_URL` | 同じデータベースを指す2つなので、必ず一緒に替える。`epimaker_backup` のシークレット `BACKUP_DATABASE_URL` も替える（替えないとバックアップが失敗する） |
| `SMTP_PASSWORD`、`ANTHROPIC_API_KEY`、`GOOGLE_CLIENT_SECRET`、`LINE_CLIENT_SECRET` | 利用者への影響は無い |

## ドメインを変える

更新の操作（ログイン・投稿など）は、`APP_URL` と同じURLで開いたときだけ受け付ける。替えた時点で、
**古いURLではログインも投稿もできなくなり、全員が新しいURLでログインし直しになる。** 締め出す時間を短くするため、次の順に進める。

1. Vercel のプロジェクトに新しいドメインを追加する
2. Google と LINE の管理画面に、新しい戻り先URLを**追加**する（古いものはまだ消さない。[deployment.md](deployment.md) の手順4）
3. `frontend/public/robots.txt` の `Sitemap:` の行と、この文書・`README.md` のURLを直して、`main` に入れる
4. DNS を切り替え、新しいURLで画面が開くのを確かめる（古いURLは、まだふつうに使える。新しいURLは、画面は開くがログインはまだできない）
5. 環境変数 `APP_URL` を新しいURLに替えて Redeploy し、新しいURLで「更新する」の確認を行う
6. すぐに、古いURLから新しいURLへ転送する。送信済みのメールのリンクが切れないように、パスと `?` 以降を残す設定にする
7. SNSの管理画面から、古い戻り先URLを消す

## 会員とお問い合わせ

- 会員の編集・削除・役割の付け外しは、管理者のメニューの「ユーザー一覧」で行う。
- **会員の削除は取り消せない。** 投稿・コメント・いいねは残り、「削除されたユーザー」と表示される。あとから誰の投稿だったかは分からないので、投稿も消してほしいという依頼なら、先に投稿を消してから会員を削除する。管理者が一覧で見つけて消せるのは、公開のエピソードだけ。**非公開のエピソードは管理者の一覧に出ず、コメントは本人にしか消せない**ので、会員を削除する前に本人に消してもらう（非公開のエピソードは、本人からURLを聞けば、管理者が開いて消すこともできる）。
- 管理者が1人もいなくなったときは、環境変数 `INITIAL_ADMIN_EMAIL` に書いたアドレスの会員が、次にログインしたときに管理者になる。そのアドレスで登録し、メール確認まで済ませていることが条件。環境変数を変えたら Redeploy し、ログイン中ならいったんログアウトする。
- お問い合わせは `CONTACT_TO_EMAIL` に届き、データベースの `contacts` にも残る。見るための画面は無い。
- お問い合わせの受付には上限がある（同じ接続元から1時間に5件、同じアドレスから24時間に3件、サイト全体で24時間に100件）。超えた分は画面で断り、ログには残らない。

## 費用

- **Vercel**：Hobby プランは無料だが、個人の非商用利用が対象。広告や販売などを始めるときは有料プランにする。
- **Neon**：無料枠の範囲で使える。容量と稼働時間に上限がある。
- **Claude API**：無料枠は無く、使った分だけかかる。直近24時間で会員1人あたり20回（`AI_DAILY_LIMIT`）、サイト全体で200回（`AI_GLOBAL_DAILY_LIMIT`）で止まる。失敗した生成も1回に数える。Claude の管理画面でも月の上限を設定しておく。
  費用を抑えるなら、環境変数 `ANTHROPIC_MODEL` を `claude-sonnet-5-6` や `claude-haiku-5-5` に変える。

## 定期点検（月に1回ほど）

1. `epimaker_backup` の Actions で、バックアップが毎日成功しているのを確かめる
2. ライブラリに既知の脆弱性が無いか調べる

   ```bash
   cd frontend && npm audit
   ```

   ```bash
   cd backend && uv export --no-dev --no-emit-project -q -o /tmp/requirements.txt && uvx pip-audit -r /tmp/requirements.txt --disable-pip
   ```

3. Claude API の利用額と、Neon の使用量を見る

2027年1月の点検では、`pillow` 13.0.0 の CVE-2026-137940 だけが見つかった。修正版はまだ出ていない。
問題になるのは `ImageMath` の割り算を使う場合で、このアプリは使っていないため影響しない。修正版が出たら更新する。
