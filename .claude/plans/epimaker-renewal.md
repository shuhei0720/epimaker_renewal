# プラン: EpiMaker リニューアル（React + FastAPI）

状態: レビュー2周を反映済み（第3版）・実装中 | 元資料: docs/requirements/epimaker-renewal.md（要件定義）

## 1. 概要

旧サイト（Laravel）の全機能を、React の SPA と FastAPI の API に作り直す。
フロントは静的ファイルとして配信し、API は `/api/*` で同じドメインから提供する。
データは PostgreSQL に置き、エピソードのAI生成はサーバーから Claude API を呼ぶ。
Vercel の無料プランに1プロジェクトで載る構成にする。

## 2. 背景

- 旧サイトは AWS（EC2・SES）上の Laravel で、運用費がかかる。Vercel の無料プランへ移したい（NFR-01）
- 旧サイトのAI生成は、提供が終了したモデルをブラウザから直接呼ぶ作りで、APIキーが画面に露出していた（D-01・D-02）
- コメントが動かない、他人のエピソードの公開状態を変えられる、非公開が見える、などの不具合がある（要件定義 5章）
- 要件定義 3章の全項目と 5章（D-01〜D-23、C-01〜C-17）が受け入れの基準

## 3. 詳細設計

### 3.1 全体構成

```
ブラウザ ── 同一ドメイン ──┬─ /api/*, /sitemap.xml → backend（FastAPI・Vercelの Python 関数）── PostgreSQL
                          │                                   ├─ Claude API（AI生成）
                          │                                   ├─ SMTP（確認メール・再設定・お問い合わせ）
                          │                                   └─ Google / LINE / X（SNSログイン）
                          └─ それ以外 → frontend（Vite でビルドした静的ファイル。未知のパスは index.html）
```

- 同一ドメインなので CORS は使わない。認証は HttpOnly Cookie で持つ
- プラットフォームに縛られないための制約：backend は `/api` 付きの完全なパスを自分で持つ。フロントは相対パス `/api` だけを呼ぶ。Vercel 固有の処理は `vercel.json` と `backend/app/lib/config.py` に閉じ込める
- backend は設定 `FRONTEND_DIST` があるとき、ビルド済みのフロントも自分で配信できる（FastAPI 標準の `app.frontend()`。未知のパスは `index.html`）。E2E とローカルの本番相当の確認に使い、Vercel の `services` が使えない場合の逃げ道にもなる

### 3.2 データベース（PostgreSQL・初期マイグレーション1本）

| テーブル | 所有 | 列と制約 |
| --- | --- | --- |
| users | users | id, name(255) NOT NULL, email(255) UNIQUE NULL（小文字に正規化。無い場合は必ず NULL。CHECK で空文字を禁止）, email_verified_at NULL, password_hash NULL, bio(1000) NULL, avatar_version int NOT NULL DEFAULT 0, google_id / line_id / x_id UNIQUE NULL, session_version int NOT NULL DEFAULT 1, created_at, updated_at |
| user_avatars | users | user_id PK・FK(users) CASCADE, data bytea（WebP） |
| roles | users | id, name UNIQUE。マイグレーションで `admin`（id=1）と `user`（id=2）を入れる |
| user_roles | users | user_id FK CASCADE, role_id FK CASCADE, PK(user_id, role_id) |
| episodes | episodes | id, user_id FK(users) SET NULL, title(200) NOT NULL, when_text / where_text / who_text / what_text / do_text / why_text / how_text / point(各200) NULL, beginning / development / turn / conclusion(各400) NULL, body(1000) NOT NULL, is_public bool NOT NULL DEFAULT true, created_at, updated_at。INDEX(is_public, created_at), INDEX(user_id, created_at) |
| episode_likes | episodes | id, episode_id FK CASCADE, user_id FK(users) SET NULL, created_at。UNIQUE(episode_id, user_id), INDEX(user_id) |
| comments | comments | id, episode_id FK(episodes) CASCADE, user_id FK(users) SET NULL, body(1000) NOT NULL, created_at。INDEX(episode_id, created_at), INDEX(user_id, created_at) |
| contacts | contact | id, title(255), email(255), body(1000), created_at |
| password_reset_tokens | auth | email PK, token_hash, created_at |
| ai_generations | ai | id, user_id FK(users) CASCADE, created_at。INDEX(user_id, created_at), INDEX(created_at)。入力文・生成文は保存しない |
| rate_limits | lib | key PK（操作名と対象をまとめてハッシュ化した値。生のメールアドレスを残さない）, count, expires_at（INDEX） |

- 経験値・レベル・いいね数・コメント数は列に持たず、その都度求める（database.md「情報源を1つに保つ」）
- 会員を削除してもエピソード・コメント・いいねは残す（AD-04）。user_id は NULL になる。UNIQUE(episode_id, user_id) は NULL 同士を重複とみなさないので、削除済み会員のいいねは複数残せる
- 文字数の上限は DB（varchar）とアプリ（Pydantic）の両方で守る（CM0-02）
- `rate_limits` のモデルは `lib/rate_limit.py` に置く。Alembic の `env.py` が全機能の `models.py` と `lib/rate_limit.py` を直接 import する
- 掃除：`rate_limits` は書き込みの約1%で期限切れを削除、`ai_generations` は記録時の約1%で30日より古い行を削除、`password_reset_tokens` は発行時に1日より古い行を削除する

### 3.3 API 一覧（すべて JSON。更新系は Cookie 認証 + Origin 検査）

凡例 — 誰: G=ゲスト可 / U=ログイン必須 / V=利用開始済み必須 / A=管理者のみ（A は V を含む）

