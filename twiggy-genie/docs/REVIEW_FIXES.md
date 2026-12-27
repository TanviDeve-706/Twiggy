# Review fixes in this revision

| Review finding | Change in this revision | Verification |
|---|---|---|
| No real AI agent | Genie now calls Ollama's tool-calling API; tool definitions are discovered from the MCP server through the official Python MCP client. | Agent code + end-to-end eval runner; live model run still required. |
| `place_order` contract broken by `approval_token` | `place_order` accepts only `confirmation_id`; backend verifies user binding, expiry, single-use, cart snapshot/version, current budget and current item eligibility. | Backend test places using confirmation ID only and rejects replay. |
| MCP accepted unauthenticated initialize/discovery; no typed outputs | ASGI preflight rejects missing/invalid bearer tokens before MCP; all eight tools return Pydantic output models. | `evals/check_remote_mcp.py` verifies preflight, exact tool list, output schemas and place_order args. |
| Evaluations only checked API reachability | `run_evals.py` runs each real intent through the LLM→MCP→Commerce path and checks actual cart/response against `expect`. | Run locally with Ollama and all three services; no results are fabricated. |
| ETA fixed at 15 minutes | ETA is prep time + a distance-derived travel estimate. User must save browser location coordinates; no address means ETA filtering is rejected. | Backend test verifies ETA requires coordinates. |
| Budget not enforced as cart limit | Backend enforces cart total ≤ `min(profile budget, current request budget)` on add, preview and place. | Backend tests for lower request budget and high-value confirmation. |
| Chat confused ETA and price; ignored allergies in free text | Constraint parser distinguishes minutes from rupees, captures explicit allergies and diet, and persists them before the LLM can add a dish. | Agent parser tests for `within 30 minutes`, `under ₹300`, `allergic to soy`, and diet wording. |

## Confirmation boundary

In Genie, `place_order` is not in the LLM's tool list. The UI's Confirm button calls an authenticated agent route that invokes MCP `place_order`. For external MCP clients, the client host must require user approval for `place_order`; the MCP protocol cannot independently prove that a third-party host displayed a confirmation UI. Do not auto-approve this tool.

## What has and has not been run here

- Backend API/safety suite: run locally in the build environment.
- Agent constraint-parser suite: run locally in the build environment.
- Python syntax compilation: run for backend, agent, MCP and evaluation modules.
- Ollama inference: not run; Ollama is not installed in the build environment.
- Live MCP server handshake: not run; the MCP SDK could not be installed in the offline build environment. Use `evals/check_remote_mcp.py` after setup.
- Vite production build: not run; npm dependency installation timed out in the offline build environment. Run `npm install` and `npm run build` locally.

## Follow-up fixes
- Orders above ₹2,000: the first `place_order` attempt is refused and instructs the client to ask the user. After explicit approval, the client retries with the same `confirmation_id`; the public MCP tool schema contains no approval bypass flag. Genie retries only after the user accepts its confirmation dialog.
- Allergy parsing covers more English and Hinglish phrasings. It is still pattern matching; the saved profile is the reliable source.
- Without a saved location, ETA is estimated from the city centre and flagged `eta_is_estimate`.
- Genie rebuilds request constraints from the current conversation each turn, so a new chat starts clean.
