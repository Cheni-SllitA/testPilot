const scopes = [
  { label: "UI", dot: "bg-indigo-500" },
  { label: "Accessibility", dot: "bg-emerald-500" },
  { label: "Forms", dot: "bg-amber-500" },
  { label: "Performance", dot: "bg-rose-500" },
  { label: "Navigation", dot: "bg-sky-500" },
];

export default function ScopeBadges() {
  return (
    <div className="flex flex-wrap gap-2">
      {scopes.map((scope) => (
        <div
          key={scope.label}
          className="inline-flex items-center gap-1.5 rounded-full border border-slate-200 dark:border-white/10 bg-white/70 dark:bg-white/5 px-3 py-1 text-xs font-medium text-slate-600 dark:text-slate-300 transition-colors hover:border-indigo-300 dark:hover:border-indigo-500/40"
        >
          <span className={`h-1.5 w-1.5 rounded-full ${scope.dot}`} />
          {scope.label}
        </div>
      ))}
    </div>
  );
}
