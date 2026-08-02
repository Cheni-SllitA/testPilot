export default function Header({ running, done }) {
  return (
    <div className="flex items-center justify-between">
      <div>
        <h1 className="text-2xl font-extrabold tracking-tight text-slate-900 dark:text-white">
          TestPilot
        </h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          AI powered QA testing assistant
        </p>
      </div>

      <div className="text-sm font-medium text-slate-500 dark:text-slate-400">
        {running && "Running tests..."}
        {!running && done && "Completed"}
      </div>
    </div>
  );
}
