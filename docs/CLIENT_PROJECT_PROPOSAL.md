# Know Envi — Client Project Proposal

**Product:** Know Envi (repository: EDU_ONE)  
**Document type:** Client-facing solution proposal  
**Version:** 1.0  
**Prepared on:** 29 November 2026  
**Status:** Proposal baseline — client-specific scope, schedule and commercials require discovery approval.

---

## 1. Executive summary

Know Envi is a modular college operations and student-success platform concept designed to bring academic administration, student services, communication and institutional reporting into one role-aware web application.

The current EDU_ONE implementation is a demonstrable portfolio/prototype foundation. It includes role-specific experiences for Super Admin, College Admin, Faculty, Student, Parent and Staff, a broad set of academic and administrative workflows, browser-persisted demo data, and a FastAPI demonstration API.

For an institution, the proposed engagement is to validate the institution's workflows, configure the solution to its approved requirements, complete production-grade backend and security work, migrate agreed data, test with nominated users, and deploy with training and support. The existing demo must not be represented as a production-ready student information system: its browser workspace and in-memory API are demonstration implementations.

## 2. Client context and problem statement

Many institutions coordinate student, academic and administrative information across spreadsheets, paper registers, messaging groups and disconnected software. This can lead to duplicate entry, delayed updates, fragmented communication, limited visibility into attendance or academic risk, and time-consuming reporting.

**Discovery items to confirm with the client**
- Current systems and data sources (SIS, ERP, LMS, spreadsheets and paper records).
- Number of campuses, departments, programmes, users and active students.
- Current attendance, assessment, fee, library and communication workflows.
- Reports required by management, departments, faculty, students and parents.
- Existing identity provider, hosting constraints and integrations.
- Data protection, retention, accessibility and audit requirements.

No quantified savings or performance improvement is claimed until a baseline is agreed with the client.

## 3. Proposed solution

A responsive, role-aware web platform with a shared institutional workspace and connected modules. Users see the functions and records relevant to their role. The final scope, workflows and integrations will be confirmed during discovery and recorded in an approved requirements specification.

### 3.1 User roles

| Role | Intended responsibilities |
|---|---|
| Super Admin | Platform-level tenant and platform administration |
| College Admin | Institution setup, users, academic operations, reports and support oversight |
| Faculty | Teaching workflows, attendance, assignments, exams and marks |
| Student | Personal attendance, courses, assignments, exams, fees and notices |
| Parent | Approved student progress and communication visibility |
| Staff | Assigned operational workflows and support tasks |

The prototype contains demo role selection and fictional demo institutions. Real identity verification, SSO, account provisioning and institution-grade authorization must be implemented and security-tested before live use.

### 3.2 Functional modules

| Module | Proposed capability |
|---|---|
| Dashboard | Role-specific summaries, priorities and relevant institutional indicators |
| Student records | Student profiles, search, filters, status and exports |
| Faculty | Faculty directory, department/designation details and workload information |
| Academics | Courses, subjects, credits, semesters, departments and faculty assignments |
| Timetable | Weekly class schedules, rooms and class-time information |
| Attendance | Session-based attendance, bulk marking, history and attendance summaries |
| Assignments | Assignment creation, publication, student submissions and progress |
| Exams | Assessment schedules, type, date, time, venue and status |
| Marks and grades | Internal/external marks, totals, grades and pass/fail status |
| Fees | Fee ledger, due-state visibility, collection reporting and payment integration scope |
| Library | Book catalogue, availability and issue/return workflows |
| Communication | Internal messages, contacts and inbox |
| Notices and alerts | Audience-targeted notices, priority, pinned items and read state |
| Student Intelligence | Explainable risk indicators using approved academic/attendance rules |
| Reports | Role-controlled operational exports and institution-specific reports |
| Support | FAQs and support-ticket workflow |
| Settings and profiles | User preferences and approved workspace administration |
| Roles and permissions | Role/module access configuration, subject to production authorization controls |
| Platform administration | Tenant, institution and platform-level administration where applicable |

Module availability in the current demo does not mean that every module is production-integrated. The production scope will explicitly distinguish existing prototype behavior, configuration, new development and third-party integration.

## 4. Key user journeys

1. **Institution onboarding:** institution details and structure are confirmed; departments, programmes, terms, roles and authorized users are configured.
2. **Student lifecycle:** authorized staff create/import a student record; the student receives an account through the approved identity process; changes are tracked.
3. **Attendance:** faculty selects a class/session, records attendance, submits it, and authorized users view the resulting summary.
4. **Assessment:** faculty publishes an assignment or exam; students view the details and submit work where included in scope; faculty records marks and releases results.
5. **Student and parent visibility:** each user sees only records permitted by the institution's policies and consent/relationship rules.
6. **Fee operations:** authorized staff maintain fee records; students view dues; actual online payment is enabled only through an approved payment provider and reconciliation process.
7. **Student support:** an authorized user raises a ticket; assigned staff manage status and resolution.
8. **Management reporting:** authorized administrators generate approved reports with access controls and export rules.

