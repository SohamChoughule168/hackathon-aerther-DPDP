# Orchestrate live multi-service E2E (Simulator + API + Citizen Web + Admin Web) + Playwright on Windows PowerShell
$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$PyUvicorn = Join-Path $RepoRoot ".venv\Scripts\uvicorn.exe"

$SimDb = Join-Path $RepoRoot "services\fiduciary-simulator\e2e_sim.db"
$ApiDb = Join-Path $RepoRoot "services\api\e2e_api.db"
if (Test-Path $SimDb) { Remove-Item $SimDb -Force }
if (Test-Path $ApiDb) { Remove-Item $ApiDb -Force }

$procs = @()
try {
    $env:APP_ENV = "local"
    $env:DEMO_MODE_ENABLED = "true"
    $env:REDIS_MEMORY_FALLBACK = "true"
    $env:INLINE_OUTBOX_DISPATCH = "true"
    $env:FIDUCIARY_SIMULATOR_BASE_URL = "http://127.0.0.1:8001"
    $env:API_CALLBACK_URL = "http://127.0.0.1:8000/api/webhooks/fiduciary-ack"
    $env:CORS_ALLOWED_ORIGINS = "http://localhost:3000,http://localhost:3001,http://127.0.0.1:3000,http://127.0.0.1:3001"
    $env:NEXT_PUBLIC_API_BASE_URL = "http://127.0.0.1:8000"

    $env:SIMULATOR_DATABASE_URL = "sqlite+aiosqlite:///./e2e_sim.db"
    $pSim = Start-Process -FilePath $PyUvicorn -ArgumentList "app.main:app", "--host", "127.0.0.1", "--port", "8001" -WorkingDirectory (Join-Path $RepoRoot "services\fiduciary-simulator") -PassThru -NoNewWindow
    $procs += $pSim

    $env:DATABASE_URL = "sqlite+aiosqlite:///./e2e_api.db"
    $pApi = Start-Process -FilePath $PyUvicorn -ArgumentList "app.main:app", "--host", "127.0.0.1", "--port", "8000" -WorkingDirectory (Join-Path $RepoRoot "services\api") -PassThru -NoNewWindow
    $procs += $pApi

    $pCit = Start-Process -FilePath "npm.cmd" -ArgumentList "run", "start" -WorkingDirectory (Join-Path $RepoRoot "apps\citizen-web") -PassThru -NoNewWindow
    $procs += $pCit

    $pAdm = Start-Process -FilePath "npm.cmd" -ArgumentList "run", "start" -WorkingDirectory (Join-Path $RepoRoot "apps\admin-web") -PassThru -NoNewWindow
    $procs += $pAdm

    $urls = @(
        "http://127.0.0.1:8001/health",
        "http://127.0.0.1:8001/ready",
        "http://127.0.0.1:8000/api/health",
        "http://127.0.0.1:8000/api/ready",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:3001"
    )
    foreach ($u in $urls) {
        $ready = $false
        for ($i = 0; $i -lt 45; $i++) {
            try {
                $r = Invoke-WebRequest -Uri $u -UseBasicParsing -TimeoutSec 2
                if ($r.StatusCode -eq 200) { $ready = $true; break }
            } catch {
                Start-Sleep -Milliseconds 500
            }
        }
        if (-not $ready) { throw "Service at $u did not become ready in time." }
        Write-Host "READY: $u"
    }

    Push-Location (Join-Path $RepoRoot "apps\citizen-web")
    try {
        npx playwright test --reporter=list
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    } finally {
        Pop-Location
    }
} finally {
    foreach ($p in $procs) {
        if ($p -and -not $p.HasExited) {
            Stop-Process -Id $p.Id -Force -ErrorAction SilentlyContinue
        }
    }
    # Clean child processes listening on our test ports if spawned via cmd wrapper
    Get-NetTCPConnection -LocalPort 8000,8001,3000,3001 -State Listen -ErrorAction SilentlyContinue | ForEach-Object {
        Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue
    }
    Remove-Item "$SimDb*" -Force -ErrorAction SilentlyContinue
    Remove-Item "$ApiDb*" -Force -ErrorAction SilentlyContinue
}
