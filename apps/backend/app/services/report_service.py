"""Turn a raw test-run result (from playwright_runner) into a report.

Maps failed/errored tests onto the Issue schema, computes a score, and assembles
the RunTestsResponse the API returns. Persistence to Supabase is intentionally
left as a follow-up (see persist_report) so this stays independent of the DB.
"""

import re
import uuid
import html
from datetime import datetime

from app.schemas.issue_schema import Issue
from app.schemas.report_schema import RunTestsResponse, RunSummary, TestResult


# pytest outcome -> issue severity
_SEVERITY = {
    "failed": "high",
    "error": "high",
    "skipped": "low",
}


def _short_message(message: str, limit: int = 500) -> str:
    """Playwright tracebacks are long; keep the issue description readable."""
    message = (message or "").strip()
    if len(message) > limit:
        return message[:limit] + " …"
    return message


# --- Turning raw pytest/Playwright tracebacks into plain-English summaries ---
#
# pytest prefixes every line of the printed exception with "E " (e.g.
# "E       AssertionError: ..."). We pull those lines out, then pattern-match
# the common Playwright failure shapes (timeouts, visibility, text/title
# mismatches, strict-mode violations, etc.) into a one- or two-sentence
# explanation a non-engineer can read. The original traceback is preserved
# separately (as `details`) for anyone who wants the technical version.

_TIMEOUT_RE = re.compile(r"(Locator|Page)\.(\w+):\s*Timeout (\d+)ms exceeded")
# Captures BOTH the offending locator and the match count. Playwright writes:
#   strict mode violation: get_by_role("button", name="Login") resolved to 2 elements:
_STRICT_RE = re.compile(r"strict mode violation:?\s*(.+?)\s+resolved to (\d+) elements")
# The call log's "waiting for <locator>" line names the locator that actually
# failed. Anchored to a locator call so it can't capture prose such as
# "waiting for element to be visible, enabled and stable".
_WAITING_FOR_RE = re.compile(
    r"waiting for ((?:locator|get_by_\w+|frame_locator)\(.+?)$", re.MULTILINE
)
# Last resort. Matches a whole locator expression rather than just the string
# inside it, so the message shows what was actually used.
_LOCATOR_RE = re.compile(r"((?:locator|get_by_\w+)\([^)]*\))")
_TEXT_RE = re.compile(r"expected to have text[^'\"]*['\"](.*?)['\"]")
_TITLE_RE = re.compile(r"title expected to be ['\"](.*?)['\"]", re.IGNORECASE)
_ACTUAL_RE = re.compile(r"Actual value:\s*(.+)")
_MODULE_RE = re.compile(r"ModuleNotFoundError: No module named '([^']+)'")
_SYNTAX_RE = re.compile(r"SyntaxError: (.+)")
_NAME_RE = re.compile(r"NameError: (.+)")
_CONN_RE = re.compile(r"ERR_CONNECTION_REFUSED|net::ERR_|ERR_NAME_NOT_RESOLVED")


def _extract_exception_text(raw: str) -> str:
    """Join pytest's 'E ...' lines (the printed exception) into one block."""
    lines = []
    for line in raw.splitlines():
        stripped = line.strip()
        if stripped.startswith("E "):
            lines.append(stripped[2:].strip())
        elif stripped == "E":
            continue
    return "\n".join(lines).strip()


def _failing_locator(text: str, limit: int = 120) -> str | None:
    """Name the locator Playwright was actually acting on.

    Order matters. When a locator is ambiguous Playwright lists the matches it
    found and suggests a narrower locator for each one ('aka locator("form")
    .get_by_role(...)'). A bare search would latch onto the first of those
    suggestions and name the wrong element, so the places that name the FAILING
    locator - the strict-mode line and the call log - are consulted first.
    """
    for pattern in (_STRICT_RE, _WAITING_FOR_RE, _LOCATOR_RE):
        if m := pattern.search(text):
            found = m.group(1).strip().rstrip(":")
            return found[:limit] + " …" if len(found) > limit else found
    return None


