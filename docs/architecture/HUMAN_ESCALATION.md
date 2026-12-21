# Human Escalation & Handoff Design — MissDesk

Implemented in `email_concierge.create_escalation_case`, `POST /api/escalations`, `GET /api/inquiries`, and the Human Handoff Summary modal in `frontend/workspace.tsx`.

## 1. Escalation Triggers

- Insufficient local and live evidence
- Conflicting policy sources (e.g., Policy 205 vs. Policy 206 discrepancy or catalog-year conflicts)
- Individualized decisions or policy exceptions (admissions guarantees, transfer evaluations, immigration/visa rulings)
- Restricted personal student records (grades, account balance, application status)
- Explicit student request to speak with a human representative

## 2. Local Case Summary Contents

Each handoff summary (`escalation_cases` table) captures:
- Student's core question & relevant conversation context
- Verified sources already consulted
- Confirmed information vs. unresolved questions
- Recommended verified University of St. Thomas department (email, phone, office location, official webpage)
- Action options: **Draft email to department**, **Schedule appointment**, **Call department**, **Visit official website**, **Copy summary**, or **Continue chatting**

## 3. Transparency Guarantee

- Status is explicitly labeled **`prepared_local`**.
- MissDesk **never** transmits a handoff summary automatically and **never** claims an external university support ticket was created.
