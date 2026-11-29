param([switch]$Development)
$ErrorActionPreference = "Stop"
$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $Root

function Set-EnvLine([string]$Path, [string]$Name, [string]$Value) {
    $lines = @(Get-Content -Path $Path -ErrorAction SilentlyContinue)
    $pattern = "^$([regex]::Escape($Name))="
    $replacement = "$Name=$Value"
    $found = $false
    $lines = @($lines | ForEach-Object {
        if ($_ -match $pattern) { $found = $true; $replacement } else { $_ }
    })
    if (-not $found) { $lines += $replacement }
    Set-Content -Path $Path -Value $lines -Encoding ascii
}

function New-RandomSecret([int]$ByteCount = 48) {
    $bytes = New-Object byte[] $ByteCount
    $rng = [Security.Cryptography.RandomNumberGenerator]::Create()
    try { $rng.GetBytes($bytes) } finally { $rng.Dispose() }
    return [Convert]::ToBase64String($bytes).TrimEnd('=').Replace('+','-').Replace('/','_')
}

if (-not (Get-Command docker -ErrorAction SilentlyContinue)) { throw "Docker Desktop is required." }
if (-not (Get-Command node -ErrorAction SilentlyContinue) -or -not (Get-Command npm -ErrorAction SilentlyContinue)) { throw "Node.js 20+ and npm are required." }
docker info *> $null
if ($LASTEXITCODE -ne 0) { throw "Start Docker Desktop and wait for its engine." }

$envFile = Join-Path $Root ".env"
if (-not (Test-Path $envFile)) {
    @(
        "POSTGRES_DB=edu_one",
        "POSTGRES_USER=eduone",
        "API_PORT=8000",
        "COOKIE_SECURE=false",
        "COOKIE_SAMESITE=lax"
    ) | Set-Content -Path $envFile -Encoding ascii
}
$envText = Get-Content -Path $envFile -Raw
if ($envText -notmatch '(?m)^POSTGRES_PASSWORD=\S+' -or $envText -match 'replace-with-a-long-random-url-safe-password') {
    Set-EnvLine $envFile "POSTGRES_PASSWORD" (New-RandomSecret 36)
}
$envText = Get-Content -Path $envFile -Raw
if ($envText -notmatch '(?m)^JWT_SECRET_KEY=\S+' -or $envText -match 'replace-with-a-random-secret') {
    Set-EnvLine $envFile "JWT_SECRET_KEY" (New-RandomSecret 48)
}

$ip = Get-NetIPConfiguration |
    Where-Object { $_.NetAdapter.Status -eq "Up" -and $_.IPv4DefaultGateway -and $_.IPv4Address } |
    Sort-Object InterfaceMetric |
    Select-Object -First 1 |
    ForEach-Object { $_.IPv4Address[0].IPAddress }
if (-not $ip) { throw "Connect to Wi-Fi/Ethernet; no LAN IPv4 address found." }

Set-EnvLine $envFile "API_PORT" "8000"
Set-EnvLine $envFile "COOKIE_SECURE" "false"
Set-EnvLine $envFile "COOKIE_SAMESITE" "lax"
$origins = "http://localhost:3000,http://127.0.0.1:3000,http://$($ip):3000"
Set-EnvLine $envFile "CORS_ORIGINS" $origins
Set-EnvLine $envFile "AUTH_ALLOWED_ORIGINS" $origins
$apiUrl = "http://$($ip):8000"
$env:NEXT_PUBLIC_INSTITUTIONAL_API_ENABLED = "true"
$env:NEXT_OUTPUT_MODE = "server"

Write-Host "Installing frontend dependencies..."
npm --prefix apps/web install --no-audit --no-fund
if ($LASTEXITCODE -ne 0) { throw "Frontend dependency installation failed." }

Write-Host "Starting PostgreSQL, applying migrations and starting API..."
docker compose up --build -d db api
if ($LASTEXITCODE -ne 0) { throw "Docker Compose failed to start the database/API." }

$ready = $false
for ($attempt = 0; $attempt -lt 45; $attempt++) {
    try {
        $health = Invoke-RestMethod "$apiUrl/ready" -TimeoutSec 3
        if ($health.status -eq "ready") { $ready = $true; break }
    } catch { Start-Sleep -Seconds 2 }
}
if (-not $ready) {
    docker compose ps
    docker compose logs --tail 100 db migrate api
    throw "Database/API did not become ready. Review the logs above."
}

if ($Development) {
    Write-Host "Starting Next.js development server..."
    $web = Start-Process -FilePath "node.exe" -ArgumentList @("node_modules/next/dist/bin/next","dev","--hostname","0.0.0.0") -WorkingDirectory (Join-Path $Root "apps/web") -PassThru -WindowStyle Minimized
} else {
    Write-Host "Building production frontend..."
    npm --prefix apps/web run build
    if ($LASTEXITCODE -ne 0) { throw "Frontend production build failed." }
    $web = Start-Process -FilePath "node.exe" -ArgumentList @("node_modules/next/dist/bin/next","start","--hostname","0.0.0.0") -WorkingDirectory (Join-Path $Root "apps/web") -PassThru -WindowStyle Minimized
}

$web.Id | Set-Content -Path (Join-Path $Root ".local-web.pid") -Encoding ascii
Start-Sleep -Seconds 5
if ($web.HasExited) { throw "The frontend server exited during startup. Check the Next.js output." }
Write-Host "Know Envi: http://localhost:3000" -ForegroundColor Green
Write-Host "Same-Wi-Fi devices: http://$($ip):3000"
Write-Host "API readiness: $apiUrl/ready | API docs: $apiUrl/docs"
Write-Host "Web process ID: $($web.Id). Stop using .\scripts\stop-local.ps1"
Write-Host "Allow ports 3000 and 8000 on Windows Private networks only if prompted."
