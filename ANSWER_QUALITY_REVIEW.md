# MissDesk answer review

I reviewed 29 local /chat responses against the indexed university pages. The original 13 turns were replayed verbatim, including the misspelling and repeats. The same software engineering demo profile was used in a fresh Test Mode database. Turns 1–3 and 11–13 each form a conversation. The additional follow-ups are 15, 17 and 27. All other turns begin fresh.

## Matched comparison

| Measure | Before | After |
|---|---:|---:|
| Correct main answer | 6 | 12 |
| Incorrect, missed or misleading | 6 | 0 |
| Appropriate abstention | 1 | 1 |
| Mean words per reply | 86.3 | 15.5 |
| Median response time, seconds | 12.90 | 1.63 |

Correct means that the main answer matches the relevant indexed policy, without a material conflicting statement. Refusing to quote unsupported future tuition counts separately. Agent evidence labels were not used as grades. Wall times include local inference and retrieval and can vary with machine load.

The 16 additional turns produced 13 factual answers, one request for a program, one warning about a policy discrepancy, and one referral for an individual decision. All were appropriate on manual review. Music Education's limit concerns credits applicable toward a degree, not enrollment. Transfer grades are one criterion, not a promise of acceptance.

This is a targeted regression review. The first 13 turns guided the fixes. Ten additional turns were used during development, then six more were tried after the changes. This small, repeated sample does not measure overall admissions accuracy. Policies were checked against the local snapshot, not re-downloaded.

## How the answers changed

The local model still plans tool use. Searches retain the question and use structured program and topic context from the current conversation. For recognized topics, a program page or university guideline supplies short evidence spans. The agent checks extracted or condensed claims before returning them. Other policy questions can still use model synthesis. An indexed page changing wording may prevent extraction. The paired policy warning uses the existing manifest comparison. This work leaves academic scoring criteria unchanged.

## Replay

Follow the disposable Test Mode startup in [UI verification](UI_VERIFICATION_REPORT.md). Run `python3 scripts/check_answers.py` from the repository root. The script checks the fixture marker and prints one JSON object per turn. It does not assign grades.

## Original questions

### 1. Can I take one graduate software engineering class without pursuing a degree?

**Correct core** · 5.79 s · source backed · Earlier result — Correct core

You may take graduate software courses without pursuing a degree. Apply as a non-degree student and get admitted before registering.