## 5. Benefits and expected outcomes

Subject to implementation and user adoption, Know Envi is intended to:
- Reduce repeated entry across agreed workflows.
- Give authorized users a more consistent view of institutional information.
- Make attendance and academic progress easier to monitor.
- Improve the timeliness and targeting of notices and updates.
- Standardize recurring operational reports.
- Surface explainable student-support signals for human review.
- Provide a foundation for future integrations and multi-campus growth.

These are intended outcomes, not guaranteed results. Success measures and baselines will be agreed during discovery.

## 6. Delivery approach and phases

| Phase | Activities | Exit criteria |
|---|---|---|
| 1. Discovery | Stakeholder workshops, current-state mapping, user roles, integrations, data and compliance review | Signed requirements and scope |
| 2. Solution design | Architecture, workflows, UI review, data model, security and deployment design | Client design approval |
| 3. Build and configuration | Implement agreed modules, permissions, integrations and institution-specific rules | Feature review against acceptance criteria |
| 4. Data preparation and migration | Data mapping, cleansing, trial imports and reconciliation | Client-approved migration results |
| 5. Verification | Functional, integration, security, performance, accessibility and user-acceptance testing | Critical defects resolved; UAT sign-off |
| 6. Deployment | Production infrastructure, monitoring, backup, release and rollback preparation | Production go-live approval |
| 7. Training and handover | Role-based training, administrator guide, technical handover and support transition | Handover checklist signed |
| 8. Support and improvement | Warranty/support process, incident handling and prioritized enhancements | Agreed service reviews |

A delivery calendar and resource plan will be supplied after discovery. Dates must not be committed before scope, integrations, data quality and client dependencies are assessed.

## 7. Deliverables

The final statement of work will specify which of the following are included:
- Approved requirements specification and scope matrix.
- Solution architecture and deployment design.
- Configured and developed web application.
- Agreed API services and integration documentation.
- Data migration mapping, scripts and reconciliation report, if migration is in scope.
- Test plan, test evidence and UAT sign-off record.
- Production deployment and rollback runbook.
- Administrator and end-user documentation.
- Role-based training sessions.
- Source-code and operational handover terms.
- Support and maintenance plan.

## 8. Technology foundation

**Current prototype foundation (verified in repository documentation):**
- Web: Next.js 14, React 18, TypeScript, Tailwind CSS, Zustand, Axios and Lucide React.
- API demonstration: FastAPI, Pydantic and Uvicorn.
- Testing and automation: Pytest, TypeScript type checking, production static build and GitHub Actions.
- Delivery demo: GitHub Pages static frontend and a local FastAPI API.

**Production architecture to be finalized with the client:**
- Server-side authentication and authorization.
- Durable relational database, schema migrations and data lifecycle controls.
- Tenant isolation where multiple institutions are hosted.
- Secure file/document storage.
- Managed secrets, encryption, backups and disaster recovery.
- Monitoring, logs, alerting, rate limits and incident response.
- Approved integrations for identity, messaging, payments and existing institutional systems.

The final hosting provider, database, cloud region, operating costs and technology versions are subject to architecture approval.

## 9. Security, privacy and governance

Before real student or institutional data is used, the production implementation must include and verify:
- Server-side authentication and authorization on every protected operation.
- Institution/tenant isolation and least-privilege access.
- Audit trails for sensitive records and administrative actions.
- Encryption in transit and appropriate encryption at rest.
- Secure secret and key management.
- Data minimization, purpose limitation, retention and deletion rules.
- Consent and parent/guardian access rules where applicable.
- Secure uploads, malware checks and access-controlled downloads.
- Backup, restore and disaster-recovery procedures.
- Vulnerability management, dependency review and security testing.
- Incident response and breach-notification responsibilities.
- Applicable Indian data-protection and other client/regulatory requirements, reviewed by the client's legal/compliance advisors.

**Current demo limitations:** the frontend uses browser-persisted demo workspace data; the FastAPI demo API is in-memory and resets on restart; demo authentication/verification is not production identity; the offline service worker is not a synchronization/conflict-resolution system. Do not enter real student, financial, health or other sensitive data into the public demo.

## 10. Integrations and dependencies