def _humanize(raw: str) -> str:
    """Best-effort plain-English summary of a failure. Falls back gracefully."""
    if not raw:
        return "Test failed."

    e_text = _extract_exception_text(raw) or raw
    locator = _failing_locator(e_text) or _failing_locator(raw)
    # Locator expressions carry their own quotes, so don't add another pair.
    # Two spellings of the fallback so it reads correctly in either position;
    # capitalising `locator` itself would corrupt code like get_by_label("Email").
    elem = locator or "the element"
    elem_cap = locator or "The element"

    if m := _TIMEOUT_RE.search(e_text):
        target, action, ms = m.group(1), m.group(2), int(m.group(3))
        seconds = ms / 1000
        if target == "Page" and action == "goto":
            return (
                f"The page took longer than {seconds:.0f}s to load and the test gave up. "
                "The site may be down, slow, or the URL may be wrong."
            )
        return (
            f"The test waited {seconds:.0f}s for {elem} to be ready ({action}) but it never appeared. "
            "It may not exist on the page, or the page changed."
        )

    if m := _STRICT_RE.search(e_text):
        # group(2) is the count; group(1) already fed `elem` via _failing_locator.
        return (
            f"{m.group(2)} different elements on the page matched {elem}, so the test could not "
            "tell which one to act on. This usually means several elements share the same "
            "visible text, label, or accessible name."
        )

    if m := _TEXT_RE.search(e_text):
        expected = m.group(1)
        actual_m = _ACTUAL_RE.search(raw)
        actual = actual_m.group(1).strip() if actual_m else None
        if actual:
            return f'{elem_cap} text didn\'t match. Expected "{expected}", but the page showed "{actual}".'
        return f'{elem_cap} text didn\'t match the expected value "{expected}".'

    if m := _TITLE_RE.search(e_text):
        expected = m.group(1)
        actual_m = _ACTUAL_RE.search(raw)
        actual = actual_m.group(1).strip() if actual_m else None
        if actual:
            return f'The page title didn\'t match. Expected "{expected}", but got "{actual}".'
        return f'The page title didn\'t match the expected value "{expected}".'

    if "expected to be visible" in e_text:
        return f"{elem_cap} was not visible on the page — it may not exist, or is hidden."

    if "expected to be hidden" in e_text:
        return f"{elem_cap} was expected to be hidden, but it was visible."

    if "expected to be enabled" in e_text:
        return f"{elem_cap} was expected to be clickable, but it was disabled."

    if "expected to be checked" in e_text:
        return f"{elem_cap} was expected to be checked, but it wasn't."

    if m := _MODULE_RE.search(e_text):
        return f"The generated test script tried to use a Python package that isn't installed: '{m.group(1)}'."

    if m := _SYNTAX_RE.search(e_text):
        return f"The generated test script had a syntax error: {m.group(1)}"

    if m := _NAME_RE.search(e_text):
        return f"The generated test script referenced something that doesn't exist: {m.group(1)}"

    if _CONN_RE.search(e_text):
        return "Could not connect to the page — the site may be down, unreachable, or the URL is incorrect."

    # Fallback: first non-empty line, with the raw "SomeError:" prefix trimmed.
    first_line = next((l for l in e_text.splitlines() if l.strip()), "").strip()
    first_line = re.sub(r"^\w*Error:\s*", "", first_line)
    if first_line:
        return first_line[:220]
    return "The test failed — see the technical details below."


def _clean_traceback(raw: str, limit: int = 3000) -> str:
    """Strip noisy temp-dir absolute paths from a traceback and cap its size."""
    if not raw:
        return ""
    raw = re.sub(r"[A-Za-z]:\\[^\s:]*?testpilot_[^\s\\]+\\", "", raw)
    raw = re.sub(r"/tmp/testpilot_[^/\s]+/", "", raw)
    raw = raw.strip()
    if len(raw) > limit:
        raw = raw[:limit] + " …"
    return raw