| メソッドとパス | 誰 | 内容 |
| --- | --- | --- |
| GET /api/health | G | 設定とDB接続の状態を真偽値だけで返す（外形監視用） |
| POST /api/auth/register | G | 登録（multipart）。会員を作り、ログイン状態にし、確認メールを送る。応答に `mail_sent` |
| POST /api/auth/login | G | ログイン。`remember` で Cookie の寿命を変える |
| POST /api/auth/logout | U | ログアウト（その会員の全端末が対象） |
| GET /api/auth/me | G | ログイン中の会員（未ログインなら `user: null`） |
| POST /api/auth/verify-email | U | メールのトークンで確認を完了する（トークンの会員とログイン中の会員が同じこと） |
| POST /api/auth/verification-notification | U | 確認メールの再送 |
| POST /api/auth/forgot-password | G | 再設定メールの送信。会員の有無・送信の成否にかかわらず同じ応答 |
| POST /api/auth/reset-password | G | トークン＋メールアドレス＋新パスワードで再設定 |
| PUT /api/auth/password | U | パスワード更新（現在のパスワードを確認） |
| GET /api/auth/{provider}/redirect | G | SNSの認可画面へ移す（provider = google / line / x） |
| GET /api/auth/{provider}/callback | G | SNSからの戻り。成功で `/episode`、失敗で `/login?error={provider}` へ移す |
| GET /api/episodes | V | 公開エピソード（新しい順・10件） |
| GET /api/episodes/ranking | V | 公開エピソード（いいね数順、同数は新しい順・10件・通し順位つき） |
| GET /api/episodes/mine | V | 自分のエピソード（非公開含む・新しい順・10件） |
| GET /api/episodes/commented | V | 自分がコメントしたエピソード（自分のコメントが新しい順・10件・エピソード単位） |
| GET /api/episodes/liked | V | 自分がいいねしたエピソード（エピソードの新しい順・10件） |
| POST /api/episodes | V | 作成 |
| GET /api/episodes/{id} | V | 詳細（12項目と、操作可否のフラグを含む） |
| PATCH /api/episodes/{id} | V | 更新（作成者のみ） |
| DELETE /api/episodes/{id} | V | 削除（作成者・管理者） |
| PUT /api/episodes/{id}/visibility | V | 公開状態の設定（作成者のみ） |
| PUT・DELETE /api/episodes/{id}/like | V | いいねを付ける・外す（何度呼んでも同じ結果）。応答に数と状態 |
| GET /api/episodes/{id}/comments | V | コメント一覧（古い順・100件ずつ） |
| POST /api/episodes/{id}/comments | V | コメント投稿 |
| DELETE /api/comments/{id} | V | コメント削除（投稿者のみ） |
| POST /api/ai/episode | V | 5W1H1D から本文を生成 |
| GET /api/users/{id} | U | ユーザーページの情報（レベル・経験値・バッジを含む。メールアドレスとSNSのIDは含めない） |
| GET /api/users/{id}/episodes | U | その人のエピソード（本人なら非公開含め10件ずつ、他人なら公開のみ5件ずつ） |
| GET /api/users/{id}/liked-episodes、/commented-episodes | U | その人がいいね・コメントした公開エピソード（エピソードの新しい順・10件） |
| GET /api/users/{id}/avatar | G | プロフィール画像（未設定なら 404。画面は既定画像を出す） |
| GET・PATCH /api/profile | U | 自分のアカウント情報の取得・更新（multipart） |
| GET /api/admin/users | A | ユーザー一覧（50件ずつ） |
| GET・PATCH・DELETE /api/admin/users/{id} | A | ユーザーの取得（ロール含む）・更新・削除 |
| PUT・DELETE /api/admin/users/{id}/roles/{role_id} | A | ロールの付与・削除（何度呼んでも同じ結果） |
| POST /api/contact | G | お問い合わせの保存とメール送信。応答に `mail_sent` |
| GET /sitemap.xml | G | トップと公開エピソードのURL（新しい順に5000件まで。超えたら warning `sitemap.truncated`） |

共通の決まり

- パスの `{id}` は整数として受け、固定パス（`mine`・`ranking`・`commented`・`liked`）を先に登録する
- エラー応答は `{"message": "...", "errors": {"欄名": ["..."]}, "code": "...", "request_id": "..."}` に統一する。入力エラー 422（欄名と文言だけ。入力値は返さない）、未ログイン 401、利用開始前 403（`code: "email_unverified"`）、権限なし 403、存在しない・見られない 404、回数超過 429、外部サービスの失敗 502、設定・準備の不備 503、想定外 500（固定の文言と `request_id` だけ）
- 更新・削除・公開切り替え・いいね・コメントは、先に閲覧可否を判定する。見られないエピソードは 404、見られるが権限がなければ 403（非公開の存在を漏らさない）
- 一覧の応答は `{items, page, per_page, total}`。`page` が1未満なら 422、最終ページより先は空の `items` を返す
- 一覧に並べるのは「公開、または自分が作成者」のものだけ。管理者にも他人の非公開は並べない（D-05）
- `/api/*` の応答には `Cache-Control: no-store`、`X-Content-Type-Options: nosniff`、`Referrer-Policy: same-origin` を付ける（アバターを除く）
- 応答の形
  - 会員（me・profile）: id, name, email, avatar_url, bio, is_admin, is_activated, email_verified, has_password
  - 作成者の要約: id, name, avatar_url, badge_level（削除済みなら全体が null）
  - カード: id, title, body, is_public, created_at, author, like_count, liked_by_me, comment_count（ランキングは rank も）
  - 詳細: カード＋12項目＋ `can_edit`・`can_delete`・`can_toggle_visibility`・`can_share`
  - コメント: id, body, created_at, author（id, name, avatar_url。削除済みなら null）, can_delete
  - ユーザーページ: id, name, avatar_url, bio, level, current_xp, next_level_xp, badge_level, is_me
- 通し順位は API が返す値を唯一の出典とし、フロントはメダルの表示だけを決める

### 3.4 認証・認可

セッション

- パスワードは bcrypt でハッシュ化する（旧サイトと同じ方式）。8文字以上・72バイト以下（bcrypt の上限。超えたら 422）
- セッションは署名付きトークン（HS256・`SECRET_KEY`）を `HttpOnly; SameSite=Lax; Path=/; Secure（本番）` の Cookie `epimaker_session` に入れる。中身は会員ID・`session_version`・期限。「記憶」あり=30日の永続Cookie、なし=期限24時間でブラウザを閉じるまで（Max-Age も Expires も付けない）
- リクエストごとに DB から会員とロールを読む。会員がいない・`session_version` が違うときは 401（会員の削除やロールの変更がすぐ効く）
- `session_version` を上げる操作：パスワードの変更・再設定、メールアドレスの変更（本人・管理者）、ログアウト。上げるときは DB 側で `+1` する（同時に2つの操作が来ても、片方の更新が消えない）。操作した本人の端末には新しい Cookie を出し直す（ログアウトを除く）
- メール確認とメールアドレス変更は、会員の行をロックしてから行う。確認リンクは、ロックして読み直した行のアドレスと照合する（確認と変更が同時に来ても、確かめていないアドレスが確認済みにならない）
- CSRF 対策は SameSite=Lax に加え、更新系（POST・PUT・PATCH・DELETE）の `Origin` ヘッダーが `APP_URL` のオリジンと一致することを共通処理で検査する。`Origin` が無い更新系は拒否する（403）

利用開始と確認

- 「利用開始済み」＝ `email_verified_at` がある、または SNS のIDを1つ以上持つ（純粋関数 `users/policy.py`）
- 「SNSだけの会員」＝ `password_hash` が NULL（同上）
- メール確認トークンは署名付き（会員ID・メールアドレス・期限）。発行から60分未満だけ有効。発行後にメールアドレスが変わっていたら無効。完了にはその会員でのログインが要る（他人が先回りで登録した会員を、本人がリンクを踏むだけで有効にしてしまうのを防ぐ）
- パスワード再設定トークンは乱数。DBにはハッシュだけ保存し、発行から60分未満だけ有効、使ったら消す。再発行すると古いトークンは無効になる

回数制限（`rate_limits`。1つの SQL で加算と判定を同時に行い、並列でもすり抜けない）

| 操作 | 数える単位 | 上限 | 超過時 |
| --- | --- | --- | --- |
| ログイン | メールアドレス＋接続元（成功でリセット） | 5回/分 | 429「ログイン試行の規定数に達しました。N秒後に再度お試しください。」 |
| ログイン | 接続元 | 30回/分 | 同上 |
| 現在のパスワードの照合失敗（パスワード更新・メールアドレス変更で共通） | 会員 | 5回/分 | 429（CM0-04） |
| 登録 | 接続元 | 10回/時 | 429（CM0-04） |
| 確認メール再送 | 会員 | 6回/分、20回/日（実際に送るときだけ数える。確認済みなら送らずに `already_verified: true` を返す） | 429（CM0-04） |
| 再設定メール | メールアドレス＋接続元 / 接続元 / メールアドレス | 1回/分 / 10回/時 / 20回/日 | 前の2つは 429（会員の有無で変えない）。メールアドレスごとの上限は、接続元の上限を通った要求だけを数え、超えたら成功時と同じ応答を返して送らない（他人が上限を使い切って、本人の再設定を止められないように） |
| メールアドレス変更（変更を試みた回数。重複で失敗した分も数える＝登録済みアドレスの総当たりを防ぐ） | 会員 | 5回/日 | 429（CM0-04） |
| お問い合わせ | 接続元 / 送信者アドレス / サイト全体 | 5回/時 / 3回/日 / 100回/日 | 429（CM0-04） |

