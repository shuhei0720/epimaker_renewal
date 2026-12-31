const DEFAULT_AVATAR = "/img/avatar-default.svg";

type Props = { src: string | null | undefined; size?: "sm" | "md" | "lg" | "xl"; alt?: string };

const SIZES = { sm: "h-8 w-8", md: "h-12 w-12", lg: "h-16 w-16", xl: "h-28 w-28" };

// プロフィール画像。未設定・削除された会員は既定の画像にする
export function Avatar({ src, size = "md", alt = "" }: Props) {
  return (
    <img
      src={src ?? DEFAULT_AVATAR}
      alt={alt}
      className={`${SIZES[size]} shrink-0 rounded-full bg-slate-200 object-cover`}
      onError={(event) => {
        if (!event.currentTarget.src.endsWith(DEFAULT_AVATAR)) {
          event.currentTarget.src = DEFAULT_AVATAR;
        }
      }}
    />
  );
}