def build_run_response(url: str, run_result: dict) -> RunTestsResponse:
    report_id = str(uuid.uuid4())

    summary = RunSummary(**run_result["summary"])

    issues = []
    tests = []
    for test in run_result.get("tests", []):
        outcome = test.get("outcome", "unknown")
        raw_message = test.get("message", "")
        friendly = _humanize(raw_message) if raw_message else ""
        details = _clean_traceback(raw_message) if raw_message else None

        tests.append(TestResult(
            name=test.get("name", ""),
            outcome=outcome,
            message=friendly,
            details=details,
        ))
        if outcome in ("failed", "error"):
            issues.append(Issue(
                title=test.get("name", "Unnamed test"),
                severity=_SEVERITY.get(outcome, "medium"),
                description=friendly or "Test failed.",
                details=details,
            ))

    # If the whole run failed to execute (syntax/import/timeout), surface that as
    # a single high-severity issue so the caller isn't left with an empty report.
    if run_result["status"] != "completed" and not issues:
        raw_stderr = run_result.get("stderr", "")
        issues.append(Issue(
            title={
                "timeout": "The test run took too long and was stopped",
                "error": "The tests could not be run",
            }.get(run_result["status"], "The tests could not be run"),
            severity="high",
            description=_humanize(raw_stderr) if raw_stderr else "The generated test script could not be executed.",
            details=_clean_traceback(raw_stderr) if raw_stderr else None,
        ))

    return RunTestsResponse(
        report_id=report_id,
        url=url,
        status=run_result["status"],
        score=run_result["score"],
        summary=summary,
        issues=issues,
        tests=tests,
        generated_script=run_result.get("generated_script", ""),
        logs=_short_message(
            (run_result.get("stdout", "") + "\n" + run_result.get("stderr", "")).strip(),
            limit=4000,
        ),
    )


def _score_color(score: int) -> str:
    if score >= 80:
        return "#16a34a"   # green
    if score >= 50:
        return "#d97706"   # amber
    return "#dc2626"       # red


_OUTCOME_BADGE = {
    "passed": ("#dcfce7", "#166534"),
    "failed": ("#fee2e2", "#991b1b"),
    "error": ("#fee2e2", "#991b1b"),
    "skipped": ("#f1f5f9", "#475569"),
}


def render_report_html(report: RunTestsResponse, generated_script: str = "") -> str:
    """Render a self-contained, styled HTML report for download.

    No external assets (CSS/JS/fonts are inlined) so the file opens correctly
    offline and can be printed to PDF from any browser.
    """
    e = html.escape
    generated_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    s = report.summary

    def _details_toggle(details: str | None) -> str:
        if not details:
            return ""
        return (
            '<details class="tech"><summary>Show technical details</summary>'
            f'<pre>{e(details)}</pre></details>'
        )

    # --- test rows ---
    test_rows = ""
    for t in report.tests:
        bg, fg = _OUTCOME_BADGE.get(t.outcome, ("#f1f5f9", "#475569"))
        msg = f'<div class="msg">{e(t.message)}</div>' if t.message else ""
        test_rows += (
            f'<tr><td class="name">{e(t.name)}{msg}{_details_toggle(t.details)}</td>'
            f'<td><span class="badge" style="background:{bg};color:{fg}">{e(t.outcome)}</span></td></tr>'
        )
    if not test_rows:
        test_rows = '<tr><td colspan="2" class="muted">No tests were executed.</td></tr>'

    # --- issues ---
    if report.issues:
        issue_items = ""
        for i in report.issues:
            issue_items += (
                f'<li><span class="sev sev-{e(i.severity)}">{e(i.severity)}</span>'
                f'<strong>{e(i.title)}</strong>'
                + (f'<p class="desc">{e(i.description)}</p>' if i.description else "")
                + _details_toggle(i.details)
                + "</li>"
            )
        issues_html = f'<ul class="issues">{issue_items}</ul>'
    else:
        issues_html = '<p class="ok">No issues found — all tests passed.</p>'

    script_section = ""
    if generated_script:
        script_section = (
            '<details class="script"><summary>Generated test script</summary>'
            f'<pre>{e(generated_script)}</pre></details>'
        )

    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>TestPilot Report — {e(report.url)}</title>
