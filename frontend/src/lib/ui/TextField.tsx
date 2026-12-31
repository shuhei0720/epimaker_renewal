import type { InputHTMLAttributes, ReactNode } from "react";
import { FormField } from "./FormField.tsx";

type Props = {
  id: string;
  label: ReactNode;
  type: "text" | "email" | "password";
  value: string;
  onChange: (value: string) => void;
  errors?: string[];
  hint?: ReactNode;
  autoComplete?: InputHTMLAttributes<HTMLInputElement>["autoComplete"];
  autoFocus?: boolean;
  disabled?: boolean;
};

// ラベル付きの1行の入力欄。入力のたびに、新しい値だけを onChange に渡す
export function TextField({
  id,
  label,
  type,
  value,
  onChange,
  errors,
  hint,
  autoComplete,
  autoFocus,
  disabled,
}: Props) {
  return (
    <FormField label={label} htmlFor={id} errors={errors} hint={hint}>
      <input
        id={id}
        type={type}
        autoComplete={autoComplete}
        autoFocus={autoFocus}
        className="field"
        disabled={disabled}
        value={value}
        onChange={(event) => onChange(event.target.value)}
      />
    </FormField>
  );
}
