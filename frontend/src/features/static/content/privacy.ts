// プライバシーポリシーの文面（UI-05）。利用者への約束なので、言い回しだけの目的で書き換えない
import type { StaticDocument } from "./types.ts";

export const PRIVACY: StaticDocument = {
  title: "プライバシーポリシー",
  lead: [
    { type: "paragraph", text: "本プライバシーポリシーは、当サイト（以下「当サイト」）が、ユーザー（以下「ユーザー」）の個人情報をどのように収集、使用、共有するかについて説明するものです。" },
  ],
  sections: [
    {
      heading: "収集する情報",
      blocks: [
        { type: "paragraph", text: "当サイトは、以下の情報を収集することがあります：" },
        {
          type: "list",
          ordered: false,
          items: [
            "ユーザー名",
            "メールアドレス",
            "パスワード",
            "ユーザー画像",
            "投稿されたエピソード",
            "IPアドレス",
            "クッキーおよびトラッキング情報",
          ],
        },
      ],
    },
    {
      heading: "情報の使用",
      blocks: [
        { type: "paragraph", text: "収集した情報は、以下の目的で使用されます：" },
        {
          type: "list",
          ordered: false,
          items: [
            "サービスの提供および改善",
            "ユーザーサポートの提供",
            "サービスの利用状況の分析",
            "マーケティングおよびプロモーション",
            "不正行為の検出および防止",
          ],
        },
      ],
    },
    {
      heading: "情報の共有",
      blocks: [
        { type: "paragraph", text: "当サイトは、以下の場合に限り、ユーザーの情報を第三者と共有することがあります：" },
        {
          type: "list",
          ordered: false,
          items: [
            "ユーザーの同意がある場合",
            "法律に基づく場合",
            "サービス提供のために必要な場合",
          ],
        },
      ],
    },
    {
      heading: "セキュリティ",
      blocks: [
        { type: "paragraph", text: "当サイトは、ユーザーの個人情報を保護するために適切なセキュリティ対策を講じます。ただし、インターネット上の通信は完全に安全であるとは限らないため、そのリスクを理解してください。" },
      ],
    },
    {
      heading: "クッキー",
      blocks: [
        { type: "paragraph", text: "当サイトは、ユーザーの利便性向上のためにクッキーを使用します。クッキーの使用を希望しない場合は、ブラウザの設定を変更することでクッキーを無効にできます。" },
      ],
    },
    {
      heading: "利用者の権利",
      blocks: [
        { type: "paragraph", text: "ユーザーは、自身の個人情報へのアクセス、訂正、削除を要求する権利があります。これらの要求は、下記の連絡先までご連絡ください。" },
      ],
    },
    {
      heading: "変更通知",
      blocks: [
        { type: "paragraph", text: "本プライバシーポリシーは、必要に応じて変更されることがあります。変更があった場合、当サイト上に掲載します。" },
      ],
    },
    {
      heading: "お問い合わせ",
      blocks: [
        { type: "paragraph", text: "プライバシーポリシーに関するお問い合わせは、以下の連絡先までお願いいたします：" },
        { type: "paragraph", text: "メール：shuhei10720@gmail.com" },
      ],
    },
  ],
  closing: [],
};
