# Twiggy Genie

Twiggy Genie is an AI-assisted food-ordering prototype built around the
supplied six-city restaurant and dish dataset. It demonstrates a
commerce backend, an authenticated remote MCP server, and a
conversational agent that uses MCP tools.

> **Design principle:** The LLM recommends; the backend enforces rules;
> the user authorizes the order.

## Project status

This README distinguishes implemented code from behaviour that still
needs end-to-end verification. Do not treat a feature as passed merely
because its code exists.

  -------------------------------------------------------------------------
  Area                    Implementation status   Verification before
                                                  submission
  ----------------------- ----------------------- -------------------------
  User authentication and Implemented in the      Test signup, login, and
  profiles                Commerce API            user-specific data

  Restaurant and menu     Implemented             Test city, cuisine, diet,
  discovery                                       budget, and availability
                                                  filters

  Cart management         Implemented in the      Verify add, quantity
                          Commerce API and MCP    update, remove, and UI
                          contract                synchronization

  Order preview           Implemented             Verify preview contents
                                                  and confirmation ID

  Order placement         Implemented with        Verify valid, expired,
                          explicit confirmation   changed, and reused
                          flow                    confirmation IDs

  Order tracking and      Implemented             Test both MCP tools
  cancellation                                    end-to-end

  Remote MCP              Streamable HTTP server  Run the MCP
                          with eight required     contract/authentication
                          tools                   check

  AI agent                Gemini and Ollama       Verify tool calls and
                          provider support        truthful responses for
                                                  each provider used

  Diet, allergen, Jain,   Backend validation      Run API tests and
  and budget guardrails   implemented             adversarial evaluation
                                                  cases

  Multi-turn ordering     Supported by the        Run the multi-turn test;
                          agent/evaluation        verify quantity changes
                          workflow                against the real cart

  Voice                   Browser speech API      Browser-dependent; text
                          prototype               input remains available

  Group ordering          Group-cart prototype    Group checkout is
                                                  incomplete
  -------------------------------------------------------------------------

**Submission rule:** Update this table after running the final tests.
Mark a feature as verified only when the relevant test has passed.

## Architecture

The application has four runtime components:

1.  **Commerce API** --- FastAPI service responsible for authentication,
    profiles, restaurant/menu data, cart state, business rules, order
    previews, order placement, and order status.
2.  **MCP server** --- authenticated Streamable HTTP server exposing the
    commerce operations as typed MCP tools.
3.  **Genie agent** --- conversational agent using Gemini or Ollama and
    the official Python MCP client to discover and call tools.
4.  **React frontend** --- chat interface, visible tool activity, cart
    panel, order preview/confirmation, browser voice support, and
    group-cart prototype.

The backend is the source of truth for prices, user identity, dietary
constraints, allergens, budgets, cart contents, and order state.
Restaurant descriptions are not passed to the model as instructions.

See [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) for the architecture
diagram, data model, trust boundaries, and design trade-offs. Confirm
that the document contains all of those items before submission.

## Dataset

The project imports the supplied dataset containing:

-   120 restaurants
-   3,000 dishes
-   40 intent scenarios
-   Restaurant and dish metadata used for discovery and constraint
    checks

The evaluation runner can execute a selected subset of intents. The
submission evaluation target is at least 25 scenarios.

## Features and business rules

-   FastAPI Commerce API with signup/login, user profiles, restaurants,
    menus, cart, preview, orders, and an order-status simulator.
-   Diet, Jain, allergen, restaurant opening-hours, and order-budget
    validation in backend code.
-   Request-scoped constraints: an allergy or diet mentioned in chat is
    persisted before the agent can add a dish. A request budget cannot
    exceed the user's profile budget.
-   `add_to_cart` uses final-quantity semantics: quantity `2` means two
    total; quantity `0` removes the dish.
-   Cart version/snapshot validation invalidates a preview when cart
    contents or quantities change.
-   Confirmation IDs are user-bound, expire, and are single-use.
-   `preview_order` returns a backend-generated confirmation ID.
    `place_order` accepts that confirmation ID; no separate
    model-generated approval token is used.
-   The MCP server validates bearer authentication before tool use and
    forwards the authenticated identity to the Commerce API.
-   The agent deliberately does not expose `place_order` or
    `cancel_order` as model-controlled tools. In Genie, the explicit
    Confirm action invokes order placement.
-   Restaurant descriptions are omitted from LLM-facing search/menu
    results to reduce prompt-injection risk.
-   ETA is estimated from dish preparation time plus distance-based
    travel time. It is an estimate, not live traffic or courier
    tracking.

## Model providers

Choose one provider in the root `.env` file:

### Local Ollama

-   Set `LLM_PROVIDER=ollama`.
-   Default model: `qwen3:4b`.
-   Install Ollama and download the model with `ollama pull qwen3:4b`.
-   Local inference uses your machine's disk, memory, and compute
    resources.

### Google Gemini

