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

Enter a unique 12+ character password. Bootstrap refuses to add an administrator if the institution already has users. 
Sign in at http://localhost:3000/auth/sign-in.

The GitHub Pages portfolio remains static and does not host the institutional API/database. Its institutional sign-in and registration actions are intentionally disabled. The local startup script enables those actions only in the connected local build and resolves the API on the same hostname used by the browser, so refresh cookies work on both localhost and same-Wi-Fi devices.

## Public account registration and approvals

Share the registration page with people who should request an institutional account:

- Laptop: http://localhost:3000/auth/sign-up
- Same-Wi-Fi devices: use the laptop LAN address printed by the startup script, followed by `/auth/sign-up`.

Give registrants the institution code created above. They choose one requested position; they do not receive access just by submitting the form. Student requests require department, college registration number and semester. HOD requests require a department. Class Advisor requests require a class/section. Parent requests require the student's college registration number and create a relationship that remains unverified until an administrator checks it.

After sign-in as the College Admin, open **Registration approvals** in the institutional workspace. Approve or reject each request. Approval creates the account and the relevant student profile or scoped role assignment. Parent accounts can sign in after approval, but student records remain hidden until the separate parent relationship verification is completed on the same page. Approved users return to the sign-in page and use the same institution code, email and password on future visits.

The registration endpoint limits each client IP to 20 attempts per hour and stores only a keyed hash of the IP for that limit. Public parent signup does not reveal whether a student registration number exists; the institution resolves it during review. The approvals page is the administrator's in-app inbox; email notifications are not configured.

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
This is a laptop-hosted local development/pilot environment, not an internet-facing production deployment. Keep `.env`, database dumps, private uploads and real user data out of Git. Public registration and sign-in throttling are implemented. Remaining production release gates are in `docs/PROJECT_STATUS.md`: verified account recovery and MFA, external notification delivery, independent security review, full end-to-end/accessibility/load tests, monitoring, tested backups, privacy/retention controls and secure HTTPS deployment. Local hosting does not remove the need for backups or security controls.
