param([string]$Destination = ".\\backups")
$ErrorActionPreference = "Stop"
$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $Root

$services = docker compose ps --services --filter "status=running"
if ($LASTEXITCODE -ne 0 -or $services -notcontains "db" -or $services -notcontains "api") {
    throw "Start the Know Envi database and API before creating a backup."
}

New-Item -ItemType Directory -Force -Path $Destination | Out-Null
$stamp = Get-Date -Format "yyyyMMdd-HHmmss"
$dest = (Resolve-Path $Destination).Path
$dbFile = Join-Path $dest "know-envi-db-$stamp.sql"
$uploadsFile = Join-Path $dest "know-envi-uploads-$stamp.tar"
$dockerPath = $dest.Replace('\','/')

Write-Host "Exporting PostgreSQL database..."
$dump = docker compose exec -T db sh -c 'pg_dump --no-owner --no-acl -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
if ($LASTEXITCODE -ne 0 -or -not $dump) { throw "PostgreSQL dump failed or returned no data." }
[IO.File]::WriteAllText($dbFile, ($dump -join [Environment]::NewLine), [Text.UTF8Encoding]::new($false))

Write-Host "Archiving private uploads..."
docker compose run --rm --no-deps --volume "${dockerPath}:/backup" api sh -c "tar -cf /backup/know-envi-uploads-$stamp.tar -C /app/private_uploads ."
if ($LASTEXITCODE -ne 0) { throw "Private uploads backup failed." }
if (-not (Test-Path $dbFile) -or -not (Test-Path $uploadsFile)) { throw "Backup verification failed; one or more output files are missing." }

$dbSize = (Get-Item $dbFile).Length
$uploadsSize = (Get-Item $uploadsFile).Length
Write-Host "Backup completed:"
Write-Host "Database: $dbFile ($dbSize bytes)"
Write-Host "Uploads:  $uploadsFile ($uploadsSize bytes)"
Write-Host "Copy these files to a separate drive. Restore testing is still required before treating the backup as disaster recovery."