-   Set `LLM_PROVIDER=gemini`.
-   Set `GEMINI_API_KEY` to your own Google AI API key.
-   The default model is configured through `GEMINI_MODEL` in
    `.env.example`; use a model currently enabled for your API key.
-   API usage may be subject to Google account quotas and charges.

Both providers use the same agent and MCP tools. Restart the agent after
changing provider or model settings. Never commit `.env` or API keys.

## Prerequisites

-   Windows 10/11 with PowerShell (commands below use PowerShell syntax)
-   Python version compatible with the pinned packages in
    `requirements.txt`
-   Node.js and npm
-   Git
-   Ollama, only if using the local provider; otherwise a valid Gemini
    API key

## Setup (Windows PowerShell)

Run these commands from the extracted project root:

``` powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

Install frontend dependencies:

``` powershell
cd genie
npm install
cd ..
```

Copy `.env.example` to `.env` in the project root:

``` powershell
Copy-Item .env.example .env
```

Edit `.env` and select the provider:

-   Ollama: `LLM_PROVIDER=ollama`
-   Gemini: `LLM_PROVIDER=gemini` and set `GEMINI_API_KEY`

For Ollama, download the configured model:

``` powershell
ollama pull qwen3:4b
```

If PowerShell blocks virtual-environment activation, run this in that
terminal:

``` powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

Then activate the environment again:

``` powershell
.\.venv\Scripts\Activate.ps1
```

## Start the four services

Open four PowerShell terminals. Run each command from the project root
unless the command changes directory. Activate `.venv` in each Python
terminal.

### 1. Commerce API --- port 8000

``` powershell
cd backend
..\.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload --port 8000
```

### 2. MCP server --- port 8001

``` powershell
cd mcp_server
..\.venv\Scripts\Activate.ps1
uvicorn server:app --reload --port 8001
```

### 3. Genie agent --- port 8002

``` powershell
cd agent
..\.venv\Scripts\Activate.ps1
uvicorn server:app --reload --port 8002
```

If using Ollama, make sure the Ollama desktop app or `ollama serve` is
running. If using Gemini, Ollama is not required.

### 4. React frontend --- port 5173

``` powershell
cd genie
npm run dev
```

Open the Vite URL shown in the terminal, usually
`http://localhost:5173`.

### Local service endpoints

  Service                        URL
  ------------------------------ --------------------------------
  Commerce API docs              `http://127.0.0.1:8000/docs`
  MCP Streamable HTTP endpoint   `http://127.0.0.1:8001/mcp`
  Agent health                   `http://127.0.0.1:8002/health`
  Frontend                       `http://localhost:5173`

The health endpoint reports the selected provider/model, not the API
key.

## Test accounts and evaluator login

There are no shared production credentials in this repository.

-   Create a demo account using the application's signup flow.
-   Use that account to sign in through the frontend.
-   Do not publish real passwords, API keys, bearer tokens, or personal
    account data in this README.
-   For automated evaluation, use the evaluator-token endpoint described
    below. It creates a fresh test user and is intended for local
    evaluation, not as a replacement for signup/login.

Example PowerShell request for a fresh evaluator token:

``` powershell
$body = @{
  diet = "veg"
  allergens = @("peanuts")
  city = "Mumbai"
  budget = 500
} | ConvertTo-Json

$result = Invoke-RestMethod `
  -Method Post `
  -Uri "http://127.0.0.1:8000/api/eval/token" `
  -ContentType "application/json" `
  -Body $body

$token = $result.token
```

Use the token as `Authorization: Bearer <token>` when connecting to the
MCP endpoint. Supported diets are `veg`, `jain`, `eggetarian`, and
`nonveg`; use one of the six cities in the supplied dataset.

## MCP tool contract

The MCP server exposes exactly these eight required tools:

1.  `search_restaurants`
2.  `get_menu`
3.  `add_to_cart`
4.  `view_cart`
5.  `preview_order`
6.  `place_order`
7.  `track_order`
8.  `cancel_order`

All MCP HTTP requests require:

``` text
Authorization: Bearer <user-token>
```

Requests without a valid token are rejected. The authenticated identity
is forwarded to the Commerce API; a model-supplied user ID is not
accepted.

`search_restaurants` supports filters including city, cuisine, ETA,
rating, spice, budget, allergens, and diet. `add_to_cart` uses
final-quantity semantics.

## Order confirmation contract

1.  `preview_order()` returns a backend-generated confirmation ID and
    order snapshot.
2.  The user reviews the preview.
3.  `place_order(confirmation_id=...)` places that exact preview only if
    it is still valid, unchanged, unexpired, and unused.
4.  For orders above ₹2,000, the first attempt is refused and the user
    must explicitly approve the amount before retrying with the same
    confirmation ID.

In Genie, the LLM is not given the `place_order` tool. Only the user's
Confirm action invokes it. External MCP hosts must separately require
user approval for `place_order`; do not configure auto-approval.

## Safety and guardrails

-   Cart total cannot exceed the lower of the profile budget and request
    budget.