<style>
  * {{ box-sizing: border-box; }}
  body {{ font-family: -apple-system, Segoe UI, Roboto, Helvetica, Arial, sans-serif;
          margin: 0; background: #f8fafc; color: #0f172a; }}
  .wrap {{ max-width: 820px; margin: 0 auto; padding: 40px 24px; }}
  header {{ display: flex; align-items: center; gap: 28px; background: #fff;
            border: 1px solid #e2e8f0; border-radius: 16px; padding: 28px; }}
  .score {{ font-size: 52px; font-weight: 800; line-height: 1; color: {_score_color(report.score)}; }}
  .score small {{ font-size: 18px; color: #94a3b8; font-weight: 600; }}
  h1 {{ font-size: 20px; margin: 0 0 4px; }}
  .meta {{ color: #64748b; font-size: 13px; word-break: break-all; }}
  .pill {{ display:inline-block; padding:2px 10px; border-radius:999px; font-size:12px;
           font-weight:600; background:#f1f5f9; color:#475569; margin-top:6px; }}
  .cards {{ display:flex; gap:12px; margin:20px 0; flex-wrap:wrap; }}
  .card {{ flex:1; min-width:90px; background:#fff; border:1px solid #e2e8f0;
           border-radius:12px; padding:14px; text-align:center; }}
  .card .n {{ font-size:24px; font-weight:700; }}
  .card .l {{ font-size:12px; color:#64748b; text-transform:uppercase; letter-spacing:.04em; }}
  h2 {{ font-size:15px; text-transform:uppercase; letter-spacing:.05em; color:#475569; margin:28px 0 12px; }}
  table {{ width:100%; border-collapse:collapse; background:#fff; border:1px solid #e2e8f0; border-radius:12px; overflow:hidden; }}
  td {{ padding:12px 16px; border-top:1px solid #f1f5f9; vertical-align:top; }}
  tr:first-child td {{ border-top:none; }}
  .name {{ font-weight:600; font-size:14px; }}
  .msg {{ font-weight:400; font-size:13px; color:#475569; line-height:1.5; margin-top:4px; }}
  .badge {{ padding:3px 10px; border-radius:999px; font-size:12px; font-weight:700; }}
  .issues {{ list-style:none; padding:0; margin:0; }}
  .issues li {{ background:#fff; border:1px solid #e2e8f0; border-radius:12px; padding:14px 16px; margin-bottom:10px; }}
  .sev {{ display:inline-block; padding:2px 8px; border-radius:6px; font-size:11px; font-weight:700;
          text-transform:uppercase; margin-right:8px; }}
  .sev-high {{ background:#fee2e2; color:#991b1b; }}
  .sev-medium {{ background:#fef3c7; color:#92400e; }}
  .sev-low {{ background:#f1f5f9; color:#475569; }}
  .desc {{ font-size:13px; color:#334155; line-height:1.5; margin:8px 0 0; }}
  .tech {{ margin-top:8px; }}
  .tech summary {{ cursor:pointer; font-size:12px; font-weight:600; color:#94a3b8; }}
  .tech summary:hover {{ color:#64748b; }}
  .tech pre {{ white-space:pre-wrap; font-size:11.5px; color:#64748b; overflow:auto; margin:8px 0 0;
               font-family:ui-monospace, Menlo, Consolas, monospace; background:#f8fafc;
               padding:10px; border-radius:8px; border:1px solid #f1f5f9; }}
  .ok {{ color:#16a34a; font-weight:600; }}
  .muted {{ color:#94a3b8; text-align:center; }}
  details.script {{ margin-top:28px; background:#fff; border:1px solid #e2e8f0; border-radius:12px; padding:14px 16px; }}
  details.script summary {{ cursor:pointer; font-weight:600; color:#475569; }}
  details.script pre {{ white-space:pre-wrap; font-size:12px; overflow:auto;
                        font-family:ui-monospace, Menlo, Consolas, monospace; }}
  footer {{ margin-top:32px; text-align:center; color:#94a3b8; font-size:12px; }}
</style></head>
<body><div class="wrap">
  <header>
    <div class="score">{report.score}<small>/100</small></div>
    <div>
      <h1>TestPilot Report</h1>
      <div class="meta">{e(report.url)}</div>
      <span class="pill">Status: {e(report.status)}</span>
    </div>
  </header>

  <div class="cards">
    <div class="card"><div class="n">{s.total}</div><div class="l">Total</div></div>
    <div class="card"><div class="n" style="color:#16a34a">{s.passed}</div><div class="l">Passed</div></div>
    <div class="card"><div class="n" style="color:#dc2626">{s.failed}</div><div class="l">Failed</div></div>
    <div class="card"><div class="n" style="color:#dc2626">{s.error}</div><div class="l">Errors</div></div>
    <div class="card"><div class="n" style="color:#64748b">{s.skipped}</div><div class="l">Skipped</div></div>
  </div>

  <h2>Issues ({len(report.issues)})</h2>
  {issues_html}

  <h2>All Tests</h2>
  <table>{test_rows}</table>

  {script_section}

  <footer>Generated by TestPilot · {generated_at} · Report ID {e(report.report_id)}</footer>
</div></body></html>"""


def persist_report(response: RunTestsResponse) -> None:
    """TODO: persist to Supabase once the `reports`/`issues` tables are defined.

    Deliberately a no-op for now so report generation does not depend on a DB
    schema. When ready, insert into the reports table here (report_id, url,
    score, status, summary) and the issues into a related table.
    """
    return None
