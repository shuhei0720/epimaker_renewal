import { Link } from "react-router";
import { HOME_PATH } from "../../lib/safeNext.ts";
import { useAuth } from "../../lib/useAuth.ts";

const INTRO = [
  "このサイトでは、日記感覚でエピソードトークを作ることができます。",
  "日常にはあなただけの人生一度だけのエピソードが日々起こっていますが、それは徐々に記憶から薄れ無くなっていきます。",
  "そこで、このサイトに記録することであなただけの物語を作っていきましょう！",
  "さらに、作成画面に沿ってエピソードを作ることで、起承転結に整理されたきれいなエピソードになり、人と話すとき話が上手な人と思われるようになるかもしれません。",
  "【new!】 AIでエピソードを作成できる機能をリリースしました。ぜひ、AIエピソード作成を使いこなしてください！",
];

const gradientText =
  "bg-gradient-to-r from-pink-500 via-blue-500 to-green-500 bg-clip-text text-transparent";

// トップ（UI-01）
export function WelcomePage() {
  const { user, isLoading } = useAuth();
  return (
    <div className="min-h-screen bg-white">
      <nav aria-label="トップのメニュー" className="hidden justify-end gap-4 px-6 py-4 sm:flex">
        {isLoading ? null : user ? (
          <Link to={HOME_PATH} className="text-sm text-slate-700 underline">
            HOME
          </Link>
        ) : (
          <>
            <Link to="/login" className="text-base font-bold text-slate-700 underline">
              ログイン
            </Link>
            <Link to="/register" className="text-base font-bold text-slate-700 underline">
              登録
            </Link>
          </>
        )}
      </nav>

      <main className="mx-auto max-w-6xl px-6 pt-6 pb-10 sm:pt-0">
        <div className="flex flex-col items-center gap-8 rounded-3xl bg-slate-50 p-6 md:flex-row md:p-10">
          <div className="w-full text-center md:w-2/5 md:text-left">
            <h1 className={`pb-2 text-4xl leading-tight font-semibold md:text-5xl ${gradientText}`}>
              EpiMaker
            </h1>
            <p className={`mt-3 text-xl leading-normal md:text-3xl ${gradientText}`}>
              AIを使って手軽にエピソードトークを作ることができます。
            </p>
            <div className="mt-8 flex flex-wrap justify-center gap-3 md:justify-start">
              <Link to="/contact/create" className="btn bg-emerald-600 text-white hover:bg-emerald-700">
                お問い合わせ
              </Link>
              <Link to="/register" className="btn bg-rose-600 text-white hover:bg-rose-700">
                ご登録はこちら
              </Link>
            </div>
            <div className="mt-3 flex justify-center md:justify-start">
              <Link to="/login" className="btn-primary">
                登録済みの方はこちら
              </Link>
            </div>
          </div>
          <div className="w-full md:w-3/5">
            <img
              src="/img/Designer.jpeg"
              alt="エピソードトークを楽しむイメージ"
              className="mx-auto w-5/6 rounded-lg shadow-xl md:mr-0"
            />
          </div>
        </div>

        <div className={`mt-10 rounded-xl border-2 border-slate-200 p-4 text-center leading-8 md:text-left ${gradientText}`}>
          {INTRO.map((line) => (
            <p key={line}>{line}</p>
          ))}
        </div>

        <footer className="pt-10 pb-6 text-center text-sm text-slate-500">@2024 EpiMaker</footer>
      </main>
    </div>
  );
}
