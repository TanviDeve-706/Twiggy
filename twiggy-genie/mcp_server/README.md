# Twiggy Genie

Food ordering through an MCP server, with a web agent (Genie) on the same tools. See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Live links
Not deployed yet.

## Evaluation results
Filled in by `evals/run_evals.py`. No completed run is recorded until this table has values.

<!-- EVAL-RESULTS:START -->
Not run yet.
<!-- EVAL-RESULTS:END -->

```powershell
$env:LLM_FALLBACK="none"   # set the same in .env before starting services
.\.venv\Scripts\python.exe evals\run_evals.py --limit 25 --delay 10
```

Run during restaurant hours (many sample restaurants open 10:00–23:00 IST); closed restaurants refuse orders by design.

## Setup (Windows PowerShell)

From the extracted `twiggy-genie` project root:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
cd genie
npm install
cd ..
# Only needed when using the local Ollama provider
ollama pull qwen3:4b
```

Copy `.env.example` to `.env` in the project root and choose the provider. For local inference keep `LLM_PROVIDER=ollama`. For Gemini set `LLM_PROVIDER=gemini` and enter your Google key in `GEMINI_API_KEY`. Keep `.env` private; it is ignored by Git. The agent loads this file automatically when it starts.

If PowerShell blocks activation, run this once in that terminal:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

### Start the four services

Open four terminals, all from the project root (activate `.venv` in the three Python terminals).

**1. Commerce API — port 8000**

```powershell
cd backend
..\.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload --port 8000
```

**2. MCP server — port 8001**

```powershell
cd mcp_server
..\.venv\Scripts\Activate.ps1
uvicorn server:app --reload --port 8001
```

**3. Genie agent — port 8002**

```powershell
cd agent
..\.venv\Scripts\Activate.ps1
uvicorn server:app --reload --port 8002
```

If `LLM_PROVIDER=ollama`, make sure Ollama is running in the background (Ollama desktop app or `ollama serve`). If `LLM_PROVIDER=gemini`, Ollama is not needed; the agent uses the Google API key in `.env`. Restart the agent whenever you change the provider or model settings.

**4. React frontend — port 5173**

```powershell
cd genie
npm run dev
```

Open the Vite URL printed in the terminal, usually `http://localhost:5173`.

Backend docs: `http://127.0.0.1:8000/docs`  
MCP endpoint: `http://127.0.0.1:8001/mcp`  
Agent health: `http://127.0.0.1:8002/health` (shows the selected provider/model, never the API key)

## MCP tool contract

The MCP server exposes exactly these eight required tools:

1. `search_restaurants`
2. `get_menu`
3. `add_to_cart`
4. `view_cart`
5. `preview_order`
6. `place_order`
7. `track_order`
8. `cancel_order`

`search_restaurants` accepts optional `max_budget`, `exclude_allergens` and `diet` constraints in addition to city/cuisine/ETA/rating/spice filters. The server applies those constraints to the authenticated user's session before searching. `add_to_cart` uses final quantity semantics.

All MCP HTTP requests require `Authorization: Bearer <user-token>`. Requests without a token or with an invalid token are rejected before MCP initialize/tool discovery. Tools also forward the authenticated identity to the Commerce API; a model-supplied user ID is never accepted.

### Evaluator test token

The evaluator-compatible endpoint creates a fresh user on every request and returns exactly `{"token":"..."}`. Send the required profile fields (`diet`, `allergens`, `city`, `budget`); supported diets are `veg`, `jain`, `eggetarian` and `nonveg`, and supported cities are the six cities in the supplied dataset. Example:

```powershell
$body = @{ diet = "veg"; allergens = @("peanuts"); city = "Mumbai"; budget = 500 } | ConvertTo-Json
$result = Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/api/eval/token" -ContentType "application/json" -Body $body
$token = $result.token
```

Use the returned value as `Authorization: Bearer $token` when connecting to `/mcp`. This endpoint is intentionally available for the evaluator contract; it is not a substitute for signup/login in a production deployment.

### Confirmation and external assistants

The contract is:

1. `preview_order()` returns a backend-generated confirmation ID and order snapshot.
2. The user reviews the preview.
3. `place_order(confirmation_id=...)` exposes only the required confirmation ID and places that exact preview if it is still valid, unchanged, unexpired and unused. For orders above ₹2,000, the first attempt is refused and the user is asked to approve the amount; after approval, invoke the same tool again with the same confirmation ID.

In Genie, the LLM is not given the `place_order` tool. Only the user's Confirm button invokes it. For external MCP clients, the host application must be configured to require user approval for the `place_order` tool call. MCP itself cannot prove that a host displayed a confirmation dialog; this is a host-level responsibility. Do not enable auto-approval for order placement in an external assistant.

For totals above ₹2,000, Genie displays an explicit high-value warning on the preview and still requires the user to click Confirm. The same confirmation-ID contract applies; there is no model-controlled `confirmed=true` flag or extra approval token.

## Deploy (Render)
1. Push to GitHub and create a Blueprint from `render.yaml`.
2. The Blueprint supplies the deployed service URLs and `ALLOWED_ORIGINS`. Add `GEMINI_API_KEY` to the Genie Agent service. For an existing deployment not managed by the Blueprint, set:
   - Frontend build environment: `VITE_API_URL=https://twiggy-f0mi.onrender.com` and `VITE_AGENT_URL=https://genie-agent-cz6z.onrender.com`
   - Commerce API and Genie Agent: `ALLOWED_ORIGINS=https://twiggy-genie-frontend-co8g.onrender.com`
   - MCP Server: `TWIGGY_API_URL=https://twiggy-f0mi.onrender.com`
   - Genie Agent: `TWIGGY_API_URL=https://twiggy-f0mi.onrender.com` and `TWIGGY_MCP_URL=https://twiggy-mcp-server-a7dr.onrender.com/mcp`
3. Redeploy the frontend after changing its `VITE_` variables; Vite embeds them at build time. Then connect MCP Inspector to `https://twiggy-mcp-server-a7dr.onrender.com/mcp` with a bearer token from `POST /api/eval/token`.

Free services sleep when idle and lose the SQLite file on redeploy.

## Bonus
Voice input and spoken replies (browser speech APIs; Chrome recommended). Hinglish is supported for common phrases. Group ordering is unfinished: no checkout.

## Tests
`pytest` inside `backend` and inside `agent`.
