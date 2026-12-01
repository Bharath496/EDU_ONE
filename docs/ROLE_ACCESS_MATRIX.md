# EDU_ONE role and data-scope matrix

This matrix describes the platform-level and institutional permission boundaries. The server-side checks are authoritative; hiding a menu item in the frontend is not a security control. Platform Owner identities are stored separately from institution users.

| Role | Current access model | Main capabilities |
|---|---|---|
| Platform Owner (display title: Founder & Chief Authorizer) | Separate platform identity and platform-only token. No institution code and no automatic access to college records. | Review college applications; approve/reject/request information; create institution tenants; issue first College Admin invitations; activate/suspend institutions; review platform audit history. Initial owner is created only by the one-time operator bootstrap. |
| College Admin | Institution-wide within the signed-in institution. | User provisioning, student/faculty administration, academics, attendance, exams/results, finance, library, placements, notices, support, reports, audit access, institution-wide leave review, grading-policy and exam-eligibility policy configuration. |
| Principal / Vice Principal | Institution-wide read access for permitted academic and operational areas. | Read student/faculty/academic/attendance/exam/marks/fee records, reports, publish notices, manage support and review leave requests. No general finance verification grant. |
| HOD | Department-scoped. The department is attached to the HOD role grant. | Read department students/faculty/academics, manage scoped attendance/marks/assignments, reports, notices, their own leave requests and review student leave requests only within their assigned department. |
| Class Advisor | Class-scoped through an explicit class assignment. | Read assigned-class students and academics, manage attendance, view marks/assignments/exams and publish notices, submit their own leave requests and review student leave requests only within their assigned class. |
| Faculty | Course-scoped through explicit course assignments. | Read students enrolled in assigned courses; read/write attendance and marks; manage assignments, review submissions and download attached files for assigned courses; read exams and library; submit their own leave requests. |
| Exam Cell | Institution-scoped for exam operations. | Read student records, manage weighted exams, issue/recheck eligible hall tickets, allocate exam seats, enter/publish marks and read reports. |
| Accounts | Institution-scoped finance access. | Read student billing identities, manage invoices, view pending payment requests, verify/reject payments and read finance reports. |
| Librarian | Institution-scoped library operations. | Read student directory for circulation, manage books and issue/return loans. |
| Placement Officer | Institution-scoped placement access. | Read student profiles, manage opportunities and application outcomes, and read reports. |
| HR | Faculty/HR access. | Read faculty records, manage HR functions, review institution leave requests and read reports. |
| Admissions | Institution-scoped admissions access. | Create student profiles and read student records/reports and submit their own leave requests. |
| Hostel Warden / Transport Coordinator | Service-specific permissions; broad student-directory access is not enabled. | Submit own leave requests. Hostel or transport operations are role grants, but dedicated assignment-scoped student lookup workflows remain to be completed. |
| Support Staff | Support-ticket access only; no general student-directory access. | Manage institutional support tickets and their message threads; submit own leave requests; authorized roles can assign tickets to Support Staff. |
| Staff | Self-service leave scope. | Submit and view own leave requests. |
| Student | Own-record scope. | Read own profile, courses, attendance, published results, assignments, fees, library loans, announcements and placements; create own leave requests, support tickets and placement applications. |
| Parent | Verified linked-student scope. | Read only student records explicitly linked and verified by the institution; create support tickets and leave requests for verified linked students. |

## Scope rules

- Every institutional route derives the user and institution from the verified access token and current database records.
- Role claims inside a token are informational; current database role grants are loaded for each request.
- Students can only access records linked to their own user account.
- Parents can only access student profiles with a verified parent/student link.
- Faculty access to student profiles requires an active course enrolment and a matching course assignment.
- HOD access requires a valid department grant; Class Advisor access requires an explicit managed class assignment.
- HOD leave review is limited to student profiles in the assigned department; Class Advisor leave review is limited to the assigned class. HR, College Admin, Principal and Vice Principal have institution-level review access.
- GPA/CGPA uses only the institution's saved grading bands and published exam results. A course is complete only when its published exam weights total 100%; incomplete courses keep the relevant GPA provisional.
- Hall tickets are visible only to the student or a verified linked parent. Exam Cell issuance requires a published exam and an institution-configured eligibility policy; held tickets include explicit attendance/fee reasons. Seating requires an issued ticket and unique room/seat allocation.
- Assignment files are private; downloads require the owning student, a verified linked parent, or staff with the matching course scope. Public file URLs are not exposed.
- A Platform Owner does not become a College Admin merely by being a platform administrator. Platform and institutional access tokens are not interchangeable.
- Unsupported or unassigned scopes fail closed.

## Known limitations

- Job designation (for example Assistant Professor, Associate Professor, mentor, or coordinator) is not yet a separate first-class field from role grants.
- Department, Programme and Class/Section entities and administration screens are implemented. Subject mapping, edit/archive lifecycle, and migration of every legacy free-text scope field remain incomplete.
- GPA currently covers active enrolments and published weighted assessments. Repeat/backlog attempts, exemptions, transfer credits and academic-year-specific recalculation policies still need institution-approved rules.
- Hall-ticket policy supports optional attendance thresholds and fee clearance; bulk seat imports, print/PDF exports and exception approvals remain to be implemented.
- Assignment uploads currently use a private local volume with content-type/signature checks. Production object storage, malware scanning, retention policies and tested backups are still required.
- Hostel and transport student access needs explicit allocation models before any student lookup is granted.
- Support ticket assignment filters and full staff workload management need further hardening. HOD and Class Advisor leave review is scoped in the API and surfaced in the institutional UI; end-to-end role-scope testing remains part of the final pilot review.
- Platform onboarding and institution lifecycle routes are implemented in the platform-owner foundation branch. Public application evidence upload, formal domain verification, public application status tracking, MFA, password recovery and broader platform-staff delegation remain incomplete.
- Multi-role UI selection/active-role switching is not yet complete even though the API can store multiple role grants.

Do not broaden a role's access to solve a missing UI workflow. Add a specific server-side permission and data scope, then test both the allowed and denied cases.