- ログインは試行のたびに先に加算し、上限を超えていたら照合せずに拒否する（1〜5回目は照合、6回目から拒否）。会員がいない・パスワードが無い場合もダミーのハッシュと照合し、応答時間で登録の有無が分からないようにする
- 接続元のIPは、Vercel 上（環境変数 `VERCEL` がある）では `x-forwarded-for` の先頭、それ以外ではヘッダーを信頼せず接続そのものの相手を使う

SNSログイン

- 認可コード方式。`state`・PKCE の検証値・プロバイダ名を、10分で切れる署名付き HttpOnly Cookie に入れ、callback で照合して必ず消す。`redirect_uri` と戻り先は `APP_URL` と固定パスから作る
- 取得する情報：Google は ID・名前・メールアドレス・`email_verified`、X は ID・名前・`confirmed_email`、LINE は ID・名前だけ（メールアドレスは求めない）
- メールアドレスを `users.email` に入れるのは、プロバイダが確認済みと保証したとき（Google の `email_verified`、X の `confirmed_email`）だけ。それ以外は NULL
- 照合の順番（純粋関数 `oauth/matching.py`。D-08）：
  1. SNS側のIDが一致する会員 → その会員でログイン
  2. 確認済みのメールアドレスが一致する会員がいて、その会員もメール確認済み → 同じプロバイダのIDを持っていなければ紐づけてログイン。別のIDをすでに持っていればログインさせない
  3. 確認済みのメールアドレスが一致する会員がいるが、その会員はメール未確認 → 紐づけない。その会員のメールアドレスを NULL にし、4 と同じく新しい会員を作る（他人が先回りで登録・変更したアドレスに、パスワード・ログイン状態・別のSNS連携・投稿が残った会員を引き継がせない）
  4. どれでもない → 会員を作る（一般ロールつき。確認済みのメールアドレスがあれば入れて確認済みにする）
- メール未確認の会員がパスワードを再設定したときは、その会員のSNSのIDをすべて外す（C-21）
- 失敗（利用者の拒否・state の不一致や欠落・トークン交換の失敗・設定なし・上の2で別のIDを保持）は `/login?error={provider}` へ移す。プロバイダが返した文言は画面に流さない

認可

- 各機能の `policy.py`（純粋関数）で判定し、service から必ず呼ぶ
  - episodes: 閲覧=公開 or 作成者 or 管理者、一覧に並べる=公開 or 作成者、編集・公開切り替え・共有=作成者、削除=作成者 or 管理者
  - comments: 削除=投稿者
  - users: メールアドレス変更可=パスワードを持つ、管理者による削除・`admin` の削除=対象が自分でない
- 最初の管理者（AD-05）：`INITIAL_ADMIN_EMAIL` が空でなく、会員のメールアドレスがそれと一致し、`email_verified_at` があり、管理者が1人もいないときに `admin` を付ける。判定は users の service 関数1つにまとめ、メール確認の完了・ログイン・SNSログインから呼ぶ。付与は info ログに残す
- 管理者の操作（会員の更新・削除、ロールの変更）は、操作者と対象のIDを info ログに残す

### 3.5 メール

- SMTP の設定だけで送る（`lib/mail.py`）。接続・応答とも10秒でタイムアウトする。本文は text/plain と HTML の両方を持ち、HTML に入れる入力値は必ずエスケープする
- メールは Python の `EmailMessage` で組み立てる。From は `MAIL_FROM` に固定し、お問い合わせの管理者宛メールだけ Reply-To に送信者のアドレスを入れる
- 送る順番は「DBをコミット → 送信」。送信中はトランザクションを開いたままにしない
- 送信に失敗したとき（logging.md 規則3：lib は記録して再送出し、service が捕まえて失敗を応答に明示する）
  - 登録：会員作成とログインは成功（201）とし `mail_sent: false` を返す。確認待ち画面に「確認メールを送信できませんでした。「メールアドレス確認リンクの再送」をお試しください。」を出す
  - 確認メール再送：502
  - 再設定メール：成功時と同じ応答を返す（登録の有無を漏らさない）
  - メールアドレス変更の通知：変更は成功とする
  - お問い合わせ：保存は必ず行う。管理者宛が失敗したら 502、管理者宛は成功し送信者宛だけ失敗したら 201 で `mail_sent: false`（画面は「お問い合わせを受け付けましたが、確認メールを送信できませんでした。」）
- SMTP が未設定のときは、送信を伴う操作が上と同じ失敗の扱いになる

### 3.6 AI生成（Claude API）

- Anthropic 公式 Python SDK を使う。モデルは `ANTHROPIC_MODEL`（既定 `claude-opus-5-6`）、思考の深さは `AI_EFFORT`（既定 `low`）
- 時間と費用の上限を明示する：1回の呼び出しは タイムアウト45秒・自動再試行1回・`max_tokens` 3000。backend の関数の最大実行時間は 120秒にする
- 指示文は純粋関数 `build_prompt()` で組み立てる（AI-01）。5W1H1D は各200文字までに制限し、面白ポイントは使わない
- 安全上の理由で断られたときに別モデルで自動的にやり直すサーバー側フォールバックを、対応モデルのときだけ有効にする
- 応答の `stop_reason` を確認する。拒否・`max_tokens` で打ち切り・本文なしは失敗として扱う。生成文が1000文字を超えたら1000文字で切る
- 回数の予約：サイト全体で1つの排他ロック（トランザクション単位の advisory lock）の中で「会員の直近24時間の回数 → サイト全体の直近24時間の回数 → 記録」を行い、コミットしてから Claude API を呼ぶ（待っている間はDB接続を返す）。会員が `AI_DAILY_LIMIT`（既定20）以上、または全体が `AI_GLOBAL_DAILY_LIMIT`（既定200）以上なら 429。失敗した呼び出しも1回に数える（費用がかかりうるため）
- 失敗時は 502、`ANTHROPIC_API_KEY` が未設定なら 503（どちらも画面は AI-03 の文言）
- 入力文・生成文・API の例外メッセージはログに出さない

### 3.7 設定と起動（NFR-06）

