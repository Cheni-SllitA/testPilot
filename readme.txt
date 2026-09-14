===============================================================================
 TestPilot - AI-Powered Web Application Testing Tool
 Project setup and run guide
===============================================================================

This document explains how to set up and run the TestPilot project from a
fresh copy of the source code. Follow the sections in order.

Estimated setup time: 20-30 minutes (mostly dependency downloads).


-------------------------------------------------------------------------------
 1. WHAT THE PROJECT DOES
-------------------------------------------------------------------------------

TestPilot lets a user open any web page in Chrome, type a plain-English
description of what they want tested, and get back an automated test suite that
is written by an AI model, executed against the live page in a real browser,
and summarised in a scored, human-readable report.

The system has three parts:

  * Frontend  - a React app packaged as a Chrome browser extension. It grabs
                the HTML of the current tab and shows the results.
  * Backend   - a FastAPI (Python) service. It asks a large language model
                (via the Groq API) to generate a pytest + Playwright test
                script, runs that script safely in a sandboxed subprocess,
                and turns the raw results into a friendly HTML report.
  * GRU model - a PyTorch model (optional, research component). It learns to
                predict a page's test score directly from its HTML, using the
                (page, report) pairs the backend saves after every run.

User accounts (register / login) are stored in a Supabase (hosted PostgreSQL)
database.


-------------------------------------------------------------------------------
 2. REPOSITORY LAYOUT
-------------------------------------------------------------------------------

  testPilot/
  |
  |-- apps/
  |   |-- frontend/     React + Vite Chrome extension (the user interface)
  |   |-- backend/      FastAPI service (AI pipeline, test runner, auth)
  |   |-- GRU/          PyTorch score-prediction model + training scripts
  |   |-- web/          UNUSED - default Turborepo/Next.js starter
  |   |-- docs/         UNUSED - default Turborepo/Next.js starter
  |
  |-- packages/         UNUSED - default Turborepo shared config/ui packages
  |-- docs-diagrams/    UML diagrams (use case, architecture, ER, etc.)
  |-- readme.txt        this file
  |-- package.json      Turborepo root (only needed for the unused web/docs apps)

Only apps/frontend, apps/backend and apps/GRU are part of the working product.
The web/, docs/ and packages/ folders are leftover scaffolding from the
Turborepo template and can be ignored - you do NOT need to build or run them.


-------------------------------------------------------------------------------
 3. PREREQUISITES
-------------------------------------------------------------------------------

Install these before you start:

  * Python 3.11 or newer          (developed and tested on Python 3.14)
  * Node.js 18 or newer           (developed and tested on Node.js 24)
  * npm 9 or newer                (ships with Node.js)
  * Google Chrome                 (needed to load the extension)
  * Git

You also need two free external accounts:

  * A Supabase project            https://supabase.com
       -> provides the database URL and API key for user accounts.
  * A Groq API key                https://console.groq.com
       -> provides access to the LLM that generates the test scripts.

Check your versions:

    python --version
    node --version
    npm --version


-------------------------------------------------------------------------------
 4. GET THE SOURCE CODE
-------------------------------------------------------------------------------

If you received a zip file, unzip it to a folder of your choice.

If you are cloning from Git:

    git clone https://github.com/Cheni-SllitA/testPilot.git
    cd testPilot

All commands below assume your terminal is in the project root (the folder that
contains this readme.txt) unless stated otherwise.


-------------------------------------------------------------------------------
 5. SET UP THE SUPABASE DATABASE
-------------------------------------------------------------------------------

5.1  Create a new project at https://supabase.com.

5.2  In the Supabase dashboard open "SQL Editor" and run the following to
     create the users table the backend expects:

    create table if not exists public.users (
        id         bigint generated always as identity primary key,
        name       text not null,
        email      text not null unique,
        password   text not null,
        created_at timestamptz not null default now()
    );

