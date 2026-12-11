# EDU_ONE — Project Status

Status reviewed: 11 December 2026  
Active branch: `main` ([current branch](https://github.com/Bharath496/EDU_ONE/tree/main))  
Application code commit with completed full Project CI: `209e1418deedb29451c2a6fbeb4f63408b3b52d5` ([CI run 48746784515](https://github.com/Bharath496/EDU_ONE/actions/runs/48746784515)); web, API and Windows script jobs all passed. The later GitHub Pages action update to `actions/configure-pages@v6` passed both Project CI and Dependency Security Audit on PR #4.  
The Platform Owner foundation, institution onboarding, signup contrast fix, configured Platform Owner email fix, GitHub Actions upgrades, Python API dependency updates and Next.js 16 / React 19 compatibility fixes are merged into `main`.  
The latest reviewed Vercel production frontend build for `main` is `READY`; the matching API production build was still running at the time of this review. GitHub Pages remains an optional static demo only; it does not host the institutional API or PostgreSQL database.  
Repository: `Bharath496/EDU_ONE`

This page is the current status snapshot. Dated sections below are historical implementation notes; when an older note conflicts with this snapshot, this section and the current `main` branch are authoritative. A green build does not replace institution-specific production security, data-protection and operational sign-off.This document supersedes the original audit's snapshot when describing work added after its base commit. The original audit remains useful as a record of the risks found in the prototype.

## Current architecture

EDU_ONE now has two separate execution paths:

1. **Portfolio demo:** fictional browser-local records and legacy in-memory API routes. Legacy API routes are disabled by default and must not be enabled on a public deployment.
2. **Institutional workspace:** versioned FastAPI `/v1` routes backed by SQLAlchemy models and Alembic migrations. Institutional sign-in uses the database-backed identity system and server-side authorization. A PostgreSQL/Docker Compose development stack is included.

The hosted GitHub Pages site remains a static portfolio/demo frontend. It does not host the institutional API or PostgreSQL database.

## Implemented foundation

- Institution, user, role, student profile, parent/student link, staff assignment, session, audit-event and tenant-owned academic hierarchy models (Department, AcademicProgramme and AcademicClass).
- Public institutional self-registration with a server allowlist of non-platform roles, institution-code validation, email/password validation, database-backed pending/rejected/approved states, College Admin-only review, and immutable role grants after approval.
- Role-specific registration: Student accounts receive a StudentProfile only after approval; HOD requests are department-bound; Class Advisor approval assigns the requested class and scoped permissions; Parent requests create an unverified student link that must be checked by an administrator before student records are visible.
- Public registration options load active institution departments, programmes and classes without exposing private account data. Persistent signup throttling allows 20 attempts per hour; persistent sign-in throttling allows 10 attempts per 15 minutes per IP/account pair and 120 attempts per 15 minutes per IP. Rate-limit records store keyed hashes, not raw IP addresses or email addresses.
- Administrator review UI displays role-specific details, approves/rejects requests, and separately verifies parent/student relationships; registration decisions are audit logged.
- College Admin user-management UI can assign Faculty to course scopes and Class Advisors to class scopes. Assignment creation is idempotent and prevents a second advisor from taking an occupied class.
- Scoped RBAC now applies scope checks only to data permissions; self-service leave permissions and explicitly institution-wide grants are not accidentally blocked by a role's general scope type.
- The static GitHub Pages portfolio disables institutional sign-in/registration because it has no backend. The connected local-server build enables those entry points.
- Twenty Alembic migrations covering identity/audit, courses/attendance, assessments, fees, library, announcements/support, timetable/calendar, placements, leave requests, formal academic structure, institution grading policies, hall tickets/seating, private assignment files, role-aware registration, rate limiting and platform-owner onboarding.
- Password hashing with PBKDF2-HMAC-SHA256 and per-password salts.
- Short-lived signed access tokens and database-stored hashed refresh tokens with rotation/revocation.
- HttpOnly refresh-cookie settings and trusted-origin checks for login, public registration, refresh and logout.
- Server-side permission map and tenant/ownership/department/class/course scope checks. HODs are tied to valid departments; Class Advisors receive class-scoped grants only for the class approved by the institution administrator.
- Student profiles, course catalogue/enrolments, attendance sessions/records/locking, exams with course assessment weights, marks/results publication, assignments/submissions/grading and private assignment-file upload/download.
- Institution-configurable grading bands and live credit-weighted SGPA/CGPA calculations. No GPA is calculated until the institution defines its official grade-point mapping and all enrolled course assessment weights have published results.
- Configurable exam eligibility policy, hall-ticket issue/recheck, attendance and fee holds, room/seat allocation, and student/verified-parent ticket views. No attendance threshold or fee-clearance rule is assumed; the institution must configure it.
- Fee invoices and pending payment requests. Only authorized finance staff can verify/reject a request; a client-provided reference is not proof of payment.
- Library catalogue and circulation, announcements/read receipts, support tickets/messages, timetable/calendar, placement opportunity/application endpoints and student/staff leave requests with HR/leadership review, HOD department-scoped review, Class Advisor class-scoped review and verified-parent submission.
- Audit events for key mutations plus a College Admin-only, institution-scoped audit reader.
- PostgreSQL transaction-scoped advisory locks serialize institutional and Platform Owner login-attempt reservations across account and IP keys; the account key is independent of client IP.
- Registration approval/rejection locks the pending request row before provisioning, preventing concurrent decisions from leaving a usable account after rejection. Public signup uses neutral responses for existing email addresses and already-assigned student registration numbers.
- Assignment uploads are capped at 12 MiB at the ASGI boundary before multipart parsing (including chunked requests), 10 MiB per file and 100 MiB cumulative per student. Students may delete their own unused uploads; submitted files are protected from deletion.
- The npm lockfile refresh workflow runs dependency installation and builds without write credentials, then commits the generated lockfile from a separate clean job with write permission.
- Missingness-aware student early-support analytics using locked attendance and published marks, with department/class scoping and a human-review disclaimer.
- Liveness and database-readiness endpoints.
- Dockerfile, PostgreSQL Compose stack, migration service and one-time first-admin bootstrap script.
- Department, programme, class and section administration UI/API with tenant-safe references and validation when creating student profiles, courses and staff assignments.
- Grading policy configuration UI, exam-weight entry and student GPA/CGPA display, plus verified-parent GPA access for linked students.
- Hall-ticket eligibility policy, Exam Cell ticket register and seating UI, and student/verified-parent hall-ticket views.
- Private assignment file workflow: 10 MB limit, extension/signature validation, DOCX/XLSX/PPTX archive checks, SHA-256 metadata, tenant-private disk storage, owner/verified-parent/assigned-faculty downloads, student submission history and faculty attachment review. Docker Compose persists uploads in a separate named volume.
- CI for frontend lint/typecheck/build, the full API test suite, migration validation, Compose configuration, API container build, PostgreSQL/API integration readiness and Windows PowerShell script parsing.
- Dependabot update configuration for npm, Python and GitHub Actions; scheduled npm and pip security audits. The current audit run reports no known vulnerabilities in the pinned dependency sets.
- Service worker restricted to public static assets; navigation and API/dynamic responses are not cached.
- Demo dashboard and learner module views (alerts, assignments, attendance, fees and marks) use explicit stable fixture IDs rather than display-name matching or a fallback to the first student.
- API responses include security headers and private `/v1` responses are marked `Cache-Control: no-store`; institutional login validates the trusted request origin.

## Verification checkpoints

These are CI results at the named commits, not a claim that every later commit has already been re-verified:

| Commit | Checks observed |
|---|---|
| `d11f600baf2810671e8674988b79fc6363a70103` | Frontend lint, TypeScript check and production build passed |
| `6bb58a380a195e27244311037a0fb355ae771910` | API suite: 70 passed; Alembic migration validation passed |
| `9910a3a55c99a8ed5133da8c9d8ca9b116c11b0d` | API suite and migration validation passed; Docker Compose config validation and API image build passed |
| `68e5f4abca475b2d9a11277834b4151a41a76407` | Full CI passed: frontend lint/typecheck/build; API suite **76 passed**; Alembic migration validation; Compose config; API image build; PostgreSQL + API Compose integration stack reached `/ready` and shut down cleanly |
| `e8ace3cc364c04102e8dd04518262a1da8e94810` | API suite **77 passed**; migration, Compose config, API image build and PostgreSQL/API integration checks passed |
| `12be1a86065d2fff0a28b2afca872d0168b7f8a3` | Frontend lint, TypeScript check and production build passed with the live timetable/calendar page included; API and PostgreSQL integration checks also passed |
| `42a7ce4c76d6348c2f8fbd00a0ad3bcc2a810302` | Full CI passed: frontend lint/typecheck/build; API suite **90 passed**; nine-migration validation; Compose config; API image build; PostgreSQL/API integration readiness; Python and npm dependency audits passed |
| `9c47b7a6e07e118d8a3eefaf1dada1cace6814bd` | Full CI passed after parent-linked leave submission and permission-matrix updates: frontend lint/typecheck/build; API suite **90 passed**; nine-migration validation; Compose config; API image build; PostgreSQL/API integration readiness. Python and npm dependency audits also passed. |
| `bc4a55216a502c34f9a9278aee7e60ee992147f6` | Full CI passed after academic hierarchy and scope enforcement: frontend lint/typecheck/build; API suite **94 passed**; ten-migration validation; Compose config; API image build; PostgreSQL/API integration readiness; Python and npm dependency audits passed |
| `5e02a54a463ff7cc88646be94ee91b4211bed170` | Full CI passed after institution-configurable grading and weighted GPA/CGPA: frontend lint/typecheck/build; API suite **99 passed**; eleven-migration validation; Compose config; API image build; PostgreSQL/API integration readiness; Python and npm dependency audits passed |
| `d1bf49d1522da00d87a832fc7375006e475d6591` | Full CI passed after parent GPA view and grading-policy validation UI: frontend lint/typecheck/build; API suite **99 passed**; eleven-migration validation; Compose config; API image build; PostgreSQL/API integration readiness; Python and npm dependency audits passed |
| `6e0c214b1b9b53f83010a87b3156837e0123c777` | Full CI passed after configurable exam eligibility, hall-ticket issuance, fee/attendance holds and seat allocation: frontend lint/typecheck/build; API suite **102 passed**; twelve-migration validation; Compose config; API image build; PostgreSQL/API integration readiness; Python and npm dependency audits passed |
| `e8d5d36644a38eb7aef6a4131339770cdb167011` | Full CI passed after private assignment uploads, student submission history and scoped file downloads: frontend lint/typecheck/build; API suite **106 passed**; thirteen-migration validation; Compose config; API image build; PostgreSQL/API integration readiness; Python and npm dependency audits passed |
| `6d390b7c4b262286efbdf0f8aa43429a16238142` | Full CI passed after role-aware registration, parent verification, scoped role assignment, local server output and session separation: frontend lint/typecheck, static export and local Next server/signup smoke test; API suite **124 passed**; eighteen-migration validation; Compose config; API image build; PostgreSQL/API integration; Windows PowerShell parsing; Python/npm security audits passed |
| `31343e7cf3913aa9df7ce9e56161cb233e5ab07e` | Re-ran the full suite after frontend warning cleanup: frontend lint/typecheck, static export and local Next server/signup smoke test; API suite **124 passed**; eighteen-migration validation; Compose config; API image build; PostgreSQL/API integration; Windows PowerShell parsing; Python/npm security audits passed |

The latest verified code commit includes the complete role-aware registration and approval workflow, parent relationship verification, scoped Faculty/Class Advisor assignment, the scoped-permission correction, local server output, same-host API cookie behavior, demo/institutional route separation, and the existing academic, finance, attendance, examination, grading, library, placement, support and private file workflows. The published-results analytics defect was fixed: risk analytics now reads published result rows after the exam lifecycle moves to `completed`; a regression fixture covers that state. Attendance sessions now remain open until every active enrolled student has a record; row-level locking prevents marking and locking from racing, with regression coverage for empty, partial and complete rosters. Frontend lint warnings in alerts/attendance and the avatar image component were also addressed. See [final Project CI run 46245120692](https://github.com/Bharath496/EDU_ONE/actions/runs/46245120692) and [dependency audit run 46245120671](https://github.com/Bharath496/EDU_ONE/actions/runs/46245120671).

## Platform Owner and institution authorization foundation — 1–3 December 2026

- Shared password policy updated: all newly created or reset passwords must be at least 8 characters and include uppercase, lowercase, a number and a special character. Backend validation is authoritative; signup and invitation forms mirror the rule. Existing credentials remain usable for sign-in until changed.


The Platform Owner foundation described below is now merged into `main`. It remains a separate platform identity and session type, independent of institution-user accounts. The implementation merge does not mean production bootstrap, SMTP and live tenant onboarding have been completed.

- Platform Owner identity and sessions use their own tables and an explicitly typed access token; the platform token cannot authenticate against institutional routes, and institutional tokens cannot authenticate against platform-owner routes.
- One-time operator bootstrap provisions the configured founder account with the display title Authorizer. The bootstrap script requires a secure operator-supplied password and explicit confirmation. No default password is committed or printed.
- Public institution applications capture institution and authorized representative details. Applications are rate-limited and enter a human-review queue.
- Platform Owner can mark applications under review, request information, approve or reject them with an audit record.
- Approval creates an inactive institution tenant with `onboarding_status=awaiting_admin`; it does not fabricate users or student records.
- Platform Owner can invite the first College Administrator using a hashed, single-use, 48-hour token delivered by SMTP. Acceptance creates the College Admin account and activates the institution.
- Platform Owner can list institutions, suspend/reactivate active institutions with a reason, and inspect platform audit history. Platform privileges do not grant access to private institutional student, parent, staff, academic, finance, file or messaging records.
- Frontend includes separate Platform Owner sign-in, database-backed owner console, public institution application form and first-admin invitation acceptance page.
- Added migration 0020, focused API tests, setup documentation and safe environment placeholders. No additional third-party Python/npm package is required; invitation email uses Python's standard SMTP/TLS libraries.
- The code and migration are merged into `main`; running the production migration, executing the one-time owner bootstrap, configuring SMTP and verifying the deployed owner/admin invitation flow remain release operations.

### Platform onboarding configuration

Required production configuration includes database/JWT secrets, exact trusted/CORS origins, `EDUONE_PUBLIC_URL`, and SMTP host/port/sender credentials. Use STARTTLS (for example port 587) or implicit TLS (for example port 465); do not disable transport encryption. See [Platform Owner setup](PLATFORM_OWNER_SETUP.md) and `.env.example`.

## Remaining work before a production pilot

- College Admin invitation delivery supports configured SMTP and a manual one-time handoff fallback. Production SMTP is not configured. Email verification for public institutional signups, owner/admin password reset and recovery, and MFA remain incomplete. Persistent signup/sign-in throttling has been implemented; independently validate production thresholds and monitoring.
- Independent full tenant-isolation/security review, database-level tenant-consistency constraints and authorization tests for every route/resource combination. The separate independent security review has not been completed.
- Production database migration sign-off, secrets/environment review, HTTPS/trusted-origin verification, encrypted backup and tested restore drills, monitoring and incident response.
- Same-site frontend/API deployment configuration for refresh-cookie reliability and production verification of the separate platform refresh-cookie path.
- Production object storage, malware scanning, short-lived download access, retention policy and restore validation for the implemented tenant-private assignment-file workflow.
- Payment gateway checkout, signed provider webhooks and reconciliation; current finance verification is manual.
- Email/SMS/push notification delivery.
- Complete academic hierarchy lifecycle (edit/archive/transfer), subject-to-programme/class mapping, and migration of remaining legacy free-text scope references. The core Department/Programme/Class entities, admin screens and HOD/Class Advisor assignment scopes are now implemented.
- Additional analytics inputs such as trend history, assignment completion and mentor context; current early-support scoring uses only locked attendance and published exam marks.
- Hall-ticket PDF/print export, bulk seating import and institution-approved exception handling; repeat/backlog and academic-year GPA rules; production object-storage integration, malware scanning, file retention and backup/restore validation; richer student/parent services.
- Full browser end-to-end, accessibility, load and independent security testing across institution, roles and real-device layouts.
- Institutional privacy/consent, retention/deletion and data-processing policies.

## Safety decision

Do not load real student, parent, staff, attendance, examination or financial records into the hosted demo or treat the repository as a production college ERP yet. Do not enable `EDUONE_DEMO_MODE` on a public API. The current work is a materially stronger development foundation, but external services, deployment controls and independent verification remain necessary.

## Local laptop hosting and responsive navigation — 29 November 2026

- Added Windows PowerShell helpers to start the local PostgreSQL/API stack and Next.js web server, create the first College Admin, stop services without deleting data, and export local database/private-upload backups.
- Added Windows laptop-hosting documentation covering same-Wi-Fi access, local secrets, firewall scope, troubleshooting and data-preservation warnings.
- Updated the institutional workspace header so its role-specific navigation links become a horizontally scrollable, non-wrapping strip on narrow screens rather than overflowing the viewport.
- Corrected the API client's expired-session redirect to the actual institutional sign-in route (/auth/sign-in).
- These script and UI changes are merged into `main` and read back from GitHub. GitHub CI validates PowerShell syntax and the local Next.js server/signup route, but the scripts have **not** been executed on the user's Windows laptop in this review. Docker startup, browser layouts on actual devices and backup restoration still require local verification.


## Role-aware registration and local-server corrections — 29 November 2026

- Added role-aware public registration for Student, Parent, Faculty, HOD, Class Advisor and supported institutional staff positions. Platform-level and College Admin roles cannot be self-requested.
- Approval creates the appropriate student profile or class-scoped assignment. Parent/student links remain unverified until an administrator checks them.
- Added a public academic-options endpoint, database-backed signup rate limiting, parent-link verification UI, readable reviewer details, and regression tests.
- Fixed the local startup script, made the Next.js output mode server-capable on the laptop while retaining static export for GitHub Pages, and resolve the API host from the browser hostname so refresh cookies remain same-site on both localhost and same-Wi-Fi devices.
- Added Windows PowerShell syntax validation to CI and hardened local backup output checks.
- CI separately builds the local server configuration and starts it to verify the public signup page returns successfully.
- Final CI now passes on the latest code commit, including the local Next.js server/signup route smoke test and Windows PowerShell parsing. The scripts have still **not** been executed on the user's own Windows laptop. Local Docker Desktop startup, first-admin creation, actual LAN access, backup restoration and real-device layout verification remain outstanding.



## Sign-in abuse protection — 29 November 2026

- Added a persistent authentication-attempt table and migration 0019.
- Repeated sign-in attempts are throttled at 10 per 15 minutes for the same client/account pair and 120 per 15 minutes per client IP. The API returns HTTP 429 with a 15-minute Retry-After value.
- IP and account identifiers are HMAC-keyed before storage; raw IP addresses and email addresses are not persisted in the rate-limit table.
- A successful sign-in clears the matching client/account attempt history. Old attempt records are pruned after 24 hours.
- Added an API regression test for the sign-in threshold. Full CI and dependency audit are being re-run on the resulting branch commit.


## Current branch verification and release gates — 3 December 2026

- The frontend has a generated `apps/web/package-lock.json` resolving Next.js 16.5.0 and React/React DOM 19.3.1. The root `package.json` contains scripts only and deliberately has no root lockfile; this avoids Next.js treating the app as a multi-lockfile workspace. The frontend lockfile is installed with Node.js 24 using a clean `npm ci` install. The React 19 AvatarGroup type issue and the removed Next.js 16 `next lint` command were corrected before merge.
- Project CI, dependency audit and GitHub Pages build workflows now use Node.js 24 (matching the Vercel frontend project's configured Node major) and deterministic npm installs. GitHub Actions were upgraded to current Node 24-compatible major versions.
- A lockfile refresh workflow runs when `apps/web/package.json` changes, regenerates the frontend lockfile, validates a clean `npm ci` install and frontend checks, and commits the lockfile update to the active branch.
- Preview database isolation remains database-level: `edu_one_preview` is separate from Production's `neondb`, but both reside on the same Neon endpoint/cluster. Preview readiness and ABC academic registration options were previously verified with HTTP 200; the Preview database has no Platform Owner bootstrap account.
- The first College Admin invitation and pending student approval require authenticated, browser-level testing with the intended accounts. No administrator invitation has been sent, and no student request has been approved or rejected by this work.
- Production SMTP is not configured. Do not treat the manual Gmail handoff as proof of delivery; verify the actual recipient and acceptance.
- The Vercel Hobby team has previously received a daily deployment-rate-limit response. Avoid unnecessary Preview deployments; CI is the authoritative code check while Vercel capacity is constrained.


### Final Preview verification — 3 December 2026

The latest Preview deployments for commit `e6cfac2fd322ba5c4e36adadfa29f5cf1d17cf4e` are READY for both frontend and API. The public frontend routes `/`, `/platform/sign-in`, `/auth/sign-up` and `/platform/accept-invitation` returned HTTP 200. The Preview API `/ready` endpoint returned HTTP 200 with the database connected, and ABC registration options returned 4 departments, 6 programmes and 36 classes. The Preview bootstrap status remains `owner_exists=false`; therefore the first-admin invitation and student-approval workflows have not been exercised end-to-end with authenticated accounts.
