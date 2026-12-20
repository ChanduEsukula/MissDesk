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
          Downloaded: kb.downloaded_ok,
          Pages: kb.total_pages_ok,
          Passages: kb.chunks_indexed,
          Skipped: kb.unavailable_or_skipped,
        }}
      />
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
  if (audit)
    return (
      <>
        <div className="row">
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
              {a.event_type} · {a.tool_name || a.actor}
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
  const stats = status.google;
  return (
    <>
      <Metrics
        items={{
          "Integration mode": stats?.mode,
          "Iteration cap": status.max_iterations,
          "Approval lifetime": status.offer_ttl_seconds + " s",
          "Allowed recipients": stats?.allowlist_count,
        }}
      />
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
export function Trace({ runs }: { runs: Data[] }) {
  const [index, pick] = useState(0),
    [step, set] = useState(0),
    [playing, play] = useState(false),
    [zoom, scale] = useState(1);
  const run = runs[index],
    steps: Data[] = run?.trace || [],
    current = steps[step];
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
              "Estimated cost": "$" + run.estimated_cost_usd,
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
  const { model, search } = report;
  if (!model) return <p>Benchmark reports unavailable.</p>;
  const r = runs[selected - 1],
    s = r?.summary || model.runs[0];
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
          Local model · {new Date(model.generated_at).toLocaleString()}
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