5.3  In the Supabase dashboard open "Project Settings" -> "API" and copy:
       * Project URL          (e.g. https://abcdefgh.supabase.co)
       * a key. The "service_role" key works for local development.
         (The "anon" key also works if Row Level Security is left disabled,
          which it is by default for a new table.)

You will paste these into the backend .env file in the next section.


-------------------------------------------------------------------------------
 6. SET UP AND RUN THE BACKEND (FastAPI)
-------------------------------------------------------------------------------

Open a terminal and go into the backend folder:

    cd apps/backend

6.1  Create and activate a Python virtual environment.

     Windows (PowerShell):
        python -m venv venv
        venv\Scripts\Activate.ps1

     Windows (Command Prompt):
        python -m venv venv
        venv\Scripts\activate.bat

     macOS / Linux:
        python3 -m venv venv
        source venv/bin/activate

6.2  Install the Python dependencies:

        pip install --upgrade pip
        pip install -r requirements.txt

6.3  Download the Playwright browser (Chromium) that the test runner uses:

        playwright install chromium

6.4  Create a file named  .env  inside  apps/backend/  with this content
     (replace the placeholder values with your own keys from sections 5 and 3):

        SUPABASE_URL=https://YOUR-PROJECT.supabase.co
        SUPABASE_KEY=your-supabase-service-role-or-anon-key
        GROQ_API_KEY=your-groq-api-key

    all three included with the submission.

     NOTE: .env is intentionally excluded from version control, so you must
     create it yourself. The backend must be started from the apps/backend
     folder so it can find this file.

6.5  Start the backend server:

        uvicorn app.main:app --reload --port 8000

     Leave this terminal running. The API is now available at
     http://localhost:8000  and interactive API docs at
     http://localhost:8000/docs

     Quick check - open http://localhost:8000/ in a browser; you should see:
        {"message":"API running"}


-------------------------------------------------------------------------------
 7. SET UP AND RUN THE FRONTEND (Chrome extension)
-------------------------------------------------------------------------------

Open a SECOND terminal (keep the backend running in the first one) and go into
the frontend folder:

    cd apps/frontend

7.1  Install the Node dependencies:

        npm install

7.2  You can run the frontend in two ways.

     -------------------------------------------------------------------
     OPTION A - Development server (for viewing / editing the UI only)
     -------------------------------------------------------------------
        npm run dev

     This serves the UI at http://localhost:5173. Useful for working on the
     interface, but the "Download page HTML" and "Run Test" features WILL NOT
     work here because they depend on Chrome extension APIs that only exist
     when the app is loaded as an actual extension. Use Option B to try the
     full workflow.

     -------------------------------------------------------------------
     OPTION B - Load as a Chrome extension (full functionality)
     -------------------------------------------------------------------
     1. Build the extension:

            npm run build

        This creates a  dist/  folder containing the packaged extension
        (index.html popup, bundled assets, manifest.json and content.js).

     2. Open Chrome and go to:   chrome://extensions

     3. Turn on "Developer mode" (toggle in the top-right corner).

     4. Click "Load unpacked" and select the folder:
            apps/frontend/dist

     5. Chrome assigns the extension an ID, shown on its card, e.g.
             nkbihfbeogaeaoehlefnkodbefgpgknn

     6. IMPORTANT - allow the backend to accept requests from your extension.
        Open  apps/backend/app/main.py  and update the CORS allow_origins
        list so the chrome-extension entry uses YOUR extension ID:

            allow_origins=[
                "http://localhost:5173",
                "chrome-extension://YOUR_EXTENSION_ID_HERE",
            ],

        Save the file. Because the backend was started with --reload it will
        restart automatically. If your extension ID changes later (e.g. after
        removing and re-adding it), repeat this step.

     7. Click the TestPilot icon in the Chrome toolbar to open the popup.


-------------------------------------------------------------------------------
 8. USING THE APPLICATION
-------------------------------------------------------------------------------

8.1  Click the TestPilot extension icon. You will see the login screen.

8.2  Click "Register", create an account (name, email, password). This inserts
     a row into the Supabase users table. You are redirected to log in.

8.3  Log in with the same credentials. The popup now shows the "Create a New
     Test" screen.

8.4  In a normal Chrome tab, navigate to the web page you want to test
     (for example your own site, or https://example.com).

8.5  Back in the TestPilot popup:
       * (Optional) confirm/adjust the URL field.
       * In "Testing Instructions", describe what to check, e.g.
            "Test the contact form. Check that submitting an empty form
             shows validation errors and a valid submission succeeds."
       * Click "Run Test".

8.6  What happens next:
       * The extension reads the current tab's HTML.
       * The backend sends it to the LLM, which writes a Playwright test script.
       * The backend runs that script (a Chromium window may briefly open).
       * A score (0-100) and list of issues appear in the popup.
       * The full report is downloaded automatically as  test_report.html
         (open it in any browser to see the detailed results).

Note: a full run typically takes 20-90 seconds depending on the page and the
LLM response time.


-------------------------------------------------------------------------------
 9. QUICK START SUMMARY (once everything is installed)
-------------------------------------------------------------------------------

Terminal 1 - backend:
    cd apps/backend
    venv\Scripts\Activate.ps1            (Windows)   OR
    source venv/bin/activate             (macOS/Linux)
    uvicorn app.main:app --reload --port 8000

Terminal 2 - frontend (rebuild after any code change):
    cd apps/frontend
    npm run build
    # then reload the extension at chrome://extensions

Open the TestPilot popup from the Chrome toolbar and use the app.


-------------------------------------------------------------------------------
 10. TROUBLESHOOTING
-------------------------------------------------------------------------------

"API running" page does not load / connection refused
    - The backend is not running, or not on port 8000. Restart it from
      apps/backend with the uvicorn command in section 6.5.

Login / Register fails with a 500 error
    - Check apps/backend/.env has correct SUPABASE_URL and SUPABASE_KEY.
    - Check the users table exists (section 5.2).
    - Look at the backend terminal for the full error message.

"Run Test" does nothing / CORS error in the extension console
    - The extension ID in apps/backend/app/main.py does not match the ID
      shown at chrome://extensions. Update it (section 7.2 step 6) and let
      the backend reload.

"Run Test" fails with a 4xx error mentioning tokens or size
    - The page is very large. TestPilot trims the HTML to stay within the
      LLM token budget; extremely large pages may still be rejected (HTTP
      413) or produce an empty script (HTTP 422). Try a simpler page.

Playwright / browser errors when a test runs
    - Run  playwright install chromium  again inside the backend venv
      (section 6.3).

"No active tab found" or chrome is undefined
    - You are running the UI via  npm run dev  instead of as a loaded
      extension. Use Option B in section 7.2.

Model training says "Only found N sample(s)"
    - The GRU needs at least 4 (page, report) pairs. Run more tests through
      the app first; each successful run adds one sample.

npm install fails
    - Ensure Node.js 18+ is installed. Delete apps/frontend/node_modules and
      apps/frontend/package-lock.json is present, then run npm install again.


-------------------------------------------------------------------------------
 11. TECHNOLOGY SUMMARY
-------------------------------------------------------------------------------

Frontend : React 19, Vite 8, Tailwind CSS v4, React Router, Axios,
           Chrome Extension Manifest V3
Backend  : Python, FastAPI, Uvicorn, Pydantic, Supabase Python client,
           bcrypt, Groq SDK (LLM: openai/gpt-oss-120b hosted on Groq)
Testing  : pytest, pytest-playwright, pytest-json-report, Playwright (Chromium)
Model    : PyTorch (GRU regression network)
Database : Supabase (hosted PostgreSQL)

===============================================================================
 End of guide
===============================================================================
