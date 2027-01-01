# プラン: リポジトリの整理（動きを変えないリファクタリング）

状態: 実施済み | 元資料: docs/rules/architecture.md・testing.md・logging.md、.claude/plans/epimaker-renewal.md

## 1. 概要

本番稼働を始めたあとの仕上げとして、コード・テスト・文書を読みやすく整える。
画面の見た目と文言、API の応答、ログ、データベースに書く値は一切変えない。

## 2. 背景

- 実装とレビューを重ねるうちに、同じ形のコードが複数の画面・機能に残った（入力欄、アカウント編集、回数制限の判定など）
- ルール（architecture.md）から外れた置き場所が少しあった（router の中の応答の組み立て、画面の中の API 呼び出し、`app/` に置いた機能のフック）
- 本番稼働後に古くなった文書の記述が残っていた（「Vercel での動作は未確認」「実装中」、存在しないファイル名など）
- 使われていない引数・設定・`# noqa`、役目を終えた E2E の準備が残っていた

## 3. 詳細設計

### 3.1 方針

- 変えてよいのは、コードの置き場所・分け方・名前と、文書の記述だけ。利用者と運用者から見える動きは変えない
- 共通化するのは「同じ理由で同時に変わるもの」だけ。たまたま形が似ているだけのもの（SNSごとの設定、機能ごとの入力の型、テーブル定義）は、そのまま各機能に置く（architecture.md「安易に共通化しない」）
- 新しく切り出した副作用のない関数には、単体テストを先に書く（testing.md）
- 既存のテストの期待値は変えない。変えるのは、移動・改名に伴う import と呼び出し方だけ（例外は4章）

### 3.2 フロントエンド `frontend/`

- 入力欄：ラベル付きの1行入力を `src/lib/ui/TextField.tsx` にまとめ、7画面の16か所を置き換える（出力する HTML は同じ）
- アカウント編集（本人用 `users/ProfilePage.tsx` と管理者用 `admin/UserEditPage.tsx`）の重複を `users/` にまとめる
  - `accountRules.ts`：入力値の型 `AccountValues`、初期値を作る `toAccountValues`、送信前の確認 `accountProblems`（副作用なし）
  - `useAccountDraft.ts`：編集中の入力・送信前の確認・保存後の作り直し
  - `SectionHeader.tsx`：区画の見出し
  - 選べる画像の種類は `avatarRules.ts` の `AVATAR_ACCEPT` の1か所に置く
- URL の番号の読み取り（4画面が、3つのファイルに書かれた同じ正規表現を使っていた）を `src/lib/recordId.ts` の `parseId` と `src/lib/ui/useIdParam.ts` にまとめる
- 取得結果の名前（`"users"`・`"episodes"`・`"comments"`）は、各機能の `api.ts` の定数（`USERS_KEY`・`EPISODES_KEY`・`COMMENTS_KEY`）を使う
- 画面に出すコメントを決める処理を `comments/visibleComments.ts`（副作用なし）へ切り出す
- 「非公開」の印（`PrivateChip`）は `episodes/EpisodeCardView.tsx` の1か所に置き、詳細画面でも同じものを使う（同じ見た目を2か所に書いていた）
- API 呼び出しは各機能の `api.ts` に置く：`contact/api.ts` を新設、ログアウトを `auth/api.ts` へ。`app/useLogout.ts` は `features/auth/useLogout.ts` へ移す
- 渡されることのない引数を消す（一覧のページ番号のパラメータ名、`EpisodeForm` の `onSaved` の引数）。同じファイルの中でしか使わない `export` を外す
- `auth/nextPath.ts` は、中身に合わせて `rememberedNext.ts` に改名する
- 実装と食い違っていたコメントを直す（`useAuth.ts`・`GuestLayout.tsx`・`router.tsx`・`AppLayout.tsx`・`admin/UserListPage.tsx`）

### 3.3 バックエンド `backend/`

