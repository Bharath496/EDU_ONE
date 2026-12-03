# Know Envi — Client Demonstration Guide

**Purpose:** A repeatable 15–20 minute walkthrough of the current EDU_ONE demo, presented as the Know Envi prototype.  
**Demo URL:** https://bharath496.github.io/EDU_ONE/  
**Repository:** https://github.com/Bharath496/EDU_ONE

## Before the meeting

- Use fictional/sample data only. Never enter real student or institutional personal data.
- Confirm the public demo is reachable and test the selected browser/device.
- Prepare a fictional institution and sample records.
- Verify each role flow and module immediately before the meeting.
- Explain that the current workspace is browser-persisted demo data and the API demonstration is in-memory.
- Do not promise live SSO, SMS, payment processing, production database persistence, or secure multi-tenant hosting based on the demo.

## Suggested 15–20 minute walkthrough

### 1. Opening and problem (2 minutes)
Explain the goal: a unified, role-aware workspace for academic operations, student services, communication and reporting. Ask which workflows currently create the most administrative effort.

### 2. Role-based entry (2 minutes)
Show the guided demo flow:
1. Select a fictional institution.
2. Select a role.
3. Use the displayed local demo verification code.
4. Enter the role-specific dashboard.

Clarify that this is a demo entry flow, not institutional SSO or production identity verification.

### 3. College Admin view (4 minutes)
Show institution-level dashboard, student/faculty records, academics, attendance, fees, notices, reports, support and role/permission controls. Focus on the relationship between records and workflows rather than clicking every menu.

### 4. Faculty view (3 minutes)
Show course/teaching context, attendance session marking, assignments, exams and marks. Explain the intended flow from class activity to student progress visibility.

### 5. Student and Parent views (3 minutes)
Show the scoped view of attendance, assignments, exams, marks, fees and notices. Explain that real parent access rules and identity/relationship verification must be configured and tested for production.

### 6. Student Intelligence and reporting (2 minutes)
Show the explainable High/Medium/Low demo risk indicators and available exports. Explain that indicators are rule-based in the current demo, are not a diagnosis or automated decision, and require institution-approved thresholds and human review.

### 7. Close and discovery (2–4 minutes)
Ask which modules are needed for the first release, what systems must integrate, what data must migrate, and who will approve security and UAT.

## Questions to ask the client

- How many campuses, students, faculty and staff will use the system?
- Which modules are essential for phase one?
- What system is the authoritative source for student and course records?
- How are attendance, marks, fees and notices handled today?
- Which user roles and approval workflows are required?
- Is parent access required? What verification and consent policy applies?
- Which reports are mandatory and how often are they generated?
- Which integrations are mandatory (SSO, ERP/SIS, LMS, email, SMS, payment)?
- What hosting region, availability, backup and recovery expectations apply?
- What data retention, audit and privacy policies must be followed?
- What are the expected peak user counts and usage periods?
- Who will provide test data, validate migration and sign off UAT?

## Honest demo boundary

The repository documentation identifies the current product as a portfolio-grade demo:
- Frontend workspace data is persisted in the browser.
- The FastAPI demo API uses in-memory data and resets on restart.
- Demo authentication is not production SSO or SMS verification.
- The service worker provides a basic offline cache layer, not production data synchronization.
- Payment completion is simulated; no live payment gateway is implied.
- Student Intelligence is explainable rule-based demo classification, not a validated predictive model.

A production rollout requires server-side identity and authorization, durable database, tenant isolation, audit logs, secure file storage, privacy/retention controls, backups, monitoring, integration hardening and security testing.

## Suggested closing statement

“Today you have seen the current Know Envi prototype and its role-based workflows. The next step is to map these workflows to your institution, confirm the modules and integrations for phase one, and produce an agreed implementation plan, schedule and quotation. We will not treat the demo environment as production until the required security, data and operational controls have been implemented and accepted.”
