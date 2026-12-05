# Launch the local app with this checkout's Python environment.
[CmdletBinding()]
param(
    [string]$PythonExecutable = (Join-Path $PSScriptRoot '.venv\Scripts\python.exe'),
    [ValidateRange(1024, 65535)][int]$Port,
    [switch]$Headless,
    [switch]$Web
)

$ErrorActionPreference = 'Stop'
if (-not (Test-Path -LiteralPath $PythonExecutable -PathType Leaf)) {
    throw 'Python environment missing. Follow docs/WINDOWS_SETUP.md to create .venv and install dependencies.'
}
$resolvedPython = (Resolve-Path -LiteralPath $PythonExecutable).Path
if (-not $env:RAG_CHAT_MODEL) { $env:RAG_CHAT_MODEL = 'qwen2.5-1.5b' }
if (-not $env:RAG_MODEL_DEVICE) { $env:RAG_MODEL_DEVICE = 'auto' }
if ($Web) {
    if (-not $PSBoundParameters.ContainsKey('Port')) { $Port = 8502 }
    $launchArguments = @((Join-Path $PSScriptRoot 'welcome-prototype\workspace_backend.py'), '--port', $Port)
}
else {
    if (-not $PSBoundParameters.ContainsKey('Port')) { $Port = 8501 }
    $launchArguments = @(
        '-m', 'streamlit', 'run', (Join-Path $PSScriptRoot 'app.py'),
        '--server.address=127.0.0.1', "--server.port=$Port", '--browser.gatherUsageStats=false'
    )
    if ($Headless) { $launchArguments += '--server.headless=true' }
}
Push-Location -LiteralPath $PSScriptRoot
try {
    & $resolvedPython @launchArguments
    $launchExitCode = $LASTEXITCODE
}
finally { Pop-Location }
exit $launchExitCode