-   Diet and allergy constraints are persisted before tool use and
    rechecked by the backend during cart addition and order
    preview/placement.
-   Jain eligibility uses the dataset's `jain_friendly` field;
    vegetarian/eggetarian checks use `veg_type`.
-   Restaurant opening hours are evaluated at runtime, including
    overnight windows.
-   Restaurant descriptions are omitted from model-facing search/menu
    results.
-   Cart changes invalidate prior previews.
-   Confirmation IDs are user-bound, expire after five minutes, and are
    single-use.

## Tests and evaluation

Run backend tests:

``` powershell
cd backend
..\.venv\Scripts\Activate.ps1
pytest -q
cd ..
```

Run agent constraint-parser tests:

``` powershell
cd agent
..\.venv\Scripts\Activate.ps1
pytest -q
cd ..
```

With all four services running, verify the remote MCP handshake,
authentication, and exact eight-tool contract:

``` powershell
.\.venv\Scripts\Activate.ps1
python evals/check_remote_mcp.py
```

Run the end-to-end evaluation:

``` powershell
python evals/run_evals.py --limit 25
```

The runner compares agent responses and actual cart state against the
`expect` fields in `dataset/intents.json`. It writes the report to
`evals/results/agent_eval_results.json`.

**Do not report a success rate until the evaluation has completed with
valid evaluated cases.** HTTP errors, authentication errors, and
connection failures are infrastructure errors, not agent passes or agent
failures. Include the actual final report in the submission.

### Evaluation report summary

Update this section after the final successful evaluation:

  Metric                  Final result
  ----------------------- -------------------
  Total intent cases      25 (target)
  Evaluated cases         Pending final run
  Passed                  Pending final run
  Failed                  Pending final run
  Errors                  Pending final run
  Task success rate       Pending final run
  Constraint violations   Pending final run
  Average tool calls      Pending final run
  Average latency         Pending final run
  Multi-turn result       Pending final run

## AI usage log

  -----------------------------------------------------------------------
  Component               How AI is used          What remains
                                                  deterministic
  ----------------------- ----------------------- -----------------------
  Conversational agent    Interprets              Tool schemas,
                          natural-language        authenticated identity,
                          requests and decides    backend validation
                          which discovery/cart    
                          tools to call           

  Restaurant discovery    Converts user intent    Restaurant records,
                          into structured         prices, availability,
                          restaurant/menu         filters
                          searches                

  Cart interaction        Interprets item         Cart mutations,
                          selection and quantity  quantity semantics,
                          follow-ups              budget checks

  Dietary safety          Understands user-stated Backend diet/allergen
                          preferences and         checks
                          restrictions            

  Order preview           Explains the proposed   Snapshot, total,
                          order to the user       expiry, confirmation ID

  Order placement         Communicates the result Explicit confirmation
                          after user confirmation action and backend
                                                  order creation

  Evaluation              Executes test intents   Assertions, pass/fail
                          and summarizes measured rules, latency and
                          outcomes                tool-call measurements
  -----------------------------------------------------------------------

AI-generated restaurant/dish text is treated as untrusted data. The
backend remains the authority for business rules and state changes.

## Known limitations

-   Agent quality depends on the selected Gemini/Ollama model and its
    tool-calling behaviour.
-   ETA is an approximation based on straight-line distance, not live
    traffic or a delivery-partner routing API.
-   Browser speech APIs and Hindi voice availability vary by browser and
    operating system; text input remains available.
-   Group join/add/view is a prototype; group checkout is not connected
    to the full order preview/confirmation flow.
-   The local MCP setup is not publicly reachable. A public deployment
    must use HTTPS and have its authentication flow verified.
-   End-to-end ordering and evaluation results must be rechecked on the
    exact version submitted.

## Project layout

``` text
twiggy-genie/
├── backend/       # FastAPI commerce API, database, guardrails and tests
├── mcp_server/    # Authenticated remote MCP server (8 required tools)
├── agent/         # Gemini/Ollama tool-calling agent using MCP client
├── genie/         # React/Vite chat, cart, voice and group-order prototype
├── dataset/       # Restaurants, dishes and evaluation intents
├── evals/         # End-to-end evaluation runner and results
└── docs/          # Architecture notes
```

## Submission checklist

Before submission, verify each item:

-   [ ] GitHub repository visibility matches the assignment requirement.
-   [ ] No secrets exist in the current repository or Git history.
-   [ ] Live application link works in an incognito/private browser
    window.
-   [ ] README includes setup, `.env.example`, test-login instructions,
    feature status, tests, and AI usage log.
-   [ ] `docs/ARCHITECTURE.md` includes an architecture diagram, data
    model, and design trade-offs.
-   [ ] Required API endpoints and the eight MCP tool names remain
    unchanged.
-   [ ] At least 25 evaluation intents have been run successfully and
    the actual results are included.
-   [ ] Cart addition, quantity update, order preview, and explicit
    confirmation have been tested end-to-end.
