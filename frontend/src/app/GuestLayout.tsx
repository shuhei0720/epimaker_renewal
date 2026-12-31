import type { ReactNode } from "react";
import { Link, Outlet } from "react-router";
import { FlashMessage } from "../lib/flash.tsx";

// ログイン・登録・再設定・お問い合わせ・規約類の枠。上部のロゴからトップへ戻れる（UI-03）
export function GuestLayout() {
  return (
    <div className="flex min-h-screen flex-col items-center px-4 py-8">
      <Link to="/" aria-label="EpiMaker トップへ">
        <img src="/img/logo.png" alt="EpiMaker" className="h-20 w-20 rounded-2xl shadow-sm" />
      </Link>
      <main className="mt-6 w-full">
        <Outlet />
      </main>
    </div>
  );
}

// 枠の中のカード。幅は用途で変える（入力フォームは狭く、文章は広く）
export function GuestCard({
  title,
  children,
  size = "narrow",
}: {
  title?: string;
  children: ReactNode;
  size?: "narrow" | "wide";
}) {
  return (
    <div className={`card mx-auto w-full p-6 sm:p-8 ${size === "narrow" ? "max-w-md" : "max-w-3xl"}`}>
      {title ? <h1 className="mb-5 text-xl font-bold text-slate-900">{title}</h1> : null}
      <FlashMessage />
      {children}
    </div>
  );
}
