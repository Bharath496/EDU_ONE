param([string]$Destination=".\backups")
$ErrorActionPreference="Stop";$Root=(Resolve-Path (Join-Path $PSScriptRoot "..")).Path;Set-Location $Root;New-Item -ItemType Directory -Force -Path $Destination|Out-Null
$stamp=Get-Date -Format "yyyyMMdd-HHmmss";$dest=(Resolve-Path $Destination).Path;$dbFile=Join-Path $dest "know-envi-db-$stamp.sql";$uploadsFile=Join-Path $dest "know-envi-uploads-$stamp.tar"
docker compose exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB"'|Set-Content -Path $dbFile -Encoding utf8;if($LASTEXITCODE -ne 0){throw "Database backup failed."}
$mount=(Get-Location).Path+"/"+$Destination.TrimStart(".","\")
docker compose run --rm --no-deps -v eduone-private-uploads:/source -v "$mount:/backup" api sh -c "tar -cf /backup/know-envi-uploads-$stamp.tar -C /app/private_uploads .";if($LASTEXITCODE -ne 0){throw "Uploads backup failed."}
Write-Host "Database backup: $dbFile";Write-Host "Uploads backup: $uploadsFile"