Potential integrations, only where approved and scoped:
- Existing SIS/ERP/LMS and student master data.
- Institutional email and SMS/notification providers.
- SSO or identity provider.
- Payment gateway and settlement/reconciliation services.
- Timetable, library or examination systems.
- Approved analytics and reporting tools.

The client is responsible for providing authorized API documentation, test credentials, vendor approvals, data dictionaries and points of contact. Third-party licensing and usage charges are separate unless expressly included.

## 11. Client responsibilities

The client will:
- Nominate a project owner and module-level decision makers.
- Provide current workflows, policies, role definitions and acceptance criteria.
- Supply lawful, accurate and appropriately minimized test/migration data.
- Obtain permissions from third-party vendors and internal stakeholders.
- Review designs and deliverables within agreed review windows.
- Arrange representative users for UAT and training.
- Approve hosting, security, privacy, retention and go-live decisions.
- Ensure staff follow the agreed data-protection and access procedures.

## 12. Assumptions, exclusions and change control

**Assumptions**
- Scope is limited to the modules and workflows approved in the signed requirements.
- The client provides timely decisions, data and integration access.
- Third-party services remain available and are governed by their own terms.
- Schedule and price are finalized only after discovery.

**Not included unless explicitly priced and approved**
- Hardware, devices, campus networking and biometric equipment.
- Third-party subscription, SMS, email, cloud, payment or identity-provider fees.
- Historical data cleansing beyond the agreed migration allowance.
- Custom mobile apps, advanced AI/ML models or integrations not listed in the signed scope.
- Legal certification, regulatory audit or penetration testing by an independent auditor.
- Ongoing managed operations beyond the agreed support term.

Any change to scope, integrations, assumptions or acceptance criteria will be documented with impact on schedule, cost and risk, and approved before work begins.

## 13. Commercial proposal

Commercials are intentionally **TBD** until discovery. No price, tax treatment or service-level commitment is implied by this document.

| Commercial item | To be agreed |
|---|---|
| Project implementation fee | TBD after approved scope |
| Payment milestones | TBD in statement of work |
| Taxes and invoicing | As applicable; confirm in contract |
| Hosting and infrastructure | Client-paid or separately quoted |
| Third-party licenses and usage | Separate unless included |
| Data migration | Scope and allowance to be priced |
| Training | Number of sessions and audience to be agreed |
| Warranty period | To be agreed |
| Support/maintenance | SLA, hours, severity and fees to be agreed |
| Change requests | Quoted and approved separately |

A formal quotation should state currency, tax, validity period, milestone amounts, payment due dates, late-payment terms and any recurring charges.

## 14. Acceptance criteria

The project will be considered ready for client acceptance when:
- All in-scope requirements map to demonstrable test cases.
- Each role can access only its approved functions and records.
- Agreed workflows pass functional and integration tests.
- Migration totals and samples reconcile to client-approved results.
- No unresolved critical/high-severity defects remain, subject to agreed exceptions.
- Security, backup/restore and operational checks meet approved criteria.
- Performance and accessibility targets agreed in discovery are met.
- Documentation, training and handover deliverables are completed.
- The client signs the UAT and go-live approval.

## 15. Risks and mitigations

| Risk | Mitigation |
|---|---|
| Incomplete or inconsistent source data | Early profiling, cleansing rules and trial migrations |
| Scope expansion | Signed scope baseline and formal change control |
| Delayed third-party access | Identify integrations and owners during discovery |
| Privacy or access-control gaps | Threat modelling, least privilege and security testing |
| Low user adoption | Role-based design, pilot group and practical training |
| Connectivity limitations | Confirm offline requirements; design synchronization explicitly if needed |
| Unclear ownership of records | Define data owners, retention and approval workflows |

## 16. Proposed next steps

1. Schedule a discovery meeting with management, academic, IT and administration representatives.
2. Complete the client discovery checklist.
3. Select the modules and integrations required for the first release.
4. Agree user counts, campuses, data migration needs and security requirements.
5. Prepare the solution design, delivery schedule, itemized quotation and statement of work.
6. Obtain written approval before production implementation begins.

## 17. Approval

This proposal is a discussion and scoping document, not a binding contract or production-readiness certification. The final scope, fees, timeline, service levels, ownership, privacy terms and acceptance criteria will be governed by a mutually signed agreement.

| For the client | For the solution provider |
|---|---|
| Name: __________________ | Name: __________________ |
| Title: __________________ | Title: __________________ |
| Signature: ______________ | Signature: ______________ |
| Date: ___________________ | Date: ___________________ |

---

**Reference implementation:** https://github.com/Bharath496/EDU_ONE  
**Demonstration site:** https://bharath496.github.io/EDU_ONE/
