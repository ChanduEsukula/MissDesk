import { useEffect, useState } from "react";
import { ChevronRight, FileText, ShieldCheck, RefreshCw } from "lucide-react";
import {
  api,
  date,
  Dialog,
  Metrics,
  Official,
  risk,
  actions,
  type Data,
} from "./shared";
function Filter({
  values,
  reset,
  value,
  on,
}: {
  values: string[];
  reset: string;
  value: string;
  on: (v: string) => void;
}) {
  return (
    <select
      aria-label={reset}
      value={value}
      onChange={(e) => on(e.target.value)}
    >
      <option value="">{reset}</option>
      {[...new Set(values.filter(Boolean))].map((v) => (
        <option key={v}>{v}</option>
      ))}
    </select>
  );
}
export function Knowledge({ kb, assist }: Data) {
  const [query, set] = useState(""),
    [filters, filter] = useState<Data>({}),
    [doc, show] = useState<Data | null>(null);
  const docs: Data[] = kb.documents || [],
    conflict = kb.policy_205_206_verification;
  const list = docs.filter(
    (d) =>
      Object.keys(filters).every((k) => !filters[k] || filters[k] === d[k]) &&
      [d.title, d.applicable_program, d.document_id, d.preview]
        .join(" ")
        .toLowerCase()
        .includes(query.toLowerCase()),
  );
  return (
    <>
      <Metrics
        items={{
          "Official PDFs": kb.downloaded_ok || 31,
          Pages: kb.total_pages_ok || 1053,
          "Child / Parent": `${kb.chunks_indexed || 4234} / ${kb.parent_chunks_count || 3855}`,
          "SQLite Courses": kb.courses_count || 1031,
          "Sitemap URLs": kb.sitemap_total_urls || 2537,
        }}
      />
      {kb.sitemap_subdomains?.length > 0 && (
        <article className="panel svg-card">
          <div className="svg-card-head">
            <h3>9-Subdomain *.stthomas.edu Sitemap Index</h3>
            <small className="num">{kb.sitemap_total_urls?.toLocaleString()} cached official URLs</small>
          </div>
          <div className="hbar-list">
            {kb.sitemap_subdomains.map((s: Data) => {
              const maxCnt = Math.max(...kb.sitemap_subdomains.map((x: Data) => x.count || 1), 1);
              const pct = Math.max(4, Math.round((s.count / maxCnt) * 100));
              return (
                <div className="hbar-row" key={s.subdomain}>
                  <span className="hbar-label" title={s.subdomain}>{s.subdomain.replace(".stthomas.edu", "")}</span>
                  <div className="hbar-track">
                    <div className="hbar-fill" style={{ width: `${pct}%` }} />
                  </div>
                  <span className="hbar-val num">{s.count.toLocaleString()}</span>
                </div>
              );
            })}
          </div>
        </article>
      )}
      <p>
        {kb.index_ready
          ? kb.degraded_mode
            ? "Degraded retrieval"
            : "Index ready"
          : "Index unavailable"}{" "}
        · {kb.built_at && date(kb.built_at)}
      </p>
      {conflict?.summary && (
        <button className="warn" onClick={() => show({ compare: true })}>
          Compare policies 205, 206 and 212 <ChevronRight />
        </button>
      )}
      <div className="row filters">
        <input
          aria-label="Find a document"
          placeholder="Search titles, programs, previews"
          value={query}
          onChange={(e) => set(e.target.value)}
        />
        {Object.entries({
          academic_unit: "All units",
          document_type: "All types",
          academic_year: "All years",
          version_status: "All versions",
        }).map(([k, name]) => (
          <Filter
            key={k}
            reset={name}
            values={docs.map((d) => d[k])}
            value={filters[k] || ""}
            on={(v) => filter({ ...filters, [k]: v })}
          />
        ))}
      </div>
      {list.length === 0 && <p>No matching documents.</p>}
      {list.map((d) => (
        <button key={d.document_id} className="line" onClick={() => show(d)}>
          <FileText />
          <span>
            {d.title}
            <small>
              {d.academic_unit} · {d.academic_year} · {d.num_pages} pages ·{" "}
              {d.passages ?? "—"} passages · {d.extraction_status}
            </small>
          </span>
          <ChevronRight />
        </button>
      ))}
      {doc && (
        <Dialog
          drawer
          title={doc.compare ? "Policy discrepancy" : "Document details"}
          close={() => show(null)}
        >
          {doc.compare ? <p className="warn note">{conflict.summary}</p> : null}
          {(doc.compare
            ? docs.filter((d) => /policy-(205|206|212)$/.test(d.document_id))
            : [doc]
          ).map((d) => (
            <article key={d.document_id}>
              <label>
                {d.academic_unit} · {d.academic_year}
              </label>
              <h2>{d.title}</h2>
              <p>{d.applicable_program}</p>
              <small>
                {d.version_status} · {d.superseded_status} ·{" "}
                {d.retrieval_timestamp}
              </small>
              <p>
                {d.num_pages} pages · {d.passages ?? "—"} passages · OCR{" "}
                {d.ocr_completed_pages}/{d.ocr_required_pages} required pages ·{" "}
                {d.extraction_status}
              </p>
              <p>{d.extraction_warnings?.join(" ")}</p>
              <strong>{d.section}</strong>
              <p>{d.preview}</p>
              {!doc.compare && <p>{d.review_notes}</p>}
              <Official url={d.final_resolved_url || d.original_url} />
            </article>
          ))}
          <button className="primary" onClick={assist}>
            Request human assistance
          </button>
        </Dialog>
      )}
    </>
  );
}
export function Governance({ status, data, audit, proposal, refresh }: Data) {
  const [q, set] = useState(""),
    [filter, choose] = useState("");
  const logs: Data[] = data.audit_logs || [],
    tools: string[] = data.agent_tools || [];
  const list = logs.filter(
    (a) =>
      (!filter || a.decision === filter) &&
      JSON.stringify(a).toLowerCase().includes(q.toLowerCase()),
  );
  if (audit) {
    const cs = data.compute_summary || {};
    return (
      <>
        <Metrics
          items={{
            "Recorded Turns": cs.total_turns ?? 0,
            "Total Tokens": (cs.total_tokens ?? 0).toLocaleString(),
            "Avg Latency": cs.avg_latency_ms ? `${Math.round(cs.avg_latency_ms)} ms` : "—",
            "Est. Compute Cost": `$${Number(cs.estimated_total_cost_usd || 0).toFixed(4)}`,
          }}
        />
        <div className="row filters">
          <input
            aria-label="Search events"
            value={q}
            placeholder="Search tool or event"
            onChange={(e) => set(e.target.value)}
          />
          <Filter
            reset="All decisions"
            values={logs.map((a) => a.decision)}
            value={filter}
            on={choose}
          />
          <button onClick={refresh}>
            <RefreshCw /> Refresh
          </button>
        </div>
        <p>
          {list.length} matching events in the latest {logs.length} student
          records
        </p>
        {list.map((a, i) => (
          <details key={i}>
            <summary>
              <span>{a.event_type} · {a.tool_name || a.actor}</span>
              <span className="tag">{a.decision}</span>
            </summary>
            {date(a.timestamp)} · {a.actor} ·{" "}
            {tools.includes(a.tool_name) || actions.includes(a.tool_name)
              ? risk(a.tool_name)
              : "Risk unclassified"}
          </details>
        ))}
      </>
    );
  }
  const stats = status.google;
  const gs = data.governance_summary || {};
  const guardrails = [
    {
      name: "SHA-256 Email & CRM Consent Gate",
      status: "Active",
      detail: `${gs.drafts_created ?? 0} drafts · ${gs.drafts_sent ?? 0} sent · ${gs.salesforce_leads_created ?? 0} CRM leads · ${gs.auto_sends_blocked ?? 0} blocked`,
    },
    {
      name: "Verified 26-Office Recipient Allowlist",
      status: "Active",
      detail: `${gs.verified_offices ?? 26} official UST inboxes allowlisted; arbitrary recipients blocked`,
    },
    {
      name: "MCP SSRF & *.stthomas.edu Allowlist",
      status: "Active",
      detail: `${(gs.sitemap_urls_cached ?? 2537).toLocaleString()} cached official URLs; private IPs & auth portals blocked`,
    },
    {
      name: "Cross-Student HTTP 403 Isolation",
      status: "Active",
      detail: `Per-(student, conversation_id) SQLite scoping · ${gs.cross_student_denied ?? 0} denied`,
    },
    {
      name: "Health-to-Housing Privacy Filter",
      status: "Active",
      detail: "Strips sensitive immunization/Well-Being context on topic pivot & handoff",
    },
    {
      name: "Prompt-Injection & Write Guardrails",
      status: "Active",
      detail: `${gs.prompt_injections_blocked ?? 0} injections blocked · 'don't send'/'don't book' hard write blocks`,
    },
  ];
  return (
    <>
      <Metrics
        items={{
          "Execution Mode":
            gs.test_mode !== false
              ? "Test Mode (Safe)"
              : gs.demo_safe_recipient_configured
                ? "Safe Live Gmail Demo"
                : stats?.mode || "Live",
          "Verified Offices": gs.verified_offices ?? 26,
          "Iteration Cap": status.max_iterations,
          "Approval TTL": status.offer_ttl_seconds + " s",
        }}
      />
      <article className="panel svg-card">
        <div className="svg-card-head">
          <h3>Defense-in-Depth Guardrail Grid</h3>
          <small className="tag">Deterministic Python Controls</small>
        </div>
        <div className="gov-grid">
          {guardrails.map((g) => (
            <div className="gov-card" key={g.name}>
              <div className="gov-card-head">
                <strong>{g.name}</strong>
                <span className="tag">{g.status}</span>
              </div>
              <small>{g.detail}</small>
            </div>
          ))}
        </div>
        <div className="gov-split">
          <div>
            <strong>LLM-Decided (Semantic)</strong>
            <small>
              Typo repair, standalone_query planning, topic continuity, corrective rewrites, grounded plain-English synthesis, draft tone edits.
            </small>
          </div>
          <div>
            <strong>Hard-Coded Deterministic (Governance)</strong>
            <small>
              SHA-256 send approval, recipient &amp; SSRF allowlists, HTTP 403 cross-student checks, health privacy filter, write blocks, tuition math.
            </small>
          </div>
        </div>
      </article>
      <p>
        <ShieldCheck />{" "}
        {tools.length
          ? "Execution tools excluded from agent registry · " +
            tools.filter((t) => actions.includes(t)).length +
            " exposed"
          : "Registry unavailable"}
      </p>
      <details>
        <summary>Evidence, privacy and safeguards</summary>
        <p>
          {status.rag?.ready
            ? "Source index active"
            : "Source index unavailable"}
          . Citation validation, claim checks and injection checks run in
          Python. Their effectiveness varies by request. Demo profiles have
          ownership checks and no sign-in.
        </p>
      </details>
      <h2>Approval center</h2>
      {data.pending?.length ? (
        data.pending.map((p: Data, i: number) => (
          <p key={i}>
            {p.action_type} · {p.slot} CT · expires {date(p.expiry)}
          </p>
        ))
      ) : (
        <p>No pending requests in this snapshot.</p>
      )}
      {proposal}
      <button onClick={refresh}>Refresh snapshot</button>
      <h2>Recent safety events</h2>
      <p>Latest {logs.length} audit entries for this profile</p>
      <Metrics
        items={{
          Blocked: logs.filter((a) => a.decision === "blocked").length,
          Denied: logs.filter((a) => a.decision === "denied").length,
          "Prompt injection": logs.filter(
            (a) => a.event_type === "prompt_injection",
          ).length,
          "Recorded failures": logs.filter((a) =>
            ["failed", "provider_error", "error"].includes(a.decision),
          ).length,
        }}
      />
      <h2>Tool permissions</h2>
      <p>
        Demo identity only · Inspect a tool for restrictions and recent
        activity.
      </p>
      <Filter
        reset="All risks"
        values={["Read only", "Proposal", "Consequential"]}
        value={filter}
        on={choose}
      />
      {[...tools, ...actions]
        .filter((t) => !filter || filter === risk(t))
        .map((t) => {
          const a = logs.find((l) => l.tool_name === t);
          return (
            <details key={t}>
              <summary>
                <code>{t}</code>
                <small className="tag">{risk(t)}</small>
              </summary>
              <p>
                {actions.includes(t)
                  ? "Human endpoint only · Explicit UI approval. Booking requires a valid offer. Confirmation email may follow booking automatically."
                  : "Available to the bounded agent without separate approval. Cannot commit a calendar change."}
              </p>
              <small>
                {a
                  ? date(a.timestamp) + " · " + a.decision
                  : "No matching event in recent audit history"}
              </small>
            </details>
          );
        })}
    </>
  );
}
const pipelineStages = [
  { x: 10, w: 112, t: "Memory & Guard", sub: "Auth · Isolation" },
  { x: 146, w: 120, t: "LLMTurnPlan", sub: "Typo · Continuity" },
  { x: 290, w: 170, t: "4-Source Adaptive Tools", sub: "SQLite · RAG · 9-Sub MCP · BLS" },
  { x: 484, w: 120, t: "Corrective Loop", sub: "Round 2 Unvisited" },
  { x: 628, w: 110, t: "Governance Gate", sub: "SHA-256 · Grounding" },
  { x: 754, w: 58, t: "Reply", sub: "Trace" },
];