- コメントの応答の組み立てを router から `comments/comment_view.py` へ移す（組み立て専用ファイル）
- 「回数を数えて、超えていたら 429」を `lib/rate_limit.py` の `enforce` にまとめる（数える対象の名前・順番・上限は変えない）
- `lib/request_context.py` のミドルウェアを、同じファイルの中の小さな関数に分ける（判定の順番・応答・ヘッダーは同じ。想定外エラーのログ `request.unhandled` は名前とキーが同じで、`trace` に出る関数名だけが、呼び出しが浅い場合に変わりうる）
- 会員情報の更新（本人・管理者）を `users/service.py` から `users/profile_update.py` へ切り出す
- 「会員がいなければ 404」を `users/service.py` の `require_existing_user` の1か所にまとめる（router と `profile_view.py` に同じ処理があった。認証の依存 `require_user`（未ログインなら 401）と紛れない名前にする）
- 入出力の型の置き場所をそろえる（`ProfileOut`・`AdminUpdateOut` → `users/schemas.py`、`JsonBody` → `lib/validation.py`、`CardPage` → `episodes/schemas.py`）
- `start_session` は会員をそのまま受け取る（6か所の呼び出しが同じ形だったため）
- エピソードの絞り込み条件（作成者）は repository の `authored_by` を通す。`get_mailer` は設定を依存として受け取る。`clock.py` は `get_now` の1本にする
- 効いていなかった `# noqa` を整理し、`except Exception` を検査する規則（BLE）を有効にする

### 3.4 テスト

- フロントの単体テストを `src/` と同じ構成に置き直す（`tests/unit/features/…`）
- バックエンドの結合テストを機能名ごとに分ける（お問い合わせとサイトマップ、いいねとコメント）。テスト補助の重複を `tests/support/` に寄せる
- E2E：`auth.spec.ts`（500行超）を流れごとに4本に分ける。同じ入力操作・同じ応答の差し替えをヘルパーにまとめる。使われていない準備（会員1人分のログイン状態づくり、スタブの未使用の口）と設定を消す
- E2E のポート番号（アプリ・メール受け・AIのスタブ）は `e2e/ports.ts` の1か所で決め、Playwright が環境変数で `e2e/support/` の各スクリプトへ渡す（各スクリプトは既定値を持たず、渡されなければ起動しない。空文字の環境変数は既定値として扱う）
- テスト名と期待値は変えない（例外は4章）

### 3.5 文書・設定

- README・`epimaker-renewal.md`（プラン）・`logging.md`・`testing.md`・AGENTS.md・`.env.example`・要件定義・`.gitignore` の、実装や現状と食い違う記述を直す

### 3.6 見送るもの

- SNSごとの設定（Google と LINE の16行の重複）、AI とエピソードの入力の型、テーブル定義の重複：機能ごとに独立して変わるものなので共通化しない
- `EpisodeForm.tsx` の中の繰り返し、認証の各画面に残るフォームの骨組み：宣言的な並びで、まとめると読みにくくなる
- 回数制限の名前・ログの名前の不揃い：変えると数えている途中の回数やログの検索に影響する（動きの変更になる）
- `auth/service.py`・`auth/router.py`・`test_oauth.py` の分割：1つの機能の手続きが順に並んでいるだけで、分けても読みやすくならない

## 4. テスト影響範囲

- 既存のテストは、移動・改名に伴う import と呼び出し方だけを書き換える。期待値は変えない
- 例外が2件。1件目：`tests/integration/test_contact.py` の「同じ接続元からは1時間に5回まで」に、`Retry-After` の確認を1つ足す（5章。確認を増やすだけで、既存の確認は変えない）
- 2件目：`tests/unit/features/auth/test_session.py` の「開発環境では Secure を付けない」は、実行時の環境変数 `APP_ENV` に結果が左右されていた（`uv run pytest tests/unit` だけを流すと落ちた）。テストの中で環境を明示する
- E2E は、使われていない準備を1件消す分だけ件数が減る（115 → 114）。それ以外のテスト名の集合は変わらない

