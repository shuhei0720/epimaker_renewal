// アカウント編集画面の、区画ごとの見出しと説明
export function SectionHeader({ title, description }: { title: string; description: string }) {
  return (
    <header className="mb-5">
      <h2 className="text-lg font-bold text-slate-900">{title}</h2>
      <p className="mt-1 text-sm text-slate-600">{description}</p>
    </header>
  );
}
