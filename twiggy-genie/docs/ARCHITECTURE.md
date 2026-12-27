# Twiggy Genie architecture

```text
React UI ──> Genie agent ──> MCP client ──> MCP server /mcp ──> Commerce API ──> database
   │              └──> Gemini (Ollama as a local fallback)             ▲
   └── sign-up, profile, cart, preview, order status ──────────────────┘
External MCP hosts ──bearer token──> MCP server
```

## Why the confirmation id lives in code
The backend creates it at preview time, bound to the user and a snapshot of the cart. It expires after five minutes and works once. Placement rechecks the cart, budget, restrictions and opening hours. A model cannot invent a valid one.

It does not prove a human agreed. In Genie, approval is the user's own “yes” (matched in code) or the confirm button. External MCP hosts must ask for approval themselves. Above ₹2,000 the first placement is refused; a second call succeeds, so the same limitation applies.

## Ask or act
- A clearly named dish or an ordinal (“the second one”) is added by code, without the model.
- An allergy mention with no recognised allergen makes the agent ask before doing anything.
- Otherwise the model searches, or asks one question when there is nothing to search on.

## Guardrails
The backend filters allergens, diet, budget and closed restaurants at cart-add, preview and placement. Restaurant descriptions are never sent to the model. A budget the user types in Genie may raise the default; a tool argument can only lower it. Allergy detection in chat is pattern matching, so the saved profile is the reliable source.

## Delivery and orders
ETA is preparation time plus 3.5 minutes per straight-line km (minimum 5), estimated from the city centre when no location is saved. A background thread advances orders one stage every 20 seconds.

## Known limits
Login tokens are stored unhashed and do not expire. SQLite on a free host is wiped on redeploy. Group ordering has no checkout. Dataset allergen labels are trusted as given.
