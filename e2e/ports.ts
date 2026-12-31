// アプリと補助サーバーのポートは、ここ1か所で決める（同じ名前の環境変数で変えられる）。
// playwright.config.ts が環境変数で support/ の各スクリプトへ渡し、テストもここから読む
export const E2E_PORT = process.env.E2E_PORT || "8010";
export const MAIL_SINK_SMTP_PORT = process.env.MAIL_SINK_SMTP_PORT || "8025";
export const MAIL_SINK_HTTP_PORT = process.env.MAIL_SINK_HTTP_PORT || "8026";
export const CLAUDE_STUB_PORT = process.env.CLAUDE_STUB_PORT || "8027";
