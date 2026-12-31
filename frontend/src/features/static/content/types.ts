// 静的ページ（サイトの使い方・プライバシーポリシー・利用規約）の文面の形。
// 文面はデータとして持ち、表示は StaticDocumentView が担う。

export type Block =
  | { type: "paragraph"; text: string } // 改行は "\n" で表す
  | { type: "subheading"; text: string }
  | { type: "list"; ordered: boolean; items: string[] }
  | { type: "image"; src: string; alt: string }
  | { type: "link"; text: string; to: string };

export type Section = {
  heading: string;
  blocks: Block[];
};

export type StaticDocument = {
  title: string;
  lead: Block[]; // 最初の節より前に出す文
  sections: Section[]; // 見出しを押して開閉する節
  closing: Block[]; // 最後の節より後に出す文（制定日など）
};
