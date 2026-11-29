param([switch]$Development)
$ErrorActionPreference="Stop";$Root=(Resolve-Path (Join-Path $PSScriptRoot "..")).Path;Set-Location $Root
function Set-EnvLine([string]$Path,[string]$Name,[string]$Value){$lines=@(Get-Content $Path -ErrorAction SilentlyContinue);$pattern="^$([regex]::Escape($Name))=";$replacement="$Name=$Value";$found=$false;$lines=@($lines|ForEach-Object{if($_ -match $pattern){$found=$true;$replacement}else{$_}});if(-not $found){$lines+=$replacement};Set-Content $Path $lines -Encoding utf8}
if(-not(Get-Command docker -ErrorAction SilentlyContinue)){throw "Docker Desktop is required."};if(-not(Get-Command node -ErrorAction SilentlyContinue)-or -not(Get-Command npm -ErrorAction SilentlyContinue)){throw "Node.js 20+ and npm are required."}
docker info *> $null;if($LASTEXITCODE -ne 0){throw "Start Docker Desktop and wait for its engine."}
$envFile=Join-Path $Root ".env"
if(-not(Test-Path $envFile)){@("POSTGRES_DB=edu_one","POSTGRES_USER=eduone","API_PORT=8000","COOKIE_SECURE=false","COOKIE_SAMESITE=lax","CORS_ORIGINS=http://localhost:3000,http://127.0.0.1:3000","AUTH_ALLOWED_ORIGINS=http://localhost:3000,http://127.0.0.1:3000")|Set-Content $envFile -Encoding utf8}
$envText=Get-Content $envFile -Raw
if($envText -notmatch '(?m)^POSTGRES_PASSWORD=.+
$ip=Get-NetIPAddress -AddressFamily IPv4|Where-Object{$_.IPAddress -notlike "127.*" -and $_.IPAddress -notlike "169.254.*"}|Sort-Object InterfaceMetric|Select-Object -First 1 -ExpandProperty IPAddress
if(-not $ip){throw "Connect to Wi-Fi/Ethernet; no LAN IPv4 address found."}
$origins="http://localhost:3000,http://127.0.0.1:3000,http://"+$ip+":3000";Set-EnvLine $envFile "CORS_ORIGINS" $origins;Set-EnvLine $envFile "AUTH_ALLOWED_ORIGINS" $origins
$apiUrl="http://"+$ip+":8000";$env:NEXT_PUBLIC_API_URL=$apiUrl
Write-Host "Installing web dependencies...";npm --prefix apps/web install;if($LASTEXITCODE -ne 0){throw "npm install failed."}
Write-Host "Starting PostgreSQL and API...";docker compose up --build -d db api;if($LASTEXITCODE -ne 0){throw "Docker Compose failed."}
$ready=$false;for($i=0;$i -lt 45;$i++){try{$r=Invoke-RestMethod "$apiUrl/ready" -TimeoutSec 3;if($r.status -eq "ready"){$ready=$true;break}}catch{Start-Sleep 2}}
if(-not $ready){docker compose ps;docker compose logs --tail 80 api db;throw "API/database did not become ready."}
if($Development){$web=Start-Process node.exe -ArgumentList @("node_modules/next/dist/bin/next","dev","--hostname","0.0.0.0") -WorkingDirectory (Join-Path $Root "apps/web") -PassThru -WindowStyle Minimized}
else{Write-Host "Building production web app...";npm run build:web;if($LASTEXITCODE -ne 0){throw "Frontend build failed."};$web=Start-Process node.exe -ArgumentList @("node_modules/next/dist/bin/next","start","--hostname","0.0.0.0") -WorkingDirectory (Join-Path $Root "apps/web") -PassThru -WindowStyle Minimized}
$web.Id | Set-Content (Join-Path $Root ".local-web.pid");Start-Sleep 5;Write-Host "Know Envi: http://localhost:3000" -ForegroundColor Green;Write-Host ("Same-Wi-Fi devices: http://"+$ip+":3000");Write-Host "API readiness: $apiUrl/ready | API docs: $apiUrl/docs";Write-Host "Web process ID: $($web.Id). Stop using .\scripts\stop-local.ps1";Write-Host "Allow ports 3000 and 8000 on Windows Private networks only if prompted."
 -or $envText -match 'replace-with-a-long-random-url-safe-password'){
  $rng=[Security.Cryptography.RandomNumberGenerator]::Create();$a=New-Object byte[] 36;$rng.GetBytes($a);$rng.Dispose()
  Set-EnvLine $envFile "POSTGRES_PASSWORD" ([BitConverter]::ToString($a).Replace('-','').ToLowerInvariant())
}
$envText=Get-Content $envFile -Raw
if($envText -notmatch '(?m)^JWT_SECRET_KEY=.+
$ip=Get-NetIPAddress -AddressFamily IPv4|Where-Object{$_.IPAddress -notlike "127.*" -and $_.IPAddress -notlike "169.254.*"}|Sort-Object InterfaceMetric|Select-Object -First 1 -ExpandProperty IPAddress
if(-not $ip){throw "Connect to Wi-Fi/Ethernet; no LAN IPv4 address found."}
$origins="http://localhost:3000,http://127.0.0.1:3000,http://"+$ip+":3000";Set-EnvLine $envFile "CORS_ORIGINS" $origins;Set-EnvLine $envFile "AUTH_ALLOWED_ORIGINS" $origins
$apiUrl="http://"+$ip+":8000";$env:NEXT_PUBLIC_API_URL=$apiUrl
Write-Host "Installing web dependencies...";npm --prefix apps/web install;if($LASTEXITCODE -ne 0){throw "npm install failed."}
Write-Host "Starting PostgreSQL and API...";docker compose up --build -d db api;if($LASTEXITCODE -ne 0){throw "Docker Compose failed."}
$ready=$false;for($i=0;$i -lt 45;$i++){try{$r=Invoke-RestMethod "$apiUrl/ready" -TimeoutSec 3;if($r.status -eq "ready"){$ready=$true;break}}catch{Start-Sleep 2}}
if(-not $ready){docker compose ps;docker compose logs --tail 80 api db;throw "API/database did not become ready."}
if($Development){$web=Start-Process cmd.exe -ArgumentList "/c npm run dev -- --hostname 0.0.0.0" -WorkingDirectory (Join-Path $Root "apps/web") -PassThru -WindowStyle Minimized}
else{Write-Host "Building production web app...";npm run build:web;if($LASTEXITCODE -ne 0){throw "Frontend build failed."};$web=Start-Process cmd.exe -ArgumentList "/c npm run start -- --hostname 0.0.0.0" -WorkingDirectory (Join-Path $Root "apps/web") -PassThru -WindowStyle Minimized}
Start-Sleep 5;Write-Host "Know Envi: http://localhost:3000" -ForegroundColor Green;Write-Host ("Same-Wi-Fi devices: http://"+$ip+":3000");Write-Host "API readiness: $apiUrl/ready | API docs: $apiUrl/docs";Write-Host "Web process ID: $($web.Id). Stop using .\scripts\stop-local.ps1";Write-Host "Allow ports 3000 and 8000 on Windows Private networks only if prompted."
 -or $envText -match 'replace-with-a-random-secret'){
  $rng=[Security.Cryptography.RandomNumberGenerator]::Create();$b=New-Object byte[] 48;$rng.GetBytes($b);$rng.Dispose()
  Set-EnvLine $envFile "JWT_SECRET_KEY" ([Convert]::ToBase64String($b).TrimEnd('=').Replace('+','-').Replace('/','_'))
}
$ip=Get-NetIPAddress -AddressFamily IPv4|Where-Object{$_.IPAddress -notlike "127.*" -and $_.IPAddress -notlike "169.254.*"}|Sort-Object InterfaceMetric|Select-Object -First 1 -ExpandProperty IPAddress
if(-not $ip){throw "Connect to Wi-Fi/Ethernet; no LAN IPv4 address found."}
$origins="http://localhost:3000,http://127.0.0.1:3000,http://"+$ip+":3000";Set-EnvLine $envFile "CORS_ORIGINS" $origins;Set-EnvLine $envFile "AUTH_ALLOWED_ORIGINS" $origins
$apiUrl="http://"+$ip+":8000";$env:NEXT_PUBLIC_API_URL=$apiUrl
Write-Host "Installing web dependencies...";npm --prefix apps/web install;if($LASTEXITCODE -ne 0){throw "npm install failed."}
Write-Host "Starting PostgreSQL and API...";docker compose up --build -d db api;if($LASTEXITCODE -ne 0){throw "Docker Compose failed."}
$ready=$false;for($i=0;$i -lt 45;$i++){try{$r=Invoke-RestMethod "$apiUrl/ready" -TimeoutSec 3;if($r.status -eq "ready"){$ready=$true;break}}catch{Start-Sleep 2}}
if(-not $ready){docker compose ps;docker compose logs --tail 80 api db;throw "API/database did not become ready."}
if($Development){$web=Start-Process cmd.exe -ArgumentList "/c npm run dev -- --hostname 0.0.0.0" -WorkingDirectory (Join-Path $Root "apps/web") -PassThru -WindowStyle Minimized}
else{Write-Host "Building production web app...";npm run build:web;if($LASTEXITCODE -ne 0){throw "Frontend build failed."};$web=Start-Process cmd.exe -ArgumentList "/c npm run start -- --hostname 0.0.0.0" -WorkingDirectory (Join-Path $Root "apps/web") -PassThru -WindowStyle Minimized}
Start-Sleep 5;Write-Host "Know Envi: http://localhost:3000" -ForegroundColor Green;Write-Host ("Same-Wi-Fi devices: http://"+$ip+":3000");Write-Host "API readiness: $apiUrl/ready | API docs: $apiUrl/docs";Write-Host "Web process ID: $($web.Id). Stop using .\scripts\stop-local.ps1";Write-Host "Allow ports 3000 and 8000 on Windows Private networks only if prompted."
