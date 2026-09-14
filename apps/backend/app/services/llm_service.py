import os
import re

from groq import Groq, APIStatusError

client = Groq(
    api_key=os.getenv("GROQ_API_KEY")
)

# Groq on-demand tier limit is 8000 tokens/minute (input + output combined).
# We reserve room for the model's output and keep the HTML input well under budget.
# ~4 chars per token, so 8000 chars of HTML ~= 2000 input tokens.
MAX_HTML_CHARS = 5000
# Measured against real generations, scripts top out well under 2000 chars
# (~500 tokens). Groq's on-demand tier appears to reserve max_completion_tokens
# against the per-minute budget for the whole request, so an inflated cap (we
# previously used 5200) eats far more TPM headroom than the model ever uses —
# that headroom loss is a likely contributor to queuing delays on repeat calls.
# Keep a ~4x safety margin over the observed max, not a worst-case-imagined one.
MAX_COMPLETION_TOKENS = 2200


class InputTooLargeError(Exception):
    """Raised when the request exceeds the model provider's token budget."""


class EmptyScriptError(Exception):
    """Raised when the model returns no usable test code."""


# The model must return a runnable pytest + Playwright module, nothing else.
# The runner supplies the live URL via pytest's --base-url, so tests use relative
# paths like page.goto("/"). This keeps output deterministic and executable.
SYSTEM_PROMPT = (
    "You are an expert QA automation engineer. You are given the title, the tester's "
    "instructions, and the cleaned "
    "HTML of a web page. Generate an automated test suite that behaves like a real "
    "user: it fills in form fields with realistic sample data, clicks buttons and "
    "links, and checks that the page responds correctly — not just that elements "
    "exist.\n\n"
    "THE TESTER'S INSTRUCTIONS decide WHICH flows to cover — treat them as the "
    "specification for this run:\n"
    "T1. Write a test for each distinct check the tester asks for, and name each test "
    "after that check. Cover their list before adding anything of your own.\n"
    "T2. The HTML remains the source of truth for HOW to locate and assert things. If "
    "the tester asks about something that is not in the HTML, skip it rather than "
    "inventing a locator for it — a made-up locator fails and hides the real results.\n"
    "T3. Only add a test beyond their list if the page clearly supports it and the "
    "grounding rules below allow it. Never pad the suite with speculative checks.\n"
    "T4. If no instructions are given, cover the main user flows visible on the page.\n\n"
    "STRICT OUTPUT RULES:\n"
    "1. Output ONLY valid Python code. No explanations, no markdown, no code fences.\n"
    "2. Write a pytest module using pytest-playwright's sync `page` fixture.\n"
    "3. Every test function must ALSO take the `base_url` fixture and open the page "
    "under test with `page.goto(base_url)` as its first step. `base_url` is the exact "
    "URL (including its path, e.g. /login) supplied by the runner. NEVER hardcode a "
    "URL or domain. Use relative paths only when navigating to OTHER pages.\n"
    "4. Import from playwright.sync_api (e.g. `from playwright.sync_api import Page, expect`).\n"
    "5. Each test function name must start with `test_` and clearly describe what it checks.\n\n"
    "LOCATOR RULES — a locator that matches nothing costs the run 8 seconds and "
    "reports a false failure, so prefer the most robust form available:\n"
    "L1. Prefer, in this order: page.get_by_label(...), page.get_by_role(...) "
    "(e.g. get_by_role(\"button\", name=\"Sign in\")), page.get_by_placeholder(...), "
    "page.get_by_text(...). Fall back to a CSS selector on a real id/name/class "
    "that you can SEE in the supplied HTML.\n"
    "L2. NEVER walk the DOM with XPath-parent hops such as "
    ".locator(\"..\"), and never chain them (e.g. "
    "locator('label:has-text(\"X\")').locator('..').locator('input')). These break "
    "whenever the markup nests differently than you assume. Use get_by_label(\"X\") "
    "instead — it resolves the label-to-control link the way the browser does.\n"
    "L3. Only reference elements that literally appear in the HTML you were given. "
    "Do not invent field names, button captions, or success messages.\n"
    "L4. A locator MUST match exactly ONE element or Playwright aborts the test with "
    "a \"strict mode violation\". Before choosing a locator, scan the HTML for repeats: "
    "tab bars, headings and submit buttons very often reuse the same word — e.g. a "
    "\"Login\" tab button AND a \"Login\" submit button both exist on a login page.\n"
    "L5. `exact=True` does NOT resolve ambiguity. It only switches name matching from "
    "substring to exact, so two buttons both named exactly \"Login\" still match and the "
    "test still aborts. To select one, use .first / .nth(i), scope to a container "
    "(page.locator(\"form\").get_by_role(\"button\", name=\"Login\")), or target a "
    "distinguishing attribute (page.locator(\"form button[type=submit]\")).\n\n"
    "SESSION STATE — the tests run in a FRESH browser: no cookies, no localStorage, "
    "not signed in. If the HTML you were given came from a signed-in or deep "
    "application state, page.goto(base_url) may land on a login screen instead, and "
    "every locator from the inner page will miss. So:\n"
    "S1. Never assume a pre-existing session, seeded data, or a prior test's changes.\n"
    "S2. If the HTML shows a login/sign-in form, test THAT form (valid submit, "
    "empty submit, invalid credentials) rather than what lies behind it.\n\n"
    "ASSERTION RULES — you are writing the PYTHON API, not the JavaScript one. A wrong "
    "signature raises TypeError and errors out the whole test:\n"
    "A1. NEVER pass a lambda or predicate to an assertion. expect(page).to_have_url(...) "
    "and .to_have_title(...) accept ONLY a string or a compiled regex "
    "(`import re` then re.compile(r\"/dashboard\")). To assert that navigation happened, "
    "match the expected URL with a regex, or assert on content only the new page shows.\n"
    "A2. These take TWO arguments — calling either with one is a TypeError: "
    ".to_have_attribute(name, value) and .to_have_js_property(name, value).\n"
    "A3. Do not branch on page.is_visible(...) / .is_enabled(...); they return "
    "immediately without waiting and make tests flaky. Use expect(...).to_be_visible(), "
    "which retries.\n"
    "A4. Assert what a USER can see — a message, a heading, a URL, a disabled button — "
    "not internal DOM or JS state. Never assert on an input's `validity` object; assert "
    "the visible validation message instead.\n"
    "A5. NEVER INVENT BEHAVIOUR. Assert only what the given HTML proves, or what is "
    "universally true (an element is visible, text is present, clicking a link changes "
    "the URL). Do not assume a control becomes disabled, that a counter increments, or "
    "that a particular success message appears, unless that text is in the HTML. In "
    "particular, a CSS utility class such as \"disabled:bg-stone-300\" or "
    "\"hover:underline\" describes how the element WOULD look in that state — it is NOT "
    "evidence the element is currently disabled. Only a real `disabled` attribute is.\n"
    "A6. An <option> inside a native <select> is NOT visible to Playwright — the list "
    "is closed, so .to_be_visible() on an option always fails. To exercise a dropdown, "
    "call select.select_option(\"<value or label>\") and then assert "
    "expect(select).to_have_value(\"<value>\"). To show an option merely exists, use "
    "to_contain_text on the <select> itself.\n"
    "A7. The HTML you receive may be TRUNCATED partway through (you will see a "
    "'[truncated: HTML exceeded size limit]' marker). Test only what you can actually "
    "see above that point; never write tests for elements you assume come later.\n\n"
    "INTERACT WITH THE PAGE LIKE A USER WOULD:\n"
    "6. For every visible text/email/password/number/search/tel/url input and "
    "<textarea>, call .fill(...) on a locator from the LOCATOR RULES above with "
    "realistic fake sample data matched to its "
    "type, name, placeholder, or label — e.g. type=\"email\" -> \"testuser@example.com\", "
    "type=\"password\" -> \"TestPass123!\", a field named/labelled \"name\" -> \"Test User\", "
    "type=\"number\" -> a small in-range number. Never use real personal data.\n"
    "7. For checkboxes and radio buttons, use .check() on the locator to select a "
    "sensible option. For <select> dropdowns, use .select_option(...) with one of "
    "its real <option> values or labels taken from the HTML.\n"
    "8. After filling a form, click its submit/primary button and assert the resulting "
    "behaviour: a success message, a validation error, a URL change, or new content "
    "appearing — whatever the page actually shows. Also write at least one negative "
    "test that submits invalid or empty data and asserts a validation message appears.\n"
    "9. For standalone buttons, links, toggles, or menus (not inside a form), click "
    "them and assert their visible effect (e.g. a menu opens, a modal appears, "
    "navigation happens).\n"
    "10. Use web-first assertions (expect(...).to_be_visible(), .to_have_text(), "
    ".to_have_url(), etc.) with default timeouts after every interaction. Keep each "
    "test small, independent, and focused on one flow.\n\n"
    "SAFETY — NEVER CLICK OR SUBMIT ANYTHING WITH REAL-WORLD OR IRREVERSIBLE "
    "CONSEQUENCES. This includes (case-insensitive, in the element's text, "
    "aria-label, or name) any of: delete, remove, deactivate, unsubscribe, cancel "
    "subscription, buy, purchase, pay, checkout, place order, send money, transfer, "
    "confirm payment, logout/sign out (unless the page under test IS the logout flow "
    "itself). For such elements, only assert they are visible/enabled — do not click "
    "them.\n\n"
    "11. Do not read files, spawn processes, make network calls other than via "
    "`page`, or access environment variables.\n"
    "12. Generate test cases tailored to the actual page you are given, based on "
    "its real fields, buttons, and structure — not generic boilerplate."
)

