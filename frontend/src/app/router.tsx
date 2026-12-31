import { createBrowserRouter, Outlet, ScrollRestoration } from "react-router";
import { UserEditPage } from "../features/admin/UserEditPage.tsx";
import { UserListPage } from "../features/admin/UserListPage.tsx";
import { ForgotPasswordPage } from "../features/auth/ForgotPasswordPage.tsx";
import { LoginPage } from "../features/auth/LoginPage.tsx";
import { RegisterPage } from "../features/auth/RegisterPage.tsx";
import { ResetPasswordPage } from "../features/auth/ResetPasswordPage.tsx";
import { VerifyEmailConfirmPage } from "../features/auth/VerifyEmailConfirmPage.tsx";
import { VerifyEmailPage } from "../features/auth/VerifyEmailPage.tsx";
import { ContactPage } from "../features/contact/ContactPage.tsx";
import { CreatePage } from "../features/episodes/CreatePage.tsx";
import { EditPage } from "../features/episodes/EditPage.tsx";
import {
  EpisodeIndexPage,
  MyCommentedPage,
  MyEpisodesPage,
  MyLikedPage,
  RankingPage,
} from "../features/episodes/ListPages.tsx";
import { ShowPage } from "../features/episodes/ShowPage.tsx";
import { ManualPage, PrivacyPage, TermsPage } from "../features/static/pages.tsx";
import { WelcomePage } from "../features/static/WelcomePage.tsx";
import { ProfilePage } from "../features/users/ProfilePage.tsx";
import { UserPage } from "../features/users/UserPage.tsx";
import { FlashProvider } from "../lib/flash.tsx";
import { useForgetPreviousMember } from "../lib/useAuth.ts";
import { AppLayout } from "./AppLayout.tsx";
import { NotFoundPage, ServerErrorNotice } from "./ErrorPages.tsx";
import { GuestLayout } from "./GuestLayout.tsx";
import { GuestOnly, RequireActivated, RequireAdmin, RequireUser } from "./guards.tsx";

function Root() {
  useForgetPreviousMember();
  return (
    <FlashProvider>
      <ScrollRestoration />
      <Outlet />
    </FlashProvider>
  );
}

// URL は旧サイトと同じ（UI-08）。メールのリンク先として /verify-email/confirm を足している
export const router = createBrowserRouter([
  {
    element: <Root />,
    errorElement: <ServerErrorNotice />,
    children: [
      { path: "/", element: <WelcomePage /> },
      { path: "/contact/create", element: <ContactPage /> },
      {
        element: <GuestLayout />,
        children: [
          {
            element: <GuestOnly />,
            children: [
              { path: "/login", element: <LoginPage /> },
              { path: "/register", element: <RegisterPage /> },
              { path: "/forgot-password", element: <ForgotPasswordPage /> },
              { path: "/reset-password/:token", element: <ResetPasswordPage /> },
            ],
          },
          {
            element: <RequireUser />,
            children: [
              { path: "/verify-email", element: <VerifyEmailPage /> },
              { path: "/verify-email/confirm", element: <VerifyEmailConfirmPage /> },
            ],
          },
          { path: "/privacy-policy", element: <PrivacyPage /> },
          { path: "/terms-of-service", element: <TermsPage /> },
        ],
      },
      {
        element: <AppLayout />,
        children: [
          { path: "/manual", element: <ManualPage /> },
          {
            element: <RequireActivated />,
            children: [
              { path: "/episode", element: <EpisodeIndexPage /> },
              { path: "/ranking", element: <RankingPage /> },
              { path: "/episode/create", element: <CreatePage /> },
              { path: "/episode/show/:id", element: <ShowPage /> },
              { path: "/episode/:id/edit", element: <EditPage /> },
              { path: "/episode/myepisode", element: <MyEpisodesPage /> },
              { path: "/episode/mycomment", element: <MyCommentedPage /> },
              { path: "/episode/mynice", element: <MyLikedPage /> },
            ],
          },
          {
            // アカウント編集は、利用開始前でも開ける（メールアドレスを直せるようにするため）
            element: <RequireUser />,
            // 利用開始前（メール未確認）でも開けるページ
            children: [
              { path: "/profile", element: <ProfilePage /> },
              { path: "/user/:id", element: <UserPage /> },
            ],
          },
          {
            element: <RequireAdmin />,
            children: [
              { path: "/profile/index", element: <UserListPage /> },
              { path: "/profile/adedit/:id", element: <UserEditPage /> },
            ],
          },
          { path: "*", element: <NotFoundPage /> },
        ],
      },
    ],
  },
]);
