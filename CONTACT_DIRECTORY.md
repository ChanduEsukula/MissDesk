# Verified University Contact Directory — MissDesk

Implemented in `contact_directory.py` and exposed via `GET /api/departments` and `GET /api/departments/route`.

## Governance Policy

- Contains **26 verified University of St. Thomas (Minnesota)** offices and college graduate departments.
- **Zero guessed email addresses:** Departments without a public general inbox (e.g., **Department of Public Safety**, **Center for Well-Being**) store `official_email: null` and direct students to their verified phone line and official webpage instead.
- **Separate Recipient Allowlist:** Verified `@stthomas.edu` departmental inboxes (`VERIFIED_UNIVERSITY_RECIPIENTS`) are enforced independently of student demo allowlists (`MISSDESK_ALLOWLIST_EMAILS`). Arbitrary external recipients and header-injection payloads are blocked with HTTP `403` / `400`.

## Directory Coverage

Includes Graduate Admissions, Undergraduate Admissions, College of Engineering Graduate Programs (`gradengineering@stthomas.edu`), Software Engineering & Data Science (`gradsoftware@stthomas.edu`), Office of International Students and Scholars (`oiss@stthomas.edu`), Office of the Registrar (`registrar@stthomas.edu`), Financial Aid (`financialaid@stthomas.edu`), Business Office (`busoffice@stthomas.edu`), Academic Advising, Career Development, Student Employment, ITS (`techdesk@stthomas.edu`), Residence Life, Dining Services, Public Safety (phone/web only), University Libraries (`library@stthomas.edu`), Disability Resources, Center for Well-Being (phone/web only), Parking & Transportation, Dean of Students, Graduation Services, Opus College of Business, School of Education, School of Law, Morrison Family College of Health, and College of Arts and Sciences.
