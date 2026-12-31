import type { ReactNode } from "react";

type Props = {
  label: ReactNode;
  htmlFor: string;
  errors?: string[];
  hint?: ReactNode;
  children: ReactNode;
};

// ラベル・入力欄・エラー文言をひとまとめにする（エラーは欄の下に出す）
export function FormField({ label, htmlFor, errors, hint, children }: Props) {
  return (
    <div>
      <label htmlFor={htmlFor} className="mb-1 block text-sm font-semibold text-slate-700">
        {label}
      </label>
      {children}
      {hint ? <div className="mt-1 text-sm">{hint}</div> : null}
      <FieldErrors id={`${htmlFor}-error`} errors={errors} />
    </div>
  );
}

export function FieldErrors({ id, errors }: { id?: string; errors?: string[] }) {
  if (!errors || errors.length === 0) return null;
  return (
    <ul id={id} role="alert" className="mt-1 space-y-0.5 text-sm text-red-600">
      {errors.map((error) => (
        <li key={error}>{error}</li>
      ))}
    </ul>
  );
}
