import { useOAuthProviders } from "./oauthProviders.ts";
import { socialLoginHref } from "./socialLoginHref.ts";
import { visibleProviders } from "./visibleProviders.ts";

// next: ログイン後に開くページ（ログイン画面・登録画面の URL の next）
type Props = { action: "ログイン" | "登録"; next: string | null };

const PROVIDERS = [
  { id: "google", name: "Google", icon: "/img/google.png", tone: "bg-gray-600 hover:bg-gray-700" },
  { id: "line", name: "LINE", icon: "/img/line.png", tone: "bg-green-500 hover:bg-green-600" },
  { id: "x", name: "X", icon: "/img/X.png", tone: "bg-black hover:bg-gray-800" },
] as const;

export const PROVIDER_NAMES: Record<string, string> = Object.fromEntries(
  PROVIDERS.map((provider) => [provider.id, provider.name]),
);

// SNSログイン（AUTH-07）。認可画面へはページごと移動する。
// 設定済みのSNSだけを出す。1つも無ければ、下の区切り線ごと出さない
export function SocialButtons({ action, next }: Props) {
  const providers = visibleProviders(PROVIDERS, useOAuthProviders());
  if (providers.length === 0) return null;
  return (
    <>
      <div className="space-y-3">
        {providers.map((provider) => (
          <a
            key={provider.id}
            href={socialLoginHref(provider.id, next)}
            className={`flex w-full items-center justify-center rounded-full px-4 py-2 font-bold text-white transition ${provider.tone}`}
          >
            <img src={provider.icon} alt="" className="mr-2 h-6 w-6" />
            {provider.name}アカウントで{action}
          </a>
        ))}
      </div>
      <hr className="my-6 border-slate-200" />
    </>
  );
}
