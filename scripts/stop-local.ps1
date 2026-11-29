Set-Location (Resolve-Path (Join-Path $PSScriptRoot ".."));docker compose down
Write-Host "API and PostgreSQL stopped; database and uploads preserved."
Write-Host "Stop the Next.js node.exe process from Task Manager if it remains running."
Write-Host "Do not use docker compose down -v unless deleting all local data is intentional."
