param([string]$Destination=".\backups")
$ErrorActionPreference="Stop";$Root=(Resolve-Path (Join-Path $PSScriptRoot "..")).Path;Set-Location $Root
New-Item -ItemType Directory -Force -Path $Destination|Out-Null
$stamp=Get-Date -Format "yyyyMMdd-HHmmss";$dest=(Resolve-Path $Destination).Path
$dbFile=Join-Path $dest "know-envi-db-$stamp.sql";$uploadsFile=Join-Path $dest "know-envi-uploads-$stamp.tar"
$dump = docker compose exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
if($LASTEXITCODE -ne 0){throw "PostgreSQL dump failed."}
[IO.File]::WriteAllText($dbFile,($dump -join [Environment]::NewLine),[Text.UTF8Encoding]::new($false))
$dockerPath=$dest.Replace('\','/')
docker compose run --rm --no-deps --volume "$dockerPath:/backup" api sh -c "tar -cf /backup/know-envi-uploads-$stamp.tar -C /app/private_uploads ."
if($LASTEXITCODE -ne 0){throw "Private uploads backup failed."}
Write-Host "Database backup: $dbFile";Write-Host "Uploads backup: $uploadsFile"