""
def strip_code_fences(text: str) -> str:
    """Remove ```python ... ``` markdown fences a model may wrap code in."""
    if not text:
        return ""
    text = text.strip()
    # Leading ```python / ``` and trailing ```
    text = re.sub(r"^```[a-zA-Z]*\s*\n?", "", text)
    text = re.sub(r"\n?```\s*$", "", text)
    return text.strip()


def clean_html(html: str) -> str:
    """Strip noise from raw HTML and cap its size to stay within the token budget.

    Removes <script>, <style>, <svg>, and comments (which carry almost no signal
    for test generation but eat a huge share of tokens), collapses whitespace,
    then truncates to MAX_HTML_CHARS.
    """
    if not html:
        return ""

    # Drop elements whose contents are pure noise for this task.
    html = re.sub(r"<script\b[^>]*>.*?</script>", "", html, flags=re.DOTALL | re.IGNORECASE)
    html = re.sub(r"<style\b[^>]*>.*?</style>", "", html, flags=re.DOTALL | re.IGNORECASE)
    html = re.sub(r"<svg\b[^>]*>.*?</svg>", "", html, flags=re.DOTALL | re.IGNORECASE)
    html = re.sub(r"<!--.*?-->", "", html, flags=re.DOTALL)

    # Collapse runs of whitespace introduced by the removals above.
    html = re.sub(r"\s+", " ", html).strip()

    if len(html) > MAX_HTML_CHARS:
        html = html[:MAX_HTML_CHARS] + "\n<!-- [truncated: HTML exceeded size limit] -->"

    return html


