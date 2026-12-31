import { useEffect, useRef, useState } from "react";
import type { ReactNode } from "react";
import { Link, NavLink, Outlet, useLocation } from "react-router";
import { useLogout } from "../features/auth/useLogout.ts";
import { FlashMessage } from "../lib/flash.tsx";
import { HOME_PATH } from "../lib/safeNext.ts";
import type { Account } from "../lib/types.ts";
import { useAuth } from "../lib/useAuth.ts";

type MenuItem = { to: string; label: string; end?: boolean };

function menuFor(user: Account): MenuItem[] {
  return [
    { to: "/episode", label: "みんなの投稿🌐", end: true },
    { to: "/ranking", label: "いいねランキング🏆" },
    { to: "/episode/create", label: "新規作成📄" },
    ...(user.is_admin ? [{ to: "/profile/index", label: "ユーザー一覧" }] : []),
    { to: "/manual", label: "サイトの使い方📚" },
  ];
}

const desktopLink = ({ isActive }: { isActive: boolean }): string =>
  `inline-flex items-center border-b-2 px-1 pt-1 text-sm font-medium transition ${
    isActive
      ? "border-brand-600 text-slate-900"
      : "border-transparent text-slate-500 hover:border-slate-300 hover:text-slate-700"
  }`;

const mobileLink = ({ isActive }: { isActive: boolean }): string =>
  `block border-l-4 py-2 pr-4 pl-3 text-base font-medium ${
    isActive
      ? "border-brand-600 bg-brand-50 text-brand-700"
      : "border-transparent text-slate-600 hover:bg-slate-50"
  }`;

function Navigation({ user }: { user: Account }) {
  const [menuOpen, setMenuOpen] = useState(false);
  const [accountOpen, setAccountOpen] = useState(false);
  const accountRef = useRef<HTMLDivElement>(null);
  const { logout, isPending: loggingOut } = useLogout();
  const items = menuFor(user);
  const profilePath = `/user/${user.id}`;

  useEffect(() => {
    if (!accountOpen) return;
    const close = (event: MouseEvent) => {
      if (!accountRef.current?.contains(event.target as Node)) setAccountOpen(false);
    };
    document.addEventListener("click", close);
    return () => document.removeEventListener("click", close);
  }, [accountOpen]);

  return (
    <nav aria-label="メインメニュー" className="border-b border-slate-200 bg-white">
      <div className="mx-auto flex h-16 max-w-6xl justify-between px-4">
        <div className="flex">
          <Link to={HOME_PATH} className="flex items-center" aria-label="EpiMaker みんなの投稿へ">
            <img src="/img/logo.png" alt="EpiMaker" className="h-10 w-10 rounded-lg" />
          </Link>
          <div className="hidden gap-6 sm:ml-8 sm:flex">
            {items.map((item) => (
              <NavLink key={item.to} to={item.to} end={item.end} className={desktopLink}>
                {item.label}
              </NavLink>
            ))}
          </div>
        </div>

        <div ref={accountRef} className="relative hidden items-center sm:flex">
          <button
            type="button"
            aria-haspopup="menu"
            aria-expanded={accountOpen}
            onClick={() => setAccountOpen((open) => !open)}
            className="inline-flex items-center gap-1 rounded-lg px-3 py-2 text-sm font-medium text-slate-600 hover:text-slate-900"
          >
            {user.name}
            <span aria-hidden="true" className="text-xs">
              ▾
            </span>
          </button>
          {accountOpen ? (
            <div
              role="menu"
              className="absolute top-14 right-0 z-20 w-48 rounded-xl border border-slate-200 bg-white py-1 shadow-lg"
            >
              <Link role="menuitem" to={profilePath} className="block px-4 py-2 text-sm hover:bg-slate-50">
                プロフィール👤
              </Link>
              <button
                type="button"
                role="menuitem"
                disabled={loggingOut}
                onClick={logout}
                className="block w-full px-4 py-2 text-left text-sm hover:bg-slate-50"
              >
                ログアウト
              </button>
            </div>
          ) : null}
        </div>

        <div className="flex items-center sm:hidden">
          <button
            type="button"
            aria-label="メニューを開閉する"
            aria-expanded={menuOpen}
            onClick={() => setMenuOpen((open) => !open)}
            className="rounded-lg p-2 text-slate-500 hover:bg-slate-100"
          >
            <svg className="h-6 w-6" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              {menuOpen ? (
                <path strokeLinecap="round" d="M6 6l12 12M18 6L6 18" />
              ) : (
                <path strokeLinecap="round" d="M4 6h16M4 12h16M4 18h16" />
              )}
            </svg>
          </button>
        </div>
      </div>

      {menuOpen ? (
        <div className="border-t border-slate-200 sm:hidden">
          <div className="space-y-1 py-2">
            {items.map((item) => (
              <NavLink key={item.to} to={item.to} end={item.end} className={mobileLink}>
                {item.label}
              </NavLink>
            ))}
          </div>
          <div className="border-t border-slate-200 py-3">
            <div className="px-4">
              <p className="text-base font-medium text-slate-800">{user.name}</p>
              <p className="text-sm break-all text-slate-500">{user.email}</p>
            </div>
            <div className="mt-2 space-y-1">
              <NavLink to={profilePath} className={mobileLink}>
                プロフィール👤
              </NavLink>
              <button
                type="button"
                disabled={loggingOut}
                onClick={logout}
                className={`${mobileLink({ isActive: false })} w-full text-left`}
              >
                ログアウト
              </button>
            </div>
          </div>
        </div>
      ) : null}
    </nav>
  );
}