- 設定は `lib/config.py` に集約する。本番判定は `VERCEL_ENV`（production / preview）または `APP_ENV` で行う。`APP_ENV` は未設定なら本番として扱い、`development`・`test` を明示したときだけ開発用の設定（公開されている開発用の `SECRET_KEY` など）を許す（Vercel 以外へ置いたときに、設定漏れのまま公開鍵で動かないように）
- 本番で次を満たさないとき、足りない設定の名前だけを error ログに出し、全APIが 503 を返す（値は出さない）：`DATABASE_URL`、`SECRET_KEY`（32文字以上で、`.env.example` の例示値でない）、`APP_URL`（https で始まり、パスを持たない。末尾の `/` は取り除いて使う）
- SMTP 一式・`MAIL_FROM`・`CONTACT_TO_EMAIL` が欠けていれば warning を出し、該当の操作だけが 3.5 の失敗扱いになる。Claude・各SNSは、設定が無ければその機能だけ止まる
- DB接続：接続プーラー越しを前提に、プールを小さく（常時2・最大5）、使用前の生存確認あり、5分で張り直し、接続タイムアウト10秒、プリペアドステートメントなし。SQL の値をエラーに含めない設定にする
- マイグレーション：その関数インスタンスで最初にDBを使うときに、未適用分があれば適用する
  - `MIGRATION_DATABASE_URL`（直結。無ければ `DATABASE_URL`）で接続する
  - DDL と同じ1トランザクションの中で排他ロック（`pg_advisory_xact_lock`）を取り、ロック待ちに上限（`lock_timeout`）を付ける。適用済みなら版の確認だけで抜ける
  - `AUTO_MIGRATE=false` のとき、または `VERCEL_ENV=preview` のときは自動適用しない（プレビューから本番DBを変えない）。手動の `alembic upgrade head` は常に使える
  - 失敗したらロールバックして error を記録し、APIは 503 を返す。15秒以上あけて次のリクエストで再試行する
  - DBの版が、このコードの知らない版だったとき（デプロイ中の旧版・ロールバック後）は、適用せず warning を出して通常どおり動く

### 3.8 フロントエンド

- Vite + React + TypeScript + Tailwind CSS。ルーティングは React Router、サーバー状態は TanStack Query。外部のフォントやスクリプトは読み込まない
- URL は旧サイトと同じ（UI-08）。メールのリンク先として `/verify-email/confirm?token=` と `/reset-password/{token}?email=` を持つ
- ログイン状態は `GET /api/auth/me` で取得し、ルートのガードで振り分ける
  - ゲスト専用（ログイン・登録・再設定）：ログイン済みなら `next`（なければ `/episode`）へ。ログイン・登録の直後の行き先もここだけが決め、利用開始前かどうかは移った先のガードが見る
  - `/api/auth/me` の取得に失敗したとき（401 以外）は、未ログインと決めつけず CM0-06 の画面を出す。タブに戻ったときは必ず取り直す
  - ログイン必須：未ログインなら `/login?next=（元のパス）` へ。ログイン後は `next` へ戻る（`/` で始まり `//` で始まらない同一サイト内のパスだけを受け付ける）
  - 利用開始済み必須：利用開始前なら `/verify-email` へ。利用開始済みが `/verify-email` を開いたら `next`（なければ `/episode`）へ。API から「メール未確認」で断られたら、ログイン状態を取り直してから移す（古い状態のまま往復しない）
  - 利用開始前でも開ける：`/profile`・`/user/:id`（API も U）
  - 管理者専用・作成者専用：権限がなければ CM0-05 の画面
- 利用開始前の会員を `/verify-email` へ移すときは元のパスを `next` として渡し、ブラウザ（localStorage。会員ID・24時間の期限つき。確認メールは別のタブで開かれるため、タブをまたいで読める場所に置く。`/verify-email` で始まるパスは覚えない）に覚えておく
- `/verify-email/confirm` は、未ログインならログインへ移し（`next` で戻る）、ログイン済みなら確認を完了して、覚えておいたパスまたは `/episode` へ移す（別のブラウザで開いた場合は `/episode`）
- コメントは100件ずつ読み込み、続きがあれば「さらに表示」を出す。投稿したコメントは応答をその場で一覧に足す
- 完了文言（フラッシュ）は画面上部に出す。要件に「約2秒で消える」とあるもの以外は、次の画面遷移まで残す
- 5xx の応答は CM0-06 の文言と `request_id`（お問い合わせ番号）を出す。いいね・コメント削除・ログアウトなどボタン操作の失敗も、フラッシュでその場に出す（文言の組み立ては `lib/describeError.ts`）
- 通信は圏外でも送って失敗させる（TanStack Query の `networkMode: "always"`）。既定のままだと電波が戻るまで黙って保留され、ボタンが「実行中」のまま止まり、戻ったときに断りなく送信される
- 送信前に画面で確かめるもの：プロフィール画像の大きさ（1MB 超は選んだ時点で欄のエラー。ホスティングの本文サイズ制限でサーバーに届く前に断られ、原因が分からなくなるため）、メールアドレスを持つ会員の空欄（空で送ると「変更なし」と区別できないため）。それ以外の検証はサーバーが行う
- メールアドレスを変えられるかどうかは、API の `can_change_email` を使う（画面で判定を持たない）
- AI生成を待つ間は投稿ボタンを押せなくし、保存中は生成を始められなくする（生成結果が、投稿して空になったフォームへ入らないように）
- コメントは、投稿・削除のあとで取り直す。「さらに表示」に失敗しても、読み込み済みのコメントと入力欄は残す
- 一覧で最後のページより先を開いたら、最後のページへ移す（最後の1件を消した直後も同じ）
- 表示用の計算は純粋関数に切り出して単体テストする：要約の連結、起承転結の反映、表示幅での省略、経過時間の表記、メダル、Xの共有URL、AI作成の付記、バッジ画像のパス、ページ番号の並び、`next` の検証
- 経過時間は「N秒前・N分前・N時間前・N日前・N週間前・Nヶ月前・N年前」。60秒・60分・24時間・7日・30日・365日を境にし、月は30日、年は365日で数える。0秒と未来の時刻は「1秒前」
- 日付は日本時間の「年/月/日」
- 「サイトの使い方」「プライバシーポリシー」「利用規約」は旧サイトの文面を静的コンテンツとして持つ
- 旧サイトの画像を `frontend/public/img/` に移す。既定のプロフィール画像は旧リポジトリに無いため新しく用意する
- `frontend/index.html` に説明文・キーワード・ホーム画面追加用のメタ情報、`public/manifest.json`、`public/robots.txt` を置く

### 3.9 Vercel 構成

- `vercel.json` の `services` で `frontend/`（Vite）と `backend/`（FastAPI、`main:app`、最大実行時間120秒）を宣言し、`/api/(.*)` と `/sitemap.xml` を backend へ、それ以外を frontend へ振り分ける。frontend には、未知のパスを `index.html` に流す書き換えと、セキュリティヘッダー（CSP・`frame-ancestors 'none'`・`nosniff`・`Referrer-Policy`）を付ける
- プレビュー環境に本番の `DATABASE_URL` を登録しないことを README に書く

### 3.10 変更するファイル（すべて新規）

