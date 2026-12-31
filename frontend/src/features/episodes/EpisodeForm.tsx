import { useState } from "react";
import type { ReactNode } from "react";
import { FormError } from "../../lib/ui/FormError.tsx";
import { FieldErrors } from "../../lib/ui/FormField.tsx";
import { useSubmit } from "../../lib/useSubmit.ts";
import { AiGenerateButton } from "../ai/AiGenerateButton.tsx";
import { withAiSuffix } from "./aiTitle.ts";
import {
  EMPTY_VALUES,
  FIVE_W_FIELDS,
  FORM_FIELD_NAMES,
  POINT_FIELD,
  STORY_FIELDS,
} from "./fields.ts";
import { composeBody } from "./kishotenketsu.ts";
import { buildSummary } from "./summary.ts";
import type { EpisodeDetail, EpisodeFormValues } from "./types.ts";

type Props = {
  mode: "create" | "edit";
  initial: EpisodeFormValues;
  send: (values: EpisodeFormValues, isPublic: boolean) => Promise<EpisodeDetail>;
  onSaved: (saved: EpisodeDetail) => void;
};

const BODY_MAX = 1000;

function Label({ htmlFor, children }: { htmlFor: string; children: ReactNode }) {
  return (
    <label htmlFor={htmlFor} className="block text-base font-semibold text-blue-800 sm:text-lg">
      {children}
    </label>
  );
}

function Example({ text }: { text: string }) {
  return <p className="mt-1 text-sm text-green-600">【例】{text}</p>;
}

function SectionTitle({ children }: { children: ReactNode }) {
  return <h2 className="text-base font-semibold text-blue-800 sm:text-lg">{children}</h2>;
}

