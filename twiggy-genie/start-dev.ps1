$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$Py = "$Root\.venv\Scripts\Activate.ps1"
function Start-ServiceWindow($Title, $Folder, $Command) {
    $Full = "Set-Location '$Folder'; . '$Py'; $Command"
    Start-Process powershell -ArgumentList @('-NoExit','-Command', $Full) -WindowStyle Normal
}
Start-ServiceWindow 'Twiggy Commerce API' "$Root\backend" 'uvicorn app.main:app --reload --port 8000'
Start-Sleep -Seconds 2
Start-ServiceWindow 'Twiggy MCP' "$Root\mcp_server" 'uvicorn server:app --reload --port 8001'
Start-Sleep -Seconds 2
Start-ServiceWindow 'Twiggy Genie Agent' "$Root\agent" 'uvicorn server:app --reload --port 8002'
Start-ServiceWindow 'Twiggy Genie Frontend' "$Root\genie" 'npm run dev'
Write-Host 'Started backend, MCP, agent and frontend terminals.'
Write-Host 'The agent reads LLM_PROVIDER from the project-root .env. Start Ollama only when LLM_PROVIDER=ollama; Gemini uses GEMINI_API_KEY.'