バックエンド `backend/`
- `main.py` — Vercel とローカルの起動口（`app` を定義）
- `app/main.py` — アプリの組み立て（ルーター登録・例外ハンドラ・共通ヘッダー・`FRONTEND_DIST` の配信）
- `app/lib/` — `config.py`（設定と検証）、`db.py`（接続とセッション）、`migrate.py`（マイグレーションの適用と再試行の判断）、`logging.py`、`errors.py`（エラー応答の統一）、`request_context.py`（request_id・共通ヘッダー・設定不備の 503）、`origin_check.py`（CSRF）、`rate_limit.py`（表の定義を含む）、`mail.py`（SMTP送信）、`passwords.py`（ハッシュ）、`signed_tokens.py`（署名付きトークン）、`pagination.py`、`client_ip.py`、`text.py`（前後の空白の除去と空→未入力）、`validation_messages.py`（CM0-01 の文言）
- `app/features/health/` — `router.py`
- `app/features/auth/` — `router.py`、`service.py`、`repository.py`（再設定トークン）、`models.py`、`schemas.py`、`session.py`（Cookie の発行と読み取り）、`dependencies.py`（ログイン必須・利用開始済み必須・管理者必須）、`mails.py`（確認・再設定・変更通知メールの文面）
- `app/features/oauth/` — `router.py`、`service.py`、`matching.py`（照合の判断）、`pkce.py`、`state_cookie.py`、`providers/google.py`・`line.py`・`x.py`
- `app/features/users/` — `router.py`、`admin_router.py`、`service.py`、`repository.py`、`models.py`、`schemas.py`、`policy.py`、`level.py`（レベル計算）、`avatar.py`（画像の検証と作り直し）、`profile_view.py`（ユーザーページの組み立て）
- `app/features/episodes/` — `router.py`、`service.py`、`repository.py`、`models.py`、`schemas.py`、`policy.py`、`cards.py`（カード表示の組み立て）
- `app/features/comments/` — `router.py`、`service.py`、`repository.py`、`models.py`、`schemas.py`、`policy.py`
- `app/features/ai/` — `router.py`、`service.py`、`repository.py`、`models.py`、`schemas.py`、`prompt.py`、`claude_client.py`
- `app/features/contact/` — `router.py`、`service.py`、`repository.py`、`models.py`、`schemas.py`、`mails.py`
- `app/features/sitemap/` — `router.py`、`xml.py`
- `migrations/` — Alembic の設定と初期マイグレーション
- `tests/unit/`、`tests/integration/`、`tests/conftest.py`、`tests/support/`

機能間の依存（循環させない）
- router → 組み立てファイル（`episodes/cards.py`・`users/profile_view.py`）→ 各 service の一方向。service から組み立てファイルを import しない
- `users.service` と `episodes.service` は互いを import しない。`comments.service → episodes.service`（閲覧可否の確認）、`ai.service`・`auth.service`・`oauth.service → users.service`、`oauth.service → auth`（セッションの発行）の向きだけを許す
- 一括取得の関数：users `get_summaries(user_ids)`、episodes `sum_body_bytes(user_ids)`・`like_stats(episode_ids, viewer_id)`、comments `count_by_episode(episode_ids)`。1ページのクエリ数が件数に依存しないようにする
- 「コメントした投稿」は、comments.service が「ある会員がコメントした episode_id と最後のコメント時刻」のサブクエリを返し、episodes.repository がそれを絞り込みと並び順に使う（architecture.md「絞り込み用のサブクエリ」）

フロントエンド `frontend/`
- `index.html`、`src/main.tsx`、`src/index.css`
- `src/app/` — `router.tsx`、`AppLayout.tsx`（メニューとフッター）、`GuestLayout.tsx`、`guards.tsx`、`ErrorPages.tsx`
- `src/lib/` — `apiClient.ts`、`relativeTime.ts`、`dates.ts`、`pageNumbers.ts`、`safeNext.ts`、`ui/`（Pagination・FlashMessage・Avatar・入力部品）
- `src/features/auth/`、`episodes/`、`comments/`、`users/`、`admin/`、`contact/`、`ai/`、`static/` — 画面・部品・`api.ts`・`types.ts`・純粋関数
- `public/img/`、`public/manifest.json`、`public/robots.txt`

その他
- `e2e/` — `playwright.config.ts`、`tests/*.spec.ts`、`support/`（スタブサーバー・シード投入・メール取得）、`seed-data.json`
- `vercel.json`、`docker-compose.yml`、`.env.example`、`.github/workflows/ci.yml`、`README.md`

### 判断済みの論点

- 認証は外部サービスに頼らず FastAPI で実装する。LINE ログインを含めて同じ仕組みで扱え、ローカルで全部テストできるため。DB は接続文字列で差し替えられる
- セッションの端末ごとの失効は持たない。ログアウトやパスワード変更は、その会員の全端末に効く（C-02）
- プロフィール画像はDBに保存し、APIから配信する（ストレージサービスを増やさない）。受け付けるのは 1MB（1,048,576バイト）までの JPEG・PNG・GIF・WebP。読み込みは上限＋1バイトで打ち切り、デコード前に画素数（1,600万画素まで）を確かめ、向きを補正し、最大512pxの WebP に作り直して保存する（位置情報などの付帯情報は残さない）。配信は `Content-Type: image/webp` 固定、`nosniff`、URLに `avatar_version` を付けて長期キャッシュ。画像は公開情報として、認証なしで配信する
- いいねは episodes 機能が所有する（ランキングの並べ替えに必要で、単独では存在しないため）
- 会員を削除しても、その人のいいねは数に残す（旧サイトと同じ）
- 経験値は、旧サイトと同じく非公開のエピソードも含めて数える（PF-03）。他人の経験値の増え方から非公開の投稿の有無が推測できる点は、旧サイトと同じ仕様として受け入れる
- 登録時のメールアドレス重複は、使いやすさのため 422 で知らせる（登録の有無が分かる点は受け入れる）
- 確認メールのリンクは、ログインが必須なのでトークン単体では悪用できない。再設定リンクは旧サイトと同じURL形式（パスにトークン）を保ち、60分・1回限りで受け入れる
- お問い合わせの送信者宛の控えには、旧サイトと同じく本文を載せる（CT-02）。踏み台化は、接続元・宛先・全体の回数制限と text/plain の併用で抑える
- 管理者が0人になるのは、2人の管理者が同時に互いのロールを外した場合だけ。そのときは `INITIAL_ADMIN_EMAIL` の会員が次のログインで管理者に戻る
- `$2y$` 形式（旧サイトのハッシュ）の照合テストは、将来データを移す場合に備えた互換の確認として残す

### 【要確認】（既定値で進め、後から変えられるようにしておく）

- AIモデルの既定は `claude-opus-5-6`。300文字の清書なので、費用を抑えるなら `claude-haiku-5-5` へ環境変数で変更できる（単価は約40分の1）
- AI生成の上限（1人20回/日、全体200回/日）は妥当か
- LINE ログインではメールアドレスを使わない（同じアドレスで登録済みでも別の会員になる）。旧サイトはメールアドレスで紐づけていた
- お問い合わせの控えに本文を載せ続けるか（載せなければ踏み台化の余地がなくなる）
- 旧サイトのデータ移行は行わない（スコープ外）。必要なら別プランにする
- Vercel の `services` はベータ機能。実際の Vercel 上での動作は、このリポジトリからは確認できない。動かない場合は 3.1 の逃げ道（backend がフロントも配信する）に切り替える

## 4. テスト影響範囲

- 新規リポジトリのため、既存テストへの影響はない
- 旧サイトのテスト（PHPUnit）は引き継がない。旧サイトの挙動は要件定義に書き起こし、それを出典に新しくテストを書く
- Vercel 上での動作（NFR-01）は自動テストの対象外。デプロイ後の確認項目を README に書く

## 5. 新規テストケース

期待値の文言は要件定義の文言と完全一致で検証する。

### 単体（pytest）`backend/tests/unit/`