## 5. 新規テストケース

結合（pytest）`backend/tests/integration/`
- lib/rate_limit（`enforce`）：上限ちょうどまでは通し、超えたら 429 と規定の文言で断る／断るときは期間の残り秒数を `Retry-After` で知らせる／期間が明ける直前までは断り、明けたら再び通す（既存のテストに `Retry-After` を確かめるものが無かったため）
- contact：回数制限で断る応答のヘッダー `Retry-After` に残り秒数が入る（既存の「同じ接続元からは1時間に5回まで」に確認を1つ足す。共通処理の分割で、ヘッダーが応答まで届かなくなる変更を検知するため）

単体（Vitest）`frontend/tests/unit/`
- lib/recordId：1以上の整数は数にする／16桁までは読む・17桁は読まない／0 と先頭の 0・数字以外・値なしは番号にしない
- features/users/accountRules：保存内容を入力欄の初期値にする／メールアドレスを持つ会員が空にしたら欄のエラー／変えられない会員（メールアドレスを持っていても）・まだ持たない会員の空欄は誤りにしない／大きすぎる画像はほかの誤りと同時に出す
- features/comments/visibleComments：読み込み済みをそのままの順で出す／投稿した分は取り直しが届くまで末尾に足す／取り直しで届いた分は二重に出さない／すべて読み込み済みで投稿より後に取り直してあれば出さない／読み込んでいないページがある間は出し続ける／削除した分は出さない

## 6. 実装順

1. 現状の計測（未使用コード・重複・複雑さ）と、領域ごとの下調べ（画面・サーバー・テストと文書）
2. 画面側：テスト（Red）→ 切り出し → 置き換え
3. サーバー側と E2E：項目ごとに関係するテストを通しながら進める
4. 文書の修正
5. 全テスト通過後、観点別レビュー3体（design・edge-case・security）→ P0/P1 を修正（3周以内）
6. コミット → CI とデプロイの確認 → 本番で主要な画面を開いて確かめる

## 7. コミット前テスト実行

- `cd backend && uv run ruff check . && uv run ruff format --check . && uv run pytest`
- `cd frontend && npm run lint && npm run test && npm run build`
- `cd e2e && npm test`

## 8. スコープ外

- 機能の追加・画面の見た目や文言の変更
- データベースの構造の変更（マイグレーションは追加しない）
- 依存パッケージの更新

## 9. 追補：本番サービスとしての仕上げ

1〜8 はコードの整理が中心で、README と文書は「作り直しの記録」の形のまま残っていた。稼働中のサービスの説明として整える。

- `README.md` を入口（何のサービスか・構成・文書の案内・手元での動かし方）に絞り、本番の運用を `docs/operations.md`、公開の手順を `docs/deployment.md` に分ける
- 要件定義・設計書・コードのコメントから、いまは確かめようのない「旧サイトと同じ」という説明を無くし、いまの出典（要件の番号・ファイル）で説明する。経緯と、変えた点の記録（設計書 2章・要件定義 5章など）は残す
- 中身が空だった `frontend/public/favicon.ico` を、ロゴの紋章から作ったアイコンにする
- `robots.txt` の `Sitemap:` を完全なURLにする（相対パスは検索エンジンに読まれない）
- データベースの書き出し（`*.sql`・`*.dump`）を `.gitignore` に入れ、会員の情報が公開リポジトリに入る事故を防ぐ
- Node.js の版を `frontend/package.json` の `engines` の1か所で決める（本番のビルドは 26、CI は 22 と食い違っていた）

テスト：E2E `static.spec.ts` に、favicon が中身のある ICO であること（新規1件）と、`robots.txt` の `Sitemap:` が完全なURLであること（既存のテストに確認を追加）を足す。