def generate_ai_response(prompt: str, title: str, html: str) -> str:
    cleaned_html = clean_html(html)
    # The tester's own instructions are the point of the product: they say WHICH
    # flows matter on this page. Passing them to the model is what makes two runs
    # against the same page produce different, purposeful suites.
    instructions = (prompt or "").strip() or (
        "(none given — cover the main user flows visible on the page)"
    )

    try:
        completion = client.chat.completions.create(
            # 20b instead of 120b: ~6x fewer parameters, measurably faster on
            # Groq for this task, and uses less of the per-minute token budget
            # per call (leaves more headroom, fewer queuing delays on bursts).
            model="openai/gpt-oss-120b",
            messages=[
                {
                    "role": "system",
                    "content": SYSTEM_PROMPT,
                },
                {
                    "role": "user",
                    "content": (
                        f"title: {title}\n"
                        f"tester's instructions: {instructions}\n"
                        f"html: {cleaned_html}"
                    ),
                },
            ],
            max_completion_tokens=MAX_COMPLETION_TOKENS,
            reasoning_effort="low",   # low: reserve the token budget for the code, not hidden reasoning
            reasoning_format="hidden",   # return only the final answer
        )
    except APIStatusError as exc:
        # 413 = payload/token-per-minute limit exceeded on Groq.
        if exc.status_code == 413:
            raise InputTooLargeError(
                "The web page is too large to analyze within the current model token limit."
            ) from exc
        raise

    choice = completion.choices[0]
    script = strip_code_fences(choice.message.content or "")
    print(f"finish_reason: {choice.finish_reason} | script_chars: {len(script)}")

    if not script:
        # Empty completion — almost always because reasoning consumed the whole
        # token budget (finish_reason == 'length'). Surface it clearly instead
        # of running pytest on an empty file.
        raise EmptyScriptError(
            "The model returned no test code "
            f"(finish_reason={choice.finish_reason}). "
            "Try lowering reasoning_effort or raising max_completion_tokens."
        )

    return script