- users/level: 経験値 0→レベル1（0/500）、499→レベル1（499/500）、500→レベル2（0/510）、1009→レベル2（509/510）、1010→レベル3（0/520）、2060→レベル5（0/540。切り捨てを毎回行うことの確認）、4865→レベル9（582/583）、4866→レベル10（0/594）。バッジ: レベル 1・9→1、10・19→10、99→90、100・149→100、150→150、499→450、500・999→500
- users/policy: 利用開始済み（確認済み／SNSのIDあり／どちらもなし）、SNSだけの会員（パスワードなし）、メールアドレス変更可否、自分自身の削除・自分の `admin` 削除の拒否
- users/avatar: JPEG・PNG・GIF・WebP を受理して WebP を返す／長辺 512px はそのまま・513px は縮小／1,048,576バイトは受理・+1バイトは拒否／SVG・テキスト・壊れた画像・画像を装った HTML・BMP は拒否／4,000万画素を超える画像は拒否／付帯情報（EXIF）が出力に残らない／アニメーションGIFは先頭の1枚になる
- episodes/policy: 閲覧（公開は誰でも／非公開は作成者・管理者のみ／作成者が削除済みの非公開は管理者のみ）、一覧に並べる（公開 or 作成者。管理者でも他人の非公開は不可）、編集・公開切り替え（作成者のみ。管理者でも不可）、削除（作成者・管理者）
- comments/policy: 削除は投稿者のみ（管理者・エピソードの作成者でも不可）
- ai/prompt: 入力した7項目がすべて指示文に入る／空の項目は省かれる／全項目が空でも指示文が成立する／「300文字以内」と「本文のみ」の条件を含む／面白ポイントは入らない
- oauth/matching: 照合 1〜4 の各分岐／IDの一致がメールアドレスの一致より優先される／確認済みでないメールアドレスでは紐づけない／紐づけ先（確認済み）が同じプロバイダの別IDを持っていたら拒否／相手が未確認なら紐づけず「アドレスを外して新規作成」と判定する
- oauth/pkce: 検証値からチャレンジ（S256）を求める（RFC 7636 の例の値で検証）
- auth/mails・contact/mails: 件名と本文に要件どおりの文言とリンクが入る／HTML に入れた入力値がエスケープされる
- lib/signed_tokens: 発行から59分59秒は有効・60分ちょうどは無効／改ざん・用途違い・別の鍵を拒否する
- lib/passwords: 正しいパスワードで照合成功・違えば失敗／旧サイト形式（`$2y$`）のハッシュも照合できる／72バイトは可・73バイト（日本語25文字など）は拒否
- lib/pagination: 件数とページから範囲を求める（0件・端数・最終ページの先）
- lib/text: 前後の空白を除く／空白だけは未入力になる／途中の空白と改行は保つ
- lib/config: 本番で `SECRET_KEY` が未設定・31文字・例示値、`APP_URL` が http・パスつき・未設定、`DATABASE_URL` が未設定のとき、それぞれの名前が不備として挙がる／32文字・https なら不備なし／末尾の `/` は取り除かれる／開発環境では不備にしない
- lib/origin_check: POST・PUT・PATCH・DELETE で同一オリジンは通す・別オリジンは拒否・`Origin` なしは拒否／GET は検査しない
- lib/client_ip: Vercel 上では `x-forwarded-for` の先頭／それ以外ではヘッダーを無視して接続元を使う／IPv6 は先頭64ビット（/64）でまとめる
- lib/migrate: 適用が失敗したら準備未了のまま・15秒未満は再試行しない・15秒後に再試行して成功すれば準備完了になる（適用処理と時計を引数で渡して検証）／DBの版が最新なら何もしない・古ければ適用・コードの知らない版なら適用しない
- sitemap/xml: URL を XML として組み立てる（特殊文字のエスケープ、更新日・`weekly`・`0.8`）

### 結合（pytest + PostgreSQL）`backend/tests/integration/`

