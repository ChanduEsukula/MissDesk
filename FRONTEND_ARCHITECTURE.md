# MissDesk frontend architecture

## Run locally

Install Node.js 22.12+ and npm alongside the Python and model prerequisites in [Setup](SETUP_GUIDE.md). Run `bash run.sh` and visit [MissDesk](http://127.0.0.1:8765/). The launcher prefers the repository virtual environment and builds missing or stale UI output. The first dependency installation needs the npm registry. To rebuild manually, run `cd frontend && npm ci && npm run build`. FastAPI serves the generated HTML, mark, fonts and hashed assets locally. The original root index.html remains as historical source and is no longer served.

## Boundaries

- [main.tsx](frontend/main.tsx) owns hash routing, the system theme listener, landing story and read-only status, report and corpus snapshots. Only theme preference persists in local storage.
- [core.tsx](frontend/core.tsx) owns the illustrative Three.js renderer. [Motion design](MOTION_DESIGN.md) describes the lifecycle.
- [workspace.tsx](frontend/workspace.tsx) remounts the session when a demo profile changes. It loads messages by conversation ID, reads appointments and pending actions, and routes confirmation through native modal dialogs. The composer waits for one server response. Starting a new conversation invalidates existing offers according to the original backend.
- [insights.tsx](frontend/insights.tsx) renders document details, permission boundaries, scoped audit snapshots, recorded executions and benchmark results. [shared.tsx](frontend/shared.tsx) contains shared views and same-origin JSON transport. Strict TypeScript checks the build. Dynamic JSON records are permissively typed and have no generated schema validation.
- React state and browser primitives handle interaction. SVG represents the four LangGraph nodes and all six internal routes. HTML meters and CSS bars expose benchmark values alongside text. This keeps rendering dependencies small outside the lazy Three.js chunk.

## Data and access

Demo IDs remain switchable and do not authenticate a real student. Keep this single-user prototype bound to loopback. Ownership checks still apply on the server. Telemetry now requires a nonempty student, filters runs and audits by that ID and omits prompt, message, tool values and audit payloads. Pending summaries omit approval tokens. Only the current in-memory proposal can be confirmed from the UI. Existing direct move, cancellation and retry endpoints retain their original server contracts. Their extra confirmation dialogs are client controls.

The catalog adds read-only chunk counts and an extracted sample. New assistant messages store the turn's retrieval mode when available. Historical messages may lack it. The reports endpoint reads the two versioned benchmark JSON files. A stored evaluation can supply case details absent from aggregate reports.

Evaluation execution is disabled unless the local operator sets a private MISSDESK_EVAL_KEY before startup. The operator enters it in Evaluation Lab. The server checks X-Eval-Key, serializes launches in this process and runs each suite in a Test Mode child process because the harness temporarily replaces module-level databases. The shared Llama service can still experience contention. The academic scoring logic is unchanged.