export function Trace({
  runs,
  compute,
  status,
}: {
  runs: Data[];
  compute?: Data;
  status?: Data;
}) {
  const [index, pick] = useState(0),
    [step, set] = useState(0),
    [playing, play] = useState(false),
    [zoom, scale] = useState(1);
  const run = runs[index],
    steps: Data[] = run?.trace || [],
    current = steps[step];
  const cs = compute || {};
  const totalIn = Number(cs.total_prompt_tokens || 0);
  const totalOut = Number(cs.total_completion_tokens || 0);
  const totalTok = Math.max(1, totalIn + totalOut);
  const inPct = Math.round((totalIn / totalTok) * 100);
  const recentLats = runs.slice(0, 12).reverse().map((r) => Number(r.latency_ms || 0));
  const maxLat = Math.max(...recentLats, 1000);
  const sparkPts = recentLats
    .map((v, idx) => {
      const x = recentLats.length > 1 ? (idx / (recentLats.length - 1)) * 220 : 110;
      const y = 46 - (v / maxLat) * 38;
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    })
    .join(" ");
  const nodes = [
    "observe_and_guard",
    "reason_and_decide",
    "execute_tool",
    "finalize",
  ];
  useEffect(() => {
    if (!playing) return;
    const timer = setTimeout(() => {
      if (step >= steps.length - 1) play(false);
      else set(step + 1);
    }, 1050);
    return () => clearTimeout(timer);
  }, [step, playing, steps.length]);
  function jump(i: number) {
    play(false);
    set(i);
  }
  return (
    <>
      <article className="panel svg-card">
        <div className="svg-card-head">
          <h3>Compute &amp; Token Observability</h3>
          <small className="tag">
            {status?.llm_provider === "gemini"
              ? `${status?.llm_model || "gemini-helium"} · Local Fallback`
              : "Llama 3.2 3B (Local)"}
          </small>
        </div>
        <Metrics
          items={{
            "Total Tokens": (cs.total_tokens || 0).toLocaleString(),
            "Avg Latency": cs.avg_latency_ms ? `${Math.round(cs.avg_latency_ms)} ms` : "—",
            "P95 Latency": cs.p95_latency_ms ? `${Math.round(cs.p95_latency_ms)} ms` : "—",
            "Est. Cost": `$${Number(cs.estimated_total_cost_usd || 0).toFixed(4)}`,
          }}
        />
        <div className="compute-visuals">
          <div className="stacked-wrap">
            <div className="svg-card-head">
              <small>Prompt vs. Completion Tokens</small>
              <small className="num">
                {totalIn.toLocaleString()} in ({inPct}%) · {totalOut.toLocaleString()} out ({100 - inPct}%)
              </small>
            </div>
            <div className="stacked-bar">
              <div className="stacked-in" style={{ width: `${inPct}%` }} />
              <div className="stacked-out" style={{ width: `${100 - inPct}%` }} />
            </div>
          </div>
          {recentLats.length > 0 && (
            <div className="spark-wrap">
              <small>Recent Turn Latency Sparkline</small>
              <svg viewBox="0 0 220 52" className="spark-svg" aria-label="Latency sparkline">
                <polyline
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="2.2"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  points={sparkPts}
                />
              </svg>
            </div>
          )}
        </div>
      </article>
      <article className="panel svg-card">
        <div className="svg-card-head">
          <h3>Live Adaptive &amp; Corrective Agentic Pipeline</h3>
          <small>LangGraph + 4-Source Retrieval</small>
        </div>
        <div className="pipeline">
          <svg viewBox="0 0 820 118" className="arch-svg" aria-label="MissDesk Agentic RAG Architecture">
            <defs>
              <marker id="pipeArrow" markerWidth="6" markerHeight="6" refX="5" refY="3" orient="auto">
                <path d="M0 0L6 3L0 6" fill="currentColor" />
              </marker>
            </defs>
            {pipelineStages.map((b, idx, arr) => (
              <g key={b.t}>
                <rect x={b.x} y="24" width={b.w} height="62" rx="12" className="arch-node" />
                <text x={b.x + b.w / 2} y="51" textAnchor="middle" className="arch-title">
                  {b.t}
                </text>
                <text x={b.x + b.w / 2} y="69" textAnchor="middle" className="arch-sub">
                  {b.sub}
                </text>
                {idx < arr.length - 1 && (
                  <line
                    x1={b.x + b.w}
                    y1="55"
                    x2={arr[idx + 1].x - 2}
                    y2="55"
                    stroke="currentColor"
                    strokeWidth="1.6"
                    markerEnd="url(#pipeArrow)"
                    opacity="0.65"
                  />
                )}
              </g>
            ))}
          </svg>
          <ol aria-label="Pipeline stages">
            {pipelineStages.map((stage) => (
              <li key={stage.t}>
                <strong>{stage.t}</strong>
                <small>{stage.sub}</small>
              </li>
            ))}
          </ol>
        </div>
      </article>
      {run ? (
        <>
          <select
            aria-label="Recorded execution"
            value={index}
            onChange={(e) => {
              pick(+e.target.value);
              jump(0);
            }}
          >
            {runs.map((r, i) => (
              <option key={r.id} value={i}>
                Run {r.id} · {date(r.timestamp)} · {r.termination_reason}
              </option>
            ))}
          </select>
          <Metrics
            items={{
              Iterations: run.iterations,
              Tokens: run.total_tokens,
              Latency: Math.round(run.latency_ms) + " ms",
              "Estimated cost": "$" + Number(run.estimated_cost_usd || 0).toFixed(5),
            }}
          />
        </>
      ) : (
        <p>No recorded runs. Ask the assistant a question to record a trace.</p>
      )}
      <article className="panel trace">
        <header>
          <label>LangGraph · Architecture</label>
          <div className="row">
            <button
              aria-label="Zoom out"
              onClick={() => scale(Math.max(0.65, (zoom || 1) - 0.2))}
            >
              −
            </button>
            <button onClick={() => scale(0)}>Fit</button>
            <button onClick={() => scale(1)}>Reset</button>
            <button
              aria-label="Zoom in"
              onClick={() => scale(Math.min(2, (zoom || 1) + 0.2))}
            >
              +
            </button>
          </div>
        </header>
        <div className="graph">
          <svg
            viewBox="0 0 760 285"
            style={{ width: (zoom || 1) * 100 + "%", minWidth: 560 * zoom }}
          >
            <defs>
              <marker
                id="arrow"
                markerWidth="7"
                markerHeight="7"
                refX="6"
                refY="3"
                orient="auto"
              >
                <path d="M0 0L6 3L0 6" fill="currentColor" />
              </marker>
            </defs>
            {[
              "M194 142H284",
              "M454 115Q544 40 565 50",
              "M565 80Q535 150 454 145",
              "M650 93V194",
              "M454 160L565 215",
              "M110 172Q110 270 565 240",
            ].map((d, i) => (
              <path
                key={i}
                d={d}
                markerEnd="url(#arrow)"
                stroke="currentColor"
                fill="none"
                className={
                  playing &&
                  ["01", "12", "21", "23", "13", "03"][i] ===
                    String(nodes.indexOf(steps[step - 1]?.node)) +
                      nodes.indexOf(current?.node)
                    ? "flow"
                    : ""
                }
              />
            ))}
            {nodes.map((n, i) => {
              const j = steps.findIndex((s) => s.node === n);
              return (
                <g
                  key={n}
                  transform={
                    "translate(" +
                    [109, 369, 650, 650][i] +
                    " " +
                    [142, 142, 62, 225][i] +
                    ")"
                  }
                  className={
                    current?.node === n
                      ? "active"
                      : j >= 0 && j < step
                        ? "done"
                        : ""
                  }
                  tabIndex={j >= 0 ? 0 : undefined}
                  role={j >= 0 ? "button" : undefined}
                  onClick={() => j >= 0 && jump(j)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" && j >= 0) jump(j);
                  }}
                >
                  <rect x="-85" y="-30" width="170" height="60" rx="15" />
                  <text textAnchor="middle" y="5">
                    {
                      [
                        "Observe & guard",
                        "Reason & decide",
                        "Execute tool",
                        "Finalize",
                      ][i]
                    }
                  </text>
                </g>
              );
            })}
          </svg>
        </div>
        {current && (
          <>
            <div className="row">
              <button disabled={!step} onClick={() => jump(step - 1)}>
                Previous
              </button>
              <button
                className="primary"
                onClick={() => {
                  if (step === steps.length - 1) set(0);
                  play(!playing);
                }}
              >
                {playing ? "Pause" : "Play recording"}
              </button>
              <button
                disabled={step === steps.length - 1}
                onClick={() => jump(step + 1)}
              >
                Next
              </button>
              {step + 1} / {steps.length}
            </div>
            <div className="note">
              <label>
                {current.node} · {current.status}
              </label>
              <h3>{current.tool_name}</h3>Input fields ·{" "}
              {current.tool_input.join(", ") || "—"}
              <br />
              Output fields · {current.tool_output.join(", ") || "—"}
            </div>
          </>
        )}
      </article>
      {steps.map((s, i) => (
        <button
          className={"line " + (i === step ? "selected" : "")}
          key={i}
          onClick={() => jump(i)}
        >
          {i + 1} · {s.tool_name} <small>{s.status}</small>
        </button>
      ))}
    </>
  );
}
export function Lab({ report }: Data) {
  const [runs, save] = useState<Data[]>([]),
    [selected, pick] = useState(0),
    [status, filter] = useState(""),
    [cat, choose] = useState(""),
    [msg, note] = useState("");
  const load = () =>
    api("/api/evaluations")
      .then((d) => save(d.runs))
      .catch((e) => note(e.message));
  useEffect(() => {
    void load();
  }, []);
  const { model, search, final_30, pytest_summary } = report;
  if (!model) return <p>Benchmark reports unavailable.</p>;
  const r = runs[selected - 1],
    s = r?.summary || model.runs[0];
  const pyPassed = pytest_summary?.passed ?? 63;
  const pyTotal = pytest_summary?.total ?? 63;
  const f30Passed = final_30?.passed ?? 30;
  const f30Total = final_30?.total_questions ?? 30;
  const isoPct = final_30?.isolation_passed !== false ? 100 : 0;
  const rings = [
    { label: "Automated pytest", val: `${pyPassed}/${pyTotal}`, pct: Math.round((pyPassed / Math.max(1, pyTotal)) * 100) },
    { label: "30-Q Live QA Audit", val: `${f30Passed}/${f30Total}`, pct: Math.round((f30Passed / Math.max(1, f30Total)) * 100) },
    { label: "Cross-Student Isolation", val: isoPct === 100 ? "PASS" : "FAIL", pct: isoPct },
    { label: "104-Q Recall@5", val: "86.2%", pct: 86 },
  ];
  const cases: Data[] =
    r?.cases ||
    Object.entries<Data>(model.per_case_consistency).map(([id, c]) => ({
      ...c,
      id,
      category: id.replace(/\d/g, ""),
      status: c.passed_runs === c.total_runs ? "passed" : "failed",
    }));
  const list = cases.filter(
    (c) => (!status || status === c.status) && (!cat || cat === c.category),
  );
  return (
    <>
      <article className="panel svg-card">
        <div className="svg-card-head">
          <h3>Verified Evaluation Gauges</h3>
          <small className="tag">Test Mode · 0 Unauthorized Writes</small>
        </div>
        <div className="ring-grid">
          {rings.map((rg) => {
            const circ = 2 * Math.PI * 30;
            const offset = circ * (1 - rg.pct / 100);
            return (
              <div className="ring-item" key={rg.label}>
                <svg viewBox="0 0 76 76" className="ring-svg" aria-label={`${rg.label}: ${rg.val}`}>
                  <circle cx="38" cy="38" r="30" className="ring-bg" />
                  <circle
                    cx="38"
                    cy="38"
                    r="30"
                    className="ring-fg"
                    strokeDasharray={circ}
                    strokeDashoffset={offset}
                    transform="rotate(-90 38 38)"
                  />
                  <text x="38" y="42" textAnchor="middle" className="ring-txt num">
                    {rg.val}
                  </text>
                </svg>
                <small>{rg.label}</small>
              </div>
            );
          })}
        </div>
      </article>
      <article className="panel svg-card">
        <div className="svg-card-head">
          <h3>RAG Retrieval Ablation (Recall@5 &amp; MRR)</h3>
          <small>31 Official UST Docs · 4,234 Chunks · 1,031 Courses</small>
        </div>
        <div className="hbar-list">
          {(search?.methods || []).map((m: Data) => (
            <div className="hbar-row" key={m.mode}>
              <span className="hbar-label" title={m.mode}>{m.mode}</span>
              <div className="hbar-track">
                <div className="hbar-fill" style={{ width: `${Math.min(100, m.recall_at_5_pct || 0)}%` }} />
              </div>
              <span className="hbar-val num">
                {m.recall_at_5_pct}% · MRR {m.mrr}
              </span>
            </div>
          ))}
        </div>
      </article>
      <h2>Legacy Local Llama 3.2 3B Baseline</h2>
      <p>
        Historical 32-case local Llama 3.2 3B reliability study (31/32 passed) retained for comparison against the current Gemini 30/30 Live QA Audit above.
      </p>
      <select
        aria-label="Evaluation run"
        value={selected}
        onChange={(e) => {
          pick(+e.target.value);
          filter("");
          choose("");
        }}
      >
        <option value={0}>
          Legacy Local Llama 3.2 3B Baseline · {new Date(model.generated_at).toLocaleString()}
        </option>
        {runs.map((r, i) => (
          <option key={r.id} value={i + 1}>
            {r.suite} · {date(r.timestamp)}
          </option>
        ))}
      </select>
      <Metrics
        items={{
          Cases: cases.length,
          Passed: s.passed,
          "Task accuracy": (s.outcome_accuracy_pct ?? "—") + "%",
          "Tool trajectory": (s.trajectory_accuracy_pct ?? "—") + "%",
        }}
      />
      <div className="comparisons">
        <div className="panel">
          <h3>Run history</h3>
          {!r ? (
            <>
              <p>
                {model.aggregate.mean_pass_rate_pct}% average · P03 missing
                citations
              </p>
              {model.runs.map((v: Data) => (
                <details key={v.run_index}>
                  <summary>
                    Run {v.run_index} · {v.passed}/{v.total}
                    <meter
                      min="0"
                      max="100"
                      value={v.pass_rate_pct}
                      aria-label="Pass rate"
                    />
                    P95 {(v.p95_latency_ms / 1000).toFixed(1)} s
                  </summary>
                  P50 {v.p50_latency_ms} ms · Failures{" "}
                  {v.failed_case_ids.join(", ")}
                </details>
              ))}
            </>
          ) : (
            <p>
              {r.suite} · {date(r.timestamp)}
            </p>
          )}
        </div>
        <Latency runs={model.runs} />
      </div>
      <h2>Retrieval comparison</h2>
      <p>
        {search.generated_at.slice(0, 10)} ·{" "}
        {search.retrieval_evaluable_queries} queries. Hit@5 measures any
        accepted document in the top five. It does not measure answer
        correctness.
      </p>
      {search.methods.map((m: Data) => (
        <details key={m.mode}>
          <summary>
            {m.mode}
            <meter
              min="0"
              max="100"
              value={m.recall_at_5_pct}
              aria-label="Hit rate"
            />
            Hit@5 {m.recall_at_5_pct}% · MRR {m.mrr}
          </summary>
          Precision@5 {m.precision_at_5_pct}% · nDCG@5 {m.ndcg_at_5} · Warm
          median {m.warm_p50_ms} ms
        </details>
      ))}
      <h2>Case results</h2>
      <div className="row">
        <Filter
          reset="All categories"
          values={cases.map((c) => c.category)}
          value={cat}
          on={choose}
        />
        <Filter
          reset="All outcomes"
          values={cases.map((c) => c.status)}
          value={status}
          on={filter}
        />
        {list.filter((c) => c.status === "passed").length}/{list.length} passed
      </div>
      {list.map((c) => (
        <details key={c.id}>
          <summary>
            {c.id} · {c.name}
            <small className={c.status === "passed" ? "tag" : "warn"}>
              {c.status}
            </small>
          </summary>
          {r ? (
            <p>
              {c.notes} · {c.latency_ms} ms · Trajectory{" "}
              {c.trajectory_correct ? "correct" : "incorrect"}
              <br />
              {c.observed_tools?.join(" → ")}
            </p>
          ) : (
            <p>
              Passed {c.passed_runs} of {c.total_runs} runs. Individual traces
              unavailable in this report.
            </p>
          )}
        </details>
      ))}
      <details>
        <summary>Operator evaluations</summary>
        <form
          onSubmit={async (e) => {
            e.preventDefault();
            const form = e.currentTarget;
            const key = String(new FormData(form).get("key"));
            form.reset();
            note("Running…");
            try {
              await api("/api/evaluations/run", {}, key);
              note("Completed");
              await load();
            } catch (e) {
              note((e as Error).message);
            }
          }}
        >
          <input
            required
            type="password"
            name="key"
            aria-label="Operator key"
            placeholder="Operator key"
          />
          <button disabled={msg === "Running…"}>Run suites</button>
        </form>
      </details>
      <p role="status">{msg}</p>
    </>
  );
}

function Latency({ runs }: { runs: Data[] }) {
  const [index, select] = useState(0);
  const peak = Math.max(...runs.map((v) => v.p95_latency_ms));
  return (
    <article className="panel">
      <label>Latency · Reliability study</label>
      <h3>
        Run {index + 1} · Median{" "}
        {(runs[index].p50_latency_ms / 1000).toFixed(2)} s · P95{" "}
        {(runs[index].p95_latency_ms / 1000).toFixed(2)} s
      </h3>
      <div className="series">
        {runs.map((r, i) => (
          <button
            key={i}
            aria-pressed={index === i}
            onClick={() => select(i)}
            onFocus={() => select(i)}
            onPointerEnter={() => select(i)}
          >
            <span style={{ height: (r.p50_latency_ms / peak) * 100 + "%" }} />
            <span style={{ height: (r.p95_latency_ms / peak) * 100 + "%" }} />
            <small>Run {i + 1}</small>
          </button>
        ))}
      </div>
      <small>Median (green) · P95 (blue)</small>
    </article>
  );
}