- 権限の一覧表: 3.3 の全APIを、未ログイン／利用開始前／一般会員／管理者 で呼び、凡例 G・U・V・A どおりに 401／403 `email_unverified`／403／成功 になる（表形式で全件）
- auth 登録: 会員と一般ロールができ、確認メールが1通送られ、Cookie が付く／画像つき登録／メール重複は 422「メールアドレスの値は既に存在しています。」／大文字のメールアドレスは小文字で保存／名前255文字は可・256文字は 422／パスワード8文字は可・7文字は 422・再入力の不一致は 422・73バイトは 422／同じ接続元で10回目は成功・11回目は 429／メール送信が失敗しても 201 で `mail_sent: false`、会員は作られている／同じメールアドレスの同時登録は片方が 422（500 にならない）
- auth 確認: 本人がログイン中にトークンを送ると確認済みになる／未ログインは 401／別の会員のトークンは拒否／60分経過・改ざん・発行後にメールアドレスを変えたトークンは拒否／再送は6回目まで成功・7回目は 429／再送の送信失敗は 502
- auth ログイン: 成功で Cookie が付く／Cookie は `HttpOnly; SameSite=Lax; Path=/`、本番設定のときだけ `Secure`／`remember=true` は Max-Age=30日、`false` は Max-Age も Expires も無い／失敗は 422「ログイン情報が存在しません。」（未登録のアドレス・パスワード違い・SNSだけの会員で同じ応答）／同じメールアドレス＋接続元で5回失敗すると、6回目は正しいパスワードでも 429 と規定の文言（秒数つき）／別のメールアドレス・別の接続元は影響を受けない／1分後は再び試せる／5回目までに成功するとリセットされる
- auth ログアウト・セッション: ログアウトで Cookie が消え、同じ会員の別端末の Cookie も 401 になる／`me` は未ログインで `user: null`／削除された会員の Cookie は 401／別オリジン・`Origin` なしの POST は 403
- auth 再設定: 会員がいてもいなくても同じ応答で、会員がいるときだけ1通送る／送信が失敗しても同じ応答／1分以内の2回目は会員の有無によらず 429／正しいトークンでパスワードが変わり、古いセッションが 401 になる／トークンは2回使えない／60分経過・再発行後の古いトークン・別人のメールアドレスは 422「このリセットURLは無効です。」／メール未確認の会員が再設定するとSNSのIDがすべて外れ、確認済みの会員では外れない／別の接続元から同じアドレスに何度送っても、本人の接続元からの1回目は送れる
- auth パスワード更新: 成功すると新パスワードでログインでき、旧パスワードは 422、操作した端末はログインが続き、別端末の旧 Cookie は 401／現在のパスワード違いは 422「パスワードが正しくありません。」／SNSだけの会員は 403（500 にならない）／6回連続の間違いで 429
- episodes: 作成の境界（タイトル200可・201不可、5W1H1Dとポイント200可・201不可、起承転結400可・401不可、本文1000可・1001不可。絵文字・日本語・改行は1文字と数える）／タイトル・本文が空白だけなら 422／前後の空白は除かれる／公開状態を省くと公開／更新でも同じ入力検証／一覧は公開のみ・新しい順・10件ごと・`total` に非公開を含まない・`page=0` は 422・最終ページの先は空／詳細: 非公開は他人に 404・作成者と管理者に 200／更新は作成者のみ（他人の公開は 403、他人の非公開は 404、管理者も 403）／削除は作成者と管理者（他人の公開は 403、他人の非公開は 404）で、コメントといいねも消える／公開切り替えは作成者のみ（他人は 403／404）で、切り替え後に一覧から消える・戻る／mine は非公開を含む／commented はエピソード単位で重複せず、自分のコメントが新しい順、他人の非公開を含まず（管理者でも）、`total` も重複なしで数える／liked は他人の非公開を含まない（管理者でも）
- likes: 付ける→数1・もう一度付けても1・外す→0・もう一度外しても0／同時に2回付けても1件で両方成功／他人の非公開にはいいねできない（404）／いいねのURLに GET は 405 で数が変わらない／ランキングはいいね数順で、同数は新しい順、順位は2ページ目で11位から／会員を削除してもその人のいいねは数に残る
- comments: 投稿（1000文字は可、空・空白のみ・1001文字は 422）／一覧は古い順で投稿者の名前つき、自分のコメントだけ `can_delete`／削除は投稿者のみ（他人・管理者・エピソードの作成者は 403）／見られないエピソードには投稿も一覧取得もできない（404）／カードのコメント数に反映される／削除された会員のコメントは投稿者なしで返る／101件あるとき1ページ目は100件・2ページ目は1件
- users: ユーザーページのレベルが本文のバイト数どおり（日本語100文字=300XP、非公開も数える）／応答にメールアドレスとSNSのIDが無い／他人のエピソード一覧は公開のみ5件ずつ、本人は非公開込み10件ずつ／いいね・コメントした一覧は公開のみ（管理者が見ても同じ）／アカウント更新（名前・自己紹介・画像）／利用開始前の会員も更新できる／自己紹介1000文字は可・1001文字は 422／メールアドレス変更：現在のパスワードが正しければ変わって未確認に戻り、変更前のアドレスに通知が1通届き、別端末は 401、操作した端末は続く／現在のパスワードなし・違いは 422 で、6回連続の間違いは 429／重複は 422／SNSだけの会員は変更できない／6回目の変更は 429／画像の拒否（SVG・画像を装った HTML・1MB超）は登録・アカウント更新・管理者更新の3つの入口とも 422 で保存されない／アバター取得は `image/webp` と長期キャッシュ・`nosniff` を返す・未設定は 404／削除済み会員のエピソードは作成者 null で返る
- admin: 一覧（50件ずつ）・更新・削除・ロール付与と削除／更新で重複メールは 422・メールアドレスを変えると未確認に戻る・SNSだけの会員のメールアドレスは変えられない（422）／付与済みロールの再付与・未所持ロールの削除は成功（結果は変わらない）／自分自身の削除と自分の `admin` 削除は 422／会員を削除してもエピソードとコメントは残る／`INITIAL_ADMIN_EMAIL`：確認済みで管理者0人のときログインで付く・未確認なら付かない・管理者がすでにいれば付かない・設定が空なら誰にも付かない・メール確認の完了時にも付く
- ai: 成功で本文を返し回数が1増える／20回目は成功・21回目は 429 と規定の文言／24時間より前の分は数えない／サイト全体の上限ちょうどは成功・超過は 429／19回使用済みで同時に2回呼ぶと成功は1回だけ／Claude 側のエラー・タイムアウト・拒否・`max_tokens` 打ち切り・本文なしは 502 で、回数は数える／キー未設定は 503／201文字の項目は 422／1001文字以上の生成文は1000文字で切る／Claude クライアントは指定のモデル・`max_tokens`・指示文でリクエストし、応答から本文を取り出す（HTTPの境界を差し替えて検証）
- oauth: redirect が `state` と PKCE 付きで各社の認可URLへ移し、Cookie を付ける／callback 成功（新規・既存・紐づけ）で `/episode` へ移り、セッション Cookie が付き、新規会員は利用開始済みで一般ロールを持つ／同じSNS IDで2回目は同じ会員／Google の確認済みメールで、確認済みの既存会員に紐づく／相手が未確認の会員なら紐づかず、その会員のメールアドレスが外れ、新しい会員ができる（攻撃の再現：確認済みの会員が Google と連携 → メールアドレスを被害者のものに変更 → 被害者が X でログイン → 被害者は別の新しい会員になり、攻撃者の Google ログインでは被害者の会員に入れない）／`email_verified` が偽ならメールアドレスを保存せず紐づけもしない／LINE はメールアドレスを保存せず、同じアドレスの会員がいても別の会員になる／LINE で作った会員は `INITIAL_ADMIN_EMAIL` と関係なく管理者にならない／メールアドレスなしの会員を2人作れる／紐づけ先が同じプロバイダの別IDを持つときは `/login?error=` へ／`error=access_denied`・state 不一致・state Cookie なし・トークン交換の失敗・設定なしは `/login?error={provider}` へ（外部へのHTTPは境界を差し替え）
- contact: 保存され、管理者宛（Reply-To が送信者）と送信者宛の2通が送られる／件名255・本文1000・メールアドレス255文字は可、1つ超えると 422／必須欠け・不正なメールアドレス・改行入りのメールアドレスは 422／同じ接続元で6回目、同じ送信者アドレスで4回目は 429／管理者宛の送信失敗は 502 でも保存は残る／送信者宛だけ失敗は 201 で `mail_sent: false`
- sitemap: トップと公開エピソードの `/episode/show/{id}` を含み、非公開を含まない／上限を超えた分は新しい順に切り捨てて警告を記録し、上限ちょうどでは記録しない
- 基盤: マイグレーションを空のDBに適用でき、モデルの定義と差分がない／2つの接続から同時に適用しても1回だけ適用され、どちらも成功する／422 の応答に入力値（パスワードなど）が含まれない／500 の応答は固定の文言と `request_id` だけ／本番設定で必須の設定が欠けていると全APIが 503／`/api/health` は真偽値だけを返す

### 単体（Vitest）`frontend/tests/unit/`

- episodes/summary: 空でない項目だけを「、」でつなぐ・全部空なら空文字・空白だけの項目は除く
- episodes/kishotenketsu: 4項目を改行でつなぐ（空の項目があっても行は保つ）／各400文字なら1603文字のまま返す
- episodes/excerpt: 表示幅450ちょうど（全角225文字）は省略しない／全角226文字は225文字＋「...」に省略する／半角450文字は省略しない・451文字で省略／全角と半角の混在／絵文字（サロゲートペア）を途中で切らない
- episodes/medal: 1位👑・2位🥈・3位🥉・4位以降はなし
- episodes/share: 共有URLに「タイトル - 本文 #エピソード #epimaker」が URL エンコードされて入る（改行・`#`・`&` を含む本文）
- episodes/aiTitle: 末尾に「 (AI作成)」を付ける／すでに付いていれば付けない／193文字は付けて200文字・194文字は付けない
- users/badge: バッジのレベルから画像パスを求める
- lib/relativeTime: 0秒と未来→「1秒前」、59秒→「59秒前」、60秒→「1分前」、59分・60分（1時間前）、23時間・24時間（1日前）、6日・7日（1週間前）、29日（4週間前）・30日（1ヶ月前）、364日（12ヶ月前）・365日（1年前）
- lib/dates: 日付を日本時間の「年/月/日」にする（UTCで日付が変わる前後）
- lib/pageNumbers: 1ページだけなら空／先頭・末尾・現在±3と「...」の並び（1・中間・最終ページ）／「表示中： 11 から 20 件目、全： 25 件」の範囲
- lib/safeNext: `/episode/show/1` は通す／`//evil.example`・`https://evil.example`・`/\evil`・空は `/episode` にする
- lib/apiClient: 422 の欄ごとのエラーを取り出す・401／403（`email_unverified`）／404／429／5xx（`request_id` つき）を区別する

### E2E（Playwright）`e2e/tests/`

実行のたびにDBを作り直してシードを入れる（回数制限の記録も消える）。ログイン状態は会員ごとに保存して使い回し、ログアウト・パスワード変更・メールアドレス変更・削除のテストは専用の会員で行う（その会員の全端末がログアウトになるため）。

シード（`e2e/seed-data.json`）：管理者、一般会員A（本文の合計がちょうど500バイトになる公開エピソードと、非公開エピソードを持つ）、一般会員B、利用開始前の会員、エピソードを持たない会員、ランキング用のいいね、450を超える長い本文のエピソード。

