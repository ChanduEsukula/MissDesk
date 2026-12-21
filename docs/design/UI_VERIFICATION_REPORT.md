# MissDesk experience verification

The starting branch and remote matched at 8627073. Baseline screenshot [before redesign](docs/ui/before.png). Local Chrome, real FastAPI, Llama 3.2 3B, the existing local index and a disposable Test Mode database were used. No live Google operation was attempted.

| Check | Observed result |
|---|---|
| Backend | Baseline 30 passed. Final 32 passed in 4.11 s with five existing native-extension deprecation warnings. The initial sandboxed run aborted during Torch import. The full local reruns passed. |
| Build | Strict TypeScript and Vite production build passed. See [performance](FRONTEND_PERFORMANCE.md). |
| Startup | bash run.sh served the built application on loopback with a test port override. |
| Browser | Two successful model calls, four citations, evidence drawer, official HTTPS destination, PDF signature, simulated transcript email, no booking before approval, booking, ICS response, move, cancellation and intentional cross-profile 403. No unexpected console or request errors in the main flow. |
| Responsive | 360, 390, 430, 768, 1024, 1280, 1440 and 1920 px passed document and content width checks. |
| Accessibility | Four sampled scans returned no violations. See [limitations](ACCESSIBILITY_REPORT.md). |

## Review passes

1. Checked landing and workspace hierarchy, then adjusted display tracking and mobile whitespace.
2. Corrected the hero mark orientation and surface visibility, introduced clearer partial-support warnings and clarified approval labels.
3. Reviewed the narrow layouts, added graph fit and day controls, and verified the disabled-WebGL fallback. The graph can scroll internally at readable scale.

## Captures

- [Hero](docs/ui/hero.jpg) · [Story](docs/ui/story.jpg) · [Fallback](docs/ui/fallback.jpg) · [Walkthrough recording with WebGL disabled](docs/ui/walkthrough.webm)
- [Assistant](docs/ui/assistant.jpg) · [Dark](docs/ui/dark.jpg) · [Commands](docs/ui/commands.jpg) · [Settings](docs/ui/settings.jpg)
- [Chat](docs/ui/chat.jpg) · [Evidence](docs/ui/evidence.jpg) · [Conflict](docs/ui/conflict.jpg) · [Library](docs/ui/knowledge.jpg) · [Document](docs/ui/document.jpg)
- [Times](docs/ui/appointments.jpg) · [Proposal](docs/ui/proposal.jpg) · [Approval](docs/ui/approval.jpg) · [Confirmed](docs/ui/confirmed.jpg) · [Moved](docs/ui/moved.jpg) · [Cancelled](docs/ui/cancelled.jpg)
- [Graph](docs/ui/trace.jpg) · [Inspector](docs/ui/inspector.jpg) · [Governance](docs/ui/governance.jpg) · [Audit](docs/ui/audit.jpg) · [Lab](docs/ui/evaluation.jpg) · [Latency](docs/ui/latency.jpg)
- [Mobile hero](docs/ui/mobile-hero.jpg) · [Assistant](docs/ui/mobile-assistant.jpg) · [Menu](docs/ui/mobile-menu.jpg) · [Graph](docs/ui/mobile-agent.jpg) · [All captures](docs/ui/)

## Reproduce

With prerequisites installed, launch a disposable server in one terminal.

```bash
VISIT_DB="$(mktemp -d)/browser-fixture.sqlite" MISSDESK_BROWSER_FIXTURE=1 MISSDESK_MODE=test MISSDESK_PORT=8766 bash run.sh
```

In another terminal with local Google Chrome installed, run the following commands. Use a new fixture for each complete run. Scheduling results depend on the weekday, current availability and model response.

```bash
.venv/bin/python -m pytest -q
cd frontend
npm run build
npm test
npm run responsive
node walkthrough.mjs
```

## Remaining limitations

The local model contradicted itself about non-degree enrollment in a partially supported answer. The interface warns before presenting this text. The verifier and academic scoring remain unchanged. Do not use this response as policy guidance. The recorded reliability study still includes P03. Full live evaluation suites and the authorized operator run path were not rerun. Evaluation data came from existing reports. Source destination links were inspected without refetching university PDFs.

The app retains switchable demo profiles. It needs real identity binding before multi-user deployment. The trace is recorded playback, with field names instead of data values. There is no live streaming or stop endpoint. Search covers the last 12 conversations returned by the API. The appointment picker groups available times by date rather than providing a full calendar. Expired or reloaded offers may require a new proposal. Approval snapshots and audit counts cover only returned records. The matrix reflects registry membership and documented endpoint rules, not independent certification. Detailed expected outputs, full historical execution traces, and metrics absent from stored results are unavailable.

## Glass and typography refresh

The home page now opens one section at a time. The revised Chrome flow exercised the real local model, citation drawer, transcript and Test Mode appointment operations again. The build, responsive suite and four sampled axe checks passed. The 3440 × 1200 visual pass covered the [home screen](docs/ui/ultrawide-home.jpg), secondary sections and [evaluation workspace](docs/ui/ultrawide-evaluation.jpg). The hero clips decorative illustration bleed at its rounded frame. No document-level horizontal scrolling was observed. The updated pointer easing was exercised in Chrome without measuring sustained hardware frame rate.