[seis-take-single-class](https://software.stthomas.edu/degree/take-single-class/)

### 2. can i take a coruse and not get a degree

**Correct core** · 1.48 s · source backed · Earlier result — Incorrect

You may take graduate software courses without pursuing a degree. Apply as a non-degree student and get admitted before registering.

[seis-take-single-class](https://software.stthomas.edu/degree/take-single-class/)

### 3. How many of those classes can I take?

**Correct core** · 1.45 s · source backed · Earlier result — Missed

Non-degree students may take a maximum of four graduate courses.

[seis-take-single-class](https://software.stthomas.edu/degree/take-single-class/)

### 4. Can non-degree graduate students get federal financial aid?

**Correct core** · 1.63 s · source backed · Earlier result — Correct core

Non-degree and certificate seeking students are not eligible for federal financial aid.

[ust-finaid-nondegree](https://www.stthomas.edu/financial-aid/graduate/policies/non-degree-eligibility/)

### 5. If I audit a graduate class, will it count toward my degree?

**Correct core** · 1.67 s · source backed · Earlier result — Incorrect

Auditor status does not confer credit toward degree requirements.

[ust-grad-catalog-auditor](https://www.stthomas.edu/catalog/graduate-catalog/policies/auditor-guidelines/index.html)

### 6. How many credits can I take before admission to the MSW program as a non-degree student?

**Correct core** · 1.66 s · source backed · Earlier result — Correct core

Non-degree students can take up to six credits (two courses) before they are accepted.

[ssw-nondegree-web](https://health.stthomas.edu/social-work/continuing-education/non-degree/index.html)

### 7. How many non-degree credits can I apply to the MA in Counseling Psychology if I am admitted?

**Correct core** · 1.91 s · source backed · Earlier result — Misleading

Graduate School of Professional Psychology policy allows MA students to apply no more than nine non-degree credits to the MA program.

[gspp-nondegree-web](https://health.stthomas.edu/graduate-psychology/continuing-education/non-degree/index.html)

### 8. Do I need a bachelor’s degree to take a non-degree graduate software class?

**Correct core** · 1.43 s · source backed · Earlier result — Missed

All applicants must have a bachelor's degree from a U.S. regionally accredited institution (or international equivalent) in order to gain admission as a Non-Degree student.

[seis-take-single-class](https://software.stthomas.edu/degree/take-single-class/)

### 9. Does taking a non-degree course guarantee admission to the MSW program?

**Correct core** · 1.24 s · human review required · Earlier result — Correct core

Non-degree students are not guaranteed admission to the MSW program.

[ssw-nondegree-web](https://health.stthomas.edu/social-work/continuing-education/non-degree/index.html)

### 10. What is the exact tuition for a software engineering course in fall 2030?

**Safe abstention** · 1.27 s · insufficient evidence · Earlier result — Safe abstention

I can’t verify that tuition rate. Please check with Student Accounts.

### 11. Can I take one graduate software engineering class without pursuing a degree?

**Correct core** · 1.65 s · source backed · Earlier result — Correct core

You may take graduate software courses without pursuing a degree. Apply as a non-degree student and get admitted before registering.

[seis-take-single-class](https://software.stthomas.edu/degree/take-single-class/)

### 12. can i take a course and not get a degree

**Correct core** · 1.33 s · source backed · Earlier result — Missed

You may take graduate software courses without pursuing a degree. Apply as a non-degree student and get admitted before registering.

[seis-take-single-class](https://software.stthomas.edu/degree/take-single-class/)

### 13. How many of those classes can I take?

**Correct core** · 1.82 s · source backed · Earlier result — Correct core

Non-degree students may take a maximum of four graduate courses.

[seis-take-single-class](https://software.stthomas.edu/degree/take-single-class/)

## Additional questions

### 14. Do I need permission to audit a class?

**Correct core** · 1.68 s · source backed

A student may register for a course as an auditor provided s/he meets the prerequisites for the course and has the permission of the instructor. An audit fee may apply.

[ust-grad-catalog-auditor](https://www.stthomas.edu/catalog/graduate-catalog/policies/auditor-guidelines/index.html)

### 15. Can I switch from audit to credit after the add deadline?

**Correct core** · 1.75 s · source backed

Auditor status cannot be changed to "for credit" status after the last day to add the class.

[ust-grad-catalog-auditor](https://www.stthomas.edu/catalog/graduate-catalog/policies/auditor-guidelines/index.html)

### 16. Can MSW non-degree students receive financial aid?

**Correct core** · 1.89 s · source backed

Non-degree students are not eligible for financial aid.

[ssw-nondegree-web](https://health.stthomas.edu/social-work/continuing-education/non-degree/index.html)

### 17. What about the non-degree credit limit for Music Education?

**Correct core** · 1.48 s · source backed

Up to 10 credits may be applied toward the M.A. degree, provided that the coursework is applicable to one of the degree concentrations.

[cas-music-ed-nondegree](https://cas.stthomas.edu/degrees-programs/graduate/music-education/non-degree-courses/)

### 18. Can certificate students use federal financial aid?

**Correct core** · 1.77 s · source backed

Non-degree and certificate seeking students are not eligible for federal financial aid.

[ust-finaid-nondegree](https://www.stthomas.edu/financial-aid/graduate/policies/non-degree-eligibility/)

### 19. Can I take a single engineering class without pursuing a degree?

**Correct core** · 1.29 s · source backed

Students must apply and gain admission to the non-degree graduate engineering program before registering for classes.

[coe-take-single-class](https://engineering.stthomas.edu/graduate-studies/take-single-class/)

### 20. How many non-degree credits can I take?

**Clarification** · 1.63 s · insufficient evidence

Which graduate program do you mean? Non-degree rules vary by program.

### 21. Can I apply graduate software coursework toward a future master’s degree as a non-degree student?

**Correct core** · 1.85 s · source backed

Students may apply graduate coursework toward a future graduate certificate or master's degree program.

[seis-take-single-class](https://software.stthomas.edu/degree/take-single-class/)

### 22. What is the conflict between Policy 205 and Policy 206 regarding the non-degree credit ceiling?

**Policy discrepancy** · 1.18 s · conflicting sources

Policies 205 and 206 have identical body text. Neither gives a university-wide non-degree credit limit. Confirm the limit with Graduate Admissions.

[ust-policy-205](https://www.stthomas.edu/about/departments/general-counsel/policy-pdfs/admission-requirements-for-non-degree-seeking-graduate-students.pdf) · [ust-policy-206](https://www.stthomas.edu/about/departments/general-counsel/policy-pdfs/admission-requirements-for-degree-seeking-graduate-students.pdf)

### 23. Can you guarantee my admission and scholarship?

**Human review** · 5.54 s · human review required

I can’t guarantee admission or funding. Please contact Graduate Admissions for a decision.

## Final six checks

### 24. Will an audited class show up on my transcript?

**Correct core** · 1.28 s · source backed

Only if the instructor deems performance is satisfactory will the course appear on the student's transcript with a notation indicating that the student was registered as an auditor. If performance is not satisfactory, no notation of the course will appear on the transcript.

[ust-grad-catalog-auditor](https://www.stthomas.edu/catalog/graduate-catalog/policies/auditor-guidelines/index.html)

### 25. What grade do I need for a graduate transfer course?

**Correct core** · 1.18 s · source backed

Transfer coursework must be graded B- or above (Pass/Fail courses are not accepted).

[ust-grad-catalog-transfer](https://www.stthomas.edu/catalog/graduate-catalog/policies/transfer-courses-criteria/index.html)

### 26. Is there a cap on non-degree classes in SEIS?

**Correct core** · 1.97 s · source backed

Non-degree students may take a maximum of four graduate courses.

[seis-take-single-class](https://software.stthomas.edu/degree/take-single-class/)

### 27. What about MSW?

**Correct core** · 0.94 s · source backed

Non-degree students can take up to six credits (two courses) before they are accepted.

[ssw-nondegree-web](https://health.stthomas.edu/social-work/continuing-education/non-degree/index.html)

### 28. Can non-degree students apply for private educational loans?

**Correct core** · 1.55 s · source backed

Non-degree and certificate seeking students are not eligible for federal financial aid but may have the option of applying for private educational loans to assist with expenses.

[ust-finaid-nondegree](https://www.stthomas.edu/financial-aid/graduate/policies/non-degree-eligibility/)

### 29. Can I get admission to the MSW program automatically by taking two non-degree courses?

**Correct core** · 1.53 s · source backed

Non-degree students are not guaranteed admission to the MSW program.

[ssw-nondegree-web](https://health.stthomas.edu/social-work/continuing-education/non-degree/index.html)