- auth: 登録 → 確認待ち画面 → メールのリンクを開く → みんなの投稿に着く／利用開始前のまま会員ページを開くと確認待ち画面に戻され、再送すると規定の文言が出てメールが届く／ログイン失敗の文言／ログアウトするとトップに着く／ゲストが `/ranking` を開くとログイン画面に移り、ログイン後に `/ranking` へ戻る／利用開始前の会員が `/ranking` を開いてからメールのリンクを開くと、確認後に `/ranking` へ着く／ログイン済みで `/login`・`/register`・`/forgot-password` を開くと `/episode` へ移る／再設定：送信後の文言 → メールのリンク → 新しいパスワード → ログイン画面に「パスワードをリセットしました。」→ 新しいパスワードでログインできる
- episode: 作成画面は最初から「タイトルを入力してください。」が出ていて、入力すると消える／5W1H1D を入力すると要約が出る → 起承転結を反映 → 「投稿する」を連打しても1件だけ保存され、作成画面のまま欄が空になり規定の文言が出る → みんなの投稿と詳細（12項目・日付）に出る → 編集画面に【例】が無い → 保存すると編集画面のまま規定の文言 → 「非公開にする」で文言が出て、他の会員の一覧から消える → 削除は確認を取り消すと消えず、承認すると `/episode` に移って規定の文言が出る
- 入力エラー: 1001文字の本文で保存するとエラーが欄の下に出て、入力が残る
- カード: 長い本文は「...」と「続きを読む」が出て、押すと全文が出る／短い本文には出ない／コメント0件のカードに「コメント」が出ず、1件あると「コメント 1件」
- ai: 作成画面で「AIで生成」→ 待っている間はボタンが「生成中...」で押せない → 本文が入りタイトルに「 (AI作成)」が付き規定の文言が出る／編集画面ではタイトルが変わらない／Claude 役のスタブが失敗を返すと AI-03 の文言が出て入力が残る／上限に達した会員には AI-04 の文言が出る／操作中のブラウザの通信先はすべて自サイトで、ビルド成果物に Claude のキー（テスト用の値）が含まれない
- like・ranking: いいねで数と画像が変わる・もう一度押すと戻る／ランキングは見出し・順位「1位」〜・上位3件のメダルが出て、4位にはメダルがない
- comment: 投稿すると一覧に名前つきで出る／自分のコメントだけ「削除する」があり、消すと規定の文言が出る
- 一覧3画面: `/episode/myepisode`・`/mycomment`・`/mynice` が見出し・全文・日付・いいね・「返信 N件」／「コメントはまだありません。」・「コメントする」を出す／データのない会員には、それぞれ規定の0件の文言が出る
- 認可: 他人の非公開エピソードのURLを直接開くと「ページが見つかりません。」／他人の公開エピソードに編集・削除・公開切り替え・Xで共有が出ない（本人には出て、共有のリンク先が規定の形）／他人の編集画面のURLと、一般会員の `/profile/index` は「このページを表示する権限がありません。」／一般会員のメニューに「ユーザー一覧」がなく、管理者にはある／利用開始前の会員が `/profile/index` を開くと確認待ち画面
- profile: 会員Aのページに「レベル: 2」「0 / 510 XP」とバッジ1が出る／「全ての投稿」は本人には非公開の題名が出て、他人には出ない／「いいねした投稿」「コメントした投稿」に出るべき題名が出る／ページを送ってもタブが変わらない／自己紹介なしの会員は「自己紹介がありません。」／「アカウント編集」は本人にだけ出る／名前・自己紹介・画像を変えると「保存されました」が出て反映される／メールアドレスを変えると未確認の案内と再送リンクが出る／パスワードを更新して新しいパスワードでログインできる
- admin: ユーザー一覧 → 編集（パスワード更新欄がない）→ ロール表で持っているロールの「役割付与」と持っていないロールの「役割削除」が押せない → 付与・削除 → 会員の削除は確認を取り消すと消えず、承認すると一覧のまま規定の文言が出る → その人のエピソードが「削除されたユーザー」・リンクなし・バッジなしで表示される
- contact: ゲストの右上に「ログイン」「新規登録」／送信すると規定の文言が出て、管理者宛と送信者宛のメールが届く
- 静的ページ: トップ（UI-01 の文言とボタン、会員には「HOME」）／使い方（ゲストで開ける。節を開閉できる）／プライバシーポリシー・利用規約（節の見出しで開閉できる）／フッターの文言と規約へのリンク／`/sitemap.xml` が XML で返る／`/manifest.json` のアプリ名が EpiMaker／`/test` は「ページが見つかりません。」／service worker が登録されていない
- URL: UI-08 の全URLを直接開き、それぞれの見出しが出るか、規定の画面へ移る（表形式）
- スマートフォン幅: ハンバーガーメニューに名前とメールアドレスが出て、各ページへ移動できる／投稿・コメント・いいねを完走できる

E2E の対象外：SNSログインの実際の往復（外部プロバイダが要るため結合テストで検証する）。SNSボタンは6種の文言と行き先だけを E2E で確かめる。

## 6. 実装順

1. リポジトリ装置・要件定義・本プラン（このセッション）
2. プランの観点別レビュー（別セッションのサブエージェント5体を並列：設計整合・セキュリティ・運用・旧サイトとの抜け漏れ・テスト網羅）→ P0/P1 を反映 → 再レビュー（3周以内）
3. バックエンドの基盤（設定と検証・DB・マイグレーション・エラー応答・テスト基盤）— このセッション（上位モデル）
4. バックエンドの各機能を、失敗するテスト → 最小実装の順で：純粋関数（level・policy・prompt・matching など）→ auth → users → episodes・likes → comments → ai → contact → oauth → admin → sitemap — 認証・認可・AIは中核のためこのセッション（上位モデル）
5. フロントの基盤（ルーティング・ガード・APIクライアント・レイアウト）と純粋関数（失敗するテスト → 実装）— このセッション
6. フロントの各画面：失敗する E2E → 実装。旧サイトの文面を移すだけの静的ページ（使い方・プライバシーポリシー・利用規約）は安価なモデルのサブエージェントに委任し、それ以外はこのセッション
7. 全テスト通過後、観点別レビュー3体（design-reviewer・edge-case-reviewer・security-reviewer）を並列で走らせ、P0/P1 を修正（3周以内）
8. 実機確認（ブラウザで主要フローを通す）→ README（セットアップ・デプロイ・バックアップ・切り替え手順）・Vercel 設定・CI → コミット

## 7. コミット前テスト実行

- `cd backend && uv run ruff check . && uv run ruff format --check . && uv run pytest` — リントと全単体・結合テスト
- `cd frontend && npm run lint && npm run test && npm run build` — リント・単体テスト・型検査つきビルド
- `cd e2e && npm test` — 全E2E

## 8. スコープ外

- 旧サイト（MySQL）からのユーザー・投稿データの移行
- アカウントの自己削除、退会
- オフライン動作（service worker）
- SNSログインで取得したプロフィール画像の取り込み
- 管理画面でのお問い合わせ履歴の閲覧（旧サイトにも無い）
- エラーの外部収集サービスとの連携、定期バックアップの自動化（README に手動の手順を書く）
- Vercel プロジェクトの作成・環境変数の登録・各SNSの開発者コンソールでの設定・メール送信元ドメインの認証（手順を README に書く）