// 作成画面と編集画面で共通の入力フォーム（EP-01〜04・EP-08）
export function EpisodeForm({ mode, initial, send, onSaved }: Props) {
  const creating = mode === "create";
  const [values, setValues] = useState<EpisodeFormValues>(initial);
  const [isPublic, setIsPublic] = useState(true);
  // 生成の結果が、投稿して空になったフォームへ入らないよう、生成を待つ間は投稿を止める
  const [generating, setGenerating] = useState(false);
  const set = (name: keyof EpisodeFormValues) => (value: string) =>
    setValues((current) => ({ ...current, [name]: value }));

  const form = useSubmit(
    (input: { values: EpisodeFormValues; isPublic: boolean }) => send(input.values, input.isPublic),
    {
      fields: FORM_FIELD_NAMES,
      onSuccess: (saved) => {
        if (creating) {
          setValues(EMPTY_VALUES);
          setIsPublic(true);
        }
        onSaved(saved);
      },
    },
  );

  const titleMissing = values.title.trim() === "";
  const summary = buildSummary(FIVE_W_FIELDS.map((field) => values[field.name]));
  const bodyLength = [...values.body].length;
  const errors = form.fieldErrors;
  const describedBy = (name: string) => (errors[name] ? `${name}-error` : undefined);

  return (
    <form
      noValidate
      className="space-y-6"
      onSubmit={(event) => {
        event.preventDefault();
        if (generating || (creating && titleMissing)) return;
        form.submit({ values, isPublic });
      }}
    >
      <AiGenerateButton
        input={{
          when_text: values.when_text,
          where_text: values.where_text,
          who_text: values.who_text,
          what_text: values.what_text,
          do_text: values.do_text,
          why_text: values.why_text,
          how_text: values.how_text,
        }}
        onPendingChange={setGenerating}
        disabled={form.isPending}
        onGenerated={(body) =>
          setValues((current) => ({
            ...current,
            body,
            title: creating ? withAiSuffix(current.title) : current.title,
          }))
        }
      />

      <FormError message={form.formError} />

      <section className="card space-y-4 p-4 sm:p-6">
        <p className="text-sm font-semibold text-green-600 sm:text-base">
          ※個人名などは抽象的な表現にしてください。【例】同級生の田中（偽名）くん
        </p>
        <div>
          <Label htmlFor="title">■タイトル(必須)</Label>
          {creating ? (
            <p className="mt-1 text-sm font-semibold text-blue-800">
              (遊び、ニュース、季節、友達、旅、健康、仕事、学校、家族、恋人、住居、食事、etc...)
            </p>
          ) : null}
          <input
            id="title"
            type="text"
            className="field mt-2"
            value={values.title}
            aria-describedby={describedBy("title")}
            onChange={(event) => set("title")(event.target.value)}
          />
          {creating ? <Example text="調子乗りの友達" /> : null}
          <FieldErrors id="title-error" errors={errors.title} />
        </div>
      </section>

      <section className="card space-y-4 p-4 sm:p-6">
        <SectionTitle>■5W1H1Dに整理する</SectionTitle>
        {[...FIVE_W_FIELDS, POINT_FIELD].map((field) => (
          <div key={field.name}>
            <Label htmlFor={field.name}>{field.label}</Label>
            <input
              id={field.name}
              type="text"
              className="field mt-2"
              value={values[field.name]}
              aria-describedby={describedBy(field.name)}
              onChange={(event) => set(field.name)(event.target.value)}
            />
            {creating ? <Example text={field.example} /> : null}
            <FieldErrors id={`${field.name}-error`} errors={errors[field.name]} />
          </div>
        ))}
        <p
          data-testid="summary"
          aria-live="polite"
          className="min-h-6 rounded-lg bg-slate-50 px-3 py-2 text-sm break-words text-slate-700 empty:hidden"
        >
          {summary}
        </p>
      </section>

      <section className="card space-y-4 p-4 sm:p-6">
        <SectionTitle>■起承転結にまとめて、フリとオチを作る</SectionTitle>
        {STORY_FIELDS.map((field) => (
          <div key={field.name}>
            <Label htmlFor={field.name}>{field.label}</Label>
            <textarea
              id={field.name}
              rows={2}
              className="field mt-2"
              value={values[field.name]}
              aria-describedby={describedBy(field.name)}
              onChange={(event) => set(field.name)(event.target.value)}
            />
            {creating ? <Example text={field.example} /> : null}
            <FieldErrors id={`${field.name}-error`} errors={errors[field.name]} />
          </div>
        ))}
        <div>
          <button
            type="button"
            className="btn bg-red-700 text-white hover:bg-red-800"
            onClick={() => set("body")(composeBody(values))}
          >
            起承転結の内容を反映
          </button>
          <p className="mt-1 text-sm text-green-600">※下記エピソードの内容をクリアして反映します。</p>
        </div>
      </section>

      <section className="card space-y-4 p-4 sm:p-6">
        <div>
          <Label htmlFor="body">■足りない所を補足して完成！（必須）</Label>
          <textarea
            id="body"
            rows={8}
            className="field mt-2"
            value={values.body}
            aria-describedby={describedBy("body")}
            onChange={(event) => set("body")(event.target.value)}
          />
          <p
            className={`mt-1 text-right text-xs ${bodyLength > BODY_MAX ? "font-semibold text-red-600" : "text-slate-500"}`}
          >
            {bodyLength} / {BODY_MAX}
          </p>
          <FieldErrors id="body-error" errors={errors.body} />
        </div>

        {creating ? (
          <div className="flex items-center gap-2">
            <label htmlFor="status" className="text-sm font-semibold text-slate-700">
              公開状態:
            </label>
            <select
              id="status"
              className="field w-auto"
              value={isPublic ? "public" : "private"}
              onChange={(event) => setIsPublic(event.target.value === "public")}
            >
              <option value="private">非公開</option>
              <option value="public">公開</option>
            </select>
          </div>
        ) : null}

        <div className="flex flex-wrap items-center gap-4">
          <button
            type="submit"
            className="btn-primary px-6"
            disabled={form.isPending || generating || (creating && titleMissing)}
          >
            {creating ? "投稿する" : "保存する"}
          </button>
          {creating && titleMissing ? (
            <p className="text-sm font-semibold text-red-600">タイトルを入力してください。</p>
          ) : null}
        </div>
      </section>
    </form>
  );
}
