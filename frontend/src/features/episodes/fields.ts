import type { EpisodeDetail, EpisodeFormValues, FiveWOneH } from "./types.ts";
import type { Kishotenketsu } from "./kishotenketsu.ts";

type FieldDef<K extends string> = { name: K; label: string; example: string; detailLabel: string };

// 5W1H1D（表示順＝要約の順）。文言の出典はこのファイル（EP-01）
export const FIVE_W_FIELDS: FieldDef<keyof FiveWOneH>[] = [
  { name: "when_text", label: "1.いつ？", example: "小学校の掃除時間", detailLabel: "いつ？ : " },
  { name: "where_text", label: "2.どこで？", example: "教室で", detailLabel: "どこで？：" },
  {
    name: "who_text",
    label: "3.だれが？",
    example: "トイレットペーパーを全身に巻いた友達が",
    detailLabel: "だれが？：",
  },
  { name: "what_text", label: "4.なにを？", example: "先生を", detailLabel: "なにを？：" },
  { name: "do_text", label: "5.どうした？", example: "怒らせた", detailLabel: "どうした？：" },
  {
    name: "why_text",
    label: "6.なぜ？",
    example: "間違って先生を驚かしたから",
    detailLabel: "なぜ？：",
  },
  {
    name: "how_text",
    label: "7.どのように？",
    example: "掃除用具入れから飛び出してきて",
    detailLabel: "どうやって？：",
  },
];

export const POINT_FIELD = {
  name: "point",
  label: "8.この話で一番共感してほしい、面白ポイントは？",
  example: "友達が調子に乗って、罰が当たるところ",
  detailLabel: "ポイント：",
} as const;

export const STORY_FIELDS: FieldDef<keyof Kishotenketsu>[] = [
  {
    name: "beginning",
    label: "9.起(フリ：導入)",
    example: "小学生のころ、すごく調子乗りな友達がいた。",
    detailLabel: "起：",
  },
  {
    name: "development",
    label: "10.承(フリ：起の情報を深める)",
    example: "「女子だけ体育館に集合」ってときに、こっそりついて行って怒られるようなお調子者だった。",
    detailLabel: "承：",
  },
  {
    name: "turn",
    label: "11.転(フリ：話の山場。聞き手の興味関心を惹く)",
    example:
      "ある日の掃除時間、その友達はトイレットペーパーを全身に巻いて掃除用具入れに隠れていた。何も知らない先生がやってきて掃除用具入れを開けた。",
    detailLabel: "転：",
  },
  {
    name: "conclusion",
    label: "12.結(オチ：最終的にどうなったか)",
    example: "するとその友達が飛び出してきて、先生ビックリ！友達はこっぴどく怒られた。",
    detailLabel: "結：",
  },
];

export const EMPTY_VALUES: EpisodeFormValues = {
  title: "",
  when_text: "",
  where_text: "",
  who_text: "",
  what_text: "",
  do_text: "",
  why_text: "",
  how_text: "",
  point: "",
  beginning: "",
  development: "",
  turn: "",
  conclusion: "",
  body: "",
};

export const FORM_FIELD_NAMES = Object.keys(EMPTY_VALUES);

// 保存済みのエピソードを、編集フォームの値にする（未入力は空文字）
export function toFormValues(episode: EpisodeDetail): EpisodeFormValues {
  const values = { ...EMPTY_VALUES };
  for (const key of Object.keys(values) as (keyof EpisodeFormValues)[]) {
    values[key] = episode[key] ?? "";
  }
  return values;
}
