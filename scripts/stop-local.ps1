$ErrorActionPreference="Continue"
$Root=(Resolve-Path (Join-Path $PSScriptRoot "..")).Path;Set-Location $Root
$pidFile=Join-Path $Root ".local-web.pid"
if(Test-Path $pidFile){
  $webPid=0
  if([int]::TryParse((Get-Content $pidFile -Raw).Trim(),[ref]$webPid)){
    $process=Get-Process -Id $webPid -ErrorAction SilentlyContinue
    if($process){Stop-Process -Id $webPid -Force;Write-Host "Stopped local web server process $webPid."}
  }
  Remove-Item $pidFile -Force -ErrorAction SilentlyContinue
}
docker compose down
if($LASTEXITCODE -ne 0){throw "Docker Compose shutdown failed."}
Write-Host "API and PostgreSQL stopped; database and private uploads preserved."
Write-Host "Do not run docker compose down -v unless deleting all local data is intentional."
