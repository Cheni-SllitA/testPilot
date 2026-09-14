# TestPilot — UML Diagrams (PlantUML Source)

All eight diagrams below were derived from the actual source in `apps/frontend`, `apps/backend` and `apps/GRU`, and each one compiles cleanly with PlantUML.

Parts of the system that are **designed but not yet implemented** are drawn in red / dashed and carry an explicit note, so the diagrams describe the intended architecture without overstating what is currently built.

To render: `plantuml -tpng <file>.puml` (or paste into https://www.plantuml.com/plantuml).

---

## 1. Use Case Diagram

Actors, system boundary, and the include/extend relationships between the account, testing, reporting and machine-learning use cases.

**File:** `01_use_case.puml`

```plantuml
@startuml TestPilot_UseCase
' ============================================================
' TestPilot - Use Case Diagram
' ============================================================
left to right direction
skinparam backgroundColor #FFFFFF
skinparam shadowing false
skinparam ArrowColor #2E5496
skinparam actorStyle awesome
skinparam usecase {
  BackgroundColor #EAF0FA
  BorderColor #2E5496
  FontColor #1F3864
}
skinparam package {
  BackgroundColor #F7F9FC
  BorderColor #9DB2D0
}

actor "Tester\n(End User)" as User
actor "Groq LLM API" as LLM <<external>>
actor "Supabase\n(Auth Database)" as DB <<external>>
actor "Target Web Page" as Page <<external>>

rectangle "TestPilot System" {

  package "Account Management" {
    usecase "Register Account" as UC1
    usecase "Log In" as UC2
    usecase "Log Out" as UC3
  }

  package "Test Execution" {
    usecase "Capture Current Page\n(HTML, URL, Title)" as UC4
    usecase "Describe Test Intent\n(Prompt)" as UC5
    usecase "Run Automated Test" as UC6
    usecase "Generate Test Script" as UC7
    usecase "Execute Script in Browser" as UC8
  }

  package "Reporting" {
    usecase "View Score and Summary" as UC9
    usecase "View Detected Issues" as UC10
    usecase "Download HTML Report" as UC11
    usecase "View Generated Script" as UC12
  }

  package "Machine Learning" {
    usecase "Save Training Sample" as UC13
    usecase "Train GRU Model" as UC14
    usecase "Predict Score from HTML" as UC15
  }
}

User --> UC1
User --> UC2
User --> UC3
User --> UC4
User --> UC5
User --> UC6
User --> UC9
User --> UC10
User --> UC11
User --> UC12
User --> UC14

UC1 --> DB
UC2 --> DB

UC6 ..> UC4 : <<include>>
UC6 ..> UC5 : <<include>>
UC6 ..> UC7 : <<include>>
UC6 ..> UC8 : <<include>>
UC6 ..> UC13 : <<include>>
UC6 ..> UC9 : <<extend>>

UC7 --> LLM
UC8 --> Page

UC14 ..> UC13 : <<include>>
UC15 ..> UC14 : <<include>>
UC6 ..> UC15 : <<extend>>

note bottom of UC15
  Planned. The trained model is not yet
  connected to the request pipeline.
end note

note bottom of UC14
  Run offline by the developer:
  python train.py
end note

@enduml
```

---

## 2. Architecture Diagram

Three-tier view: the Chrome extension client, the FastAPI application tier with its API/service/automation/schema layers, the offline GRU component, and the external services.

**File:** `02_architecture.puml`

```plantuml
@startuml TestPilot_Architecture
' ============================================================
' TestPilot - System Architecture Diagram
' ============================================================
skinparam backgroundColor #FFFFFF
skinparam shadowing false
skinparam ArrowColor #2E5496
skinparam componentStyle rectangle
skinparam component {
  BackgroundColor #EAF0FA
  BorderColor #2E5496
  FontColor #1F3864
}
skinparam database {
  BackgroundColor #FFF3E0
  BorderColor #C77700
}
skinparam node {
  BackgroundColor #F7F9FC
  BorderColor #9DB2D0
}
skinparam folder {
  BackgroundColor #F0F7F0
  BorderColor #4E8C4E
}

actor Tester

node "Client Tier\n(Chrome Browser)" as Client {
  component "TestPilot Extension\n(React + Vite, Manifest V3)" as Ext {
    component "Popup UI\nApp.jsx / Home / Login / Register" as UI
    component "authService.js\n(axios + localStorage token)" as AuthSvc
    component "promptService.js\n(axios)" as PromptSvc
    component "chromeService.js\n(chrome.tabs messaging)" as ChromeSvc
  }
  component "content.js\n(Content Script)" as Content
}

node "Application Tier\n(FastAPI, Uvicorn :8000)" as Server {
  component "main.py\nCORS + Router Registration" as Main

  folder "API Layer" {
    component "ai_routes.py\nPOST /api/ai/generate" as AIRoute
    component "auth_service.py (router)\nPOST /api/auth/register | /login" as AuthRoute
  }

  folder "Service Layer" {
    component "llm_service.py\nprompt build, HTML clean, Groq call" as LLMSvc
    component "report_service.py\nbuild_run_response, render_report_html" as ReportSvc
    component "gru_data_service.py\nsave_gru_sample" as GruSvc
    component "database_service.py\nSupabase client" as DbSvc
  }

  folder "Automation Layer" {
    component "playwright_runner.py\nsandboxed subprocess runner" as Runner
  }

  folder "Schema Layer (Pydantic)" {
    component "ai_schema / report_schema\nissue_schema / userModel" as Schemas
  }
}

node "ML Component\n(apps/GRU, offline)" as ML {
  component "dataset.py\ntokenizer + Vocab" as GruData
  component "model.py\nGRUScorePredictor" as GruModel
  component "train.py" as GruTrain
  component "predict.py" as GruPredict
  folder "File Store" as GruStore {
    component "webpages/*.html" as WP
    component "testresults/*.json" as TR
  }
}

cloud "External Services" {
  component "Groq API\ngpt-oss-120b" as Groq
  database "Supabase\n(PostgreSQL) - users" as Supabase
  component "Target Web Page\n(live URL)" as Target
}

Tester --> UI
UI --> ChromeSvc
ChromeSvc <--> Content : chrome.runtime message\n{GET_PAGE_HTML}
Content ..> Target : reads document.documentElement.outerHTML

UI --> PromptSvc
UI --> AuthSvc
PromptSvc --> AIRoute : HTTP POST (JSON)
AuthSvc --> AuthRoute : HTTP POST (JSON)

Main --> AIRoute
Main --> AuthRoute

AIRoute --> LLMSvc
AIRoute --> Runner
AIRoute --> ReportSvc
AIRoute --> GruSvc
AuthRoute --> DbSvc

LLMSvc --> Groq : chat.completions.create
Runner --> Target : pytest + Playwright (chromium)
DbSvc --> Supabase : REST (supabase-py)

AIRoute ..> Schemas
ReportSvc ..> Schemas

GruSvc --> WP : write HTML
GruSvc --> TR : write report JSON
GruData --> WP
GruData --> TR
GruTrain --> GruData
GruTrain --> GruModel
GruPredict --> GruModel

note right of ML
  Currently one-directional: the backend
  only WRITES training data. The prediction
  path (dashed) is designed but not yet wired.
end note

AIRoute ..> GruPredict #red;line.dashed : planned score prediction

@enduml
```

---

## 3. Data Flow Diagram (Level 0 and Level 1)

Context diagram plus a nine-process decomposition with four data stores.

**File:** `03_data_flow.puml`

```plantuml
@startuml TestPilot_DFD
' ============================================================
' TestPilot - Data Flow Diagram (Level 0 and Level 1)
' ============================================================
skinparam backgroundColor #FFFFFF
skinparam shadowing false
skinparam ArrowColor #2E5496
skinparam rectangle {
  BackgroundColor #EAF0FA
  BorderColor #2E5496
  FontColor #1F3864
}
skinparam database {
  BackgroundColor #FFF3E0
  BorderColor #C77700
}

title TestPilot - Data Flow Diagram

' ---------- LEVEL 0 (Context Diagram) ----------
package "Level 0 - Context Diagram" {
  rectangle "Tester" as L0_User #FFFFFF
  rectangle "0\nTestPilot\nSystem" as L0_Sys #D6E4F7
  rectangle "Groq LLM API" as L0_LLM #FFFFFF
  rectangle "Target Web Page" as L0_Page #FFFFFF
  rectangle "Supabase" as L0_DB #FFFFFF

  L0_User --> L0_Sys : credentials, prompt
  L0_Sys --> L0_User : score, issues, HTML report
  L0_Sys --> L0_LLM : title + cleaned HTML
  L0_LLM --> L0_Sys : generated pytest script
  L0_Sys --> L0_Page : browser interactions
  L0_Page --> L0_Sys : page HTML, responses
  L0_Sys --> L0_DB : user record
  L0_DB --> L0_Sys : stored user
}

' ---------- LEVEL 1 ----------
package "Level 1 - Process Decomposition" {

  rectangle "Tester" as User #FFFFFF
  rectangle "Target Web Page" as Page #FFFFFF
  rectangle "Groq LLM API" as LLM #FFFFFF

  rectangle "1.0\nAuthenticate\nUser" as P1
  rectangle "2.0\nCapture Page\nContent" as P2
  rectangle "3.0\nClean and\nGenerate Script" as P3
  rectangle "4.0\nExecute Test\nScript" as P4
  rectangle "5.0\nBuild Report\nand Score" as P5
  rectangle "6.0\nRender and\nDeliver Report" as P6
  rectangle "7.0\nSave Training\nSample" as P7
  rectangle "8.0\nTrain GRU\nModel" as P8
  rectangle "9.0\nPredict Score\n(planned)" as P9 #FFE9E9

  database "D1 | users\n(Supabase)" as D1
  database "D2 | webpages/\n<report_id>.html" as D2
  database "D3 | testresults/\n<report_id>.json" as D3
  database "D4 | model/\ngru_score_model.pt + vocab.json" as D4

  User --> P1 : email, password
  P1 --> D1 : hashed credentials
  D1 --> P1 : user record
  P1 --> User : auth token

  User --> P2 : run request
  P2 --> Page : GET_PAGE_HTML
  Page --> P2 : html, url, title
  P2 --> P3 : raw html, title
  User --> P3 : prompt

  P3 --> LLM : system prompt + cleaned html
  LLM --> P3 : python test script
  P3 --> P4 : generated script, base_url

  P4 --> Page : pytest + Playwright actions
  Page --> P4 : page state, assertions
  P4 --> P5 : run result (summary, tests, logs)

  P5 --> P6 : RunTestsResponse
  P5 --> P7 : report + original html
  P6 --> User : HTML report file + X-Test-Report header

  P7 --> D2 : page html
  P7 --> D3 : report json

  D2 --> P8 : token sequences
  D3 --> P8 : score labels
  P8 --> D4 : trained weights + vocab

  D4 --> P9 : model, vocab
  P3 ..> P9 #red;line.dashed : cleaned html
  P9 ..> User #red;line.dashed : predicted score

  note bottom of P9
    Process 9.0 is designed but not yet
    implemented in the running system.
  end note
}

@enduml
```

---

## 4. Entity Relationship Diagram

Derived strictly from the source code: the one Supabase table, the paired files written per test run, and the model artifacts. Each entity cites the file that proves it.

**File:** `04_er_diagram.puml`

```plantuml
@startuml TestPilot_ER
' ============================================================
' TestPilot - Entity Relationship Diagram
' EVERY field below is taken directly from the source code.
' Nothing is inferred. Each entity cites the file that proves it.
' ============================================================
skinparam backgroundColor #FFFFFF
skinparam shadowing false
skinparam ArrowColor #2E5496
skinparam linetype ortho
skinparam class {
  BackgroundColor #EAF0FA
  BorderColor #2E5496
  FontColor #1F3864
  AttributeFontColor #333333
}
skinparam package {
  BackgroundColor #F7F9FC
  BorderColor #9DB2D0
}

title TestPilot - Entity Relationship Diagram (derived from source code)

package "A. Relational Store - Supabase" {

  entity "users" as users #D6E4F7 {
    id : <type not set in code>
    --
    name
    email
    password  (bcrypt hash)
    --
    .. evidence ..
    services/auth_service.py
    insert: name, email, password
    select: id, name, email
  }
}

package "B. File Store - apps/GRU (one pair per test run)" {

  entity "webpages/<report_id>.html" as page #E9F5E9 {
    <b>filename stem = report_id</b> <<PK>>
    --
    content : raw page HTML (utf-8)
    --
    .. evidence ..
    services/gru_data_service.py
    WEBPAGES_DIR / f"{report.report_id}.html"
  }

  entity "testresults/<report_id>.json" as result #E9F5E9 {
    <b>report_id</b> : str <<PK>>
    --
    url : str
    status : str
    score : int
    generated_script : str
    logs : str | null
    --
    .. evidence ..
    gru_data_service.py -> report.model_dump_json()
    schemas/report_schema.py :: RunTestsResponse
    verified against a stored .json file
  }

  entity "summary  (embedded object)" as summary #F3FAF3 {
    total : int
    passed : int
    failed : int
    error : int
    skipped : int
    --
    schemas/report_schema.py :: RunSummary
  }

  entity "tests[]  (embedded array)" as tests #F3FAF3 {
    name : str
    outcome : str
    message : str
    details : str | null
    --
    schemas/report_schema.py :: TestResult
  }

  entity "issues[]  (embedded array)" as issues #F3FAF3 {
    title : str
    severity : str
    description : str
    details : str | null
    --
    schemas/issue_schema.py :: Issue
    severity from report_service._SEVERITY
    failed -> high, error -> high, skipped -> low
  }
}

package "C. Model Artifacts - apps/GRU/model" {

  entity "gru_score_model.pt" as weights #FFF3E0 {
    torch state_dict of GRUScorePredictor
    --
    train.py: torch.save(model.state_dict(), ...)
    written only when val_loss improves
  }

  entity "vocab.json" as vocab #FFF3E0 {
    token_to_idx : dict[str, int]
    --
    dataset.py :: Vocab.to_json()
    train.py writes it beside the weights
  }
}

' ---------- Relationships proven by code ----------
page   ||--|| result  : "same report_id\n(load_pairs matches by filename stem)"
result ||--|| summary : "contains"
result ||--o{ tests   : "contains"
result ||--o{ issues  : "contains"
result }o--|| vocab   : "many results train"
result }o--|| weights : "many results train"

note as N_USERS
  <b>No link exists between users and reports.</b>
  The string "user_id" appears nowhere in the
  codebase. ai_routes.py requires no authentication
  and records no user. Associating a test run with
  the user who ran it is not implemented.
end note

note as N_UNIQUE
  <b>No database-level UNIQUE constraint is proven.</b>
  auth_service.register() checks for a duplicate email
  with a manual SELECT before inserting, rather than
  relying on a constraint violation.
end note

note as N_TYPES
  <b>Column types are not determined by the code.</b>
  The table was created in the Supabase dashboard, not
  by a migration in this repository. The only type hint
  is user_schema.py :: UserResponse.id : str — and that
  schema is never imported.
end note

note as N_UNUSED
  <b>Declared but never persisted.</b>
  These Pydantic schemas exist in the repository and are
  never imported by any route or service:
  • test_schema.py :: TestRequest {url, browser, test_type}
  • test_schema.py :: TestResponse {status, score, report_id}
  • report_schema.py :: ReportResponse {report_id, url, score, issues}
  • user_schema.py :: UserResponse {id, email}
  • auth_schema.py :: UserRegister / UserLogin / AuthResponse
  They indicate intended future entities, not stored data.
end note

note as N_NOPERSIST
  <b>Reports are not written to the database.</b>
  report_service.persist_report() is an explicit no-op
  with a TODO. A report exists only as the two files in
  package B and as the HTTP response.
end note

users .. N_USERS
users .. N_UNIQUE
users .. N_TYPES
result .. N_NOPERSIST

@enduml
```

---

## 5. API Flow Diagram

Every endpoint with its request body, status codes, and the internal call chain of POST /api/ai/generate.

**File:** `05_api_flow.puml`

```plantuml
@startuml TestPilot_API_Flow
' ============================================================
' TestPilot - API Flow Diagram
' ============================================================
skinparam backgroundColor #FFFFFF
skinparam shadowing false
skinparam ArrowColor #2E5496
skinparam rectangle {
  BackgroundColor #EAF0FA
  BorderColor #2E5496
  FontColor #1F3864
}

title TestPilot - API Endpoint Flow

rectangle "Chrome Extension Client\nbaseURL http://localhost:8000" as Client #FFFFFF

package "FastAPI Application (main.py)" {

  rectangle "CORS Middleware\nallow_origins: localhost:5173,\nchrome-extension://<id>\nexpose: X-Test-Report,\nContent-Disposition" as CORS #FFF3E0

  package "/api/auth  (auth_service.router)" {
    rectangle "**POST /api/auth/register**\nBody: RegisterUser\n{name, email, password}\n--\n200 {message, user}\n400 Email already exists" as R1
    rectangle "**POST /api/auth/login**\nBody: LoginUser\n{email, password}\n--\n200 {message, user,\naccess_token, token_type}\n401 Invalid email / password" as R2
  }

  package "/api/ai  (ai_routes.router)" {
    rectangle "**POST /api/ai/generate**\nBody: AIRequest\n{prompt, url, title, html}\n--\n200 text/html report\n+ header X-Test-Report\n+ Content-Disposition attachment\n413 Input too large\n422 Empty script" as R3
  }

  rectangle "**GET /**\n200 {message: API running}" as R0
}

package "Internal Call Chain of POST /api/ai/generate" {
  rectangle "1. llm_service.generate_ai_response\n   clean_html -> Groq -> strip_code_fences" as S1
  rectangle "2. playwright_runner.run_test_script\n   subprocess pytest, 120s timeout,\n   scrubbed env, temp workdir" as S2
  rectangle "3. report_service.build_run_response\n   map outcomes to Issue, compute score" as S3
  rectangle "4. report_service.persist_report\n   (no-op placeholder)" as S4
  rectangle "5. gru_data_service.save_gru_sample\n   write html + json to apps/GRU" as S5
  rectangle "6. report_service.render_report_html\n   build downloadable HTML" as S6
}

package "External Dependencies" {
  rectangle "Groq API\nmodel: openai/gpt-oss-120b\nmax_completion_tokens: 2200" as Groq #E8F5E9
  rectangle "Supabase REST\ntable: users" as Supa #E8F5E9
  rectangle "Target URL\nvia --base-url" as Target #E8F5E9
}

Client --> CORS
CORS --> R0
CORS --> R1
CORS --> R2
CORS --> R3

R1 --> Supa : insert (bcrypt hashed)
R2 --> Supa : select by email

R3 --> S1
S1 --> Groq
S1 --> S2 : generated script
S2 --> Target
S2 --> S3 : run_result dict
S3 --> S4
S3 --> S5
S3 --> S6
S6 --> Client : HTML body + JSON header

note bottom of S4
  Stub. Reports are not yet
  written to the database.
end note

note bottom of R2
  Returns the literal string "token"
  as access_token. JWT issuing and
  verification are not yet implemented.
end note

@enduml
```

---

## 6. Sequence Diagram

End-to-end message sequence for a single test run, including the alt branches for the 413, 422, timeout and collection-error paths.

**File:** `06_sequence.puml`

```plantuml
@startuml TestPilot_Sequence
' ============================================================
' TestPilot - Sequence Diagram (Run a Test)
' ============================================================
skinparam backgroundColor #FFFFFF
skinparam shadowing false
skinparam sequence {
  ArrowColor #2E5496
  LifeLineBorderColor #9DB2D0
  LifeLineBackgroundColor #F0F4FA
  ParticipantBorderColor #2E5496
  ParticipantBackgroundColor #EAF0FA
  ParticipantFontColor #1F3864
  ActorBorderColor #2E5496
}
autonumber

title TestPilot - Sequence Diagram: Generate and Run a Test

actor Tester
participant "Popup UI\n(Home.jsx)" as UI
participant "chromeService.js" as CS
participant "content.js" as CJS
participant "ai_routes.py\nPOST /api/ai/generate" as API
participant "llm_service.py" as LLM
participant "Groq API" as GROQ
participant "playwright_runner.py" as RUN
participant "Target Page" as PAGE
participant "report_service.py" as REP
participant "gru_data_service.py" as GRU

Tester -> UI : enter prompt, click Run
activate UI

UI -> CS : downloadPageHTML()
activate CS
CS -> CS : chrome.windows.getLastFocused()
CS -> CJS : sendMessage {type: GET_PAGE_HTML}
activate CJS
CJS -> CJS : document.documentElement.outerHTML
CJS --> CS : {html, url, title}
deactivate CJS
CS --> UI : pageData
deactivate CS

UI -> API : POST {prompt, url, title, html}
activate API

API -> LLM : generate_ai_response(prompt, title, html)
activate LLM
LLM -> LLM : clean_html()\nstrip script/style/svg/comments\ncap at 5000 chars
LLM -> GROQ : chat.completions.create\n(system prompt + cleaned html)
activate GROQ
GROQ --> LLM : python test script
deactivate GROQ
LLM -> LLM : strip_code_fences()

alt script is empty
  LLM --> API : raise EmptyScriptError
  API --> UI : 422 Unprocessable Entity
else HTTP 413 from Groq
  LLM --> API : raise InputTooLargeError
  API --> UI : 413 Payload Too Large
else success
  LLM --> API : generated script
end
deactivate LLM

API -> RUN : run_test_script(script, url)
activate RUN
RUN -> RUN : mkdtemp(), write test_generated.py
RUN -> RUN : build scrubbed env (drop KEY/SECRET/TOKEN...)
RUN -> PAGE : subprocess: pytest --base-url <url>\n--browser chromium
activate PAGE
PAGE --> RUN : page responses, assertion outcomes
deactivate PAGE

alt run exceeds 120 s
  RUN --> API : {status: timeout, score: 0}
else no report.json / collection error
  RUN --> API : {status: error, score: 0}
else completed
  RUN -> RUN : _parse_report()\nscore = round(passed/total*100)
  RUN --> API : {status, score, summary, tests, logs}
end
RUN -> RUN : rmtree(work_dir)
deactivate RUN

API -> REP : build_run_response(url, run_result)
activate REP
REP -> REP : uuid4() report_id
REP -> REP : map failed/error -> Issue(severity)
REP -> REP : _humanize(), _clean_traceback()
REP --> API : RunTestsResponse
deactivate REP

API -> REP : persist_report(report)
note right of REP : no-op placeholder

API -> GRU : save_gru_sample(html, report)
activate GRU
GRU -> GRU : write GRU/webpages/<report_id>.html
GRU -> GRU : write GRU/testresults/<report_id>.json
note right of GRU
  Wrapped in try/except OSError so a
  disk failure never breaks the request.
end note
GRU --> API : None
deactivate GRU

API -> REP : render_report_html(report, script)
activate REP
REP --> API : HTML document
deactivate REP

API --> UI : 200 text/html\n+ X-Test-Report (JSON summary)\n+ Content-Disposition: attachment
deactivate API

UI -> UI : parse X-Test-Report -> setReport()
UI -> UI : create Blob, trigger download
UI --> Tester : score ring, issue list,\ntest_report.html downloaded
deactivate UI

@enduml
```

---

## 7. Class Diagram

Pydantic schemas, service modules, the Playwright runner, and the GRU model classes with their real attributes and methods.

**File:** `07_class.puml`

```plantuml
@startuml TestPilot_Class
' ============================================================
' TestPilot - Class Diagram
' ============================================================
skinparam backgroundColor #FFFFFF
skinparam shadowing false
skinparam ArrowColor #2E5496
skinparam classAttributeIconSize 0
skinparam class {
  BackgroundColor #EAF0FA
  BorderColor #2E5496
  FontColor #1F3864
}
skinparam package {
  BackgroundColor #F7F9FC
  BorderColor #9DB2D0
}

title TestPilot - Class Diagram

package "Schemas (Pydantic BaseModel)" {

  class AIRequest {
    + prompt : str
    + url : str
    + title : str
    + html : str
  }

  class RegisterUser {
    + name : str
    + email : EmailStr
    + password : str
  }

  class LoginUser {
    + email : EmailStr
    + password : str
  }

  class Issue {
    + title : str
    + severity : str
    + description : str
    + details : Optional[str]
  }

  class TestResult {
    + name : str
    + outcome : str
    + message : str
    + details : Optional[str]
  }

  class RunSummary {
    + total : int
    + passed : int
    + failed : int
    + error : int
    + skipped : int
  }

  class RunTestsResponse {
    + report_id : str
    + url : str
    + status : str
    + score : int
    + generated_script : str
    + logs : Optional[str]
  }
}

package "Services" {

  class LLMService <<module: llm_service>> {
    - SYSTEM_PROMPT : str
    - MAX_HTML_CHARS : int = 5000
    - MAX_COMPLETION_TOKENS : int = 2200
    + clean_html(html) : str
    + strip_code_fences(text) : str
    + generate_ai_response(prompt, title, html) : str
  }

  class InputTooLargeError <<Exception>>
  class EmptyScriptError <<Exception>>

  class ReportService <<module: report_service>> {
    - _SEVERITY : dict
    + build_run_response(url, run_result) : RunTestsResponse
    + render_report_html(report, script) : str
    + persist_report(response) : None
    - _humanize(raw) : str
    - _clean_traceback(raw, limit) : str
    - _score_color(score) : str
  }

  class GruDataService <<module: gru_data_service>> {
    - WEBPAGES_DIR : Path
    - RESULTS_DIR : Path
    + save_gru_sample(html, report) : None
  }

  class AuthService <<module: auth_service>> {
    + register(user : RegisterUser)
    + login(user : LoginUser)
  }

  class DatabaseService <<module: database_service>> {
    + supabase : Client
  }
}

package "Automation" {
  class PlaywrightRunner <<module: playwright_runner>> {
    - RUN_TIMEOUT_SECONDS : int = 120
    - _SECRET_KEY_PATTERN : Pattern
    + run_test_script(script, base_url) : dict
    - _scrubbed_env() : dict
    - _parse_report(report_file, proc) : dict
    - _clean_nodeid(nodeid) : str
  }
}

package "GRU Model (apps/GRU)" {

  class GRUScorePredictor <<nn.Module>> {
    - embedding : nn.Embedding
    - gru : nn.GRU
    - dropout : nn.Dropout
    - fc : nn.Linear
    + __init__(vocab_size, embed_dim=64,\n  hidden_dim=128, num_layers=1, dropout=0.2)
    + forward(token_ids, lengths) : Tensor
  }

  class Vocab {
    + token_to_idx : dict
    + idx_to_token : dict
    + __len__() : int
    + encode(tokens) : list[int]
    + {static} build(token_lists) : Vocab
    + to_json() : dict
    + {static} from_json(data) : Vocab
  }

  class WebpageScoreDataset <<Dataset>> {
    + samples : list
    + __len__() : int
    + __getitem__(idx) : tuple
  }

  class DatasetModule <<module: dataset>> {
    - MAX_TOKENS : int = 800
    - MAX_VOCAB_SIZE : int = 6000
    - MIN_TOKEN_FREQ : int = 2
    + tokenize_html(html) : list[str]
    + load_pairs() : list[tuple]
    + collate_batch(batch) : tuple
  }

  class TrainModule <<module: train>> {
    - MIN_SAMPLES : int = 4
    + set_seed(seed)
    + train(args) : None
  }

  class PredictModule <<module: predict>> {
    + load_model() : tuple
    + predict_score(html, model, vocab) : float
  }
}

package "API Routes" {
  class AIRoutes <<module: ai_routes>> {
    + generate(request : AIRequest) : Response
  }
}

' ---------- Relationships ----------
RunTestsResponse *-- RunSummary : summary
RunTestsResponse *-- "0..*" Issue : issues
RunTestsResponse *-- "0..*" TestResult : tests

AIRoutes ..> AIRequest : consumes
AIRoutes ..> LLMService : uses
AIRoutes ..> PlaywrightRunner : uses
AIRoutes ..> ReportService : uses
AIRoutes ..> GruDataService : uses
AIRoutes ..> RunTestsResponse : returns

LLMService ..> InputTooLargeError : raises
LLMService ..> EmptyScriptError : raises

ReportService ..> Issue : creates
ReportService ..> TestResult : creates
ReportService ..> RunSummary : creates

GruDataService ..> RunTestsResponse : reads

AuthService ..> RegisterUser
AuthService ..> LoginUser
AuthService --> DatabaseService : uses

WebpageScoreDataset --> Vocab : encodes with
DatasetModule ..> Vocab : builds
DatasetModule ..> WebpageScoreDataset : builds
TrainModule --> GRUScorePredictor : trains
TrainModule --> DatasetModule : uses
PredictModule --> GRUScorePredictor : loads
PredictModule --> Vocab : loads

GruDataService ..> DatasetModule : writes files\nconsumed by

@enduml
```

---

## 8. User Flow Diagram

Swimlane activity diagram across Tester, Extension and Backend, from opening the extension to logging out.

**File:** `08_user_flow.puml`

```plantuml
@startuml TestPilot_UserFlow
' ============================================================
' TestPilot - User Flow / Activity Diagram
' ============================================================
skinparam backgroundColor #FFFFFF
skinparam shadowing false
skinparam ArrowColor #2E5496
skinparam activity {
  BackgroundColor #EAF0FA
  BorderColor #2E5496
  FontColor #1F3864
  DiamondBackgroundColor #FFF3E0
  DiamondBorderColor #C77700
  StartColor #2E5496
  EndColor #2E5496
}

title TestPilot - User Flow Diagram

|#F7F9FC|Tester|
start
:Open TestPilot extension\n(click toolbar icon);

|#EFF4FB|Extension|
:ProtectedRoute reads auth token\nfrom localStorage;
if (Token present and not expired?) then (no)

  |Tester|
  :Redirected to /login;
  if (Have an account?) then (no)
    :Go to /register;
    :Enter name, email, password;

    |#F5F0FA|Backend|
    :POST /api/auth/register;
    if (Email already exists?) then (yes)
      |Tester|
      :See "Email already exists";
      stop
    else (no)
      |Backend|
      :bcrypt hash password;
      :Insert into Supabase users table;
      |Tester|
      :Redirected to /login;
    endif
  else (yes)
  endif

  :Enter email and password;

  |Backend|
  :POST /api/auth/login;
  if (Credentials valid?) then (no)
    |Tester|
    :See 401 error message;
    stop
  else (yes)
    |Extension|
    :saveToken() with 1-hour expiry;
  endif
else (yes)
endif

|Tester|
:Land on Home page;
:Navigate the browser to the page under test;
:Type a prompt describing what to check;

if (Prompt is empty?) then (yes)
  :Run button stays inactive;
  stop
else (no)
endif

:Click "Run";

|Extension|
:Set running = true, show spinner;
:chromeService.downloadPageHTML();
:content.js returns html, url, title;
:POST /api/ai/generate;

|Backend|
:clean_html() and call Groq LLM;
if (HTML too large - HTTP 413?) then (yes)
  |Tester|
  :See "page too large" error;
  stop
else (no)
endif

|Backend|
if (Model returned empty script - HTTP 422?) then (yes)
  |Tester|
  :See "no test code generated" error;
  stop
else (no)
endif

|Backend|
:Run pytest + Playwright in sandbox\n(120 s timeout, scrubbed env);

if (Run outcome?) then (timeout)
  :status = timeout, score = 0;
elseif (collection / syntax error) then
  :status = error, score = 0;
else (completed)
  :score = round(passed / total * 100);
endif

:build_run_response()\nmap failures to Issue objects;
:save_gru_sample()\nwrite HTML + JSON to apps/GRU;
:render_report_html();

|Extension|
:Read X-Test-Report header;
:Render score ring and issue list;
:Auto-download test_report.html;
:Set done = true;

|Tester|
:Review score, summary and issues;
if (Open the downloaded report?) then (yes)
  :Inspect full report\n(tests, tracebacks, generated script);
else (no)
endif

if (Run another test?) then (yes)
  :Edit prompt or change page;
  detach
else (no)
  :Click Logout;
endif

|Extension|
:logoutUser() clears localStorage;

|Tester|
:Returned to /login;
stop

@enduml
```

---
