import { Page } from "../../app/AppLayout.tsx";
import { GuestCard } from "../../app/GuestLayout.tsx";
import { MANUAL } from "./content/manual.ts";
import { PRIVACY } from "./content/privacy.ts";
import { TERMS } from "./content/terms.ts";
import { StaticDocumentView } from "./StaticDocumentView.tsx";

// サイトの使い方（UI-04）。ゲストも見られる。各節は閉じた状態から始める（旧サイトと同じ）
export function ManualPage() {
  return (
    <Page title={MANUAL.title}>
      <StaticDocumentView document={MANUAL} defaultOpen={false} />
    </Page>
  );
}

// プライバシーポリシー（UI-05）
export function PrivacyPage() {
  return (
    <GuestCard title={PRIVACY.title} size="wide">
      <StaticDocumentView document={PRIVACY} defaultOpen />
    </GuestCard>
  );
}

// 利用規約（UI-05）
export function TermsPage() {
  return (
    <GuestCard title={TERMS.title} size="wide">
      <StaticDocumentView document={TERMS} defaultOpen />
    </GuestCard>
  );
}
