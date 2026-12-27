$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root
if (-not (Test-Path '.venv')) { python -m venv .venv }
& "$Root\.venv\Scripts\python.exe" -m pip install --upgrade pip
& "$Root\.venv\Scripts\python.exe" -m pip install -r requirements.txt
Push-Location "$Root\genie"
npm install
Pop-Location
Write-Host "Setup complete. Copy .env.example to .env and choose LLM_PROVIDER=ollama or LLM_PROVIDER=gemini."
Write-Host "For Ollama: run ollama pull qwen3:4b. For Gemini: set GEMINI_API_KEY in .env (API usage may be billed)."
Write-Host "Then start the four services using .\start-dev.ps1"
