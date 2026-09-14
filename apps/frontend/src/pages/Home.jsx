import { useState } from "react";

import ScopeBadges from "../components/testing/ScopeBadges";
import ResultList from "../components/results/ResultList";
import { downloadPageHTML } from "../services/chromeService";
import Navbar from "../components/common/Navbar";

export default function Home() {
  const [url, setUrl] = useState("http://localhost:5173");
  const [prompt, setPrompt] = useState("");
  const [running, setRunning] = useState(false);
  const [done, setDone] = useState(false);
  const [result, setResult] = useState("");
  const [report, setReport] = useState(null);
  const [error, setError] = useState("");

  const handleRun = async () => {
    if (!prompt.trim() || running) return;

    try {
      setRunning(true);
      setDone(false);
      setReport(null);
      setError("");

      const pageData = await downloadPageHTML();
      // Show which page is actually under test — the active tab, not the field.
      setUrl(pageData.url);

      console.log("Page Data:", pageData);

      const response = await fetch(
        "http://localhost:8000/api/ai/generate",
        {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify({
            prompt,
            url: pageData.url,
            title: pageData.title,
            html: pageData.html,
          }),
        }
      );

      if (!response.ok) {
        // Error responses (413 too large, 422 validation) are still JSON.
        const err = await response.json().catch(() => ({}));
        throw new Error(err.detail || `Request failed with status ${response.status}`);
      }

      // Test results travel in the X-Test-Report header (JSON).
      const reportHeader = response.headers.get("X-Test-Report");
      const reportData = reportHeader ? JSON.parse(reportHeader) : null;
      console.log("Test report:", reportData);
      setReport(reportData);

      // The response body is the final HTML test report — download it.
      const reportHtml = await response.text();
      setResult(reportHtml);

      const blob = new Blob([reportHtml], { type: "text/html" });
      const link = document.createElement("a");
      link.href = URL.createObjectURL(blob);
      link.download = "test_report.html";
      link.click();
      URL.revokeObjectURL(link.href);

      setDone(true);
    } catch (err) {
      // Must surface in the UI: without this the spinner just stops and the
      // user is left staring at a dead button with no idea what went wrong.
      console.error("Test run failed:", err);
      setError(
        err?.message === "Failed to fetch"
          ? "Could not reach the TestPilot backend at http://localhost:8000. Is it running?"
          : err?.message || "The test run failed for an unknown reason."
      );
    } finally {
      setRunning(false);
    }
  };

  // ---- presentational helpers (no behaviour) ----
  const score = report ? Math.max(0, Math.min(100, report.score)) : 0;
  const RING_R = 52;
  const RING_C = 2 * Math.PI * RING_R;
  const ringOffset = RING_C * (1 - score / 100);
  const scoreColor =
    score >= 80 ? "#22c55e" : score >= 50 ? "#f59e0b" : "#ef4444";
  const sevStyle = (severity) => {
    const s = (severity || "").toLowerCase();
    if (s === "high")
      return "bg-rose-100 text-rose-700 dark:bg-rose-500/15 dark:text-rose-300";
    if (s === "medium")
      return "bg-amber-100 text-amber-700 dark:bg-amber-500/15 dark:text-amber-300";
    return "bg-slate-100 text-slate-600 dark:bg-white/10 dark:text-slate-300";
  };

  return (
    <div className="app-bg relative min-h-screen text-slate-900 dark:text-slate-100">
      {/* Decorative background blobs */}
      <div className="pointer-events-none fixed inset-0 overflow-hidden">
        <div className="animate-blob absolute -left-40 top-10 h-96 w-96 rounded-full bg-indigo-400/20 blur-3xl dark:bg-indigo-600/20" />
        <div className="animate-blob animation-delay-2000 absolute right-0 top-40 h-96 w-96 rounded-full bg-violet-400/20 blur-3xl dark:bg-violet-600/20" />
        <div className="animate-blob animation-delay-4000 absolute bottom-0 left-1/3 h-96 w-96 rounded-full bg-fuchsia-400/10 blur-3xl dark:bg-fuchsia-600/15" />
      </div>

      <div className="relative z-10">
        <Navbar />

        <main className="mx-auto max-w-2xl px-4 py-12">
          {/* Hero */}
          <div className="animate-fade-up mb-8 text-center">
            <span className="inline-flex items-center gap-1.5 rounded-full border border-indigo-200 dark:border-indigo-500/30 bg-indigo-50 dark:bg-indigo-500/10 px-3 py-1 text-xs font-semibold text-indigo-600 dark:text-indigo-300">
              <span className="h-1.5 w-1.5 rounded-full bg-indigo-500 animate-pulse" />
              AI test generation
            </span>
            <h2 className="mt-4 text-4xl font-extrabold tracking-tight">
              Create a <span className="text-gradient">New Test</span>
            </h2>
            <p className="mx-auto mt-2 max-w-md text-sm text-slate-500 dark:text-slate-400">
              Point TestPilot at a page and describe what to check — it writes,
              runs, and reports the tests for you.
            </p>
          </div>

          {/* Main card */}
          <div className="animate-fade-up delay-100 rounded-3xl border border-slate-200/80 dark:border-white/10 bg-white/80 dark:bg-slate-900/60 glass p-7 shadow-xl shadow-slate-900/5 dark:shadow-black/30">

            {/* URL */}
            <div className="mb-5">
              <label className="mb-2 block text-sm font-semibold text-slate-700 dark:text-slate-200">
                Page under test{" "}
                <span className="font-normal text-slate-400">
                  (your active browser tab)
                </span>
              </label>
              <div className="flex gap-2.5">
                <div className="relative flex-1">
                  <span className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-400">
                    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className="h-4 w-4">
                      <circle cx="12" cy="12" r="10" />
                      <path d="M2 12h20" />
                      <path d="M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10Z" />
                    </svg>
                  </span>
                  {/* Read-only: the HTML and the URL both come from the active
                      tab. Letting these two diverge is what makes the runner
                      test a different page than the one that was captured. */}
                  <input
                    value={url}
                    readOnly
                    title="TestPilot tests whichever tab is active when you press Run."
                    placeholder="https://example.com"
                    className="w-full cursor-default rounded-xl border border-slate-300 dark:border-white/10 bg-slate-50 dark:bg-slate-950/50 py-2.5 pl-9 pr-3 text-sm text-slate-600 dark:text-slate-300 placeholder-slate-400 outline-none"
                  />
                </div>
                <button
                  onClick={async () => {
                    try {
                      setError("");
                      const pageData = await downloadPageHTML();
                      setUrl(pageData.url);
                    } catch (err) {
                      setError(
                        "Could not read the active tab. Open the page you want to " +
                          "test in a normal tab, then try again."
                      );
                    }
                  }}
                  className="rounded-xl border border-slate-300 dark:border-white/10 bg-slate-50 dark:bg-white/5 px-4 py-2.5 text-sm font-semibold text-slate-700 dark:text-slate-200 transition-colors hover:bg-slate-100 dark:hover:bg-white/10"
                >
                  Detect
                </button>
              </div>
            </div>

            {/* Prompt */}
            <div className="mb-6">
              <label className="mb-2 block text-sm font-semibold text-slate-700 dark:text-slate-200">
                Testing Instructions
              </label>
              <textarea
                rows={6}
                value={prompt}
                onChange={(e) => setPrompt(e.target.value)}
                placeholder={`Example:
• Test the login form
• Check validation messages
• Verify mobile responsiveness
• Test dashboard navigation`}
                className="w-full resize-none rounded-xl border border-slate-300 dark:border-white/10 bg-white dark:bg-slate-950/50 px-3.5 py-3 text-sm text-slate-900 dark:text-slate-100 placeholder-slate-400 outline-none transition-all focus:border-indigo-500 focus:ring-2 focus:ring-indigo-500/25"
              />
            </div>

            {/* Scope */}
            <div className="mb-6 rounded-2xl border border-slate-200 dark:border-white/10 bg-slate-50/70 dark:bg-white/[0.03] p-4">
              <h3 className="mb-3 text-xs font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                Test Scope
              </h3>
              <ScopeBadges />
            </div>

            {/* Run Button */}
            <button
              onClick={handleRun}
              disabled={running}
              className="btn-gradient flex w-full items-center justify-center gap-2 rounded-xl py-3.5 text-sm font-bold text-white disabled:cursor-not-allowed disabled:opacity-70"
            >
              {running ? (
                <>
                  <svg className="h-4 w-4 animate-spin" viewBox="0 0 24 24" fill="none">
                    <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                    <path className="opacity-90" fill="currentColor" d="M4 12a8 8 0 0 1 8-8V0C5.4 0 0 5.4 0 12h4Z" />
                  </svg>
                  Running Tests…
                </>
              ) : (
                <>
                  <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="currentColor" className="h-4 w-4">
                    <path d="M8 5v14l11-7z" />
                  </svg>
                  Run Test
                </>
              )}
            </button>

            {/* Error banner */}
            {error && (
              <div
                role="alert"
                className="animate-fade-up mt-4 flex items-start gap-2.5 rounded-2xl border border-rose-200 dark:border-rose-500/30 bg-rose-50 dark:bg-rose-500/10 px-4 py-3"
              >
                <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className="mt-0.5 h-4 w-4 shrink-0 text-rose-600 dark:text-rose-400">
                  <circle cx="12" cy="12" r="10" />
                  <path d="M12 8v4" />
                  <path d="M12 16h.01" />
                </svg>
                <div>
                  <p className="text-sm font-semibold text-rose-700 dark:text-rose-300">
                    Test run failed
                  </p>
                  <p className="mt-0.5 text-xs text-rose-600 dark:text-rose-400">
                    {error}
                  </p>
                </div>
              </div>
            )}

            {/* Session Status */}
            <div className="mt-6 flex items-center gap-3 rounded-2xl border border-slate-200 dark:border-white/10 bg-slate-50/70 dark:bg-white/[0.03] px-4 py-3">
              <span
                className={`flex h-9 w-9 items-center justify-center rounded-full ${
                  running
                    ? "bg-indigo-100 dark:bg-indigo-500/20 text-indigo-600 dark:text-indigo-300"
                    : done
                    ? "bg-emerald-100 dark:bg-emerald-500/20 text-emerald-600 dark:text-emerald-300"
                    : "bg-slate-200 dark:bg-white/10 text-slate-400"
                }`}
              >
                {running ? (
                  <span className="h-2.5 w-2.5 rounded-full bg-current animate-pulse" />
                ) : done ? (
                  <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" className="h-4 w-4">
                    <path d="M20 6 9 17l-5-5" />
                  </svg>
                ) : (
                  <span className="h-2.5 w-2.5 rounded-full bg-current" />
                )}
              </span>
              <div className="flex-1">
                <p className="text-sm font-semibold">
                  {running ? "Analyzing" : done ? "Completed" : "Waiting"}
                </p>
                <p className="text-xs text-slate-500 dark:text-slate-400">
                  Status: {done ? "Done" : "—"} · Generated Tests: {done ? "1" : "0"}
                </p>
              </div>
            </div>

            {/* Test Report */}
            {report && (
              <div className="animate-fade-up mt-6 border-t border-slate-200 dark:border-white/10 pt-6">
                <div className="flex flex-col items-center gap-5 sm:flex-row sm:items-center">
                  {/* Score ring */}
                  <div className="relative h-32 w-32 shrink-0">
                    <svg className="h-32 w-32 -rotate-90" viewBox="0 0 128 128">
                      <circle
                        cx="64" cy="64" r={RING_R}
                        fill="none" strokeWidth="10"
                        className="stroke-slate-200 dark:stroke-white/10"
                      />
                      <circle
                        cx="64" cy="64" r={RING_R}
                        fill="none" strokeWidth="10" strokeLinecap="round"
                        stroke={scoreColor}
                        strokeDasharray={RING_C}
                        strokeDashoffset={ringOffset}
                        className="ring-animate"
                        style={{ "--ring-circ": RING_C }}
                      />
                    </svg>
                    <div className="absolute inset-0 flex flex-col items-center justify-center">
                      <span className="text-3xl font-extrabold" style={{ color: scoreColor }}>
                        {report.score}
                      </span>
                      <span className="text-xs font-medium text-slate-400">/ 100</span>
                    </div>
                  </div>

                  <div className="flex-1 text-center sm:text-left">
                    <h2 className="text-lg font-bold">Test Report</h2>
                    <p className="mt-0.5 text-sm text-slate-500 dark:text-slate-400">
                      Status:{" "}
                      <span className="font-semibold text-slate-700 dark:text-slate-200">
                        {report.status}
                      </span>
                    </p>
                    <div className="mt-3 flex flex-wrap justify-center gap-2 sm:justify-start">
                      <span className="rounded-lg bg-emerald-100 dark:bg-emerald-500/15 px-2.5 py-1 text-xs font-bold text-emerald-700 dark:text-emerald-300">
                        {report.summary.passed} passed
                      </span>
                      <span className="rounded-lg bg-slate-100 dark:bg-white/10 px-2.5 py-1 text-xs font-bold text-slate-600 dark:text-slate-300">
                        {report.summary.total} total
                      </span>
                    </div>
                  </div>
                </div>

                {report.issues.length > 0 && (
                  <ul className="mt-6 space-y-2.5">
                    {report.issues.map((issue, i) => (
                      <li
                        key={i}
                        className="rounded-2xl border border-slate-200 dark:border-white/10 bg-white/70 dark:bg-white/[0.03] p-4"
                      >
                        <p className="flex items-center gap-2 text-sm font-semibold text-slate-800 dark:text-slate-100">
                          <span className={`inline-block rounded-md px-2 py-0.5 text-[10px] font-bold uppercase tracking-wide ${sevStyle(issue.severity)}`}>
                            {issue.severity}
                          </span>
                          {issue.title}
                        </p>
                        {issue.description && (
                          <p className="mt-2 whitespace-pre-wrap font-mono text-xs text-slate-500 dark:text-slate-400">
                            {issue.description}
                          </p>
                        )}
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            )}

            {/* Full report */}
            {result && (
              <div className="animate-fade-up mt-6 border-t border-slate-200 dark:border-white/10 pt-6">
                <h2 className="text-base font-bold">Full Report</h2>
                <p className="mb-4 mt-0.5 text-sm text-slate-500 dark:text-slate-400">
                  The report was downloaded as{" "}
                  <code className="rounded bg-slate-100 dark:bg-white/10 px-1.5 py-0.5 text-xs">
                    test_report.html
                  </code>
                  .
                </p>
                <button
                  onClick={() => {
                    const blob = new Blob([result], { type: "text/html" });
                    window.open(URL.createObjectURL(blob), "_blank");
                  }}
                  className="inline-flex items-center gap-2 rounded-xl border border-slate-300 dark:border-white/10 bg-white dark:bg-white/5 px-4 py-2.5 text-sm font-semibold text-slate-700 dark:text-slate-200 transition-colors hover:bg-slate-100 dark:hover:bg-white/10"
                >
                  <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className="h-4 w-4">
                    <path d="M15 3h6v6" />
                    <path d="M10 14 21 3" />
                    <path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6" />
                  </svg>
                  Open Full Report
                </button>
              </div>
            )}

          </div>
        </main>
      </div>
    </div>
  );
}
