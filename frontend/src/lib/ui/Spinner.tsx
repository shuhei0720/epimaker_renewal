export function Spinner({ label = "読み込み中" }: { label?: string }) {
  return (
    <div role="status" className="flex justify-center py-16">
      <span className="h-8 w-8 animate-spin rounded-full border-4 border-slate-200 border-t-brand-600" />
      <span className="sr-only">{label}</span>
    </div>
  );
}
