import { lazy, Suspense, useState, useEffect } from "react";
import { createRoot } from "react-dom/client";
import "@fontsource/instrument-serif/latin-400-italic.css";
import "./style.css";
import { Brand, Theme, Metrics, api, repo, docs, type Data } from "./shared";
import {
  ArrowRight,
  ArrowUpRight,
  Play,
  ShieldCheck,
  BookOpenCheck,
  Workflow,
  HardDrive,
  FileText,
  CalendarDays,
  GraduationCap,
  Menu,
  Check,
  ChevronDown,
} from "lucide-react";
const Core = lazy(() => import("./core")),
  Workspace = lazy(() => import("./workspace"));
const stages = ["Understand", "Retrieve", "Verify", "Escalate", "Approve"];
const story = [
  "Can I take a graduate AI course without joining a degree program?",
  "Search the graduate admissions policies for non-degree enrollment.",
  "Check what the source actually supports. Course eligibility may depend on the program.",
  "Ask an advisor about prerequisites and open seats.",
  "Choose an available time and review the proposal before booking.",
];
function Sculpture() {
  const [step, set] = useState(0);
  return (
    <div className="art" aria-label="Illustration of the admissions process">
      <svg viewBox="0 0 600 600" aria-hidden="true">
        {[0, 180].map((n) => (
          <g
            key={n}
            transform={"rotate(" + n + " 300 300)"}
            fill="none"
            stroke="currentColor"
          >
            {[0, 1, 2, 3, 4].map((i) => (
              <path
                key={i}
                opacity=".35"
                d={"M-80 " + (195 + i * 18) + " l130 70 h52 l175 94"}
              />
            ))}
            <path
              strokeDasharray="4 5"
              d="M75 188v78l190 102M420 83v94l-122 67M3 412l129-70 74 40"
            />
            {[
              [75, 266],
              [132, 342],
              [420, 177],
              [50, 301],
              [192, 215],
              [362, 100],
              [40, 390],
              [150, 130],
            ].map(([x, y], i) => (
              <circle
                key={x}
                cx={x}
                cy={y}
                r={i < 4 ? 4 : 2}
                fill="currentColor"
                stroke="white"
              />
            ))}
          </g>
        ))}
      </svg>
      <Suspense fallback={null}>
        <Core stage={step} />
      </Suspense>
      {[FileText, ShieldCheck, CalendarDays, GraduationCap].map((Icon, i) => (
        <button
          key={i}
          aria-label={stages[i + 1]}
          onClick={() => set(i + 1)}
          className={"sat s" + i + (step === i + 1 ? " lit" : "")}
        >
          <Icon />
        </button>
      ))}
      <button
        className="caption"
        onClick={() => set((step + 1) % 5)}
        title="Next illustrative stage"
      >
        <i /> 0{step + 1} / 05 &nbsp; {stages[step]} <ArrowRight />
      </button>
    </div>
  );
}
function Landing({ toggle, kb, report, status }: Data) {
  const [open, menu] = useState(false),
    [step, set] = useState(0);
  const r = report.model?.runs[0],
    h = report.search?.methods.find((m: Data) => m.mode === "hybrid");
  return (
    <main className="landing" id="home">
      <nav>
        <Brand />
        <div
          className={"links " + (open ? "open" : "")}
          onClick={() => menu(false)}
        >
          {[
            "Platform",
            "How it works",
            "Knowledge",
            "Governance",
            "Evaluation",
          ].map((x, i) => (
            <a key={x} href={"#part" + i}>
              {x}
            </a>
          ))}
        </div>
        <div className="row">
          <Theme toggle={toggle} />
          <a className="btn primary" href="#assistant">
            Launch workspace <ArrowUpRight />
          </a>
          <button
            className="icon mobile"
            aria-label="Menu"
            onClick={() => menu(!open)}
          >
            <Menu />
          </button>
        </div>
      </nav>
      <section className="hero" id="part0">
        <div className="intro">
          <label>
            <i /> AI-powered graduate admissions
          </label>
          <h1>
            Every question.
            <br />
            Grounded in
            <br />
            <em>evidence.</em>
          </h1>
          <p>
            MissDesk answers graduate admissions questions with official
            university sources and coordinates advising appointments with human
            oversight.
          </p>
          <div className="row">
            <a className="btn primary" href="#assistant">
              Launch MissDesk <ArrowRight />
            </a>
            <a className="btn" href="#part1">
              <Play /> Explore the agent
            </a>
          </div>
        </div>
        <Sculpture />
      </section>
      <div className="trust">
        {[BookOpenCheck, ShieldCheck, Workflow, HardDrive].map((Icon, i) => (
          <div key={i}>
            <Icon />
            {
              [
                "Source-backed answers",
                "Human oversight",
                "Traceable decisions",
                "Local inference",
              ][i]
            }
          </div>
        ))}
      </div>
      <section className="split" id="part1">
        <div>
          <label>How it works</label>
          <h2>
            From question to <em>decision.</em>
          </h2>
          {stages.map((s, i) => (
            <button
              key={s}
              className={"line " + (i === step ? "selected" : "")}
              onClick={() => set(i)}
            >
              0{i + 1} &nbsp; {s}
              <ArrowRight />
            </button>
          ))}
        </div>
        <article className="panel demo">
          <label>Illustrative conversation</label>
          <p className="bubble">{story[0]}</p>
          <img width="38" src="/mark.svg" alt="MissDesk" />
          <p aria-live="polite" key={step}>
            {step === 0
              ? "First, identify the program and whether the student is seeking a degree."
              : story[step]}
          </p>
          {step >= 1 && (
            <div className="note">
              <FileText /> Policy 205 · <mark>Non-degree admission</mark>
            </div>
          )}
          {step >= 2 && (
            <p>
              <Check /> Scope checked · Course access unresolved
            </p>
          )}
          {step === 4 ? (
            <a className="btn primary" href="#appointments">
              Explore appointments <ArrowRight />
            </a>
          ) : (
            <button className="primary" onClick={() => set(step + 1)}>
              Next stage <ArrowRight />
            </button>
          )}
        </article>
      </section>
      <section id="part2">
        <label>Institutional knowledge</label>
        <h2>
          Inside the <em>library.</em>
        </h2>
        <Metrics
          items={{
            "Downloaded sources": kb.downloaded_ok,
            Pages: kb.total_pages_ok,
            "Indexed passages": kb.chunks_indexed,
            "Academic units":
              kb.documents &&
              new Set(kb.documents.map((d: Data) => d.academic_unit)).size,
          }}
        />
        <p>
          University of St. Thomas · Index built{" "}
          {kb.built_at
            ? new Date(kb.built_at * 1000).toLocaleDateString()
            : "—"}
        </p>
        <a className="btn" href="#knowledge">
          Browse sources <ArrowRight />
        </a>
      </section>
      <section className="split" id="part3">
        <div>
          <label>AI governance</label>
          <h2>
            People stay <em>in control.</em>
          </h2>
          <a className="btn" href="#governance">
            Explore safeguards <ArrowRight />
          </a>
        </div>
        <div>
          {Object.entries({
            "Bounded execution":
              "The agent has a limit of " +
              (status.max_iterations ?? "—") +
              " iterations. Tool errors can trigger replanning.",
            "Human approval":
              "Students review appointment changes and transcript emails before execution.",
            "Evidence checks":
              "Claim checks and source references help flag conflicting policies for human review.",
            "Privacy and audit":
              "Demo profiles separate conversations. Input checks guard against instruction overrides. Selected decisions are logged. Demo identities are switchable.",
          }).map(([k, v]) => (
            <details key={k}>
              <summary>
                {k}
                <ChevronDown />
              </summary>
              <p>{v}</p>
            </details>
          ))}
        </div>
      </section>
      <section id="part4">
        <label>Evaluation · Local Llama</label>
        <h2>
          Measured <em>performance.</em>
        </h2>
        {r && (
          <>
            <Metrics
              items={{
                "Cases per run": r.total,
                "Mean task success":
                  report.model.aggregate.mean_pass_rate_pct + "%",
                "Tool trajectory · run 1": r.trajectory_accuracy_pct + "%",
                "Hybrid Hit@5": h.recall_at_5_pct + "%",
                "Hybrid MRR": h.mrr,
              }}
            />
            <p>
              {report.model.generated_at.slice(0, 10)} ·{" "}
              {report.model.runs_executed} model runs. P03 failed on citation
              output. Retrieval measured separately on {h.queries_evaluated}{" "}
              queries.
            </p>
          </>
        )}
        <a className="btn" href="#evaluation">
          Evaluation Lab <ArrowRight />
        </a>
      </section>
      <footer>
        <Brand />
        <h2>Bring your admissions questions.</h2>
        <a className="btn primary" href="#assistant">
          Launch MissDesk <ArrowRight />
        </a>
        <p>Independent academic prototype · No university endorsement</p>
        <div className="row">
          <a href={repo}>GitHub</a>
          {["README", "ARCHITECTURE", "AI_USE_DISCLOSURE"].map((k) => (
            <a key={k} href={docs + k + ".md"}>
              {k.replaceAll("_", " ")}
            </a>
          ))}
        </div>
      </footer>
    </main>
  );
}
function App() {
  const [hash, set] = useState(location.hash.slice(1)),
    [theme, change] = useState(localStorage.theme || "system"),
    [data, update] = useState<Data>({ kb: {}, report: {}, status: {} });
  useEffect(() => {
    const media = matchMedia("(prefers-color-scheme:dark)"),
      apply = () =>
        (document.documentElement.dataset.theme =
          theme === "system" ? (media.matches ? "dark" : "light") : theme);
    apply();
    localStorage.theme = theme;
    media.addEventListener("change", apply);
    return () => media.removeEventListener("change", apply);
  }, [theme]);
  useEffect(() => {
    function route() {
      set(location.hash.slice(1));
    }
    window.addEventListener("hashchange", route);
    function refresh() {
      for (const [k, p] of Object.entries({
        kb: "knowledge-base",
        report: "reports",
        status: "status",
      }))
        api("/api/" + p)
          .then((v) => update((d) => ({ ...d, [k]: v })))
          .catch(() => update((d) => ({ ...d, [k]: { error: true } })));
    }
    refresh();
    window.addEventListener("focus", refresh);
    return () => {
      window.removeEventListener("hashchange", route);
      window.removeEventListener("focus", refresh);
    };
  }, []);
  useEffect(() => {
    document.getElementById(hash)?.scrollIntoView();
  }, [hash]);
  const props = {
    ...data,
    theme,
    change,
    toggle: () =>
      change(
        document.documentElement.dataset.theme === "dark" ? "light" : "dark",
      ),
  };
  return !hash || hash === "home" || hash.startsWith("part") ? (
    <Landing {...props} />
  ) : (
    <Suspense fallback={<p role="status">Opening workspace…</p>}>
      <Workspace {...props} hash={hash} />
    </Suspense>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
