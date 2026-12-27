# Genie Agent

Genie discovers and invokes Twiggy MCP tools using the official Python MCP client. The LLM provider is selectable: **Ollama (local)** or **Google Gemini (online)**. Both providers use the same prompt, MCP tool discovery, constraint handling, tool loop and streaming UI.

## Configure the provider

From the project root, copy `.env.example` to `.env`. The agent automatically loads this file. Restart the agent after changing it.

### Option A — Local Ollama (default, no API usage charge)

```dotenv
LLM_PROVIDER=ollama
OLLAMA_URL=http://127.0.0.1:11434
OLLAMA_MODEL=qwen3:4b
```

Install Ollama, pull the model, and make sure Ollama is running:

```powershell
ollama pull qwen3:4b
ollama serve
```

### Option B — Online Gemini (Google API)

```dotenv
LLM_PROVIDER=gemini
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai
GEMINI_MODEL=gemini-3.8-flash
GEMINI_TIMEOUT=180
```

Create an API key in your Google AI Studio account and place it only in your local `.env` file. Do not commit or share that file. Gemini API usage may be billed; check your Google account's current pricing and limits. You do not need Ollama installed when using Gemini.

## Start the agent

Run from this directory after the Commerce API and MCP server are running:

```powershell
uvicorn server:app --reload --port 8002
```

Install dependencies from the project root using `pip install -r requirements.txt`. The agent reads the project-root `.env` on startup. `/health` reports the selected provider and model without exposing the API key.

The agent intentionally does not receive `place_order` or `cancel_order` in its LLM tool list. The authenticated `/api/confirm-order` route calls MCP `place_order` only after the Genie UI's Confirm button is clicked. Explicit constraints extracted from the current utterance (budget, allergies, diet) are applied to the authenticated backend profile before the LLM can add a dish.