// ゲストがこの枠のページ（サイトの使い方・見つからないページ）を開いたときの上部。ロゴからトップへ戻れる
function GuestHeader() {
  return (
    <nav aria-label="メインメニュー" className="border-b border-slate-200 bg-white">
      <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-4">
        <Link to="/" aria-label="EpiMaker トップへ">
          <img src="/img/logo.png" alt="EpiMaker" className="h-10 w-10 rounded-lg" />
        </Link>
        <div className="flex gap-4 text-sm font-semibold">
          <Link to="/login" className="link">
            ログイン
          </Link>
          <Link to="/register" className="link">
            登録
          </Link>
        </div>
      </div>
    </nav>
  );
}

function Footer() {
  return (
    <footer className="mt-12 border-t border-slate-200 bg-white py-10 text-center text-sm text-slate-500">
      <p>© All rights reserved by Epimaker.</p>
      <p className="mt-2 space-x-4">
        <Link to="/privacy-policy" className="link">
          プライバシーポリシー
        </Link>
        <Link to="/terms-of-service" className="link">
          利用規約
        </Link>
      </p>
    </footer>
  );
}

// 会員画面の枠（メニューとフッター）。ゲストも開ける「サイトの使い方」と、見つからないページにも使う。
// 見出しと完了文言は、各ページが下の Page で出す
export function AppLayout() {
  const { user } = useAuth();
  const location = useLocation();
  return (
    <div className="flex min-h-screen flex-col">
      {/* 画面を移るたびに作り直して、開いていたメニューを閉じる */}
      {user ? <Navigation key={location.key} user={user} /> : <GuestHeader />}
      <main className="flex-1">
        <Outlet />
      </main>
      <Footer />
    </div>
  );
}

// ページの見出しと本文。完了文言は見出しのすぐ下に出す
export function Page({ title, children, wide }: { title: string; children: ReactNode; wide?: boolean }) {
  return (
    <>
      <header className="border-b border-slate-200 bg-white">
        <div className={`mx-auto px-4 py-5 ${wide ? "max-w-6xl" : "max-w-4xl"}`}>
          <h1 className="text-xl font-bold text-slate-900">{title}</h1>
        </div>
      </header>
      <div className={`mx-auto px-4 py-6 ${wide ? "max-w-6xl" : "max-w-4xl"}`}>
        <FlashMessage />
        {children}
      </div>
    </>
  );
}
