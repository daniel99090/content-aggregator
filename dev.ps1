param(
    [ValidateSet('up', 'down', 'test', 'logs', 'status', 'worker', 'native', 'native-init', 'native-test')]
    [string]$Task = 'status'
)
$ErrorActionPreference = 'Stop'
Push-Location $PSScriptRoot
try {
    if ($Task -in @('native', 'native-init', 'native-test')) {
        $pythonPath = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
        if (-not (Test-Path -LiteralPath $pythonPath)) {
            throw 'Create a virtual environment and install the project first; see README. No dependency installation is automatic.'
        }
        switch ($Task) {
            'native' { & $pythonPath -m readdesk serve --initialize }
            'native-init' { & $pythonPath -m readdesk init-db }
            'native-test' { & $pythonPath -m pytest }
        }
    } else {
        if (-not (Get-Command docker -ErrorAction SilentlyContinue)) { throw 'Docker Desktop is required for Docker mode.' }
        switch ($Task) {
            'up' { & docker compose up --build -d app }
            'down' { & docker compose --profile worker --profile test down }
            'test' { & docker compose --profile test run --build --rm tests }
            'logs' { & docker compose logs -f app }
            'status' { & docker compose --profile worker --profile test ps }
            'worker' { & docker compose --profile worker up --build -d worker }
        }
    }
    if ($LASTEXITCODE -ne 0) { throw "Task '$Task' failed with exit code $LASTEXITCODE. Check Docker engine readiness or dependencies yourself." }
} catch {
    Write-Error $_
    exit 1
} finally {
    Pop-Location
}
