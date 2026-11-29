# Run Know Envi locally on Windows

The laptop hosts the Next.js website, FastAPI service and PostgreSQL database. PostgreSQL and private uploads use local Docker volumes. Other devices on the same trusted Wi-Fi can open the site using the laptop's LAN address.

## Requirements
- Windows 10/11 64-bit, PowerShell 5.1+.
- Docker Desktop with Linux container engine running.
- Node.js 20+ and npm.
- 8 GB RAM minimum recommended; 16 GB preferred.
- Initial internet access is needed for dependency/image downloads. Application data stays in local volumes.

## First start
Open PowerShell in the repository root:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\scripts\start-local.ps1
```

The script creates random local secrets in `.env` if missing, detects the laptop LAN IPv4, configures trusted origins, installs dependencies, starts PostgreSQL/API, waits for database readiness, builds the production frontend and starts it on all interfaces.

- Laptop: http://localhost:3000
- Other devices on same Wi-Fi: use the exact LAN URL printed by the script.
- API health: http://localhost:8000/health
- Database readiness: http://localhost:8000/ready
- API docs: http://localhost:8000/docs

Allow inbound ports 3000 and 8000 on **Private networks only** if prompted. Never expose these ports to public networks or configure router port forwarding.

## Create first administrator
After API readiness:

```powershell
.\scripts\create-admin.ps1 -InstitutionName "Your Institution" -InstitutionCode "YOURCOLLEGE01" -AdminName "Institution Administrator" -AdminEmail "admin@example.edu"
```

Enter a unique 12+ character password. Bootstrap refuses to add an administrator if the institution already has users. Sign in at http://localhost:3000/auth/sign-in.

## Development mode
For hot reload:

```powershell
.\scripts\start-local.ps1 -Development
```

## Stop and restart
```powershell
.\scripts\stop-local.ps1
.\scripts\start-local.ps1
```

Stopping preserves database and private uploads. **Do not run `docker compose down -v` unless you intend to delete all local records and uploaded files.**

## Backup
With services running:

```powershell
.\scripts\backup-local.ps1
```

The script exports PostgreSQL and private uploads. Copy backups to a separate device/drive to protect against laptop failure. Test a restore before relying on backups.

## Mobile/LAN access
Phones/tablets must use the laptop's printed LAN IP on the same Wi-Fi. Guest Wi-Fi/client isolation may block devices. The laptop must remain awake, powered and connected. If its IP changes, rerun the start script. Do not use public Wi-Fi for institutional records.

## Troubleshooting
- Docker unavailable: start Docker Desktop and wait for its engine.
- API not ready: `docker compose logs --tail 100 db migrate api`.
- Login origin rejected: rerun start script after reconnecting to Wi-Fi.
- Phone cannot connect: check same Wi-Fi, Private-network firewall access and client isolation.
- Port conflict: stop the process using 3000/8000 and restart.

## Security boundary
This is a laptop-hosted local development/pilot environment, not an internet-facing production deployment. Keep `.env`, database dumps, private uploads and real user data out of Git. Remaining production release gates are in `docs/PROJECT_STATUS.md`: account recovery/MFA/rate limiting, independent security review, full end-to-end/accessibility/load tests, monitoring, tested backups, privacy/retention controls and secure deployment. Local hosting does not remove the need for backups or security controls.
