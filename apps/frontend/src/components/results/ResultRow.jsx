export default function ResultRow({ result }) {
  return (
    <div className="rounded-2xl border border-slate-200 dark:border-white/10 bg-white/80 dark:bg-white/[0.03] p-4 shadow-sm transition-shadow hover:shadow-md">
      <div className="mb-2 flex items-center justify-between">
        <h3 className="font-semibold text-slate-800 dark:text-slate-100">
          {result.title}
        </h3>

        <span
          className={`rounded-full px-2.5 py-1 text-xs font-bold ${
            result.status === "pass"
              ? "bg-emerald-100 text-emerald-700 dark:bg-emerald-500/15 dark:text-emerald-300"
              : "bg-rose-100 text-rose-700 dark:bg-rose-500/15 dark:text-rose-300"
          }`}
        >
          {result.status}
        </span>
      </div>

      <p className="text-sm text-slate-600 dark:text-slate-400">
        {result.description}
      </p>
    </div>
  );
}
